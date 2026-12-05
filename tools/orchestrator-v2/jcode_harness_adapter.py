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
from typing import Any, Callable, Protocol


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
    def find_await(self, coordinator_session_id: str, idempotency_key: str) -> dict[str, Any] | None: ...
    def await_members(self, request: dict[str, Any]) -> dict[str, Any]: ...
    def list_members(self, request: dict[str, Any]) -> dict[str, Any]: ...
    def stop(self, request: dict[str, Any]) -> dict[str, Any]: ...
    def get_report(self, request: dict[str, Any]) -> dict[str, Any]: ...


def canonical_json(value: Any) -> str:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def digest(value: Any) -> str:
    return "sha256:" + hashlib.sha256(canonical_json(value).encode("utf-8")).hexdigest()


class SpawnOutbox:
    """Durable local intent/result ledger; safe to reopen after process restart."""

    def __init__(self, db_path: str):
        self.db = sqlite3.connect(db_path, isolation_level=None, timeout=5, check_same_thread=False)
        self.db.row_factory = sqlite3.Row
        self.db.execute("PRAGMA busy_timeout=5000")
        self.db.execute("""
            CREATE TABLE IF NOT EXISTS jcode_await_outbox (
              coordinator_session_id TEXT NOT NULL,
              idempotency_key TEXT NOT NULL,
              request_digest TEXT NOT NULL,
              request_json TEXT NOT NULL,
              dependency_id TEXT,
              status TEXT NOT NULL CHECK(status IN ('INTENT','REGISTERED')),
              created_at REAL NOT NULL,
              updated_at REAL NOT NULL,
              PRIMARY KEY(coordinator_session_id, idempotency_key),
              CHECK((status='INTENT' AND dependency_id IS NULL) OR
                    (status='REGISTERED' AND dependency_id IS NOT NULL))
            )
        """)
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

    def prepare_await(self, coordinator_session_id: str, idempotency_key: str,
                      request: dict[str, Any]) -> sqlite3.Row:
        request_digest = digest(request)
        now = time.time()
        self.db.execute("BEGIN IMMEDIATE")
        try:
            row = self.db.execute(
                "SELECT * FROM jcode_await_outbox WHERE coordinator_session_id=? AND idempotency_key=?",
                (coordinator_session_id, idempotency_key)).fetchone()
            if row:
                if row["request_digest"] != request_digest:
                    raise IdempotencyConflict("await key reused with changed request")
            else:
                self.db.execute("""
                    INSERT INTO jcode_await_outbox
                    (coordinator_session_id,idempotency_key,request_digest,request_json,
                     status,created_at,updated_at)
                    VALUES(?,?,?,?, 'INTENT',?,?)
                """, (coordinator_session_id,idempotency_key,request_digest,
                      canonical_json(request),now,now))
            self.db.execute("COMMIT")
        except Exception:
            self.db.execute("ROLLBACK")
            raise
        return self.db.execute(
            "SELECT * FROM jcode_await_outbox WHERE coordinator_session_id=? AND idempotency_key=?",
            (coordinator_session_id,idempotency_key)).fetchone()

    def record_await(self, coordinator_session_id: str, idempotency_key: str,
                     request_digest: str, result: dict[str, Any]) -> sqlite3.Row:
        dependency_id = result.get("dependency_id")
        if not isinstance(dependency_id, str) or not dependency_id:
            raise AdapterError("JCode await response missing typed dependency_id")
        self.db.execute("BEGIN IMMEDIATE")
        try:
            row = self.db.execute(
                "SELECT request_digest,dependency_id FROM jcode_await_outbox "
                "WHERE coordinator_session_id=? AND idempotency_key=?",
                (coordinator_session_id,idempotency_key)).fetchone()
            if not row or row["request_digest"] != request_digest:
                raise AdapterError("await outbox intent changed or missing")
            if row["dependency_id"] and row["dependency_id"] != dependency_id:
                raise AdapterError("server changed dependency ID for committed await key")
            self.db.execute("""
                UPDATE jcode_await_outbox SET dependency_id=?,status='REGISTERED',updated_at=?
                WHERE coordinator_session_id=? AND idempotency_key=? AND request_digest=?
            """, (dependency_id,time.time(),coordinator_session_id,idempotency_key,request_digest))
            self.db.execute("COMMIT")
        except Exception:
            self.db.execute("ROLLBACK")
            raise
        return self.db.execute(
            "SELECT * FROM jcode_await_outbox WHERE coordinator_session_id=? AND idempotency_key=?",
            (coordinator_session_id,idempotency_key)).fetchone()

    def get_await(self, coordinator_session_id: str, idempotency_key: str) -> sqlite3.Row | None:
        return self.db.execute(
            "SELECT * FROM jcode_await_outbox WHERE coordinator_session_id=? AND idempotency_key=?",
            (coordinator_session_id,idempotency_key)).fetchone()


class JCodeHarnessAdapter:
    REQUIRED_CAPABILITY = "swarm_control_v1"

    def __init__(self, transport: Transport, outbox: SpawnOutbox,\n                 approval_verifier: Callable[[dict[str, Any], dict[str, str]], bool] | None = None):
        self.transport = transport
        self.outbox = outbox
        self.approval_verifier = approval_verifier
        hello = transport.hello()
        if hello.get("api_version_major") != 1 or hello.get("api_version_minor", 0) < 12:
            raise UnsupportedCapability("Harness API v1.12 or newer is required")
        if self.REQUIRED_CAPABILITY not in hello.get("capabilities", []):
            raise UnsupportedCapability("server did not negotiate swarm_control_v1")

    def list_members(self, coordinator_session_id: str, swarm_id: str) -> dict[str, Any]:
        """Read a typed member snapshot; this is informational, never completion evidence."""
        if not coordinator_session_id or not swarm_id:
            raise AdapterError("coordinator session and swarm ID are required")
        request = {"coordinator_session_id": coordinator_session_id, "swarm_id": swarm_id}
        result = self.transport.list_members(request)
        if result.get("coordinator_session_id") != coordinator_session_id:
            raise AdapterError("JCode list response coordinator binding missing or mismatched")
        if result.get("swarm_id") != swarm_id:
            raise AdapterError("JCode list response swarm binding missing or mismatched")
        members = result.get("members")
        if not isinstance(members, list):
            raise AdapterError("JCode list response members must be a typed array")
        seen: set[str] = set()
        normalized = []
        for member in members:
            if not isinstance(member, dict):
                raise AdapterError("JCode list member must be an object")
            session_id = member.get("worker_session_id")
            status = member.get("status")
            if not isinstance(session_id, str) or not session_id or session_id in seen:
                raise AdapterError("JCode list member session ID missing or duplicated")
            if not isinstance(status, str) or not status:
                raise AdapterError("JCode list member status missing")
            seen.add(session_id)
            normalized.append({"worker_session_id": session_id, "status": status,
                               "lane_id": member.get("lane_id")})
        return {"coordinator_session_id": coordinator_session_id, "swarm_id": swarm_id,
                "members": normalized, "informational_only": True}

    def stop_swarm(self, coordinator_session_id: str, swarm_id: str,
                   authorization: dict[str, Any]) -> dict[str, Any]:
        """Stop requires an explicit scope-bound approval receipt."""
        if not isinstance(authorization, dict):
            raise AdapterError("explicit stop authorization receipt is required")
        if self.approval_verifier is None:
            raise AdapterError("trusted approval verifier is not configured; stop is disabled")
        expected = {"approved": True, "action": "stop",
                    "coordinator_session_id": coordinator_session_id, "swarm_id": swarm_id}
        if any(authorization.get(k) != v for k, v in expected.items()):
            raise AdapterError("stop authorization scope/action/approval is invalid")
        approval_id = authorization.get("approval_id")
        if not isinstance(approval_id, str) or not approval_id.strip():
            raise AdapterError("stop authorization approval_id is required")
        scope = {"action": "stop", "coordinator_session_id": coordinator_session_id,
                 "swarm_id": swarm_id}
        try:
            verified = self.approval_verifier(dict(authorization), scope)
        except Exception as exc:
            raise AdapterError("trusted approval verification failed") from exc
        if verified is not True:
            raise AdapterError("stop authorization signature/issuer/scope was not verified")
        result = self.transport.stop({"coordinator_session_id": coordinator_session_id,
                                      "swarm_id": swarm_id, "approval_id": approval_id})
        if result.get("coordinator_session_id") != coordinator_session_id or result.get("swarm_id") != swarm_id:
            raise AdapterError("JCode stop response scope binding missing or mismatched")
        status = result.get("status")
        if status not in {"stop_requested", "already_stopped"}:
            raise AdapterError("JCode stop response status is invalid")
        return {"coordinator_session_id": coordinator_session_id, "swarm_id": swarm_id,
                "status": status, "approval_id": approval_id}

    def get_report(self, coordinator_session_id: str, swarm_id: str,
                   worker_session_id: str) -> dict[str, Any]:
        """Return diagnostics only; reports are never trusted task evidence."""
        result = self.transport.get_report({"coordinator_session_id": coordinator_session_id,
                                            "swarm_id": swarm_id,
                                            "worker_session_id": worker_session_id})
        for key, expected in (("coordinator_session_id", coordinator_session_id),
                              ("swarm_id", swarm_id), ("worker_session_id", worker_session_id)):
            if result.get(key) != expected:
                raise AdapterError(f"JCode report {key} binding missing or mismatched")
        status, summary = result.get("status"), result.get("summary")
        if not isinstance(status, str) or not status or not isinstance(summary, str):
            raise AdapterError("JCode report status and summary must be typed strings")
        return {"coordinator_session_id": coordinator_session_id, "swarm_id": swarm_id,
                "worker_session_id": worker_session_id, "status": status,
                "summary": summary, "trusted_evidence": False}

    def await_members(self, coordinator_session_id: str, idempotency_key: str,
                      request: dict[str, Any]) -> dict[str, Any]:
        row = self.outbox.prepare_await(coordinator_session_id,idempotency_key,request)
        if row["status"] == "REGISTERED":
            return {"dependency_id": row["dependency_id"], "reused_existing": True}
        existing = self.transport.find_await(coordinator_session_id,idempotency_key)
        if existing is None:
            wire_request = {
                "coordinator_session_id": coordinator_session_id,
                "idempotency_key": idempotency_key,
                "request_digest": row["request_digest"],
                **request,
            }
            existing = self.transport.await_members(wire_request)
        if existing.get("idempotency_key") != idempotency_key:
            raise AdapterError("JCode await idempotency key missing or mismatched")
        if existing.get("request_digest") != row["request_digest"]:
            raise AdapterError("JCode await request digest missing or mismatched")
        dependency_id = existing.get("dependency_id")
        if not isinstance(dependency_id,str) or not dependency_id:
            raise AdapterError("JCode await response missing typed dependency_id")
        if existing.get("completed") and existing.get("timed_out"):
            raise AdapterError("await cannot be both completed and timed out")
        saved = self.outbox.record_await(
            coordinator_session_id,idempotency_key,row["request_digest"],existing)
        return {"dependency_id": saved["dependency_id"],
                "completed": bool(existing.get("completed",False)),
                "timed_out": bool(existing.get("timed_out",False)),
                "reused_existing": bool(existing.get("reused_existing",False))}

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
