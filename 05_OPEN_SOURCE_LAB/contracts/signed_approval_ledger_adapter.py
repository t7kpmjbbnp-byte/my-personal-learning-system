"""Synthetic signed-approval trust adapter with atomic SQLite nonce reservation.

The trust snapshot is supplied by the caller and must be authenticated outside
this module. No identity provider, key store, revocation service, or executor
is integrated here.
"""
from __future__ import annotations
from typing import Any
from signed_approval_protocol import verify_signed_approval
from sqlite_safety_ledger import SQLiteSafetyLedger


def verify_and_record_signed_approval(
    token: str, approval: dict[str, Any], task: dict[str, Any],
    plan: dict[str, Any], now: str, ledger: SQLiteSafetyLedger, *,
    trust_snapshot: dict[str, Any] | None,
    expected_issuer: str, expected_audience: str,
    revoked_approval_ids: set[str] | None = None,
) -> dict[str, Any]:
    """Verify signature and exact bindings, then reserve nonce atomically once."""
    result = verify_signed_approval(
        token, approval, task, plan, now,
        trust_snapshot=trust_snapshot,
        expected_issuer=expected_issuer,
        expected_audience=expected_audience,
        revoked_approval_ids=revoked_approval_ids,
    )
    if result.get("valid") is not True:
        return result
    try:
        if ledger.reserve_approval(approval, now) is not True:
            return {"valid": False, "reasonCode": "NONCE_ALREADY_USED_OR_RESERVATION_FAILED"}
    except Exception:
        return {"valid": False, "reasonCode": "NONCE_RESERVATION_ERROR"}
    return {**result, "nonceReserved": True}
