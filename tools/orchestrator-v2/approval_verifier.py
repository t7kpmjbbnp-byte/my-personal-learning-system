"""Fail-closed HMAC approval receipt verifier for the JCode adapter.

This is a standard-library reference implementation. Production key issuance,
storage, rotation and identity policy must be provided by a trusted approval
service; never embed signing keys in the repository.
"""
from __future__ import annotations

import hashlib
import hmac
import json
import sqlite3
import time
from pathlib import Path
from typing import Any, Callable


class ApprovalVerificationError(ValueError):
    pass


def canonical_payload(payload: dict[str, Any]) -> bytes:
    return json.dumps(payload, sort_keys=True, separators=(",", ":"),
                      ensure_ascii=False).encode("utf-8")


class HmacApprovalVerifier:
    """Verify signed, scoped, expiring, one-use approval receipts.

    Receipt shape:
      {"payload": {iss, aud, kid, jti, approval_id, action,
                   coordinator_session_id, swarm_id, iat, exp},
       "alg": "HS256", "signature": "<hex HMAC-SHA256>"}

    The replay ledger is durable SQLite. The caller must protect its database
    and keyring with OS-level access controls and backups.
    """

    def __init__(
        self,
        keyring: dict[str, dict[str, bytes]],
        *,
        expected_issuer: str,
        expected_audience: str,
        replay_db_path: str,
        clock: Callable[[], float] = time.time,
        max_lifetime_seconds: int = 300,
        clock_skew_seconds: int = 30,
    ) -> None:
        if not isinstance(keyring, dict) or not keyring or not expected_issuer or not expected_audience:
            raise ValueError("trusted keyring, issuer and audience are required")
        if max_lifetime_seconds <= 0 or clock_skew_seconds < 0:
            raise ValueError("invalid verifier time policy")
        # Snapshot the keyring so callers cannot mutate trusted keys after
        # verifier construction. Reject malformed entries at the boundary.
        copied_keyring: dict[str, dict[str, bytes]] = {}
        for issuer, keys in keyring.items():
            if not isinstance(issuer, str) or not issuer.strip() or not isinstance(keys, dict):
                raise ValueError("malformed trusted keyring")
            copied_keys: dict[str, bytes] = {}
            for kid, secret in keys.items():
                if not isinstance(kid, str) or not kid.strip() or not isinstance(secret, bytes):
                    raise ValueError("malformed trusted key entry")
                copied_keys[kid] = bytes(secret)
            copied_keyring[issuer] = copied_keys
        self.keyring = copied_keyring
        self.expected_issuer = expected_issuer
        self.expected_audience = expected_audience
        self.clock = clock
        self.max_lifetime_seconds = max_lifetime_seconds
        self.clock_skew_seconds = clock_skew_seconds
        self.db = sqlite3.connect(
            str(Path(replay_db_path)), isolation_level=None, timeout=5,
            check_same_thread=False,
        )
        self.db.execute("PRAGMA busy_timeout=5000")
        # FULL synchronous commits make the one-use ledger's commit boundary
        # explicit. WAL supports independent verifier connections/processes.
        self.db.execute("PRAGMA journal_mode=WAL")
        self.db.execute("PRAGMA synchronous=FULL")
        self.db.execute("""
            CREATE TABLE IF NOT EXISTS consumed_approvals (
                issuer TEXT NOT NULL,
                jti TEXT NOT NULL,
                approval_id TEXT NOT NULL,
                expires_at INTEGER NOT NULL,
                consumed_at INTEGER NOT NULL,
                PRIMARY KEY (issuer, jti)
            )
        """)

    def close(self) -> None:
        self.db.close()

    def __call__(self, receipt: dict[str, Any], expected_scope: dict[str, str]) -> bool:
        try:
            return self.verify(receipt, expected_scope)
        except (ApprovalVerificationError, sqlite3.Error, TypeError, ValueError):
            # Callable contract is fail-closed even when the replay store is
            # unavailable or the supplied receipt/scope is malformed.
            return False

    def verify(self, receipt: dict[str, Any], expected_scope: dict[str, str]) -> bool:
        if (not isinstance(receipt, dict) or receipt.get("alg") != "HS256"
                or not isinstance(expected_scope, dict)
                or not {"action", "coordinator_session_id", "swarm_id"}.issubset(expected_scope)
                or any(not isinstance(k, str) or not isinstance(v, str) or not v
                       for k, v in expected_scope.items())):
            raise ApprovalVerificationError("unsupported receipt, algorithm or scope")
        payload = receipt.get("payload")
        signature = receipt.get("signature")
        if not isinstance(payload, dict) or not isinstance(signature, str):
            raise ApprovalVerificationError("receipt payload/signature missing")

        required = (
            "iss", "aud", "kid", "jti", "approval_id", "action",
            "coordinator_session_id", "swarm_id", "iat", "exp",
        )
        if any(key not in payload for key in required):
            raise ApprovalVerificationError("required approval claim missing")
        if any(not isinstance(payload[k], str) or not payload[k].strip()
               for k in required[:8]):
            raise ApprovalVerificationError("approval identity/scope claim malformed")
        if type(payload["iat"]) is not int or type(payload["exp"]) is not int:
            raise ApprovalVerificationError("approval timestamps must be integers")
        if payload["iss"] != self.expected_issuer or payload["aud"] != self.expected_audience:
            raise ApprovalVerificationError("untrusted issuer or audience")
        for key, expected in expected_scope.items():
            if payload.get(key) != expected:
                raise ApprovalVerificationError("approval scope mismatch")

        issuer_keys = self.keyring.get(payload["iss"], {})
        key = issuer_keys.get(payload["kid"])
        if not isinstance(key, bytes) or len(key) < 32:
            raise ApprovalVerificationError("unknown key or weak HMAC key")
        expected_signature = hmac.new(key, canonical_payload(payload), hashlib.sha256).hexdigest()
        if not hmac.compare_digest(signature, expected_signature):
            raise ApprovalVerificationError("invalid approval signature")

        now = int(self.clock())
        issued_at, expires_at = payload["iat"], payload["exp"]
        if issued_at > now + self.clock_skew_seconds:
            raise ApprovalVerificationError("approval issued in the future")
        if expires_at <= now - self.clock_skew_seconds:
            raise ApprovalVerificationError("approval expired")
        if expires_at <= issued_at or expires_at - issued_at > self.max_lifetime_seconds:
            raise ApprovalVerificationError("approval lifetime outside policy")

        # Consume only after all cryptographic and scope checks pass. A unique
        # issuer/JTI constraint makes concurrent replay attempts single-use.
        try:
            self.db.execute("BEGIN IMMEDIATE")
            self.db.execute(
                "DELETE FROM consumed_approvals WHERE expires_at < ?",
                (now - self.clock_skew_seconds,),
            )
            self.db.execute(
                """INSERT INTO consumed_approvals
                   (issuer,jti,approval_id,expires_at,consumed_at)
                   VALUES(?,?,?,?,?)""",
                (payload["iss"], payload["jti"], payload["approval_id"],
                 expires_at, now),
            )
            self.db.execute("COMMIT")
        except sqlite3.IntegrityError as exc:
            self._rollback_if_needed()
            raise ApprovalVerificationError("approval receipt replayed") from exc
        except sqlite3.Error as exc:
            self._rollback_if_needed()
            raise ApprovalVerificationError("approval replay ledger unavailable") from exc
        except Exception:
            self._rollback_if_needed()
            raise
        return True

    def _rollback_if_needed(self) -> None:
        """Avoid masking the original failure when BEGIN itself did not succeed."""
        try:
            if self.db.in_transaction:
                self.db.execute("ROLLBACK")
        except sqlite3.Error:
            # The caller already fails closed; rollback is best-effort cleanup.
            pass
