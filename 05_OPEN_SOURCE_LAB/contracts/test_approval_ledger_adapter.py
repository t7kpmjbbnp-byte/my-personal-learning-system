"""Integration tests for verifier-to-SQLite atomic approval binding (synthetic only)."""
import tempfile
import unittest
from pathlib import Path

from permission_gate_prototype import canonical_plan_hash, evaluate_policy
from sqlite_safety_ledger import SQLiteSafetyLedger
from approval_ledger_adapter import verify_and_record_approval

NOW = "2026-12-04T15:00:00Z"
FRESH = "2026-12-06T00:00:00Z"


def fixtures():
    task = {
        "schemaVersion": 1, "taskId": "task_synthetic_001", "createdAt": NOW,
        "requestedBy": {"subjectId": "synthetic-user", "channel": "human"},
        "goal": "Verify a synthetic fixture", "requestedCapabilities": ["fixture.read"],
        "resources": [{"resourceId": "fixture-001", "scope": "metadata-read"}],
        "risk": "low",
    }
    plan = {
        "schemaVersion": 1, "taskId": task["taskId"], "planId": "plan_synthetic_001",
        "createdAt": NOW,
        "steps": [{"stepId": "step_0001", "operation": "fixture.read",
                   "capability": "fixture.read", "resourceId": "fixture-001",
                   "inputDigest": "sha256:" + "a" * 64}],
    }
    plan["planHash"] = canonical_plan_hash(plan)
    registry = [{
        "capability": "fixture.read", "status": "active",
        "evidenceExpiresAt": FRESH, "allowedOperations": ["fixture.read"],
        "allowedScopes": ["metadata-read"],
    }]
    policy = evaluate_policy(
        task, plan, registry, NOW, registry_verifier=lambda _: True
    )
    approval = {
        "schemaVersion": 1, "approvalId": "approval_synthetic_001",
        "taskId": task["taskId"], "planHash": plan["planHash"],
        "capabilities": ["fixture.read"],
        "resources": [{"resourceId": "fixture-001", "scope": "metadata-read"}],
        "approverId": "synthetic-human", "approvedAt": NOW,
        "expiresAt": "2026-12-05T15:00:00Z", "nonce": "synthetic-nonce-000001",
    }
    return task, plan, policy, approval


class ApprovalLedgerAdapterTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.path = Path(self.temp.name) / "approval-ledger.sqlite3"
        self.ledger = SQLiteSafetyLedger(self.path)
        self.task, self.plan, self.policy, self.approval = fixtures()
        self.policy_verifier = lambda _: True
        self.identity_verifier = lambda approver, approval_id, nonce: (
            approver == "synthetic-human"
            and approval_id == self.approval["approvalId"]
            and nonce == self.approval["nonce"]
        )

    def tearDown(self):
        self.temp.cleanup()

    def verify(self, approval=None):
        return verify_and_record_approval(
            approval or self.approval, self.task, self.plan, self.policy, NOW,
            self.ledger, policy_decision_verifier=self.policy_verifier,
            identity_verifier=self.identity_verifier,
        )

    def test_valid_verification_persists_complete_binding(self):
        result = self.verify()
        self.assertTrue(result["valid"])
        stored = self.ledger.get_approval(self.approval["approvalId"])
        self.assertEqual(stored["task_id"], self.task["taskId"])
        self.assertEqual(stored["plan_hash"], self.plan["planHash"])
        self.assertEqual(stored["capabilities_json"], '["fixture.read"]')
        self.assertEqual(stored["resources_json"],
                         '[{"resourceId":"fixture-001","scope":"metadata-read"}]')
        self.assertEqual(len(self.ledger.list_events("approval")), 1)

    def test_replay_is_rejected_without_second_record(self):
        self.assertTrue(self.verify()["valid"])
        replay = self.verify()
        self.assertFalse(replay["valid"])
        self.assertEqual(replay["reasonCode"], "NONCE_ALREADY_USED_OR_RESERVATION_FAILED")
        self.assertEqual(len(self.ledger.list_events("approval")), 1)

    def test_replay_is_rejected_after_database_reopen(self):
        self.assertTrue(self.verify()["valid"])
        reopened = SQLiteSafetyLedger(self.path)
        result = verify_and_record_approval(
            self.approval, self.task, self.plan, self.policy, NOW, reopened,
            policy_decision_verifier=self.policy_verifier,
            identity_verifier=self.identity_verifier,
        )
        self.assertFalse(result["valid"])
        self.assertEqual(result["reasonCode"], "NONCE_ALREADY_USED_OR_RESERVATION_FAILED")
        self.assertEqual(len(reopened.list_events("approval")), 1)

    def test_failed_identity_does_not_persist_new_approval(self):
        changed = dict(self.approval)
        changed["approvalId"] = "approval_synthetic_002"
        changed["nonce"] = "synthetic-nonce-000002"
        result = verify_and_record_approval(
            changed, self.task, self.plan, self.policy, NOW, self.ledger,
            policy_decision_verifier=self.policy_verifier,
            identity_verifier=lambda *_: False,
        )
        self.assertFalse(result["valid"])
        self.assertEqual(result["reasonCode"], "IDENTITY_NOT_VERIFIED")
        self.assertIsNone(self.ledger.get_approval(changed["approvalId"]))

    def test_policy_deny_never_reaches_ledger(self):
        denied_policy = dict(self.policy)
        denied_policy["decision"] = "deny"
        result = verify_and_record_approval(
            self.approval, self.task, self.plan, denied_policy, NOW, self.ledger,
            policy_decision_verifier=self.policy_verifier,
            identity_verifier=self.identity_verifier,
        )
        self.assertFalse(result["valid"])
        self.assertEqual(result["reasonCode"], "POLICY_NOT_ALLOW")
        self.assertIsNone(self.ledger.get_approval(self.approval["approvalId"]))

    def test_plan_mismatch_never_reaches_ledger(self):
        changed = dict(self.approval)
        changed["planHash"] = "sha256:" + "b" * 64
        result = self.verify(changed)
        self.assertFalse(result["valid"])
        self.assertEqual(result["reasonCode"], "APPROVAL_PLAN_MISMATCH")
        self.assertIsNone(self.ledger.get_approval(changed["approvalId"]))

    def test_ledger_failure_is_fail_closed(self):
        class RejectingLedger:
            def reserve_approval(self, approval, now):
                return False
        result = verify_and_record_approval(
            self.approval, self.task, self.plan, self.policy, NOW, RejectingLedger(),
            policy_decision_verifier=self.policy_verifier,
            identity_verifier=self.identity_verifier,
        )
        self.assertFalse(result["valid"])
        self.assertEqual(result["reasonCode"], "NONCE_ALREADY_USED_OR_RESERVATION_FAILED")


if __name__ == "__main__":
    unittest.main(verbosity=2)
