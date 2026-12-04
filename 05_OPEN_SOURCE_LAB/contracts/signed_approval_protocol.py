"""Synthetic Ed25519/JWS signed-approval protocol v1.

Verifies a compact JWS against an injected trust snapshot. It does not load
production keys, authenticate a login session, manage revocation feeds, persist
nonce reservations, or execute operations. Reserve nonce separately after this
verification succeeds.
"""
from __future__ import annotations
import base64
import json
import re
from datetime import datetime, timezone
from typing import Any
from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
from jsonschema import Draft202012Validator, FormatChecker
from permission_gate_prototype import canonical_plan_hash, _valid

_TYP_V1 = "sach-troi-approval+jws"
_TYP_V2 = "sach-troi-approval-v2+jws"
_ALG = "EdDSA"
_B64 = re.compile(r"^[A-Za-z0-9_-]+$")
_HASH = re.compile(r"^sha256:[a-f0-9]{64}$")
_SCHEMA = {
    "type": "object", "additionalProperties": False,
    "required": ["schemaVersion", "issuer", "audience", "approvalId", "approverId",
                 "taskId", "planHash", "capabilities", "resources",
                 "issuedAt", "notBefore", "expiresAt", "nonce"],
    "properties": {
        "schemaVersion": {"enum": [1, 2]},
        "issuer": {"type": "string", "minLength": 1, "maxLength": 256},
        "audience": {"type": "string", "minLength": 1, "maxLength": 256},
        "approvalId": {"type": "string", "minLength": 8, "maxLength": 128},
        "approverId": {"type": "string", "minLength": 1, "maxLength": 128},
        "taskId": {"type": "string", "pattern": "^task_[A-Za-z0-9_-]{8,80}$"},
        "planHash": {"type": "string", "pattern": "^sha256:[a-f0-9]{64}$"},
        "capabilities": {"type": "array", "minItems": 1, "uniqueItems": True,
                         "items": {"type": "string", "minLength": 1, "maxLength": 128}},
        "resources": {"type": "array", "minItems": 1, "uniqueItems": True,
                      "items": {"type": "object", "additionalProperties": False,
                                "required": ["resourceId", "scope"],
                                "properties": {"resourceId": {"type": "string", "minLength": 1},
                                               "scope": {"type": "string", "minLength": 1},
                                               "version": {"type": "string"}}}},
        "issuedAt": {"type": "string", "format": "date-time"},
        "notBefore": {"type": "string", "format": "date-time"},
        "expiresAt": {"type": "string", "format": "date-time"},
        "nonce": {"type": "string", "pattern": "^[A-Za-z0-9_-]{16,128}$"},
        "policyDecisionId": {"type": "string", "minLength": 8, "maxLength": 128},
        "policyDecisionDigest": {"type": "string", "pattern": "^sha256:[a-f0-9]{64}$"},
    },
    "allOf": [{
        "if": {"properties": {"schemaVersion": {"const": 2}}, "required": ["schemaVersion"]},
        "then": {"required": ["policyDecisionId", "policyDecisionDigest"]}
    }, {
        "if": {"properties": {"schemaVersion": {"const": 1}}, "required": ["schemaVersion"]},
        "then": {"not": {"anyOf": [
            {"required": ["policyDecisionId"]},
            {"required": ["policyDecisionDigest"]}
        ]}}
    }]
}
_VALIDATOR = Draft202012Validator(_SCHEMA, format_checker=FormatChecker())

def _canonical(value: Any) -> bytes:
    return json.dumps(value, sort_keys=True, separators=(",", ":"),
                      ensure_ascii=False, allow_nan=False).encode("utf-8")

def _decode(segment: str) -> bytes:
    if not isinstance(segment, str) or not _B64.fullmatch(segment):
        raise ValueError("invalid base64url")
    raw = base64.b64decode(segment + "=" * ((4 - len(segment) % 4) % 4),
                            altchars=b"-_", validate=True)
    if base64.urlsafe_b64encode(raw).rstrip(b"=").decode("ascii") != segment:
        raise ValueError("non-canonical base64url")
    return raw

def _pairs(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate JSON member")
        result[key] = value
    return result

def _json_segment(segment: str) -> dict:
    raw = _decode(segment)
    value = json.loads(raw.decode("utf-8"), object_pairs_hook=_pairs)
    if not isinstance(value, dict) or _canonical(value) != raw:
        raise ValueError("non-canonical JSON")
    return value

def _time(value: str) -> datetime:
    parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if parsed.tzinfo is None:
        raise ValueError("timezone required")
    return parsed.astimezone(timezone.utc)

def _resources(items: list[dict]) -> list[dict]:
    return sorted(items, key=lambda x: (x.get("resourceId", ""),
                                       x.get("scope", ""), x.get("version", "")))

def verify_signed_approval(token: str, approval: dict, task: dict, plan: dict,
                           now: str, *, trust_snapshot: dict | None,
                           expected_issuer: str, expected_audience: str,
                           revoked_approval_ids: set[str] | None = None,
                           expected_policy_decision_id: str | None = None,
                           expected_policy_decision_digest: str | None = None) -> dict:
    """Verify the strict compact-JWS profile; every malformed condition denies."""
    def deny(code):
        return {"valid": False, "reasonCode": code}
    if not isinstance(trust_snapshot, dict):
        return deny("TRUST_SNAPSHOT_UNAVAILABLE")
    if trust_snapshot.get("issuer") != expected_issuer:
        return deny("TRUST_ISSUER_MISMATCH")
    if not isinstance(token, str) or len(token) > 16384:
        return deny("INVALID_TOKEN")
    try:
        parts = token.split(".")
        if len(parts) != 3:
            return deny("INVALID_JWS_SHAPE")
        header, claims = _json_segment(parts[0]), _json_segment(parts[1])
        signature = _decode(parts[2])
        if set(header) != {"alg", "kid", "typ", "v"}:
            return deny("INVALID_PROTECTED_HEADER")
        version = claims.get("schemaVersion")
        expected_typ = _TYP_V2 if version == 2 else _TYP_V1
        expected_header_version = 2 if version == 2 else 1
        if (header.get("alg"), header.get("typ"), header.get("v")) != (
                _ALG, expected_typ, expected_header_version):
            return deny("UNSUPPORTED_JWS_PROFILE")
        if version not in {1, 2}:
            return deny("UNSUPPORTED_APPROVAL_VERSION")
        kid = header.get("kid")
        if not isinstance(kid, str) or not kid or len(kid) > 128:
            return deny("INVALID_KEY_ID")
        keys = trust_snapshot.get("keys")
        if not isinstance(keys, dict) or kid not in keys:
            return deny("UNTRUSTED_KEY")
        record = keys[kid]
        if not isinstance(record, dict):
            return deny("INVALID_TRUST_KEY_RECORD")
        status = record.get("status")
        if status == "revoked":
            return deny("KEY_REVOKED")
        if status not in {"active", "verify-only"}:
            return deny("KEY_NOT_TRUSTED")
        public_key = record.get("public_key")
        if not isinstance(public_key, str):
            return deny("INVALID_TRUST_PUBLIC_KEY")
        public_bytes = _decode(public_key)
        if len(public_bytes) != 32:
            return deny("INVALID_TRUST_PUBLIC_KEY")
        signing_input = (parts[0] + "." + parts[1]).encode("ascii")
        try:
            Ed25519PublicKey.from_public_bytes(public_bytes).verify(signature, signing_input)
        except (InvalidSignature, ValueError):
            return deny("SIGNATURE_INVALID")
        if not _VALIDATOR.is_valid(claims):
            return deny("INVALID_CLAIMS")
        approval_v1_projection = {k: approval[k] for k in (
            "schemaVersion", "approvalId", "taskId", "planHash", "capabilities",
            "resources", "approverId", "approvedAt", "expiresAt", "nonce"
        )} if isinstance(approval, dict) and all(k in approval for k in (
            "schemaVersion", "approvalId", "taskId", "planHash", "capabilities",
            "resources", "approverId", "approvedAt", "expiresAt", "nonce"
        )) else approval
        if isinstance(approval_v1_projection, dict):
            approval_v1_projection["schemaVersion"] = 1
        if (not _valid("Approval", approval_v1_projection) or not _valid("Task", task)
                or not _valid("Plan", plan)):
            return deny("INVALID_BOUND_RECORD_CONTRACT")
        if version == 2:
            if (not isinstance(expected_policy_decision_id, str)
                    or not isinstance(expected_policy_decision_digest, str)):
                return deny("POLICY_DECISION_BINDING_CONTEXT_REQUIRED")
            if (claims.get("policyDecisionId") != expected_policy_decision_id
                    or approval.get("policyDecisionId") != expected_policy_decision_id):
                return deny("POLICY_DECISION_ID_MISMATCH")
            if (claims.get("policyDecisionDigest") != expected_policy_decision_digest
                    or approval.get("policyDecisionDigest") != expected_policy_decision_digest):
                return deny("POLICY_DECISION_DIGEST_MISMATCH")
        elif expected_policy_decision_id is not None or expected_policy_decision_digest is not None:
            return deny("APPROVAL_VERSION_BINDING_MISMATCH")
        if claims["issuer"] != expected_issuer:
            return deny("ISSUER_MISMATCH")
        if claims["audience"] != expected_audience:
            return deny("AUDIENCE_MISMATCH")
        if claims["issuer"] != trust_snapshot["issuer"]:
            return deny("TRUST_ISSUER_MISMATCH")
        if claims["approvalId"] in (revoked_approval_ids or set()):
            return deny("APPROVAL_REVOKED")
        current = _time(now)
        issued, nbf, expiry = (_time(claims[k]) for k in ("issuedAt", "notBefore", "expiresAt"))
        key_start, key_end = _time(record["not_before"]), _time(record["not_after"])
        signing_end = _time(record["signing_not_after"])
        if key_start >= key_end or signing_end > key_end or issued < key_start or issued >= key_end:
            return deny("KEY_OUTSIDE_VALIDITY")
        if issued >= signing_end:
            return deny("KEY_NOT_VALID_AT_ISSUANCE")
        if not (key_start <= current < key_end):
            return deny("KEY_OUTSIDE_VALIDITY")
        if nbf > current:
            return deny("TOKEN_NOT_YET_VALID")
        if current >= expiry:
            return deny("APPROVAL_EXPIRED")
        if issued > current or issued > nbf or nbf > expiry or issued > expiry:
            return deny("INVALID_TOKEN_TIME_WINDOW")
        if claims["approvalId"] != approval.get("approvalId"):
            return deny("APPROVAL_ID_MISMATCH")
        if claims["approverId"] != approval.get("approverId"):
            return deny("APPROVER_ID_MISMATCH")
        if claims["taskId"] != task.get("taskId") or approval.get("taskId") != task.get("taskId"):
            return deny("TASK_MISMATCH")
        if claims["planHash"] != plan.get("planHash") or approval.get("planHash") != plan.get("planHash"):
            return deny("PLAN_HASH_MISMATCH")
        if not isinstance(plan.get("planHash"), str) or not _HASH.fullmatch(plan["planHash"]):
            return deny("PLAN_HASH_NOT_CANONICAL")
        if canonical_plan_hash(plan) != plan["planHash"]:
            return deny("PLAN_HASH_NOT_CANONICAL")
        expected_caps = sorted({step["capability"] for step in plan["steps"]})
        if (sorted(claims["capabilities"]) != expected_caps
                or sorted(approval.get("capabilities", [])) != expected_caps):
            return deny("CAPABILITY_BINDING_MISMATCH")
        used = {step["resourceId"] for step in plan["steps"]}
        expected_resources = _resources([item for item in task["resources"]
                                          if item["resourceId"] in used])
        if _resources(claims["resources"]) != expected_resources:
            return deny("RESOURCE_BINDING_MISMATCH")
        if _resources(approval.get("resources", [])) != expected_resources:
            return deny("APPROVAL_RESOURCE_MISMATCH")
        if (claims["issuedAt"] != approval.get("approvedAt")
                or claims["expiresAt"] != approval.get("expiresAt")):
            return deny("APPROVAL_TIME_BINDING_MISMATCH")
        if claims["nonce"] != approval.get("nonce"):
            return deny("NONCE_BINDING_MISMATCH")
        if _time(approval["approvedAt"]) > current or _time(approval["expiresAt"]) <= current:
            return deny("APPROVAL_TIME_INVALID")
        return {"valid": True, "reasonCode": "SIGNED_APPROVAL_VERIFIED",
                "issuer": claims["issuer"], "audience": claims["audience"],
                "approverId": claims["approverId"], "keyId": kid,
                "approvalId": claims["approvalId"], "nonce": claims["nonce"]}
    except (KeyError, TypeError, ValueError, UnicodeDecodeError, json.JSONDecodeError):
        return deny("MALFORMED_SIGNED_APPROVAL")
