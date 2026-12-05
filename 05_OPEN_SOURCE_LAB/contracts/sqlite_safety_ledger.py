"""Synthetic SQLite approval and execution-claim ledgers.

This module persists approval bindings and execution claims only. It does not
authenticate approvals, authorize operations, or execute side effects.
Uses Python's standard-library sqlite3; keep the database on local storage.
"""
from __future__ import annotations

import hashlib
import json
import re
import sqlite3
import uuid
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterator


_SCHEMA_VERSION = 2
_PLAN_HASH = re.compile(r"^sha256:[a-f0-9]{64}$")
_TASK_ID = re.compile(r"^task_[A-Za-z0-9_-]{8,80}$")
_NONCE = re.compile(r"^[A-Za-z0-9_-]{16,128}$")
_APPROVAL_ID = re.compile(r"^[A-Za-z0-9_-]{8,128}$")
_IDEMPOTENCY_KEY = re.compile(r"^[A-Za-z0-9_.:-]{16,256}$")
_TERMINAL_STATES = {"succeeded", "failed", "uncertain", "blocked"}


def _timestamp(value: str) -> datetime:
    if not isinstance(value, str):
        raise ValueError("timestamp must be a string")
    parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if parsed.tzinfo is None:
        raise ValueError("timestamp must include a timezone")
    return parsed.astimezone(timezone.utc)


def _iso(value: datetime) -> str:
    return value.astimezone(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


def _canonical(value: Any) -> str:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


class SQLiteSafetyLedger:
    """Local durable ledger with atomic nonce reservation and idempotent claims.

    The caller must independently authenticate an approval before calling
    reserve_approval. This class treats its input as already verified claims;
    it is not an identity provider or cryptographic verifier.
    """

    def __init__(self, database_path: str | Path, *, timeout_seconds: float = 5.0):
        if str(database_path) == ":memory:":
            raise ValueError("use a file-backed SQLite database for durability tests")
        self.database_path = str(Path(database_path))
        self.timeout_seconds = timeout_seconds
        Path(self.database_path).parent.mkdir(parents=True, exist_ok=True)
        self._initialize()

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(
            self.database_path,
            timeout=self.timeout_seconds,
            isolation_level=None,
        )
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys = ON")
        connection.execute(f"PRAGMA busy_timeout = {int(self.timeout_seconds * 1000)}")
        connection.execute("PRAGMA synchronous = FULL")
        return connection

    @contextmanager
    def _transaction(self) -> Iterator[sqlite3.Connection]:
        connection = self._connect()
        try:
            connection.execute("BEGIN IMMEDIATE")
            yield connection
            connection.commit()
        except Exception:
            connection.rollback()
            raise
        finally:
            connection.close()

    def _initialize(self) -> None:
        connection = self._connect()
        try:
            connection.executescript(
                """
                CREATE TABLE IF NOT EXISTS ledger_meta (
                    singleton INTEGER PRIMARY KEY CHECK (singleton = 1),
                    schema_version INTEGER NOT NULL
                );

                CREATE TABLE IF NOT EXISTS approval_records (
                    approval_id TEXT PRIMARY KEY,
                    task_id TEXT NOT NULL,
                    plan_hash TEXT NOT NULL,
                    capabilities_json TEXT NOT NULL,
                    resources_json TEXT NOT NULL,
                    approver_id TEXT NOT NULL,
                    approved_at TEXT NOT NULL,
                    expires_at TEXT NOT NULL,
                    nonce_hash TEXT NOT NULL UNIQUE,
                    recorded_at TEXT NOT NULL,
                    policy_decision_id TEXT,
                    policy_decision_digest TEXT,
                    CHECK (
                        (policy_decision_id IS NULL AND policy_decision_digest IS NULL)
                        OR
                        (policy_decision_id IS NOT NULL AND policy_decision_digest IS NOT NULL)
                    )
                );

                CREATE TABLE IF NOT EXISTS nonce_reservations (
                    nonce_hash TEXT PRIMARY KEY,
                    approval_id TEXT NOT NULL UNIQUE REFERENCES approval_records(approval_id),
                    reserved_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS execution_claims (
                    claim_id TEXT NOT NULL UNIQUE,
                    idempotency_key TEXT PRIMARY KEY,
                    approval_id TEXT NOT NULL REFERENCES approval_records(approval_id),
                    task_id TEXT NOT NULL,
                    plan_hash TEXT NOT NULL,
                    capability TEXT NOT NULL,
                    resource_id TEXT NOT NULL,
                    resource_scope TEXT NOT NULL,
                    operation TEXT NOT NULL,
                    state TEXT NOT NULL CHECK (
                        state IN ('claimed', 'running', 'succeeded', 'failed', 'uncertain', 'blocked')
                    ),
                    claimed_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS ledger_events (
                    event_id TEXT PRIMARY KEY,
                    event_type TEXT NOT NULL,
                    entity_type TEXT NOT NULL,
                    entity_id TEXT NOT NULL,
                    occurred_at TEXT NOT NULL,
                    details_json TEXT NOT NULL
                );

                CREATE INDEX IF NOT EXISTS idx_claims_state ON execution_claims(state);
                CREATE INDEX IF NOT EXISTS idx_events_entity ON ledger_events(entity_type, entity_id);

                CREATE TRIGGER IF NOT EXISTS approval_policy_binding_pair_insert
                BEFORE INSERT ON approval_records
                WHEN (NEW.policy_decision_id IS NULL) != (NEW.policy_decision_digest IS NULL)
                BEGIN SELECT RAISE(ABORT, 'policy decision binding must be complete'); END;

                CREATE TRIGGER IF NOT EXISTS approval_policy_binding_pair_update
                BEFORE UPDATE OF policy_decision_id, policy_decision_digest ON approval_records
                WHEN (NEW.policy_decision_id IS NULL) != (NEW.policy_decision_digest IS NULL)
                BEGIN SELECT RAISE(ABORT, 'policy decision binding must be complete'); END;

                CREATE TRIGGER IF NOT EXISTS approval_records_no_update
                BEFORE UPDATE ON approval_records
                BEGIN SELECT RAISE(ABORT, 'approval records are immutable'); END;

                CREATE TRIGGER IF NOT EXISTS approval_records_no_delete
                BEFORE DELETE ON approval_records
                BEGIN SELECT RAISE(ABORT, 'approval records are immutable'); END;

                CREATE TRIGGER IF NOT EXISTS nonce_reservations_no_update
                BEFORE UPDATE ON nonce_reservations
                BEGIN SELECT RAISE(ABORT, 'nonce reservations are immutable'); END;

                CREATE TRIGGER IF NOT EXISTS nonce_reservations_no_delete
                BEFORE DELETE ON nonce_reservations
                BEGIN SELECT RAISE(ABORT, 'nonce reservations are immutable'); END;

                CREATE TRIGGER IF NOT EXISTS ledger_events_no_update
                BEFORE UPDATE ON ledger_events
                BEGIN SELECT RAISE(ABORT, 'ledger events are append-only'); END;

                CREATE TRIGGER IF NOT EXISTS ledger_events_no_delete
                BEFORE DELETE ON ledger_events
                BEGIN SELECT RAISE(ABORT, 'ledger events are append-only'); END;

                CREATE TRIGGER IF NOT EXISTS claims_identity_immutable
                BEFORE UPDATE OF claim_id, idempotency_key, approval_id, task_id,
                    plan_hash, capability, resource_id, resource_scope, operation, claimed_at
                ON execution_claims
                BEGIN SELECT RAISE(ABORT, 'claim identity fields are immutable'); END;

                CREATE TRIGGER IF NOT EXISTS claims_valid_transition
                BEFORE UPDATE OF state ON execution_claims
                WHEN NOT (
                    (OLD.state = 'claimed' AND NEW.state IN ('running', 'uncertain', 'blocked'))
                    OR
                    (OLD.state = 'running' AND NEW.state IN ('succeeded', 'failed', 'uncertain', 'blocked'))
                )
                BEGIN SELECT RAISE(ABORT, 'invalid execution claim state transition'); END;

                CREATE TRIGGER IF NOT EXISTS claims_no_delete
                BEFORE DELETE ON execution_claims
                BEGIN SELECT RAISE(ABORT, 'execution claims are retained'); END;
                """
            )
            row = connection.execute(
                "SELECT schema_version FROM ledger_meta WHERE singleton = 1"
            ).fetchone()
            if row is None:
                connection.execute(
                    "INSERT INTO ledger_meta(singleton, schema_version) VALUES (1, ?)",
                    (_SCHEMA_VERSION,),
                )
            elif row["schema_version"] == 1:
                columns = {item["name"] for item in connection.execute(
                    "PRAGMA table_info(approval_records)"
                ).fetchall()}
                if "policy_decision_id" not in columns:
                    connection.execute("ALTER TABLE approval_records ADD COLUMN policy_decision_id TEXT")
                if "policy_decision_digest" not in columns:
                    connection.execute("ALTER TABLE approval_records ADD COLUMN policy_decision_digest TEXT")
                connection.execute(
                    "UPDATE ledger_meta SET schema_version = ? WHERE singleton = 1",
                    (_SCHEMA_VERSION,),
                )
                connection.commit()
            elif row["schema_version"] != _SCHEMA_VERSION:
                raise RuntimeError("unsupported safety ledger schema version")
            else:
                columns = {item["name"] for item in connection.execute(
                    "PRAGMA table_info(approval_records)"
                ).fetchall()}
                if not {"policy_decision_id", "policy_decision_digest"}.issubset(columns):
                    raise RuntimeError("safety ledger schema metadata does not match approval_records")
        finally:
            connection.close()

    @staticmethod
    def _validate_approval(approval: dict[str, Any], now: str) -> dict[str, str]:
        if not isinstance(approval, dict):
            raise ValueError("approval must be an object")
        required = (
            "schemaVersion", "approvalId", "taskId", "planHash", "capabilities", "resources",
            "approverId", "approvedAt", "expiresAt", "nonce",
        )
        if any(key not in approval for key in required):
            raise ValueError("approval is missing required fields")
        if approval["schemaVersion"] not in (1, 2):
            raise ValueError("unsupported approval schemaVersion")
        if approval["schemaVersion"] == 2:
            if (not isinstance(approval.get("policyDecisionId"), str)
                    or not _APPROVAL_ID.fullmatch(approval["policyDecisionId"])):
                raise ValueError("invalid policyDecisionId")
            if (not isinstance(approval.get("policyDecisionDigest"), str)
                    or not _PLAN_HASH.fullmatch(approval["policyDecisionDigest"])):
                raise ValueError("invalid policyDecisionDigest")
        elif "policyDecisionId" in approval or "policyDecisionDigest" in approval:
            raise ValueError("v1 approval cannot contain v2 policy decision bindings")
        if not isinstance(approval["approvalId"], str) or not _APPROVAL_ID.fullmatch(approval["approvalId"]):
            raise ValueError("invalid approvalId")
        if not isinstance(approval["taskId"], str) or not _TASK_ID.fullmatch(approval["taskId"]):
            raise ValueError("invalid taskId")
        if not isinstance(approval["planHash"], str) or not _PLAN_HASH.fullmatch(approval["planHash"]):
            raise ValueError("invalid planHash")
        if not isinstance(approval["approverId"], str) or not approval["approverId"]:
            raise ValueError("invalid approverId")
        if not isinstance(approval["nonce"], str) or not _NONCE.fullmatch(approval["nonce"]):
            raise ValueError("invalid nonce")
        if not isinstance(approval["capabilities"], list) or not all(
            isinstance(item, str) and item for item in approval["capabilities"]
        ):
            raise ValueError("invalid capabilities")
        if not isinstance(approval["resources"], list) or not all(
            isinstance(item, dict)
            and isinstance(item.get("resourceId"), str)
            and isinstance(item.get("scope"), str)
            for item in approval["resources"]
        ):
            raise ValueError("invalid resources")
        current = _timestamp(now)
        approved = _timestamp(approval["approvedAt"])
        expires = _timestamp(approval["expiresAt"])
        if approved > current or expires <= current or expires <= approved:
            raise ValueError("approval is not currently valid")
        return {
            "approval_id": approval["approvalId"],
            "task_id": approval["taskId"],
            "plan_hash": approval["planHash"],
            "approver_id": approval["approverId"],
            "approved_at": _iso(approved),
            "expires_at": _iso(expires),
            "recorded_at": _iso(current),
            "nonce_hash": hashlib.sha256(approval["nonce"].encode("utf-8")).hexdigest(),
            "capabilities_json": _canonical(sorted(set(approval["capabilities"]))),
            "resources_json": _canonical(sorted(
                approval["resources"],
                key=lambda item: (item["resourceId"], item["scope"], item.get("version", "")),
            )),
            "policy_decision_id": approval.get("policyDecisionId"),
            "policy_decision_digest": approval.get("policyDecisionDigest"),
        }

    def reserve_approval(self, approval: dict[str, Any], now: str) -> bool:
        """Atomically persist an approval binding and reserve its nonce once.

        Returns False for duplicate approval IDs/nonces. Invalid or expired
        claims raise ValueError. The raw nonce is never stored.
        """
        values = self._validate_approval(approval, now)
        with self._transaction() as connection:
            duplicate = connection.execute(
                """
                SELECT 1 FROM approval_records
                WHERE approval_id = ? OR nonce_hash = ?
                """,
                (values["approval_id"], values["nonce_hash"]),
            ).fetchone()
            if duplicate is not None:
                return False
            connection.execute(
                    """
                    INSERT INTO approval_records(
                        approval_id, task_id, plan_hash, capabilities_json,
                        resources_json, approver_id, approved_at, expires_at,
                        nonce_hash, recorded_at, policy_decision_id, policy_decision_digest
                    ) VALUES (
                        :approval_id, :task_id, :plan_hash, :capabilities_json,
                        :resources_json, :approver_id, :approved_at, :expires_at,
                        :nonce_hash, :recorded_at, :policy_decision_id, :policy_decision_digest
                    )
                    """,
                    values,
                )
            connection.execute(
                """
                INSERT INTO nonce_reservations(nonce_hash, approval_id, reserved_at)
                VALUES (?, ?, ?)
                """,
                (values["nonce_hash"], values["approval_id"], values["recorded_at"]),
            )
            self._append_event(
                connection, "approval_reserved", "approval",
                values["approval_id"], values["recorded_at"],
                {
                    "taskId": values["task_id"],
                    "planHash": values["plan_hash"],
                    **({"policyDecisionId": values["policy_decision_id"],
                        "policyDecisionDigest": values["policy_decision_digest"]}
                       if values["policy_decision_id"] is not None else {}),
                },
            )
        return True

    def claim_execution(
        self,
        *,
        idempotency_key: str,
        approval_id: str,
        task_id: str,
        plan_hash: str,
        capability: str,
        resource_id: str,
        resource_scope: str,
        operation: str,
        now: str,
    ) -> dict[str, Any]:
        """Record a single-use claim; this method never performs the operation."""
        if not isinstance(idempotency_key, str) or not _IDEMPOTENCY_KEY.fullmatch(idempotency_key):
            raise ValueError("invalid idempotency key")
        if not isinstance(task_id, str) or not _TASK_ID.fullmatch(task_id):
            raise ValueError("invalid task ID")
        if not isinstance(plan_hash, str) or not _PLAN_HASH.fullmatch(plan_hash):
            raise ValueError("invalid plan hash")
        if not all(isinstance(v, str) and v for v in (approval_id, capability, resource_id, resource_scope, operation)):
            raise ValueError("claim binding fields must be non-empty strings")
        claimed_at = _iso(_timestamp(now))
        with self._transaction() as connection:
            existing = connection.execute(
                "SELECT * FROM execution_claims WHERE idempotency_key = ?",
                (idempotency_key,),
            ).fetchone()
            if existing is not None:
                same_binding = all(existing[key] == value for key, value in {
                    "approval_id": approval_id, "task_id": task_id,
                    "plan_hash": plan_hash, "capability": capability,
                    "resource_id": resource_id, "resource_scope": resource_scope,
                    "operation": operation,
                }.items())
                return {
                    "status": "replay" if same_binding else "conflict",
                    "claim": dict(existing),
                }

            approval = connection.execute(
                "SELECT task_id, plan_hash, expires_at, capabilities_json, resources_json FROM approval_records WHERE approval_id = ?",
                (approval_id,),
            ).fetchone()
            if approval is None:
                return {"status": "denied", "reasonCode": "APPROVAL_NOT_RECORDED"}
            if approval["task_id"] != task_id or approval["plan_hash"] != plan_hash:
                return {"status": "denied", "reasonCode": "APPROVAL_BINDING_MISMATCH"}
            approved_capabilities = set(json.loads(approval["capabilities_json"]))
            if capability not in approved_capabilities:
                return {"status": "denied", "reasonCode": "CAPABILITY_NOT_APPROVED"}
            approved_resources = json.loads(approval["resources_json"])
            if not any(
                item.get("resourceId") == resource_id and item.get("scope") == resource_scope
                for item in approved_resources
            ):
                return {"status": "denied", "reasonCode": "RESOURCE_SCOPE_NOT_APPROVED"}
            if _timestamp(approval["expires_at"]) <= _timestamp(now):
                return {"status": "denied", "reasonCode": "APPROVAL_EXPIRED"}

            claim_id = "claim_" + uuid.uuid4().hex
            connection.execute(
                """
                INSERT INTO execution_claims(
                    claim_id, idempotency_key, approval_id, task_id, plan_hash,
                    capability, resource_id, resource_scope, operation, state, claimed_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 'claimed', ?, ?)
                """,
                (
                    claim_id, idempotency_key, approval_id, task_id, plan_hash,
                    capability, resource_id, resource_scope, operation, claimed_at, claimed_at,
                ),
            )
            self._append_event(
                connection, "execution_claimed", "execution_claim",
                claim_id, claimed_at,
                {"taskId": task_id, "planHash": plan_hash, "idempotencyKeyHash":
                 hashlib.sha256(idempotency_key.encode("utf-8")).hexdigest()},
            )
            row = connection.execute(
                "SELECT * FROM execution_claims WHERE idempotency_key = ?",
                (idempotency_key,),
            ).fetchone()
            return {"status": "created", "claim": dict(row)}

    def start_claim(self, idempotency_key: str, now: str) -> bool:
        timestamp = _iso(_timestamp(now))
        with self._transaction() as connection:
            row = connection.execute(
                "SELECT claim_id, state FROM execution_claims WHERE idempotency_key = ?",
                (idempotency_key,),
            ).fetchone()
            if row is None or row["state"] != "claimed":
                return False
            connection.execute(
                "UPDATE execution_claims SET state = 'running', updated_at = ? WHERE idempotency_key = ?",
                (timestamp, idempotency_key),
            )
            self._append_event(
                connection, "execution_started", "execution_claim",
                row["claim_id"], timestamp, {},
            )
        return True

    def finish_claim(self, idempotency_key: str, outcome: str, now: str) -> bool:
        if outcome not in _TERMINAL_STATES:
            raise ValueError("invalid terminal outcome")
        timestamp = _iso(_timestamp(now))
        with self._transaction() as connection:
            row = connection.execute(
                "SELECT claim_id, state FROM execution_claims WHERE idempotency_key = ?",
                (idempotency_key,),
            ).fetchone()
            if row is None or row["state"] != "running":
                return False
            connection.execute(
                "UPDATE execution_claims SET state = ?, updated_at = ? WHERE idempotency_key = ?",
                (outcome, timestamp, idempotency_key),
            )
            self._append_event(
                connection, "execution_" + outcome, "execution_claim",
                row["claim_id"], timestamp, {},
            )
        return True

    def recover_inflight(self, now: str) -> int:
        """Conservatively mark claimed/running records uncertain after restart."""
        timestamp = _iso(_timestamp(now))
        recovered = 0
        with self._transaction() as connection:
            rows = connection.execute(
                "SELECT claim_id, idempotency_key FROM execution_claims WHERE state IN ('claimed', 'running')"
            ).fetchall()
            for row in rows:
                connection.execute(
                    "UPDATE execution_claims SET state = 'uncertain', updated_at = ? WHERE idempotency_key = ?",
                    (timestamp, row["idempotency_key"]),
                )
                self._append_event(
                    connection, "execution_recovered_uncertain", "execution_claim",
                    row["claim_id"], timestamp, {},
                )
                recovered += 1
        return recovered

    def get_approval(self, approval_id: str) -> dict[str, Any] | None:
        connection = self._connect()
        try:
            row = connection.execute(
                "SELECT * FROM approval_records WHERE approval_id = ?", (approval_id,)
            ).fetchone()
            return dict(row) if row else None
        finally:
            connection.close()

    def get_claim(self, idempotency_key: str) -> dict[str, Any] | None:
        connection = self._connect()
        try:
            row = connection.execute(
                "SELECT * FROM execution_claims WHERE idempotency_key = ?",
                (idempotency_key,),
            ).fetchone()
            return dict(row) if row else None
        finally:
            connection.close()

    def list_events(self, entity_type: str | None = None, entity_id: str | None = None) -> list[dict[str, Any]]:
        connection = self._connect()
        try:
            query = "SELECT * FROM ledger_events"
            filters: list[str] = []
            params: list[str] = []
            if entity_type is not None:
                filters.append("entity_type = ?")
                params.append(entity_type)
            if entity_id is not None:
                filters.append("entity_id = ?")
                params.append(entity_id)
            if filters:
                query += " WHERE " + " AND ".join(filters)
            query += " ORDER BY rowid"
            return [dict(row) for row in connection.execute(query, params).fetchall()]
        finally:
            connection.close()

    @staticmethod
    def _append_event(
        connection: sqlite3.Connection,
        event_type: str,
        entity_type: str,
        entity_id: str,
        occurred_at: str,
        details: dict[str, Any],
    ) -> None:
        connection.execute(
            """
            INSERT INTO ledger_events(event_id, event_type, entity_type, entity_id, occurred_at, details_json)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (
                "event_" + uuid.uuid4().hex, event_type, entity_type,
                entity_id, occurred_at, _canonical(details),
            ),
        )
