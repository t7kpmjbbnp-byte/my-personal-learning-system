"""Narrow adapter joining the synthetic Approval Verifier to SQLite.

The verifier calls reserve_nonce(approval_id, nonce) only after its policy,
binding, time, and identity checks pass. This adapter uses that callback point
to persist the complete verified approval record and nonce reservation in one
SQLite transaction. It does not authenticate real identities or policies.
"""
from __future__ import annotations

import copy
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

    # Snapshot mutable inputs once so the values verified are exactly the
    # values persisted by the callback (no caller-side mutation/TOCTOU gap).
    approval_snapshot = copy.deepcopy(approval)
    task_snapshot = copy.deepcopy(task)
    plan_snapshot = copy.deepcopy(plan)
    policy_snapshot = copy.deepcopy(policy_decision)

    def reserve_verified_nonce(approval_id: str, nonce: str) -> bool:
        if (
            approval_id != approval_snapshot.get("approvalId")
            or nonce != approval_snapshot.get("nonce")
        ):
            return False
        return ledger.reserve_approval(approval_snapshot, now) is True

    return verify_approval(
        approval_snapshot,
        task_snapshot,
        plan_snapshot,
        policy_snapshot,
        now,
        policy_decision_verifier=policy_decision_verifier,
        identity_verifier=identity_verifier,
        reserve_nonce=reserve_verified_nonce,
    )
