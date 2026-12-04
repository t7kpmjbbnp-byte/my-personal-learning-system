"""Offline structural and cross-record contract tests; no runtime execution or private data."""
import json
import unittest
from datetime import datetime, timezone
from pathlib import Path

SCHEMA_PATH = Path(__file__).with_name("agent-contracts.v1.schema.json")
EXPECTED = {
    "Task", "Plan", "PolicyDecision", "Approval",
    "ExecutionClaim", "ExecutionResult", "EvidenceEvent",
}


def load_schema():
    return json.loads(SCHEMA_PATH.read_text(encoding="utf-8"))


def approval_matches_plan(approval, plan):
    """Fail-closed binding check used only by synthetic tests."""
    required = ("taskId", "planHash")
    if any(not approval.get(key) or not plan.get(key) for key in required):
        return False
    if any(approval[key] != plan[key] for key in required):
        return False
    if not approval.get("approverId") or not approval.get("nonce"):
        return False
    try:
        expiry = datetime.fromisoformat(approval["expiresAt"].replace("Z", "+00:00"))
        now = datetime.now(timezone.utc)
    except (KeyError, TypeError, ValueError):
        return False
    if expiry.tzinfo is None or expiry <= now:
        return False
    return True


def approval_nonce_is_fresh(nonce, seen_nonces):
    return bool(nonce) and nonce not in seen_nonces


class VersionedContractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.schema = load_schema()
        cls.defs = cls.schema["$defs"]

    def test_schema_is_json_schema_2020_12(self):
        self.assertEqual(self.schema["$schema"], "https://json-schema.org/draft/2020-12/schema")

    def test_all_seven_contracts_are_defined(self):
        self.assertTrue(EXPECTED <= set(self.defs))
        self.assertEqual(len(EXPECTED), 7)

    def test_resource_scope_is_shared_closed_definition(self):
        self.assertIs(self.defs["ResourceScope"]["additionalProperties"], False)

    def test_every_contract_is_closed_to_unknown_fields(self):
        for name in EXPECTED:
            with self.subTest(contract=name):
                self.assertIs(self.defs[name]["additionalProperties"], False)

    def test_every_contract_is_versioned(self):
        for name in EXPECTED:
            with self.subTest(contract=name):
                self.assertEqual(self.defs[name]["properties"]["schemaVersion"]["const"], 1)

    def test_task_does_not_accept_self_approval(self):
        task_props = self.defs["Task"]["properties"]
        self.assertNotIn("approved", task_props)
        self.assertNotIn("approval", task_props)
        self.assertNotIn("approvalHash", task_props)

    def test_plan_hash_is_sha256_bound_value(self):
        self.assertEqual(self.defs["Plan"]["properties"]["planHash"]["pattern"], "^sha256:[a-f0-9]{64}$")

    def test_approval_requires_independent_identity_and_nonce(self):
        required = set(self.defs["Approval"]["required"])
        self.assertTrue({"approverId", "nonce", "expiresAt", "planHash", "taskId"} <= required)

    def test_claim_requires_durable_idempotency_key(self):
        required = set(self.defs["ExecutionClaim"]["required"])
        self.assertIn("idempotencyKey", required)
        self.assertIn("state", required)

    def test_uncertain_claim_state_is_representable(self):
        self.assertIn("uncertain", self.defs["ExecutionClaim"]["properties"]["state"]["enum"])

    def test_execution_result_represents_partial_and_uncertain(self):
        statuses = self.defs["ExecutionResult"]["properties"]["status"]["enum"]
        self.assertTrue({"partial", "uncertain", "blocked"} <= set(statuses))

    def test_evidence_event_has_digest_not_raw_payload_field(self):
        props = self.defs["EvidenceEvent"]["properties"]
        self.assertIn("payloadDigest", props)
        self.assertNotIn("payload", props)
        self.assertNotIn("secret", props)
        self.assertNotIn("sourceText", props)

    def test_approval_matches_exact_task_and_plan(self):
        approval = {
            "taskId": "task_synthetic_001",
            "planHash": "sha256:" + "a" * 64,
            "approverId": "human-reviewer-1",
            "nonce": "n" * 24,
            "expiresAt": "2999-01-01T00:00:00Z",
        }
        plan = {"taskId": approval["taskId"], "planHash": approval["planHash"]}
        self.assertTrue(approval_matches_plan(approval, plan))

    def test_plan_mutation_invalidates_approval(self):
        approval = {
            "taskId": "task_synthetic_001",
            "planHash": "sha256:" + "a" * 64,
            "approverId": "human-reviewer-1",
            "nonce": "n" * 24,
            "expiresAt": "2999-01-01T00:00:00Z",
        }
        changed_plan = {"taskId": approval["taskId"], "planHash": "sha256:" + "b" * 64}
        self.assertFalse(approval_matches_plan(approval, changed_plan))

    def test_task_id_mismatch_invalidates_approval(self):
        approval = {
            "taskId": "task_synthetic_001",
            "planHash": "sha256:" + "a" * 64,
            "approverId": "human-reviewer-1",
            "nonce": "n" * 24,
            "expiresAt": "2999-01-01T00:00:00Z",
        }
        plan = {"taskId": "task_synthetic_002", "planHash": approval["planHash"]}
        self.assertFalse(approval_matches_plan(approval, plan))

    def test_expired_approval_fails_closed(self):
        approval = {
            "taskId": "task_synthetic_001",
            "planHash": "sha256:" + "a" * 64,
            "approverId": "human-reviewer-1",
            "nonce": "n" * 24,
            "expiresAt": "2000-01-01T00:00:00Z",
        }
        plan = {"taskId": approval["taskId"], "planHash": approval["planHash"]}
        self.assertFalse(approval_matches_plan(approval, plan))

    def test_missing_approver_identity_fails_closed(self):
        approval = {
            "taskId": "task_synthetic_001",
            "planHash": "sha256:" + "a" * 64,
            "nonce": "n" * 24,
            "expiresAt": "2999-01-01T00:00:00Z",
        }
        plan = {"taskId": approval["taskId"], "planHash": approval["planHash"]}
        self.assertFalse(approval_matches_plan(approval, plan))

    def test_missing_expiry_fails_closed(self):
        approval = {
            "taskId": "task_synthetic_001",
            "planHash": "sha256:" + "a" * 64,
            "approverId": "human-reviewer-1",
            "nonce": "n" * 24,
        }
        plan = {"taskId": approval["taskId"], "planHash": approval["planHash"]}
        self.assertFalse(approval_matches_plan(approval, plan))

    def test_duplicate_nonce_is_rejected(self):
        seen = {"nonce-used-once-0001"}
        self.assertFalse(approval_nonce_is_fresh("nonce-used-once-0001", seen))
        self.assertTrue(approval_nonce_is_fresh("nonce-new-value-0002", seen))

    def test_fake_approved_flag_is_not_an_authorization_contract(self):
        task = {"schemaVersion": 1, "taskId": "task_synthetic_001", "approved": True}
        self.assertNotIn("approved", self.defs["Task"]["properties"])
        self.assertIn("approved", task)
        self.assertFalse(approval_matches_plan(task, {"taskId": task["taskId"], "planHash": "x"}))


if __name__ == "__main__":
    unittest.main(verbosity=2)
