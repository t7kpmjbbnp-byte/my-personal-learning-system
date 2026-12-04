"""Synthetic end-to-end trust-chain adapter; verification only, never execution.

Resolves Registry, Policy and Approval verification keys from the latest
root-authenticated TrustSnapshotManager state. Every signed artifact is still
verified by its protocol verifier; untrusted JWS headers/claims are used only
to select a candidate key and are never treated as proof.
"""
from __future__ import annotations

import json
from typing import Callable, Any

from permission_gate_prototype import verify_approval
from signed_policy_registry_trust import verify_signed_policy_and_registry
from signed_approval_protocol import verify_signed_approval
from trust_root_snapshot_manager import _json


def _deny(code: str) -> dict:
    return {"valid": False, "reasonCode": code}


def _artifact_metadata(token: str) -> tuple[dict, dict]:
    if not isinstance(token, str) or len(token) > 65536:
        raise ValueError("invalid token")
    parts = token.split(".")
    if len(parts) != 3:
        raise ValueError("invalid JWS shape")
    # These unverified fields only select a key. Protocol signature verification
    # below is mandatory before any result is accepted.
    return _json(parts[0]), _json(parts[1])


def _resolve_key(manager, token: str, purpose: str, now: str,
                 expected_issuer: str) -> tuple[dict, str]:
    header, claims = _artifact_metadata(token)
    kid, issued = header.get("kid"), claims.get("issuedAt")
    if not isinstance(kid, str) or not kid or not isinstance(issued, str):
        raise ValueError("missing key metadata")
    resolved = manager.key_for(kid, purpose, now, artifact_issued_at=issued)
    if not resolved.get("accepted"):
        raise PermissionError(resolved.get("reasonCode", "TRUST_KEY_REJECTED"))
    artifact_id = claims.get("artifactId", claims.get("approvalId"))
    if artifact_id is not None:
        revoked = manager.artifact_is_revoked(artifact_id, now)
        if not revoked.get("accepted"):
            raise PermissionError(revoked.get("reasonCode", "TRUST_ARTIFACT_REVOKED"))
    record = resolved["key"]
    trust = {
        "issuer": expected_issuer,
        "keys": {
            kid: {
                "public_key": record["publicKey"],
                "purpose": purpose,
                "status": record["status"],
                "not_before": record["notBefore"],
                "signing_not_after": record["signingNotAfter"],
                "not_after": record["notAfter"],
            }
        },
    }
    return trust, kid


def verify_unified_trust_chain(
    *, manager, registry_token: str, policy_token: str, approval_token: str,
    approval: dict, task: dict, plan: dict, policy_bundle: dict, now: str,
    registry_issuer: str, policy_issuer: str, approval_issuer: str,
    audience: str, identity_verifier: Callable[[str, str, str], bool] | None,
    reserve_nonce: Callable[[str, str], bool] | None,
    minimum_registry_sequence: int = 0,
) -> dict:
    """Verify Root -> Registry -> Policy -> Signed Approval -> Permission Gate.

    Identity and nonce callbacks are mandatory and must be supplied by a
    trusted adapter in a real system. Tests inject ephemeral in-memory doubles.
    No Executor or side-effect interface exists in this module.
    """
    if identity_verifier is None:
        return _deny("IDENTITY_VERIFIER_UNAVAILABLE")
    if reserve_nonce is None:
        return _deny("NONCE_RESERVATION_UNAVAILABLE")
    try:
        registry_trust, registry_kid = _resolve_key(
            manager, registry_token, "registry-signing", now, registry_issuer)
        policy_trust, policy_kid = _resolve_key(
            manager, policy_token, "policy-signing", now, policy_issuer)
        approval_trust, approval_kid = _resolve_key(
            manager, approval_token, "approval-signing", now, approval_issuer)
        registry_policy = verify_signed_policy_and_registry(
            policy_token, registry_token, task, plan, policy_bundle, now,
            registry_trust=registry_trust, policy_trust=policy_trust,
            registry_issuer=registry_issuer, policy_issuer=policy_issuer,
            audience=audience,
            minimum_registry_sequence=minimum_registry_sequence)
        if not registry_policy.get("valid"):
            return _deny("POLICY_REGISTRY_CHAIN_" +
                         str(registry_policy.get("reasonCode", "INVALID")))
        policy_header, policy_claims = _artifact_metadata(policy_token)
        policy_payload = policy_claims["payload"]
        decision = {
            "schemaVersion": 1,
            "decisionId": policy_payload["decisionId"],
            "taskId": policy_payload["taskId"],
            "planHash": policy_payload["planHash"],
            "decision": policy_payload["decision"],
            "policyVersion": policy_payload["policyVersion"],
            "evaluatedAt": policy_payload["evaluatedAt"],
            "allowedCapabilities": policy_payload["allowedCapabilities"],
            "deniedCapabilities": policy_payload["deniedCapabilities"],
            "reasonCodes": policy_payload["reasonCodes"],
        }
        # The signed policy verifier has already authenticated this JWS. Bind
        # Approval v2 to both the exact decision ID and digest of its signed payload.
        policy_claims_verified = _artifact_metadata(policy_token)[1]
        policy_payload_verified = policy_claims_verified["payload"]
        policy_decision_id = policy_payload_verified["decisionId"]
        policy_decision_digest = policy_claims_verified["payloadDigest"]
        signed_approval = verify_signed_approval(
            approval_token, approval, task, plan, now,
            trust_snapshot=approval_trust,
            expected_issuer=approval_issuer,
            expected_audience=audience,
            expected_policy_decision_id=policy_decision_id,
            expected_policy_decision_digest=policy_decision_digest)
        if not signed_approval.get("valid"):
            return _deny("SIGNED_APPROVAL_" +
                         str(signed_approval.get("reasonCode", "INVALID")))
        # The gate accepts the exact policy object reconstructed from the
        # signed payload only after the independent signed-policy verifier above
        # succeeds. It then checks the same Task/Plan/Capability/Resource binding.
        gate_approval = {k: v for k, v in approval.items() if k not in {
            "policyDecisionId", "policyDecisionDigest"
        }}
        gate_approval["schemaVersion"] = 1
        gate = verify_approval(
            gate_approval, task, plan, decision, now,
            policy_decision_verifier=lambda candidate: (
                candidate == decision and registry_policy.get("valid") is True),
            identity_verifier=identity_verifier,
            reserve_nonce=reserve_nonce)
        if not gate.get("valid"):
            return _deny("PERMISSION_GATE_" +
                         str(gate.get("reasonCode", "DENIED")))
        return {
            "valid": True,
            "reasonCode": "ROOT_REGISTRY_POLICY_APPROVAL_GATE_VERIFIED",
            "registrySequence": registry_policy["registry"]["sequence"],
            "registrySnapshotId": registry_policy["registry"]["snapshotId"],
            "policyDecisionId": registry_policy["policy"]["decisionId"],
            "approvalId": signed_approval["approvalId"],
            "approverId": signed_approval["approverId"],
            "verifiedKeyIds": {
                "registry": registry_kid, "policy": policy_kid,
                "approval": approval_kid,
            },
            "execution": "NOT_PERFORMED",
        }
    except PermissionError as exc:
        return _deny("TRUST_CHAIN_" + str(exc))
    except (KeyError, TypeError, ValueError, json.JSONDecodeError):
        return _deny("MALFORMED_TRUST_CHAIN_INPUT")
    except Exception:
        return _deny("TRUST_CHAIN_VERIFICATION_FAILURE")
