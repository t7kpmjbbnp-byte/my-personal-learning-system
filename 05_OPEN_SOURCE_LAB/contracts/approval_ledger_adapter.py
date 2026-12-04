"""Narrow adapter joining the synthetic Approval Verifier to SQLite.

The verifier calls reserve_nonce(approval_id, nonce) only after its policy,
binding, time, and identity checks pass. This adapter uses that callback point
to persist the complete verified approval record and nonce reservation in one
SQLite transaction. It does not authenticate real identities or policies.
"""
from __future__ import annotations

from typing import Any, Callable

from permission_gate_prototype import verify_approval
from sqlite_safety_ledger import SQLiteSafetyLedger


def verify_and_persist_approval(
    approval: dict[str, Any],
    task: dict[str, Any],
    plan: dict[str, Any],
    policy_decision: dict[str, Any],
    now: str,
    ledger: SQLiteSafetyLedger,
    *,
    policy_decision_verifier: Callable[[dict[str, Any]], bool] | None,
    identity_verifier: Callable[[str, str, str], bool] | None,
) -> dict[str, Any]:
    """Run the independent verifier and atomically persist its complete approval.

    The captured approval object is persisted only when verify_approval reaches
    its nonce callback, which occurs after all preceding validation succeeds.
    A repeated nonce or approval ID fails closed and leaves no partial row.
    """
    if not isinstance(ledger, SQLiteSafetyLedger):
        return {"valid": False, "reasonCode": "SQLITE_LEDGER_UNAVAILABLE"}

    def reserve_verified_nonce(approval_id: str, nonce: str) -> bool:
        if (
            approval_id != approval.get("approvalId")
            or nonce != approval.get("nonce")
        ):
            return False
        return ledger.reserve_approval(approval, now) is True

    return verify_approval(
        approval,
        task,
        plan,
        policy_decision,
        now,
        policy_decision_verifier=policy_decision_verifier,
        identity_verifier=identity_verifier,
        reserve_nonce=reserve_verified_nonce,
    )
