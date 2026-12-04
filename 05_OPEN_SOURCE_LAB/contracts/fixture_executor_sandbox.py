"""In-memory fixture-only executor sandbox.

This module deliberately has no shell, filesystem, network, subprocess, plugin,
dynamic import, or arbitrary callback execution path. It supports one read-only
operation against caller-supplied synthetic fixture data.
"""
from __future__ import annotations

from copy import deepcopy
import math
from typing import Any, Callable

from approval_ledger_adapter import verify_and_record_approval
from sqlite_safety_ledger import SQLiteSafetyLedger

_ALLOWED_OPERATION = "fixture.read"
_ALLOWED_CAPABILITY = "fixture.read"
_ALLOWED_SCOPE = "metadata-read"


def _is_json_value(value: Any) -> bool:
    """Accept only exact built-in JSON values; reject executable/custom objects."""
    if value is None or type(value) in (str, int, bool):
        return True
    if type(value) is float:
        return math.isfinite(value)
    if type(value) is list:
        return all(_is_json_value(item) for item in value)
    if type(value) is dict:
        return all(type(key) is str and _is_json_value(item) for key, item in value.items())
    return False


def execute_fixture_plan(
    *,
    approval: dict[str, Any],
    task: dict[str, Any],
    plan: dict[str, Any],
    policy_decision: dict[str, Any],
    now: str,
    idempotency_key: str,
    ledger: SQLiteSafetyLedger,
    fixture_data: dict[str, dict[str, Any]],
    policy_decision_verifier: Callable[[dict[str, Any]], bool] | None,
    identity_verifier: Callable[[str, str, str], bool] | None,
) -> dict[str, Any]:
    """Verify, claim, and execute exactly one synthetic fixture.read operation.

    Only a newly created claim may enter the executor. Replays, conflicts,
    expired/uncertain claims, and every other status are never re-executed.
    """
    if type(fixture_data) is not dict or not _is_json_value(fixture_data):
        return {"status": "denied", "reasonCode": "INVALID_FIXTURE_STORE"}
    if type(task) is not dict:
        return {"status": "denied", "reasonCode": "INVALID_TASK"}
    resources = task.get("resources")
    if type(resources) is not list or any(type(item) is not dict for item in resources):
        return {"status": "denied", "reasonCode": "INVALID_TASK_RESOURCES"}
    if type(plan) is not dict:
        return {"status": "denied", "reasonCode": "INVALID_PLAN"}
    steps = plan.get("steps")
    if type(steps) is not list or len(steps) != 1 or type(steps[0]) is not dict:
        return {"status": "denied", "reasonCode": "SANDBOX_REQUIRES_ONE_STEP"}
    step = steps[0]
    if (
        step.get("operation") != _ALLOWED_OPERATION
        or step.get("capability") != _ALLOWED_CAPABILITY
    ):
        return {"status": "denied", "reasonCode": "OPERATION_NOT_IN_SANDBOX_ALLOWLIST"}
    resource_id = step.get("resourceId")
    declared = [item for item in resources if item.get("resourceId") == resource_id]
    if not declared or any(item.get("scope") != _ALLOWED_SCOPE for item in declared):
        return {"status": "denied", "reasonCode": "RESOURCE_SCOPE_NOT_IN_SANDBOX_ALLOWLIST"}
    if resource_id not in fixture_data:
        return {"status": "denied", "reasonCode": "FIXTURE_NOT_FOUND"}

    verified = verify_and_record_approval(
        approval, task, plan, policy_decision, now, ledger,
        policy_decision_verifier=policy_decision_verifier,
        identity_verifier=identity_verifier,
    )
    if verified.get("valid") is not True:
        return {"status": "denied", "reasonCode": verified.get("reasonCode", "APPROVAL_NOT_VERIFIED")}

    claim_result = ledger.claim_execution(
        idempotency_key=idempotency_key,
        approval_id=approval["approvalId"],
        task_id=task["taskId"],
        plan_hash=plan["planHash"],
        capability=_ALLOWED_CAPABILITY,
        resource_id=resource_id,
        resource_scope=_ALLOWED_SCOPE,
        operation=_ALLOWED_OPERATION,
        now=now,
    )
    if claim_result.get("status") != "created":
        return {
            "status": claim_result.get("status", "denied"),
            "reasonCode": claim_result.get("reasonCode", "CLAIM_NOT_NEW"),
            "claim": claim_result.get("claim"),
        }

    if ledger.start_claim(idempotency_key, now) is not True:
        return {"status": "blocked", "reasonCode": "CLAIM_COULD_NOT_START"}
    try:
        # The sole executor is a bounded in-memory dictionary read.
        result = deepcopy(fixture_data[resource_id])
    except Exception:
        # Do not report a definite failure if the ledger could not persist the
        # terminal transition. The operation outcome is then uncertain.
        try:
            finalized = ledger.finish_claim(idempotency_key, "failed", now)
        except Exception:
            finalized = False
        if finalized is not True:
            return {"status": "uncertain", "reasonCode": "CLAIM_FINALIZATION_FAILED"}
        return {"status": "failed", "reasonCode": "FIXTURE_READ_FAILED"}
    if ledger.finish_claim(idempotency_key, "succeeded", now) is not True:
        return {"status": "uncertain", "reasonCode": "CLAIM_FINALIZATION_FAILED"}
    return {
        "status": "succeeded",
        "operation": _ALLOWED_OPERATION,
        "resourceId": resource_id,
        "result": result,
        "claim": ledger.get_claim(idempotency_key),
    }
