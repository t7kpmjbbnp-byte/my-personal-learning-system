"""Independent verifier contract prototype; standard-library only.

This module defines a deterministic verification boundary. Cryptographic signature
verification, authoritative resource reads, nonce reservation and decision signing
are injected adapters. Test doubles are explicitly not production security services.
"""
from __future__ import annotations

import hashlib
import json
from typing import Callable, Any


class VerificationError(ValueError):
    pass


def canonical_json(value: Any) -> str:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False,
                      allow_nan=False)


def digest(value: Any) -> str:
    return "sha256:" + hashlib.sha256(canonical_json(value).encode("utf-8")).hexdigest()


def _require(condition: bool, message: str):
    if not condition:
        raise VerificationError(message)


class IndependentVerifier:
    """Verify a frozen evidence bundle and sign an ACCEPT/REJECT/INCOMPLETE decision."""

    def __init__(self, *, verifier_id: str, issuer: str, audience: str,
                 signature_verifier: Callable, trust_snapshot_verifier: Callable,
                 policy_verifier: Callable, worker_identity_resolver: Callable,
                 resource_resolver: Callable, nonce_reserver: Callable,
                 decision_signer: Callable,
                 max_request_age: int = 300, clock_skew: int = 30):
        _require(bool(verifier_id and issuer and audience), "verifier identity/issuer/audience required")
        _require(isinstance(max_request_age, int) and max_request_age > 0, "invalid max_request_age")
        _require(isinstance(clock_skew, int) and clock_skew >= 0, "invalid clock_skew")
        self.verifier_id = verifier_id
        self.issuer = issuer
        self.audience = audience
        self.signature_verifier = signature_verifier
        self.trust_snapshot_verifier = trust_snapshot_verifier
        self.policy_verifier = policy_verifier
        self.worker_identity_resolver = worker_identity_resolver
        self.resource_resolver = resource_resolver
        self.nonce_reserver = nonce_reserver
        self.decision_signer = decision_signer
        self.max_request_age = max_request_age
        self.clock_skew = clock_skew

    def verify(self, request: dict, evidence: list, policy: dict, trust: dict,
               criteria_evaluator: Callable, *, now: int) -> dict:
        # Validate exact request identity and bounded freshness before touching evidence.
        required = ("project_id", "task_id", "attempt_id", "plan_hash", "criteria_digest",
                    "policy_digest", "nonce", "issued_at", "expires_at", "capabilities",
                    "resources", "evidence_refs", "required_worker_ids", "execution_policy")
        _require(isinstance(request, dict) and all(k in request for k in required),
                 "malformed verification request")
        _require(request.get("issuer") == self.issuer, "wrong request issuer")
        _require(request.get("audience") == self.audience, "wrong request audience")
        _require(isinstance(now, int) and not isinstance(now, bool), "invalid verifier clock")
        issued, expires = request["issued_at"], request["expires_at"]
        _require(isinstance(issued, int) and isinstance(expires, int) and expires > issued,
                 "invalid request validity window")
        _require(issued <= now + self.clock_skew, "request issued in the future")
        _require(expires >= now - self.clock_skew, "request expired")
        _require(now - issued <= self.max_request_age + self.clock_skew, "request exceeds freshness limit")
        _require(isinstance(request["nonce"], str) and request["nonce"], "missing nonce")
        _require(isinstance(request["capabilities"], list) and len(request["capabilities"]) == len(set(request["capabilities"])),
                 "invalid or duplicate capabilities")
        _require(isinstance(request["resources"], list), "resources must be a list")
        _require(isinstance(request["evidence_refs"], list), "evidence_refs must be a list")
        required_workers = request["required_worker_ids"]
        _require(isinstance(required_workers, list) and required_workers
                 and all(isinstance(x, str) and x for x in required_workers)
                 and len(required_workers) == len(set(required_workers)),
                 "invalid required worker identities")
        execution_policy = request["execution_policy"]
        _require(execution_policy in {"ALL_REQUIRED", "ANY_ACCEPTED", "QUORUM"},
                 "unsupported execution policy")
        quorum_required = request.get("quorum_required")
        if execution_policy == "QUORUM":
            _require(isinstance(quorum_required, int) and not isinstance(quorum_required, bool)
                     and 1 <= quorum_required <= len(required_workers), "invalid quorum requirement")
        else:
            _require(quorum_required is None, "quorum is only valid for QUORUM policy")
        request_digest = digest(request)

        # Trust snapshot must be authenticated by its distribution adapter and fresh.
        _require(isinstance(trust, dict), "malformed trust snapshot")
        _require(self.trust_snapshot_verifier(trust) is True,
                 "trust snapshot signature/authenticity invalid")
        _require(trust.get("issuer") == self.issuer and trust.get("audience") == self.audience,
                 "trust snapshot issuer/audience mismatch")
        _require(isinstance(trust.get("sequence"), int) and trust["sequence"] > 0,
                 "invalid trust snapshot sequence")
        _require(isinstance(trust.get("expires_at"), int) and trust["expires_at"] >= now,
                 "trust snapshot expired")
        _require(isinstance(trust.get("issued_at"), int)
                 and now - trust["issued_at"] <= trust.get("max_age", 0),
                 "trust snapshot stale")
        _require(isinstance(trust.get("revoked_key_ids"), list), "missing revocation list")

        # Policy is exact-bound: no capability widening and no plan/policy substitution.
        _require(isinstance(policy, dict), "malformed policy decision")
        _require(self.policy_verifier(policy, trust) is True,
                 "policy decision signature/provenance invalid")
        _require(policy.get("plan_hash") == request["plan_hash"], "plan hash mismatch")
        _require(policy.get("policy_digest") == request["policy_digest"], "policy digest mismatch")
        _require(policy.get("decision") == "ALLOW", "policy does not allow execution")
        allowed = policy.get("capabilities")
        _require(isinstance(allowed, list) and set(allowed) == set(request["capabilities"]),
                 "capability set mismatch")
        _require(policy.get("project_id") == request["project_id"]
                 and policy.get("task_id") == request["task_id"]
                 and policy.get("attempt_id") == request["attempt_id"],
                 "policy task binding mismatch")
        _require(policy.get("execution_policy") == execution_policy
                 and policy.get("quorum_required") == quorum_required,
                 "policy execution policy mismatch")
        policy_resources = policy.get("resources")
        _require(isinstance(policy_resources, list), "policy resource scope missing")
        _require({(r.get("resource_id"), r.get("version")) for r in policy_resources}
                 == {(r.get("resource_id"), r.get("version")) for r in request["resources"]},
                 "resource scope/version set mismatch")

        # Resolve and verify every evidence artifact. References must be exact and unique.
        refs = {item.get("evidence_id"): item.get("artifact_digest") for item in request["evidence_refs"]}
        _require(None not in refs and len(refs) == len(request["evidence_refs"]), "duplicate/malformed evidence refs")
        _require(len(evidence) == len(refs), "evidence set is incomplete or contains extras")
        accepted_evidence = []
        seen_workers = set()
        for item in evidence:
            _require(isinstance(item, dict) and isinstance(item.get("envelope"), dict),
                     "malformed evidence item")
            env, payload = item["envelope"], item.get("payload")
            evidence_id = env.get("evidence_id")
            _require(evidence_id in refs and refs[evidence_id] == digest(payload),
                     "artifact digest mismatch or unrequested evidence")
            _require(env.get("project_id") == request["project_id"]
                     and env.get("task_id") == request["task_id"]
                     and env.get("attempt_id") == request["attempt_id"],
                     "evidence project/task/attempt binding mismatch")
            _require(isinstance(env.get("worker_id"), str) and env["worker_id"],
                     "missing worker identity")
            _require(isinstance(env.get("worker_session_id"), str) and env["worker_session_id"],
                     "missing worker session")
            worker_id = env["worker_id"]
            _require(worker_id in required_workers, "evidence worker is outside required worker set")
            _require(self.worker_identity_resolver(worker_id, env["worker_session_id"], request) is True,
                     "worker/session identity is not authenticated")
            seen_workers.add(worker_id)
            signature = env.get("signature", {})
            key_id = signature.get("key_id")
            _require(isinstance(key_id, str) and key_id, "missing evidence signing key")
            _require(key_id not in trust["revoked_key_ids"], "evidence signing key revoked")
            _require(self.signature_verifier(env, payload, trust) is True,
                     "evidence signature/provenance invalid")
            accepted_evidence.append({"evidence_id": evidence_id, "worker_id": worker_id,
                                      "payload": payload, "artifact_digest": refs[evidence_id]})

        # Read authoritative resource versions; never trust worker-supplied versions alone.
        for resource in request["resources"]:
            _require(isinstance(resource, dict) and resource.get("resource_id") and resource.get("version"),
                     "malformed resource binding")
            actual = self.resource_resolver(resource["resource_id"])
            _require(actual == resource["version"], "authoritative resource version changed")

        # Evaluator must return per-worker results. Cross-worker partial criteria cannot combine.
        evaluation = criteria_evaluator(request, accepted_evidence)
        _require(isinstance(evaluation, dict) and isinstance(evaluation.get("worker_results"), list),
                 "malformed criterion evaluation")
        criterion_ids = evaluation.get("criterion_ids")
        _require(isinstance(criterion_ids, list) and criterion_ids
                 and all(isinstance(x, str) and x for x in criterion_ids)
                 and len(set(criterion_ids)) == len(criterion_ids), "invalid criterion IDs")
        worker_results = evaluation["worker_results"]
        result_by_worker = {}
        for result in worker_results:
            _require(isinstance(result, dict) and result.get("worker_id") in seen_workers,
                     "criterion result references unknown worker")
            wid = result["worker_id"]
            _require(wid not in result_by_worker, "duplicate worker criterion result")
            rows = result.get("criteria_results")
            _require(isinstance(rows, list), "missing worker criteria")
            mapped = {row.get("criterion_id"): row for row in rows if isinstance(row, dict)}
            _require(len(mapped) == len(rows) and set(mapped) == set(criterion_ids),
                     "worker criterion set incomplete/extra/duplicate")
            result_by_worker[wid] = mapped
        passed_workers = []
        for wid, mapped in result_by_worker.items():
            if all(mapped[c]["outcome"] == "PASS" for c in criterion_ids):
                passed_workers.append(wid)
        _require(set(result_by_worker) == seen_workers, "criterion results do not cover exact evidence worker set")
        if execution_policy == "ALL_REQUIRED":
            decision = ("INCOMPLETE" if seen_workers != set(required_workers)
                        else ("ACCEPTED" if set(passed_workers) == set(required_workers) else "REJECTED"))
        elif execution_policy == "ANY_ACCEPTED":
            decision = "ACCEPTED" if passed_workers else "REJECTED"
        else:
            decision = ("ACCEPTED" if len(passed_workers) >= quorum_required
                        else ("INCOMPLETE" if len(seen_workers) < quorum_required else "REJECTED"))
        _require(bool(result_by_worker), "no worker criterion results")

        # Atomically reserve the nonce at the adapter boundary before issuing a decision.
        reserved = self.nonce_reserver(self.issuer, request["nonce"], request_digest)
        _require(reserved is True, "nonce replay or nonce reservation failure")
        payload = {
            "schema_version": "independent-verification-decision-v1",
            "verifier_id": self.verifier_id,
            "issuer": self.issuer,
            "audience": self.audience,
            "issued_at": now,
            "expires_at": min(expires, now + 120),
            "project_id": request["project_id"],
            "task_id": request["task_id"],
            "attempt_id": request["attempt_id"],
            "plan_hash": request["plan_hash"],
            "criteria_digest": request["criteria_digest"],
            "policy_digest": request["policy_digest"],
            "request_digest": request_digest,
            "evidence_digest": digest(sorted(
                [{"evidence_id": x["evidence_id"], "artifact_digest": x["artifact_digest"]}
                 for x in accepted_evidence], key=lambda x: x["evidence_id"])),
            "resource_digest": digest(sorted(request["resources"], key=lambda x: x["resource_id"])),
            "decision": decision,
            "passed_worker_ids": sorted(passed_workers),
            "criterion_ids": criterion_ids,
            "nonce": request["nonce"]
        }
        signature = self.decision_signer(payload)
        _require(isinstance(signature, dict) and signature.get("key_id")
                 and signature.get("algorithm") and signature.get("value"),
                 "decision signer returned malformed signature")
        return {"payload": payload, "signature": signature}
