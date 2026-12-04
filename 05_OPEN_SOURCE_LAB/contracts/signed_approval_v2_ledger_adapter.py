"""SQLite persistence adapter for the verified Signed Approval v2 chain.

The unified verifier authenticates Root -> Registry -> Policy -> Approval and
checks the human identity before invoking the nonce callback. This adapter
then atomically stores the exact v2 approval, including its signed policy
decision ID and digest. Synthetic prototype only; no production trust roots.
"""
from __future__ import annotations

from typing import Any

from sqlite_safety_ledger import SQLiteSafetyLedger
from unified_signed_trust_chain import verify_unified_trust_chain


def verify_and_record_signed_approval_v2(
    *, ledger: SQLiteSafetyLedger, approval: dict[str, Any], now: str,
    **verification_args: Any,
) -> dict[str, Any]:
    """Verify the complete signed chain, then persist its exact v2 approval.

    Callers cannot inject or replace the nonce callback: it is bound here to
    the exact approval object and ledger. A missing/failing identity verifier
    or any cryptographic/policy failure prevents the write.
    """
    if not isinstance(ledger, SQLiteSafetyLedger):
        raise TypeError("ledger must be SQLiteSafetyLedger")
    if not isinstance(approval, dict) or approval.get("schemaVersion") != 2:
        raise ValueError("Signed Approval v2 is required")
    if "reserve_nonce" in verification_args or "approval" in verification_args or "now" in verification_args:
        raise ValueError("reserved verification argument supplied")
    approval_id = approval.get("approvalId")
    nonce = approval.get("nonce")

    def reserve_verified_nonce(candidate_id: str, candidate_nonce: str) -> bool:
        if candidate_id != approval_id or candidate_nonce != nonce:
            return False
        return ledger.reserve_approval(approval, now) is True

    result = verify_unified_trust_chain(
        approval=approval,
        now=now,
        reserve_nonce=reserve_verified_nonce,
        **verification_args,
    )
    if result.get("valid") is True:
        result["ledger"] = "SQLITE_APPROVAL_V2_RECORDED"
    return result
