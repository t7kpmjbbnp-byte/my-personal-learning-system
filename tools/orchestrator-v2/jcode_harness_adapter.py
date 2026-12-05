"""JCode Harness v1.12 adapter contract (transport injected; no real daemon here).

The outbox is authoritative for dispatch intent. The remote server MUST provide
durable coordinator-scoped idempotency; lookup-before-retry is reconciliation,
not a substitute for server-side idempotency under concurrent requests.
"""
from __future__ import annotations

import hashlib
import json
import sqlite3
import time
from typing import Any, Protocol


class AdapterError(RuntimeError):
    pass


class UnsupportedCapability(AdapterError):
    pass


class IdempotencyConflict(AdapterError):
    pass


class Transport(Protocol):
    def hello(self) -> dict[str, Any]: ...
    def find_spawn(self, coordinator_session_id: str, idempotency_key: str) -> dict[str, Any] | None: ...
    def spawn(self, request: dict[str, Any]) -> dict[str, Any]: ...


def canonical_json(value: Any) -> str:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def digest(value: Any) -> str:
    return "sha256:" + hashlib.sha256(canonical_json(value).encode("utf-8")).hexdigest()


class SpawnOutbox:
    """Durable local intent/result ledger; safe to reopen after process restart."""

    def __init__(self, db_path: str):
        self.db = sqlite3.connect(db_path, isolation_level=None, timeout=5)
        self.db.row_factory = sqlite3.Row
        self.db.execute("PRAGMA busy_timeout=5000")
        self.db.execute("""
            CREATE TABLE IF NOT EXISTS jcode_spawn_outbox (
              coordinator_session_id TEXT NOT NULL,
              idempotency_key TEXT NOT NULL,
              request_digest TEXT NOT NULL,
              request_json TEXT NOT NULL,
              status TEXT NOT NULL CHECK(status IN ('INTENT','DISPATCHED')),
              worker_session_id TEXT,
              lane_id TEXT,
              created_at REAL NOT NULL,
              updated_at REAL NOT NULL,
              PRIMARY KEY(coordinator_session_id, idempotency_key),
              CHECK((status='INTENT' AND worker_session_id IS NULL) OR
                    (status='DISPATCHED' AND worker_session_id IS NOT NULL))
            )
        """)

    def close(self) -> None:
        self.db.close()

    def prepare(self, coordinator_session_id: str, idempotency_key: str,
                request: dict[str, Any]) -> sqlite3.Row:
        if not coordinator_session_id or not idempotency_key:
            raise AdapterError("coordinator session and idempotency key are required")
        request_digest = digest(request)
        now = time.time()
        self.db.execute("BEGIN IMMEDIATE")
        try:
            row = self.db.execute(
                "SELECT * FROM jcode_spawn_outbox WHERE coordinator_session_id=? AND idempotency_key=?",
                (coordinator_session_id, idempotency_key)).fetchone()
            if row:
                if row["request_digest"] != request_digest:
                    raise IdempotencyConflict("same idempotency key used with changed request")
            else:
                self.db.execute("""
                    INSERT INTO jcode_spawn_outbox
                    (coordinator_session_id,idempotency_key,request_digest,request_json,
                     status,created_at,updated_at)
                    VALUES(?,?,?,?, 'INTENT',?,?)
                """, (coordinator_session_id, idempotency_key, request_digest,
                      canonical_json(request), now, now))
            self.db.execute("COMMIT")
        except Exception:
            self.db.execute("ROLLBACK")
            raise
        return self.db.execute(
            "SELECT * FROM jcode_spawn_outbox WHERE coordinator_session_id=? AND idempotency_key=?",
            (coordinator_session_id, idempotency_key)).fetchone()

    def record_result(self, coordinator_session_id: str, idempotency_key: str,
                      request_digest: str, result: dict[str, Any]) -> sqlite3.Row:
        session_id = result.get("worker_session_id")
        if not isinstance(session_id, str) or not session_id:
            raise AdapterError("JCode response missing exact worker_session_id")
        lane_id = result.get("lane_id")
        self.db.execute("BEGIN IMMEDIATE")
        try:
            row = self.db.execute(
                "SELECT request_digest,worker_session_id FROM jcode_spawn_outbox "
                "WHERE coordinator_session_id=? AND idempotency_key=?",
                (coordinator_session_id, idempotency_key)).fetchone()
            if not row or row["request_digest"] != request_digest:
                raise AdapterError("outbox intent changed or missing")
            if row["worker_session_id"] and row["worker_session_id"] != session_id:
                raise AdapterError("server returned a different session for committed idempotency key")
            self.db.execute("""
                UPDATE jcode_spawn_outbox
                SET status='DISPATCHED',worker_session_id=?,lane_id=?,updated_at=?
                WHERE coordinator_session_id=? AND idempotency_key=? AND request_digest=?
            """, (session_id, lane_id, time.time(), coordinator_session_id,
                  idempotency_key, request_digest))
            self.db.execute("COMMIT")
        except Exception:
            self.db.execute("ROLLBACK")
            raise
        return self.db.execute(
            "SELECT * FROM jcode_spawn_outbox WHERE coordinator_session_id=? AND idempotency_key=?",
            (coordinator_session_id, idempotency_key)).fetchone()

    def get(self, coordinator_session_id: str, idempotency_key: str) -> sqlite3.Row | None:
        return self.db.execute(
            "SELECT * FROM jcode_spawn_outbox WHERE coordinator_session_id=? AND idempotency_key=?",
            (coordinator_session_id, idempotency_key)).fetchone()


class JCodeHarnessAdapter:
    REQUIRED_CAPABILITY = "swarm_control_v1"

    def __init__(self, transport: Transport, outbox: SpawnOutbox):
        self.transport = transport
        self.outbox = outbox
        hello = transport.hello()
        if hello.get("api_version_major") != 1 or hello.get("api_version_minor", 0) < 12:
            raise UnsupportedCapability("Harness API v1.12 or newer is required")
        if self.REQUIRED_CAPABILITY not in hello.get("capabilities", []):
            raise UnsupportedCapability("server did not negotiate swarm_control_v1")

    def spawn(self, coordinator_session_id: str, idempotency_key: str,
              request: dict[str, Any]) -> dict[str, Any]:
        row = self.outbox.prepare(coordinator_session_id, idempotency_key, request)
        if row["status"] == "DISPATCHED":
            return {"worker_session_id": row["worker_session_id"],
                    "lane_id": row["lane_id"], "reused_existing": True}

        # Always reconcile before dispatch. If the prior process died after the
        # remote spawn, lookup returns its exact session; otherwise retry spawn.
        existing = self.transport.find_spawn(coordinator_session_id, idempotency_key)
        if existing is None:
            wire_request = {
                "coordinator_session_id": coordinator_session_id,
                "idempotency_key": idempotency_key,
                "request_digest": row["request_digest"],
                **request,
            }
            existing = self.transport.spawn(wire_request)

        if existing.get("idempotency_key") != idempotency_key:
            raise AdapterError("JCode response idempotency key missing or mismatched")
        if existing.get("request_digest") != row["request_digest"]:
            raise AdapterError("JCode response request digest missing or mismatched")
        saved = self.outbox.record_result(
            coordinator_session_id, idempotency_key, row["request_digest"], existing)
        return {"worker_session_id": saved["worker_session_id"],
                "lane_id": saved["lane_id"], "reused_existing": bool(existing.get("reused_existing", False))}
