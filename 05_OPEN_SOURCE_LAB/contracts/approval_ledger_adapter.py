"""Synthetic adapter joining Approval Verifier to the SQLite safety ledger.

Identity and policy verifiers remain independent injected trust adapters.
The SQLite callback atomically records the complete approval binding and its
nonce digest; this module never executes an operation or creates a claim.
"""
from __future__ import annotations
from typing import Any, Callable
from permission_gate_prototype import verify_approval
from sqlite_safety_ledger import SQLiteSafetyLedger


def verify_and_record_approval(
    approval: dict[str, Any], task: dict[str, Any], plan: dict[str, Any],
    policy_decision: dict[str, Any], now: str, ledger: SQLiteSafetyLedger, *,
    policy_decision_verifier: Callable[[dict[str, Any]], bool] | None = None,
    identity_verifier: Callable[[str, str, str], bool] | None = None,
) -> dict[str, Any]:
    """Verify approval and atomically persist its full binding exactly once."""
    def reserve_verified_approval(approval_id: str, nonce: str) -> bool:
        if approval_id != approval.get("approvalId") or nonce != approval.get("nonce"):
            return False
        return ledger.reserve_approval(approval, now) is True

    return verify_approval(
        approval, task, plan, policy_decision, now,
        policy_decision_verifier=policy_decision_verifier,
        identity_verifier=identity_verifier,
        reserve_nonce=reserve_verified_approval,
    )
