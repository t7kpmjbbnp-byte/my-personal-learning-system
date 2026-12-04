"""Synthetic signed policy-decision and registry-provenance verifier.

Strict compact JWS Ed25519 profile. Trust snapshots are injected and must be
authenticated out-of-band. No production key custody, trust distribution,
revocation service, policy engine, registry publisher, or executor is included.
"""
from __future__ import annotations
import base64, hashlib, json, re
from datetime import datetime, timezone
from typing import Any
from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
from permission_gate_prototype import canonical_plan_hash

_B64 = re.compile(r"^[A-Za-z0-9_-]+$")
_HASH = re.compile(r"^sha256:[a-f0-9]{64}$")
_TYPES = {
    "registry": ("sach-troi-registry+jws", "registry-signing"),
    "policy": ("sach-troi-policy-decision+jws", "policy-signing"),
}

def canonical_bytes(value: Any) -> bytes:
    return json.dumps(value, sort_keys=True, separators=(",", ":"),
                      ensure_ascii=False, allow_nan=False).encode("utf-8")

def digest(value: Any) -> str:
    return "sha256:" + hashlib.sha256(canonical_bytes(value)).hexdigest()

def _decode(segment: str) -> bytes:
    if not isinstance(segment, str) or not _B64.fullmatch(segment):
        raise ValueError("invalid base64url")
    raw = base64.b64decode(segment + "=" * ((4-len(segment)%4)%4),
                           altchars=b"-_", validate=True)
    if base64.urlsafe_b64encode(raw).rstrip(b"=").decode() != segment:
        raise ValueError("non-canonical base64url")
    return raw

def _pairs(pairs):
    out = {}
    for key, value in pairs:
        if key in out:
            raise ValueError("duplicate JSON member")
        out[key] = value
    return out

def _json(segment):
    raw = _decode(segment)
    value = json.loads(raw.decode("utf-8"), object_pairs_hook=_pairs)
    if not isinstance(value, dict) or canonical_bytes(value) != raw:
        raise ValueError("non-canonical JSON")
    return value

def _time(value):
    parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if parsed.tzinfo is None:
        raise ValueError("timezone required")
    return parsed.astimezone(timezone.utc)

def _deny(code):
    return {"valid": False, "reasonCode": code}

def _verify_jws(token, kind, now, trust, issuer, audience, revoked_ids):
    try:
        if kind not in _TYPES or not isinstance(trust, dict):
            return _deny("TRUST_UNAVAILABLE")
        if trust.get("issuer") != issuer:
            return _deny("TRUST_ISSUER_MISMATCH")
        if not isinstance(token, str) or len(token) > 32768:
            return _deny("INVALID_TOKEN")
        parts = token.split(".")
        if len(parts) != 3:
            return _deny("INVALID_JWS_SHAPE")
        header, claims, signature = _json(parts[0]), _json(parts[1]), _decode(parts[2])
        typ, purpose = _TYPES[kind]
        if set(header) != {"alg","kid","typ","v"} or header != {
            "alg":"EdDSA","kid":header.get("kid"),"typ":typ,"v":1
        }:
            return _deny("INVALID_PROTECTED_HEADER")
        kid = header["kid"]
        if not isinstance(kid, str) or not kid:
            return _deny("INVALID_KEY_ID")
        record = trust.get("keys", {}).get(kid)
        if not isinstance(record, dict) or record.get("purpose") != purpose:
            return _deny("UNTRUSTED_KEY_OR_WRONG_PURPOSE")
        if record.get("status") == "revoked":
            return _deny("KEY_REVOKED")
        if record.get("status") not in {"active", "verify-only"}:
            return _deny("KEY_NOT_TRUSTED")
        public = _decode(record["public_key"])
        if len(public) != 32:
            return _deny("INVALID_PUBLIC_KEY")
        Ed25519PublicKey.from_public_bytes(public).verify(
            signature, (parts[0]+"."+parts[1]).encode("ascii"))
        if claims.get("issuer") != issuer:
            return _deny("ISSUER_MISMATCH")
        if claims.get("audience") != audience:
            return _deny("AUDIENCE_MISMATCH")
        required = {"schemaVersion","issuer","audience","artifactId","issuedAt",
                    "notBefore","expiresAt","sequence","payload","payloadDigest"}
        if set(claims) != required or claims["schemaVersion"] != 1:
            return _deny("INVALID_ARTIFACT_CLAIMS")
        if not isinstance(claims["artifactId"], str) or not claims["artifactId"]:
            return _deny("INVALID_ARTIFACT_ID")
        if not isinstance(claims["sequence"], int) or isinstance(claims["sequence"], bool) or claims["sequence"] < 1:
            return _deny("INVALID_SEQUENCE")
        payload = claims["payload"]
        if not isinstance(payload, dict) or claims["payloadDigest"] != digest(payload):
            return _deny("PAYLOAD_DIGEST_MISMATCH")
        current = _time(now)
        issued, nbf, expiry = (_time(claims[k]) for k in
                               ("issuedAt","notBefore","expiresAt"))
        key_start, signing_end, key_end = (_time(record[k]) for k in
                                           ("not_before","signing_not_after","not_after"))
        if not key_start < signing_end <= key_end:
            return _deny("INVALID_KEY_LIFETIME")
        if issued < key_start or issued >= signing_end:
            return _deny("KEY_NOT_VALID_AT_ISSUANCE")
        if not key_start <= current < key_end:
            return _deny("KEY_OUTSIDE_VALIDITY")
        if issued > current or nbf > current:
            return _deny("ARTIFACT_NOT_YET_VALID")
        if not issued <= nbf < expiry or current >= expiry:
            return _deny("ARTIFACT_EXPIRED_OR_INVALID_WINDOW")
        if claims["artifactId"] in (revoked_ids or set()):
            return _deny("ARTIFACT_REVOKED")
        return {"valid":True,"claims":claims,"keyId":kid}
    except InvalidSignature:
        return _deny("SIGNATURE_INVALID")
    except Exception as exc:
        # Fail closed while preserving a bounded diagnostic class for synthetic CI.
        return _deny("MALFORMED_SIGNED_ARTIFACT")

def verify_signed_registry_snapshot(token, now, *, trust_snapshot,
                                    expected_issuer, expected_audience,
                                    minimum_sequence=0, revoked_snapshot_ids=None):
    result = _verify_jws(token,"registry",now,trust_snapshot,expected_issuer,
                         expected_audience,revoked_snapshot_ids)
    if not result["valid"]:
        return result
    claims = result["claims"]
    payload = claims["payload"]
    if set(payload) != {"registryVersion","capabilities"}:
        return _deny("INVALID_REGISTRY_PAYLOAD")
    if not isinstance(payload["registryVersion"],str) or not payload["registryVersion"]:
        return _deny("INVALID_REGISTRY_VERSION")
    entries = payload["capabilities"]
    if not isinstance(entries,list) or not entries:
        return _deny("INVALID_REGISTRY_ENTRIES")
    seen=set()
    for entry in entries:
        if not isinstance(entry,dict) or set(entry) != {
            "capability","status","allowedOperations","allowedScopes","evidenceExpiresAt"
        }:
            return _deny("INVALID_REGISTRY_ENTRY")
        cap=entry["capability"]
        if not isinstance(cap,str) or not cap or cap in seen:
            return _deny("DUPLICATE_OR_INVALID_CAPABILITY")
        seen.add(cap)
        if entry["status"] not in {"active","disabled"}:
            return _deny("INVALID_CAPABILITY_STATUS")
        if (not isinstance(entry["allowedOperations"],list) or
            not entry["allowedOperations"] or
            not all(isinstance(x,str) and x for x in entry["allowedOperations"]) or
            len(set(entry["allowedOperations"])) != len(entry["allowedOperations"])):
            return _deny("INVALID_OPERATION_ALLOWLIST")
        if (not isinstance(entry["allowedScopes"],list) or
            not all(isinstance(x,str) and x for x in entry["allowedScopes"]) or
            len(set(entry["allowedScopes"])) != len(entry["allowedScopes"])):
            return _deny("INVALID_SCOPE_ALLOWLIST")
        if not isinstance(entry["evidenceExpiresAt"],str):
            return _deny("INVALID_EVIDENCE_EXPIRY")
        try:
            expiry=_time(entry["evidenceExpiresAt"])
            if expiry <= _time(now):
                return _deny("STALE_CAPABILITY_EVIDENCE")
        except (TypeError,ValueError,AttributeError):
            return _deny("INVALID_EVIDENCE_EXPIRY")
    if claims["sequence"] < minimum_sequence:
        return _deny("REGISTRY_ROLLBACK")
    return {"valid":True,"reasonCode":"SIGNED_REGISTRY_VERIFIED",
            "snapshotId":claims["artifactId"],"sequence":claims["sequence"],
            "snapshotDigest":claims["payloadDigest"],"registry":payload,
            "issuer":claims["issuer"],"keyId":result["keyId"],
            "expiresAt":claims["expiresAt"]}

def verify_signed_policy_decision(token, task, plan, registry_token, policy_bundle,
                                  now, *, registry_trust, trust_snapshot,
                                  expected_registry_issuer, expected_issuer,
                                  expected_audience, minimum_registry_sequence=0,
                                  revoked_registry_ids=None, revoked_decision_ids=None):
    """Verify both signed artifacts internally; caller cannot inject a fake verified registry."""
    from permission_gate_prototype import _valid
    if not isinstance(task,dict) or not isinstance(plan,dict) or not isinstance(policy_bundle,dict):
        return _deny("INVALID_POLICY_CONTEXT")
    if not _valid("Task",task) or not _valid("Plan",plan):
        return _deny("INVALID_TASK_OR_PLAN_CONTRACT")
    registry_result=verify_signed_registry_snapshot(
        registry_token,now,trust_snapshot=registry_trust,
        expected_issuer=expected_registry_issuer,expected_audience=expected_audience,
        minimum_sequence=minimum_registry_sequence,
        revoked_snapshot_ids=revoked_registry_ids)
    if not registry_result["valid"]:
        return {"valid":False,"reasonCode":"REGISTRY_"+registry_result["reasonCode"]}
    result = _verify_jws(token,"policy",now,trust_snapshot,expected_issuer,
                         expected_audience,revoked_decision_ids)
    if not result["valid"]:
        return result
    claims=result["claims"]
    payload=claims["payload"]
    required={"decisionId","taskId","planHash","decision","policyVersion",
              "policyBundleDigest","registrySnapshotDigest","allowedCapabilities",
              "deniedCapabilities","reasonCodes","evaluatedAt"}
    if not isinstance(payload,dict) or set(payload) != required:
        return _deny("INVALID_POLICY_DECISION_PAYLOAD")
    if (not isinstance(payload["decisionId"],str) or not payload["decisionId"]
        or not isinstance(payload["policyVersion"],str) or not payload["policyVersion"]
        or not isinstance(payload["policyBundleDigest"],str) or not _HASH.fullmatch(payload["policyBundleDigest"])
        or not isinstance(payload["registrySnapshotDigest"],str) or not _HASH.fullmatch(payload["registrySnapshotDigest"])
        or not isinstance(payload["allowedCapabilities"],list)
        or not isinstance(payload["deniedCapabilities"],list)
        or not isinstance(payload["reasonCodes"],list)):
        return _deny("INVALID_POLICY_DECISION_FIELDS")
    if payload["decision"] != "allow":
        return _deny("POLICY_NOT_ALLOW")
    if payload["taskId"] != task.get("taskId") or plan.get("taskId") != task.get("taskId"):
        return _deny("POLICY_TASK_MISMATCH")
    if payload["planHash"] != plan.get("planHash") or canonical_plan_hash(plan) != plan.get("planHash"):
        return _deny("POLICY_PLAN_HASH_MISMATCH")
    if payload["registrySnapshotDigest"] != registry_result["snapshotDigest"]:
        return _deny("POLICY_REGISTRY_BINDING_MISMATCH")
    try:
        if payload["policyBundleDigest"] != digest(policy_bundle):
            return _deny("POLICY_BUNDLE_DIGEST_MISMATCH")
    except (TypeError,ValueError):
        return _deny("INVALID_POLICY_BUNDLE")
    expected=sorted({step["capability"] for step in plan["steps"]})
    if (not isinstance(payload["allowedCapabilities"],list) or
        not all(isinstance(x,str) for x in payload["allowedCapabilities"]) or
        sorted(payload["allowedCapabilities"]) != expected or
        len(set(payload["allowedCapabilities"])) != len(payload["allowedCapabilities"])):
        return _deny("POLICY_CAPABILITY_BINDING_MISMATCH")
    if payload["deniedCapabilities"] != [] or payload["reasonCodes"] != []:
        return _deny("POLICY_DECISION_NOT_CLEAN_ALLOW")
    entries={x["capability"]:x for x in registry_result["registry"]["capabilities"]}
    resources={x["resourceId"]:x for x in task["resources"]}
    for step in plan["steps"]:
        entry=entries.get(step["capability"])
        resource=resources.get(step["resourceId"])
        if not entry or entry["status"] != "active":
            return _deny("CAPABILITY_NOT_ACTIVE_IN_SIGNED_REGISTRY")
        if not resource or step["operation"] not in entry["allowedOperations"]:
            return _deny("OPERATION_OR_RESOURCE_NOT_AUTHORIZED")
        if resource["scope"] not in entry["allowedScopes"]:
            return _deny("RESOURCE_SCOPE_NOT_AUTHORIZED")
        if _time(entry["evidenceExpiresAt"]) <= _time(now):
            return _deny("STALE_CAPABILITY_EVIDENCE")
    try:
        evaluated=_time(payload["evaluatedAt"])
        if evaluated > _time(now) or evaluated < _time(claims["issuedAt"]):
            return _deny("INVALID_POLICY_EVALUATION_TIME")
    except (KeyError,TypeError,ValueError):
        return _deny("INVALID_POLICY_EVALUATION_TIME")
    return {"valid":True,"reasonCode":"SIGNED_POLICY_DECISION_VERIFIED",
            "decisionId":payload["decisionId"],"taskId":payload["taskId"],
            "planHash":payload["planHash"],"policyBundleDigest":payload["policyBundleDigest"],
            "registrySnapshotDigest":payload["registrySnapshotDigest"],
            "allowedCapabilities":expected,"issuer":claims["issuer"],
            "keyId":result["keyId"],"expiresAt":claims["expiresAt"],
            "registrySnapshotId":registry_result["snapshotId"],
            "registrySequence":registry_result["sequence"]}

def verify_signed_policy_and_registry(policy_token, registry_token, task, plan,
                                      policy_bundle, now, *, registry_trust,
                                      policy_trust, registry_issuer, policy_issuer,
                                      audience, minimum_registry_sequence=0,
                                      revoked_registry_ids=None,
                                      revoked_policy_ids=None):
    registry=verify_signed_registry_snapshot(
        registry_token,now,trust_snapshot=registry_trust,
        expected_issuer=registry_issuer,expected_audience=audience,
        minimum_sequence=minimum_registry_sequence,
        revoked_snapshot_ids=revoked_registry_ids)
    if not registry["valid"]:
        return {"valid":False,"reasonCode":"REGISTRY_"+registry["reasonCode"]}
    policy=verify_signed_policy_decision(
        policy_token,task,plan,registry_token,policy_bundle,now,
        registry_trust=registry_trust,trust_snapshot=policy_trust,
        expected_registry_issuer=registry_issuer,expected_issuer=policy_issuer,
        expected_audience=audience,minimum_registry_sequence=minimum_registry_sequence,
        revoked_registry_ids=revoked_registry_ids,revoked_decision_ids=revoked_policy_ids)
    if not policy["valid"]:
        return policy
    return {"valid":True,"reasonCode":"SIGNED_POLICY_AND_REGISTRY_VERIFIED",
            "registry":{k:registry[k] for k in ("snapshotId","sequence","snapshotDigest","expiresAt")},
            "policy":policy}
