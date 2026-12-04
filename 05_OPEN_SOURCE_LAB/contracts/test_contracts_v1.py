"""Offline schema, policy-boundary, and replay-resistance tests.

All identities, registry records, timestamps, and resources are synthetic.
This module is a test harness, not a production authorization service.
"""
import json
import sqlite3
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path

from jsonschema import Draft202012Validator, FormatChecker

SCHEMA_PATH = Path(__file__).with_name("agent-contracts.v1.schema.json")
EXPECTED = {
    "Task", "Plan", "PolicyDecision", "Approval",
    "ExecutionClaim", "ExecutionResult", "EvidenceEvent",
}
HASH_A = "sha256:" + "a" * 64
HASH_B = "sha256:" + "b" * 64
NOW = "2026-12-04T15:00:00Z"


def load_schema():
    return json.loads(SCHEMA_PATH.read_text(encoding="utf-8"))


def validator_for(schema, name):
    validator = Draft202012Validator(
        {"$schema": schema["$schema"], "$ref": f"#/$defs/{name}", "$defs": schema["$defs"]},
        format_checker=FormatChecker(),
    )
    Draft202012Validator.check_schema(schema)
    return validator


def approval_matches_plan(approval, plan, now):
    """Fail-closed binding check; identity authenticity is deliberately not inferred."""
    try:
        if approval["taskId"] != plan["taskId"] or approval["planHash"] != plan["planHash"]:
            return False
        if not approval["approverId"] or not approval["nonce"]:
            return False
        expiry = datetime.fromisoformat(approval["expiresAt"].replace("Z", "+00:00"))
        current = datetime.fromisoformat(now.replace("Z", "+00:00"))
        if expiry.tzinfo is None or current.tzinfo is None or expiry <= current:
            return False
        plan_capabilities = {step["capability"] for step in plan["steps"]}
        plan_resources = {step["resourceId"] for step in plan["steps"]}
        if not plan_capabilities <= set(approval["capabilities"]):
            return False
        if not plan_resources <= {item["resourceId"] for item in approval["resources"]}:
            return False
        return True
    except (KeyError, TypeError, ValueError):
        return False


def evaluate_plan_against_registry(task, plan, registry, now):
    """Small deterministic test oracle: unknown/stale/out-of-scope always deny."""
    if task.get("taskId") != plan.get("taskId"):
        return False, "TASK_MISMATCH"
    declared_resources = {item["resourceId"] for item in task.get("resources", [])}
    requested = set(task.get("requestedCapabilities", []))
    entries = {item.get("capability"): item for item in registry}
    current = datetime.fromisoformat(now.replace("Z", "+00:00"))
    for step in plan.get("steps", []):
        if step.get("capability") not in requested:
            return False, "CAPABILITY_NOT_REQUESTED"
        if step.get("resourceId") not in declared_resources:
            return False, "RESOURCE_OUT_OF_SCOPE"
        entry = entries.get(step.get("capability"))
        if not entry or entry.get("status") != "active":
            return False, "UNKNOWN_OR_INACTIVE_CAPABILITY"
        try:
            evidence_expiry = datetime.fromisoformat(entry["evidenceExpiresAt"].replace("Z", "+00:00"))
        except (KeyError, TypeError, ValueError):
            return False, "MISSING_OR_INVALID_EVIDENCE"
        if evidence_expiry.tzinfo is None or evidence_expiry <= current:
            return False, "STALE_REGISTRY_EVIDENCE"
        if step.get("operation") not in entry.get("allowedOperations", []):
            return False, "OPERATION_NOT_ALLOWLISTED"
    return True, "ALLOW_SYNTHETIC_FIXTURE_ONLY"


def reserve_once(database_path, task_id, nonce, idempotency_key):
    """SQLite uniqueness fixture to model durable replay detection across reopen."""
    connection = sqlite3.connect(database_path)
    try:
        connection.execute(
            """CREATE TABLE IF NOT EXISTS claims (
                task_id TEXT PRIMARY KEY,
                nonce TEXT UNIQUE NOT NULL,
                idempotency_key TEXT UNIQUE NOT NULL
            )"""
        )
        try:
            connection.execute(
                "INSERT INTO claims(task_id, nonce, idempotency_key) VALUES (?, ?, ?)",
                (task_id, nonce, idempotency_key),
            )
            connection.commit()
            return True
        except sqlite3.IntegrityError:
            connection.rollback()
            return False
    finally:
        # sqlite3.Connection context managers do not close the handle on Windows.
        connection.close()


class VersionedContractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.schema = load_schema()
        cls.defs = cls.schema["$defs"]
        cls.validators = {name: validator_for(cls.schema, name) for name in EXPECTED}

    def valid_instances(self):
        task = {
            "schemaVersion": 1, "taskId": "task_synthetic_001", "createdAt": NOW,
            "requestedBy": {"subjectId": "synthetic-user", "channel": "human"},
            "goal": "Validate a synthetic fixture", "requestedCapabilities": ["fixture.read"],
            "resources": [{"resourceId": "fixture-001", "scope": "metadata-read"}], "risk": "low",
        }
        plan = {
            "schemaVersion": 1, "taskId": task["taskId"], "planId": "plan_synthetic_001",
            "createdAt": NOW,
            "steps": [{"stepId": "step_0001", "operation": "fixture.read",
                       "capability": "fixture.read", "resourceId": "fixture-001",
                       "inputDigest": HASH_A}],
            "planHash": HASH_A,
        }
        approval = {
            "schemaVersion": 1, "approvalId": "approval_001", "taskId": task["taskId"],
            "planHash": HASH_A, "capabilities": ["fixture.read"],
            "resources": [{"resourceId": "fixture-001", "scope": "metadata-read"}],
            "approverId": "synthetic-human", "approvedAt": NOW,
            "expiresAt": "2026-12-05T15:00:00Z", "nonce": "synthetic-nonce-000001",
        }
        return {
            "Task": task,
            "Plan": plan,
            "PolicyDecision": {
                "schemaVersion": 1, "decisionId": "decision_001", "taskId": task["taskId"],
                "planHash": HASH_A, "decision": "allow", "policyVersion": "test-v1",
                "evaluatedAt": NOW, "allowedCapabilities": ["fixture.read"],
                "deniedCapabilities": [], "reasonCodes": [],
            },
            "Approval": approval,
            "ExecutionClaim": {
                "schemaVersion": 1, "claimId": "claim_001", "idempotencyKey": "synthetic-idempotency-0001",
                "taskId": task["taskId"], "planHash": HASH_A, "approvalId": "approval_001",
                "claimedAt": NOW, "state": "claimed",
            },
            "ExecutionResult": {
                "schemaVersion": 1, "taskId": task["taskId"], "planHash": HASH_A,
                "claimId": "claim_001", "status": "succeeded", "startedAt": NOW,
                "finishedAt": NOW, "artifactDigests": [HASH_A],
            },
            "EvidenceEvent": {
                "schemaVersion": 1, "eventId": "event_001", "taskId": task["taskId"],
                "eventType": "task-created", "occurredAt": NOW, "actorType": "human",
                "actorId": "synthetic-human", "references": ["task_synthetic_001"],
                "payloadDigest": HASH_A,
            },
        }

    def test_all_seven_schemas_validate_against_draft_2020_12(self):
        self.assertEqual(set(self.validators), EXPECTED)
        Draft202012Validator.check_schema(self.schema)

    def test_valid_synthetic_instance_for_each_contract(self):
        for name, instance in self.valid_instances().items():
            with self.subTest(contract=name):
                self.validators[name].validate(instance)

    def test_schema_rejects_unknown_fields_and_fake_task_approval(self):
        task = self.valid_instances()["Task"]
        task["approved"] = True
        self.assertTrue(list(self.validators["Task"].iter_errors(task)))

    def test_schema_rejects_wrong_version_and_malformed_timestamp(self):
        task = self.valid_instances()["Task"]
        task["schemaVersion"] = 2
        self.assertTrue(list(self.validators["Task"].iter_errors(task)))
        task["schemaVersion"] = 1
        task["createdAt"] = "not-a-date"
        self.assertTrue(list(self.validators["Task"].iter_errors(task)))

    def test_all_contract_objects_are_closed_to_unknown_fields(self):
        for name in EXPECTED:
            with self.subTest(contract=name):
                self.assertIs(self.defs[name]["additionalProperties"], False)

    def test_approval_binds_exact_task_plan_capabilities_and_resources(self):
        instances = self.valid_instances()
        self.assertTrue(approval_matches_plan(instances["Approval"], instances["Plan"], NOW))

    def test_plan_mutation_invalidates_approval(self):
        instances = self.valid_instances()
        instances["Plan"]["planHash"] = HASH_B
        self.assertFalse(approval_matches_plan(instances["Approval"], instances["Plan"], NOW))

    def test_task_mismatch_invalidates_approval(self):
        instances = self.valid_instances()
        instances["Plan"]["taskId"] = "task_synthetic_002"
        self.assertFalse(approval_matches_plan(instances["Approval"], instances["Plan"], NOW))

    def test_expired_approval_fails_closed(self):
        instances = self.valid_instances()
        instances["Approval"]["expiresAt"] = "2000-01-01T00:00:00Z"
        self.assertFalse(approval_matches_plan(instances["Approval"], instances["Plan"], NOW))

    def test_approval_missing_capability_fails_closed(self):
        instances = self.valid_instances()
        instances["Approval"]["capabilities"] = []
        self.assertFalse(approval_matches_plan(instances["Approval"], instances["Plan"], NOW))

    def test_approval_missing_resource_fails_closed(self):
        instances = self.valid_instances()
        instances["Approval"]["resources"] = []
        self.assertFalse(approval_matches_plan(instances["Approval"], instances["Plan"], NOW))

    def test_missing_approver_identity_fails_closed(self):
        instances = self.valid_instances()
        instances["Approval"]["approverId"] = ""
        self.assertFalse(approval_matches_plan(instances["Approval"], instances["Plan"], NOW))

    def test_registry_allows_fresh_declared_capability_in_scope(self):
        instances = self.valid_instances()
        registry = [{"capability": "fixture.read", "status": "active",
                     "evidenceExpiresAt": "2026-12-06T00:00:00Z",
                     "allowedOperations": ["fixture.read"]}]
        self.assertEqual(
            evaluate_plan_against_registry(instances["Task"], instances["Plan"], registry, NOW),
            (True, "ALLOW_SYNTHETIC_FIXTURE_ONLY"),
        )

    def test_unknown_capability_fails_closed(self):
        instances = self.valid_instances()
        registry = []
        self.assertEqual(
            evaluate_plan_against_registry(instances["Task"], instances["Plan"], registry, NOW)[1],
            "UNKNOWN_OR_INACTIVE_CAPABILITY",
        )

    def test_unrequested_capability_fails_closed(self):
        instances = self.valid_instances()
        instances["Plan"]["steps"][0]["capability"] = "fixture.write"
        registry = [{"capability": "fixture.write", "status": "active",
                     "evidenceExpiresAt": "2026-12-06T00:00:00Z",
                     "allowedOperations": ["fixture.read"]}]
        self.assertEqual(
            evaluate_plan_against_registry(instances["Task"], instances["Plan"], registry, NOW)[1],
            "CAPABILITY_NOT_REQUESTED",
        )

    def test_resource_scope_mismatch_fails_closed(self):
        instances = self.valid_instances()
        instances["Plan"]["steps"][0]["resourceId"] = "other-resource"
        registry = [{"capability": "fixture.read", "status": "active",
                     "evidenceExpiresAt": "2026-12-06T00:00:00Z",
                     "allowedOperations": ["fixture.read"]}]
        self.assertEqual(
            evaluate_plan_against_registry(instances["Task"], instances["Plan"], registry, NOW)[1],
            "RESOURCE_OUT_OF_SCOPE",
        )

    def test_stale_registry_evidence_fails_closed(self):
        instances = self.valid_instances()
        registry = [{"capability": "fixture.read", "status": "active",
                     "evidenceExpiresAt": "2020-01-01T00:00:00Z",
                     "allowedOperations": ["fixture.read"]}]
        self.assertEqual(
            evaluate_plan_against_registry(instances["Task"], instances["Plan"], registry, NOW)[1],
            "STALE_REGISTRY_EVIDENCE",
        )

    def test_non_allowlisted_operation_fails_closed(self):
        instances = self.valid_instances()
        instances["Plan"]["steps"][0]["operation"] = "fixture.delete"
        registry = [{"capability": "fixture.read", "status": "active",
                     "evidenceExpiresAt": "2026-12-06T00:00:00Z",
                     "allowedOperations": ["fixture.read"]}]
        self.assertEqual(
            evaluate_plan_against_registry(instances["Task"], instances["Plan"], registry, NOW)[1],
            "OPERATION_NOT_ALLOWLISTED",
        )

    def test_task_id_and_nonce_replay_are_rejected_after_database_reopen(self):
        with tempfile.TemporaryDirectory() as directory:
            database = str(Path(directory) / "synthetic-ledger.sqlite")
            self.assertTrue(reserve_once(database, "task_synthetic_001", "nonce-000000000001", "idem-000000000001"))
            # New connection simulates process restart; uniqueness survives close/reopen.
            self.assertFalse(reserve_once(database, "task_synthetic_001", "nonce-000000000002", "idem-000000000002"))
            self.assertFalse(reserve_once(database, "task_synthetic_002", "nonce-000000000001", "idem-000000000003"))
            self.assertFalse(reserve_once(database, "task_synthetic_003", "nonce-000000000003", "idem-000000000001"))

    def test_partial_and_uncertain_outcomes_are_explicit(self):
        statuses = self.defs["ExecutionResult"]["properties"]["status"]["enum"]
        self.assertTrue({"partial", "uncertain", "blocked"} <= set(statuses))
        claim_states = self.defs["ExecutionClaim"]["properties"]["state"]["enum"]
        self.assertIn("uncertain", claim_states)

    def test_evidence_event_stores_digest_not_raw_payload(self):
        props = self.defs["EvidenceEvent"]["properties"]
        self.assertIn("payloadDigest", props)
        self.assertNotIn("payload", props)
        self.assertNotIn("secret", props)
        self.assertNotIn("sourceText", props)


if __name__ == "__main__":
    unittest.main(verbosity=2)
