"""Optional Ed25519 approval verifier; requires PyNaCl.

The issuer alone holds the private signing key. This verifier accepts public
keys only and consumes each (issuer, jti) once in a durable SQLite ledger.
It is a prototype: production still requires trusted key distribution,
revocation, shared replay storage, and operational recovery controls.
"""
from __future__ import annotations

import json
import sqlite3
import time
from pathlib import Path
from typing import Any, Callable

try:
    from nacl.exceptions import BadSignatureError
    from nacl.signing import VerifyKey
except ImportError as exc:  # Keep the core adapter importable without this extra.
    raise ImportError(
        "Ed25519 verification requires the optional dependency "
        "PyNaCl==1.6.2; install requirements-approval-verifier.txt"
    ) from exc


class Ed25519ApprovalError(ValueError):
    """Invalid, out-of-scope, expired, or replayed approval receipt."""


def canonical_payload(payload: dict[str, Any]) -> bytes:
    """Canonical JSON representation used by both issuer and verifier."""
    return json.dumps(
        payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False,
        allow_nan=False,
    ).encode("utf-8")


class Ed25519ApprovalVerifier:
    """Verify exact-scope Ed25519 receipts using trusted public keys only.

    Receipt: {"alg":"Ed25519","payload":{...claims...},"signature":"<hex>"}
    Required claims: iss, aud, kid, jti, approval_id, action,
    coordinator_session_id, swarm_id, iat, exp.
    """

    REQUIRED_SCOPE = frozenset({"action", "coordinator_session_id", "swarm_id"})
    REQUIRED_CLAIMS = (
        "iss", "aud", "kid", "jti", "approval_id", "action",
        "coordinator_session_id", "swarm_id", "iat", "exp",
    )

    def __init__(
        self,
        public_keyring: dict[str, dict[str, bytes]],
        *,
        expected_issuer: str,
        expected_audience: str,
        replay_db_path: str,
        clock: Callable[[], float] = time.time,
        max_lifetime_seconds: int = 300,
        clock_skew_seconds: int = 30,
    ) -> None:
        if not isinstance(public_keyring, dict) or not public_keyring:
            raise ValueError("trusted public keyring is required")
        if not expected_issuer or not expected_audience:
            raise ValueError("expected issuer and audience are required")
        if max_lifetime_seconds <= 0 or clock_skew_seconds < 0:
            raise ValueError("invalid verifier time policy")
        # VerifyKey validates Ed25519 public-key length. Snapshot the keyring.
        copied: dict[str, dict[str, VerifyKey]] = {}
        for issuer, keys in public_keyring.items():
            if not isinstance(issuer, str) or not issuer.strip() or not isinstance(keys, dict):
                raise ValueError("malformed public keyring")
            copied[issuer] = {}
            for kid, raw_key in keys.items():
                if not isinstance(kid, str) or not kid.strip() or not isinstance(raw_key, bytes):
                    raise ValueError("malformed public key entry")
                copied[issuer][kid] = VerifyKey(bytes(raw_key))
        self.public_keyring = copied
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
        except (Ed25519ApprovalError, sqlite3.Error, TypeError, ValueError):
            return False

    def verify(self, receipt: dict[str, Any], expected_scope: dict[str, str]) -> bool:
        if (not isinstance(receipt, dict) or set(receipt) != {"alg", "payload", "signature"}
                or receipt.get("alg") != "Ed25519"
                or not isinstance(expected_scope, dict)
                or not self.REQUIRED_SCOPE.issubset(expected_scope)
                or any(not isinstance(k, str) or not isinstance(v, str) or not v
                       for k, v in expected_scope.items())):
            raise Ed25519ApprovalError("unsupported receipt or incomplete scope")
        payload, signature_hex = receipt["payload"], receipt["signature"]
        if not isinstance(payload, dict) or not isinstance(signature_hex, str):
            raise Ed25519ApprovalError("payload/signature missing")
        if any(key not in payload for key in self.REQUIRED_CLAIMS):
            raise Ed25519ApprovalError("required claim missing")
        if any(not isinstance(payload[k], str) or not payload[k].strip()
               for k in self.REQUIRED_CLAIMS[:8]):
            raise Ed25519ApprovalError("malformed identity/scope claim")
        if type(payload["iat"]) is not int or type(payload["exp"]) is not int:
            raise Ed25519ApprovalError("timestamps must be integers")
        if payload["iss"] != self.expected_issuer or payload["aud"] != self.expected_audience:
            raise Ed25519ApprovalError("issuer/audience mismatch")
        if any(payload.get(k) != v for k, v in expected_scope.items()):
            raise Ed25519ApprovalError("approval scope mismatch")
        key = self.public_keyring.get(payload["iss"], {}).get(payload["kid"])
        if key is None:
            raise Ed25519ApprovalError("unknown signing key")
        try:
            signature = bytes.fromhex(signature_hex)
            key.verify(canonical_payload(payload), signature)
        except (ValueError, BadSignatureError) as exc:
            raise Ed25519ApprovalError("invalid signature or encoding") from exc

        now = int(self.clock())
        issued_at, expires_at = payload["iat"], payload["exp"]
        if issued_at > now + self.clock_skew_seconds:
            raise Ed25519ApprovalError("receipt issued in the future")
        if expires_at <= now - self.clock_skew_seconds:
            raise Ed25519ApprovalError("receipt expired")
        if expires_at <= issued_at or expires_at - issued_at > self.max_lifetime_seconds:
            raise Ed25519ApprovalError("receipt lifetime outside policy")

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
                (payload["iss"], payload["jti"], payload["approval_id"], expires_at, now),
            )
            self.db.execute("COMMIT")
        except sqlite3.IntegrityError as exc:
            self._rollback_if_needed()
            raise Ed25519ApprovalError("receipt replayed") from exc
        except sqlite3.Error as exc:
            self._rollback_if_needed()
            raise Ed25519ApprovalError("replay ledger unavailable") from exc
        except Exception:
            self._rollback_if_needed()
            raise
        return True

    def _rollback_if_needed(self) -> None:
        try:
            if self.db.in_transaction:
                self.db.execute("ROLLBACK")
        except sqlite3.Error:
            pass
