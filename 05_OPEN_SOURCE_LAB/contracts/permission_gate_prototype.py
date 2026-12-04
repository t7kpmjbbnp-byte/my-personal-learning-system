"""Synthetic-only Permission Gate and Approval Verifier prototypes.

These functions decide whether a synthetic request meets declared policy.
They do not execute operations, authenticate identities, or provide durable
nonce storage. Production callers must supply independently trusted adapters.
"""
from __future__ import annotations

import hashlib
import json
import re
from datetime import datetime
from pathlib import Path
from typing import Callable, Any

from jsonschema import Draft202012Validator, FormatChecker

SCHEMA_PATH = Path(__file__).with_name("agent-contracts.v1.schema.json")
_SCHEMA = json.loads(SCHEMA_PATH.read_text(encoding="utf-8"))
_FORMAT_CHECKER = FormatChecker()
_HASH_ZERO = "sha256:" + ("0" * 64)


def _validator(name: str) -> Draft202012Validator:
    Draft202012Validator.check_schema(_SCHEMA)
    return Draft202012Validator(
        {
            "$schema": _SCHEMA["$schema"],
            "$ref": f"#/$defs/{name}",
            "$defs": _SCHEMA["$defs"],
        },
        format_checker=_FORMAT_CHECKER,
    )


def _valid(name: str, value: dict[str, Any]) -> bool:
    return not list(_validator(name).iter_errors(value))


def _parse_time(value: str) -> datetime:
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


def canonical_plan_hash(plan: dict[str, Any]) -> str:
    """Hash canonical plan content while excluding its self-referential hash."""
    payload = {key: value for key, value in plan.items() if key != "planHash"}
    encoded = json.dumps(
        payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False
    ).encode("utf-8")
    return "sha256:" + hashlib.sha256(encoded).hexdigest()


def _safe_task_id(task: dict[str, Any]) -> str:
    candidate = task.get("taskId", "")
    return candidate if isinstance(candidate, str) and re.fullmatch(r"task_[A-Za-z0-9_-]{8,80}", candidate) else "task_invalid_0000"


def _safe_plan_hash(plan: dict[str, Any]) -> str:
    candidate = plan.get("planHash", "")
    return candidate if isinstance(candidate, str) and re.fullmatch(r"sha256:[a-f0-9]{64}", candidate) else _HASH_ZERO


def _decision(
    task: dict[str, Any],
    plan: dict[str, Any],
    decision: str,
    allowed: list[str],
    denied: list[str],
    reasons: list[str],
    policy_version: str,
    now: str,
) -> dict[str, Any]:
    task_id = _safe_task_id(task)
    plan_hash = _safe_plan_hash(plan)
    identity = f"{task_id}|{plan_hash}|{decision}|{','.join(reasons)}"
    decision_id = "decision_" + hashlib.sha256(identity.encode()).hexdigest()[:24]
    return {
        "schemaVersion": 1,
        "decisionId": decision_id,
        "taskId": task_id,
        "planHash": plan_hash,
        "decision": decision,
        "policyVersion": policy_version,
        "evaluatedAt": now,
        "allowedCapabilities": sorted(set(allowed)),
        "deniedCapabilities": sorted(set(denied)),
        "reasonCodes": sorted(set(reasons)),
    }


def evaluate_policy(
    task: dict[str, Any],
    plan: dict[str, Any],
    registry: list[dict[str, Any]],
    now: str,
    policy_version: str = "permission-gate-prototype-v1",
    registry_verifier: Callable[[list[dict[str, Any]]], bool] | None = None,
) -> dict[str, Any]:
    """Evaluate a plan against declared synthetic policy; fail closed by default."""
    if not isinstance(task, dict):
        task = {}
    if not isinstance(plan, dict):
        plan = {}
    invalid_registry = not isinstance(registry, list)
    if invalid_registry:
        registry = []
    requested = task.get("requestedCapabilities", [])
    requested_set = {item for item in requested if isinstance(item, str)} if isinstance(requested, list) else set()
    task_resources = task.get("resources", [])
    invalid_task_resources = not isinstance(task_resources, list)
    if invalid_task_resources:
        task_resources = []
    steps = plan.get("steps", [])
    step_caps = {
        s.get("capability") for s in steps
        if isinstance(s, dict) and isinstance(s.get("capability"), str)
    } if isinstance(steps, list) else set()
    reasons: list[str] = ["INVALID_REGISTRY"] if invalid_registry else []
    if invalid_task_resources:
        reasons.append("INVALID_TASK_RESOURCES")
    if registry_verifier is None:
        reasons.append("REGISTRY_VERIFIER_UNAVAILABLE")
    else:
        try:
            if registry_verifier(registry) is not True:
                reasons.append("REGISTRY_EVIDENCE_NOT_AUTHENTIC")
        except Exception:
            reasons.append("REGISTRY_VERIFIER_ERROR")
    allowed: list[str] = []
    denied: list[str] = []

    if not _valid("Task", task):
        reasons.append("INVALID_TASK_CONTRACT")
    if not _valid("Plan", plan):
        reasons.append("INVALID_PLAN_CONTRACT")
    if task.get("taskId") != plan.get("taskId"):
        reasons.append("TASK_MISMATCH")
    if plan.get("planHash") != canonical_plan_hash(plan):
        reasons.append("PLAN_HASH_MISMATCH")
    safe_now = now
    try:
        current = _parse_time(now)
        if current.tzinfo is None:
            raise ValueError("timezone required")
    except (TypeError, ValueError):
        current = None
        safe_now = "1970-01-01T00:00:00Z"
        reasons.append("INVALID_EVALUATION_TIME")

    registry_by_capability: dict[str, dict[str, Any]] = {}
    duplicate_registry_capabilities: set[str] = set()
    for item in registry:
        if not isinstance(item, dict):
            continue
        capability_id = item.get("capability")
        if not isinstance(capability_id, str):
            continue
        if capability_id in registry_by_capability:
            duplicate_registry_capabilities.add(capability_id)
        else:
            registry_by_capability[capability_id] = item
    if duplicate_registry_capabilities:
        # Never let registry ordering decide which policy record wins.
        reasons.append("DUPLICATE_REGISTRY_CAPABILITY")
    if not steps:
        reasons.append("EMPTY_PLAN")

    for step in steps if isinstance(steps, list) else []:
        if not isinstance(step, dict):
            reasons.append("INVALID_PLAN_STEP")
            continue
        capability = step.get("capability")
        resource_id = step.get("resourceId")
        operation = step.get("operation")
        if not all(isinstance(value, str) and value for value in (capability, resource_id, operation)):
            reasons.append("INVALID_PLAN_STEP")
            continue
        if capability not in requested_set:
            reasons.append("CAPABILITY_NOT_REQUESTED")
            denied.append(str(capability))
            continue

        declared_entries = [
            item for item in task_resources
            if isinstance(item, dict) and item.get("resourceId") == resource_id
        ]
        if not declared_entries:
            reasons.append("RESOURCE_OUT_OF_SCOPE")
            denied.append(str(capability))
            continue

        entry = registry_by_capability.get(capability)
        if not entry or entry.get("status") != "active":
            reasons.append("UNKNOWN_OR_INACTIVE_CAPABILITY")
            denied.append(str(capability))
            continue

        if current is None:
            denied.append(str(capability))
            continue
        try:
            expiry = _parse_time(entry["evidenceExpiresAt"])
            if expiry.tzinfo is None or expiry <= current:
                reasons.append("STALE_REGISTRY_EVIDENCE")
                denied.append(str(capability))
                continue
        except (KeyError, TypeError, ValueError):
            reasons.append("MISSING_OR_INVALID_EVIDENCE")
            denied.append(str(capability))
            continue

        allowed_operations = entry.get("allowedOperations")
        if not isinstance(allowed_operations, list) or not all(
            isinstance(item, str) for item in allowed_operations
        ):
            reasons.append("INVALID_REGISTRY_OPERATIONS")
            denied.append(str(capability))
            continue
        if operation not in allowed_operations:
            reasons.append("OPERATION_NOT_ALLOWLISTED")
            denied.append(str(capability))
            continue

        raw_allowed_scopes = entry.get("allowedScopes")
        if not isinstance(raw_allowed_scopes, list) or not all(
            isinstance(item, str) for item in raw_allowed_scopes
        ):
            reasons.append("INVALID_REGISTRY_SCOPES")
            denied.append(str(capability))
            continue
        allowed_scopes = set(raw_allowed_scopes)
        requested_scopes = {
            item.get("scope") for item in declared_entries
            if isinstance(item.get("scope"), str)
        }
        if not requested_scopes or not requested_scopes <= allowed_scopes:
            reasons.append("RESOURCE_SCOPE_NOT_ALLOWLISTED")
            denied.append(str(capability))
            continue

        if task.get("risk") in {"high", "critical"}:
            reasons.append("HUMAN_REVIEW_REQUIRED")
            denied.append(str(capability))
            continue

        allowed.append(str(capability))

    if reasons:
        decision = "needs-review" if "HUMAN_REVIEW_REQUIRED" in reasons else "deny"
        allowed = []
        denied = sorted(step_caps | set(denied))
    elif not step_caps:
        decision = "deny"
        reasons.append("EMPTY_PLAN")
    else:
        decision = "allow"

    result = _decision(task, plan, decision, allowed, denied, reasons, policy_version, safe_now)
    # Never return an invalid policy-decision contract as an authorization signal.
    if not _valid("PolicyDecision", result):
        return _decision(
            task, plan, "deny", [], sorted(step_caps),
            ["INVALID_POLICY_DECISION"], policy_version, safe_now
        )
    return result


def verify_approval(
    approval: dict[str, Any],
    task: dict[str, Any],
    plan: dict[str, Any],
    policy_decision: dict[str, Any],
    now: str,
    policy_decision_verifier: Callable[[dict[str, Any]], bool] | None = None,
    identity_verifier: Callable[[str, str, str], bool] | None = None,
    reserve_nonce: Callable[[str, str], bool] | None = None,
) -> dict[str, Any]:
    """Verify exact binding; injected identity and atomic nonce adapters are mandatory.

    reserve_nonce(approval_id, nonce) must atomically reserve the nonce exactly
    once. A mere read/check callback is unsafe under concurrency.
    """
    def reject(reason: str) -> dict[str, Any]:
        return {"valid": False, "reasonCode": reason}

    if policy_decision_verifier is None:
        return reject("POLICY_DECISION_VERIFIER_UNAVAILABLE")
    if identity_verifier is None:
        return reject("IDENTITY_VERIFIER_UNAVAILABLE")
    if reserve_nonce is None:
        return reject("NONCE_RESERVATION_UNAVAILABLE")
    if not _valid("Approval", approval):
        return reject("INVALID_APPROVAL_CONTRACT")
    if not _valid("Task", task) or not _valid("Plan", plan):
        return reject("INVALID_TASK_OR_PLAN_CONTRACT")
    if not _valid("PolicyDecision", policy_decision):
        return reject("INVALID_POLICY_DECISION_CONTRACT")
    try:
        if policy_decision_verifier(policy_decision) is not True:
            return reject("POLICY_DECISION_NOT_AUTHENTIC")
    except Exception:
        return reject("POLICY_DECISION_VERIFIER_ERROR")
    if policy_decision.get("decision") != "allow":
        return reject("POLICY_NOT_ALLOW")
    if policy_decision.get("taskId") != task.get("taskId"):
        return reject("POLICY_TASK_MISMATCH")
    if policy_decision.get("planHash") != plan.get("planHash"):
        return reject("POLICY_PLAN_MISMATCH")
    # A signed "allow" must authorize precisely the capabilities used by this
    # plan, with no denied capabilities or residual policy reason codes.
    # Binding only taskId + planHash is insufficient if the decision payload
    # itself contains contradictory capability fields.
    expected_capabilities = sorted({step["capability"] for step in plan["steps"]})
    if sorted(policy_decision.get("allowedCapabilities", [])) != expected_capabilities:
        return reject("POLICY_ALLOWED_CAPABILITIES_MISMATCH")
    if policy_decision.get("deniedCapabilities") != []:
        return reject("POLICY_CONTAINS_DENIED_CAPABILITIES")
    if policy_decision.get("reasonCodes") != []:
        return reject("POLICY_DECISION_HAS_REASON_CODES")
    if plan.get("taskId") != task.get("taskId"):
        return reject("TASK_MISMATCH")
    if plan.get("planHash") != canonical_plan_hash(plan):
        return reject("PLAN_HASH_MISMATCH")
    if approval.get("taskId") != task.get("taskId"):
        return reject("APPROVAL_TASK_MISMATCH")
    if approval.get("planHash") != plan.get("planHash"):
        return reject("APPROVAL_PLAN_MISMATCH")

    expected_capabilities = sorted({step["capability"] for step in plan["steps"]})
    if sorted(approval.get("capabilities", [])) != expected_capabilities:
        return reject("APPROVAL_CAPABILITY_MISMATCH")

    used_resources = {step["resourceId"] for step in plan["steps"]}
    expected_resources = sorted(
        (item for item in task["resources"] if item["resourceId"] in used_resources),
        key=lambda item: (item["resourceId"], item["scope"], item.get("version", "")),
    )
    actual_resources = sorted(
        approval.get("resources", []),
        key=lambda item: (item["resourceId"], item["scope"], item.get("version", "")),
    )
    if actual_resources != expected_resources:
        return reject("APPROVAL_RESOURCE_MISMATCH")

    try:
        current = _parse_time(now)
        approved_at = _parse_time(approval["approvedAt"])
        expires_at = _parse_time(approval["expiresAt"])
        if any(value.tzinfo is None for value in (current, approved_at, expires_at)):
            return reject("INVALID_APPROVAL_TIME")
        if approved_at > current:
            return reject("APPROVAL_FROM_FUTURE")
        if expires_at <= current:
            return reject("APPROVAL_EXPIRED")
    except (KeyError, TypeError, ValueError):
        return reject("INVALID_APPROVAL_TIME")

    try:
        if identity_verifier(
            approval["approverId"], approval["approvalId"], approval["nonce"]
        ) is not True:
            return reject("IDENTITY_NOT_VERIFIED")
    except Exception:
        return reject("IDENTITY_VERIFIER_ERROR")

    try:
        if reserve_nonce(approval["approvalId"], approval["nonce"]) is not True:
            return reject("NONCE_ALREADY_USED_OR_RESERVATION_FAILED")
    except Exception:
        return reject("NONCE_RESERVATION_ERROR")

    return {"valid": True, "reasonCode": "SYNTHETIC_APPROVAL_VERIFIED"}
