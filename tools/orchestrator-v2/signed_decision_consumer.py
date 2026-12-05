"""Consume signed independent Verification Decisions with binding and CAS checks.

This is a local reference implementation. The signature verifier is an injected
trust boundary; production cryptographic and identity services are not included.
"""
from __future__ import annotations

import json
import time
import uuid
from typing import Callable

from orchestrator import OrchestrationError, canonical_json, digest_json


def register_verification_request(orchestrator, project_id: str, task_id: str, request: dict):
    """Persist the immutable verifier request before it leaves the Orchestrator."""
    if not isinstance(request, dict):
        raise OrchestrationError("verification request must be an object")
    with orchestrator.tx():
        task = dict(orchestrator._task(project_id, task_id))
        attempt_id = task["active_attempt_id"]
        if task["status"] != "COLLECTING" or not attempt_id:
            raise OrchestrationError("task is not ready to register a verification request")
        if request.get("project_id") != project_id or request.get("task_id") != task_id:
            raise OrchestrationError("verification request project/task binding mismatch")
        if request.get("attempt_id") != attempt_id:
            raise OrchestrationError("verification request attempt binding mismatch")
        if request.get("execution_policy") != task["execution_policy"]:
            raise OrchestrationError("verification request execution policy mismatch")
        if request.get("quorum_required") != task["quorum_required"]:
            raise OrchestrationError("verification request quorum mismatch")
        criteria = json.loads(task["acceptance_criteria_json"])
        if request.get("criteria_digest") != digest_json(criteria):
            raise OrchestrationError("verification request criteria digest mismatch")
        workers = [r["worker_id"] for r in orchestrator.db.execute(
            "SELECT worker_id FROM workers WHERE project_id=? AND attempt_id=? ORDER BY worker_id",
            (project_id, attempt_id))]
        if set(request.get("required_worker_ids", [])) != set(workers):
            raise OrchestrationError("verification request worker set mismatch")
        evidence = [dict(r) for r in orchestrator.db.execute(
            "SELECT evidence_id,artifact_digest FROM evidence_artifacts "
            "WHERE project_id=? AND attempt_id=? ORDER BY evidence_id", (project_id, attempt_id))]
        expected_refs = [{"evidence_id": r["evidence_id"], "artifact_digest": r["artifact_digest"]}
                         for r in evidence]
        if request.get("evidence_refs") != expected_refs:
            raise OrchestrationError("verification request evidence set mismatch")
        orchestrator.db.execute("""
        CREATE TRIGGER IF NOT EXISTS signed_verification_requests_no_update
        BEFORE UPDATE ON legacy_records
        WHEN OLD.source_table='signed_verification_requests'
        BEGIN SELECT RAISE(ABORT,'signed verification requests are immutable'); END
        """)
        orchestrator.db.execute("""
        CREATE TRIGGER IF NOT EXISTS signed_verification_requests_no_delete
        BEFORE DELETE ON legacy_records
        WHEN OLD.source_table='signed_verification_requests'
        BEGIN SELECT RAISE(ABORT,'signed verification requests are immutable'); END
        """)
        existing = orchestrator.db.execute(
            "SELECT payload_json FROM legacy_records WHERE source_table='signed_verification_requests' AND record_key=?",
            (attempt_id,)).fetchone()
        if existing:
            if existing["payload_json"] != canonical_json(request):
                raise OrchestrationError("verification request is immutable for this Attempt")
            return digest_json(request)
        orchestrator.db.execute(
            "INSERT INTO legacy_records VALUES(?,?,?)",
            ("signed_verification_requests", attempt_id, canonical_json(request)))
        orchestrator._event(project_id, "verification_request", attempt_id,
                            "VERIFICATION_REQUEST_REGISTERED", {"request_digest": digest_json(request)})
        return digest_json(request)


def consume_verification_decision(orchestrator, project_id: str, task_id: str,
                                  request: dict, signed_decision: dict,
                                  signature_verifier: Callable, *, now: int | None = None):
    """Verify a signed decision against a frozen request and current DB snapshot.

    Signature verification runs outside the write transaction. The exact Task,
    Worker and Evidence snapshot is then re-read under BEGIN IMMEDIATE before
    any state transition, preventing a verify/commit TOCTOU race.
    """
    if not callable(signature_verifier):
        raise OrchestrationError("decision signature verifier is required")
    if not isinstance(request, dict) or not isinstance(signed_decision, dict):
        raise OrchestrationError("request and signed decision must be objects")
    payload = signed_decision.get("payload")
    signature = signed_decision.get("signature")
    if not isinstance(payload, dict) or not isinstance(signature, dict):
        raise OrchestrationError("signed decision envelope is malformed")
    if not all(isinstance(signature.get(k), str) and signature[k].strip()
               for k in ("algorithm", "key_id", "value")):
        raise OrchestrationError("decision signature metadata is incomplete")

    required_request = {
        "issuer", "audience", "project_id", "task_id", "attempt_id", "plan_hash",
        "criteria_digest", "policy_digest", "nonce", "issued_at", "expires_at",
        "capabilities", "resources", "evidence_refs", "required_worker_ids",
        "execution_policy",
    }
    if not required_request.issubset(request):
        raise OrchestrationError("verification request is missing required bindings")
    required_payload = {
        "schema_version", "verifier_id", "issuer", "audience", "issued_at",
        "expires_at", "project_id", "task_id", "attempt_id", "plan_hash",
        "criteria_digest", "policy_digest", "request_digest", "evidence_digest",
        "resource_digest", "decision", "passed_worker_ids", "criterion_ids", "nonce",
    }
    if not required_payload.issubset(payload):
        raise OrchestrationError("verification decision is missing required bindings")
    if payload["schema_version"] != "independent-verification-decision-v1":
        raise OrchestrationError("unsupported Verification Decision schema")
    if payload["decision"] not in {"ACCEPTED", "REJECTED", "INCOMPLETE"}:
        raise OrchestrationError("unsupported Verification Decision outcome")

    now = int(time.time()) if now is None else now
    if not isinstance(now, int) or isinstance(now, bool):
        raise OrchestrationError("invalid consumer clock")
    if (not isinstance(payload["issued_at"], int) or not isinstance(payload["expires_at"], int)
            or payload["issued_at"] > now or payload["expires_at"] < now
            or payload["expires_at"] <= payload["issued_at"]):
        raise OrchestrationError("Verification Decision is not currently valid")

    # Capture authoritative state before verifying the external signature.
    with orchestrator.tx():
        task_row = orchestrator._task(project_id, task_id)
        if task_row["status"] != "COLLECTING" or not task_row["active_attempt_id"]:
            raise OrchestrationError("task is not awaiting a signed Verification Decision")
        task = dict(task_row)
        attempt_id = task["active_attempt_id"]
        registered = orchestrator.db.execute(
            "SELECT payload_json FROM legacy_records WHERE source_table='signed_verification_requests' AND record_key=?",
            (attempt_id,)).fetchone()
        if registered is None or registered["payload_json"] != canonical_json(request):
            raise OrchestrationError("verification request does not match the immutable registered request")
        workers = [dict(r) for r in orchestrator.db.execute(
            "SELECT * FROM workers WHERE project_id=? AND attempt_id=? ORDER BY worker_id",
            (project_id, attempt_id))]
        evidence_rows = [dict(r) for r in orchestrator.db.execute(
            "SELECT * FROM evidence_artifacts WHERE project_id=? AND attempt_id=? ORDER BY evidence_id",
            (project_id, attempt_id))]
        if not workers or any(w["status"] not in {"SUBMITTED", "FAILED", "STOPPED", "TIMED_OUT"}
                              for w in workers):
            raise OrchestrationError("worker set is incomplete or still active")
        snapshot_digest = digest_json({"task": task, "workers": workers, "evidence": evidence_rows})

    # The decision must be signed by the independent verifier before its claims
    # are considered. Exceptions and non-True results fail closed.
    try:
        signature_valid = signature_verifier(payload, signature) is True
    except Exception as exc:
        raise OrchestrationError("decision signature verifier raised; rejected") from exc
    if not signature_valid:
        raise OrchestrationError("Verification Decision signature is invalid")

    def require(condition, message):
        if not condition:
            raise OrchestrationError(message)

    require(request["project_id"] == project_id and request["task_id"] == task_id,
            "request project/task binding mismatch")
    require(request["attempt_id"] == attempt_id, "request attempt binding mismatch")
    require(request["execution_policy"] == task["execution_policy"],
            "request execution policy differs from authoritative Task")
    require(request.get("quorum_required") == task["quorum_required"],
            "request quorum differs from authoritative Task")
    require(request["criteria_digest"] == digest_json(json.loads(task["acceptance_criteria_json"])),
            "request acceptance criteria digest differs from authoritative Task")
    require(set(request["required_worker_ids"]) == {w["worker_id"] for w in workers},
            "request worker set differs from authoritative Attempt")
    require(len(request["required_worker_ids"]) == len(set(request["required_worker_ids"])),
            "request contains duplicate worker IDs")

    expected_bindings = {
        "issuer": request["issuer"], "audience": request["audience"],
        "project_id": project_id, "task_id": task_id, "attempt_id": attempt_id,
        "plan_hash": request["plan_hash"], "criteria_digest": request["criteria_digest"],
        "policy_digest": request["policy_digest"], "nonce": request["nonce"],
    }
    for key, expected in expected_bindings.items():
        require(payload.get(key) == expected, f"Verification Decision {key} binding mismatch")
    require(payload["request_digest"] == digest_json(request), "Verification Decision request digest mismatch")

    evidence_refs = request["evidence_refs"]
    require(isinstance(evidence_refs, list), "request evidence refs must be a list")
    ref_map = {}
    for ref in evidence_refs:
        require(isinstance(ref, dict) and isinstance(ref.get("evidence_id"), str)
                and isinstance(ref.get("artifact_digest"), str), "malformed evidence reference")
        require(ref["evidence_id"] not in ref_map, "duplicate evidence reference")
        ref_map[ref["evidence_id"]] = ref["artifact_digest"]
    actual_evidence = {r["evidence_id"]: r["artifact_digest"] for r in evidence_rows}
    require(ref_map == actual_evidence, "request evidence set/digest differs from persisted evidence")
    expected_evidence_digest = digest_json(sorted(
        [{"evidence_id": k, "artifact_digest": v} for k, v in ref_map.items()],
        key=lambda x: x["evidence_id"]))
    require(payload["evidence_digest"] == expected_evidence_digest,
            "Verification Decision evidence digest mismatch")

    resources = request["resources"]
    require(isinstance(resources, list), "request resources must be a list")
    resource_ids = [r.get("resource_id") for r in resources if isinstance(r, dict)]
    require(len(resource_ids) == len(resources) and all(isinstance(x, str) and x for x in resource_ids)
            and len(resource_ids) == len(set(resource_ids)), "request resource set is malformed")
    expected_resource_digest = digest_json(sorted(resources, key=lambda x: x["resource_id"]))
    require(payload["resource_digest"] == expected_resource_digest,
            "Verification Decision resource digest mismatch")

    passed = payload["passed_worker_ids"]
    require(isinstance(passed, list) and all(isinstance(x, str) and x for x in passed)
            and len(passed) == len(set(passed)), "passed worker IDs are malformed")
    worker_ids = {w["worker_id"] for w in workers}
    require(set(passed).issubset(worker_ids), "decision contains an unknown passed worker")
    if payload["decision"] == "ACCEPTED":
        if task["execution_policy"] == "ALL_REQUIRED":
            require(set(passed) == worker_ids, "ALL_REQUIRED decision does not pass every worker")
        elif task["execution_policy"] == "ANY_ACCEPTED":
            require(bool(passed), "ANY_ACCEPTED decision has no passing worker")
        else:
            require(len(passed) >= task["quorum_required"], "QUORUM decision does not meet quorum")
    criterion_ids = payload["criterion_ids"]
    expected_criteria = [c["criterion_id"] for c in json.loads(task["acceptance_criteria_json"])]
    require(isinstance(criterion_ids, list) and len(criterion_ids) == len(set(criterion_ids))
            and set(criterion_ids) == set(expected_criteria), "decision criterion set mismatch")

    # Atomic compare-and-swap: no writes occur unless the exact snapshot remains current.
    with orchestrator.tx():
        current_task = dict(orchestrator._task(project_id, task_id))
        current_workers = [dict(r) for r in orchestrator.db.execute(
            "SELECT * FROM workers WHERE project_id=? AND attempt_id=? ORDER BY worker_id",
            (project_id, attempt_id))]
        current_evidence = [dict(r) for r in orchestrator.db.execute(
            "SELECT * FROM evidence_artifacts WHERE project_id=? AND attempt_id=? ORDER BY evidence_id",
            (project_id, attempt_id))]
        current_digest = digest_json({"task": current_task, "workers": current_workers,
                                      "evidence": current_evidence})
        require(current_task["status"] == "COLLECTING"
                and current_task["active_attempt_id"] == attempt_id
                and current_digest == snapshot_digest,
                "verification snapshot changed before commit; decision not committed")

        verification_id = "ver_" + uuid.uuid4().hex
        timestamp = time.time()
        reason_codes = ["SIGNED_DECISION_CONSUMED"]
        # Durable, globally unique nonce consumption shares the Task commit transaction.
        # A crash rolls this insert back; a committed decision permanently reserves it.
        orchestrator.db.execute(
            "INSERT INTO consumed_verification_nonces "
            "(issuer,audience,nonce,project_id,task_id,attempt_id,decision_digest,consumed_at) "
            "VALUES(?,?,?,?,?,?,?,?)",
            (payload["issuer"], payload["audience"], payload["nonce"], project_id, task_id,
             attempt_id, digest_json(signed_decision), timestamp))
        orchestrator.db.execute(
            "INSERT INTO verification_runs VALUES(?,?,?,?,?,?,?)",
            (verification_id, task_id, attempt_id, payload["decision"], payload["verifier_id"],
             canonical_json(reason_codes), timestamp))
        evidence_status = "SIGNATURE_VALID" if payload["decision"] == "ACCEPTED" else "VERIFIED_NON_ACCEPT"
        orchestrator.db.execute(
            "UPDATE evidence_artifacts SET verification_status=? WHERE project_id=? AND attempt_id=?",
            (evidence_status, project_id, attempt_id))
        final_status = {"ACCEPTED": "COMPLETED", "REJECTED": "FAILED", "INCOMPLETE": "INCOMPLETE"}[payload["decision"]]
        orchestrator.db.execute(
            "UPDATE tasks SET status=?,updated_at=? WHERE task_id=? AND project_id=? AND status='COLLECTING' AND active_attempt_id=?",
            (final_status, timestamp, task_id, project_id, attempt_id))
        require(orchestrator.db.execute("SELECT changes()").fetchone()[0] == 1,
                "Task compare-and-swap failed")
        orchestrator.db.execute(
            "UPDATE task_attempts SET status=?,updated_at=? WHERE attempt_id=? AND status='COLLECTING'",
            (final_status, timestamp, attempt_id))
        require(orchestrator.db.execute("SELECT changes()").fetchone()[0] == 1,
                "Attempt compare-and-swap failed")
        orchestrator._event(project_id, "verification", verification_id,
                            "VERIFICATION_" + payload["decision"],
                            {"task_id": task_id, "attempt_id": attempt_id,
                             "reason_codes": reason_codes, "signed_decision_digest": digest_json(payload),
                             "signed_decision": signed_decision, "request_digest": digest_json(request)})
        return {"verification_id": verification_id, "decision": payload["decision"],
                "task_status": final_status, "attempt_id": attempt_id}


