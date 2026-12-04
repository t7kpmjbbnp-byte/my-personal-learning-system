"""Integration tests for verifier-gated, atomic SQLite approval persistence."""
import tempfile
import unittest
from pathlib import Path

from approval_ledger_adapter import verify_and_persist_approval
from permission_gate_prototype import canonical_plan_hash, evaluate_policy
from sqlite_safety_ledger import SQLiteSafetyLedger

NOW = "2026-12-04T15:00:00Z"
FRESH = "2026-12-06T00:00:00Z"


def fixtures():
    task = {
        "schemaVersion": 1,
        "taskId": "task_synthetic_001",
        "createdAt": NOW,
        "requestedBy": {"subjectId": "synthetic-user", "channel": "human"},
        "goal": "Verify and persist a synthetic approval",
        "requestedCapabilities": ["fixture.read"],
        "resources": [{"resourceId": "fixture-001", "scope": "metadata-read"}],
        "risk": "low",
    }
    plan = {
        "schemaVersion": 1,
        "taskId": task["taskId"],
        "planId": "plan_synthetic_001",
        "createdAt": NOW,
        "steps": [{
            "stepId": "step_0001",
            "operation": "fixture.read",
            "capability": "fixture.read",
            "resourceId": "fixture-001",
            "inputDigest": "sha256:" + "a" * 64,
        }],
    }
    plan["planHash"] = canonical_plan_hash(plan)
    registry = [{
        "capability": "fixture.read",
        "status": "active",
        "evidenceExpiresAt": FRESH,
        "allowedOperations": ["fixture.read"],
        "allowedScopes": ["metadata-read"],
    }]
    approval = {
        "schemaVersion": 1,
        "approvalId": "approval_synthetic_001",
        "taskId": task["taskId"],
        "planHash": plan["planHash"],
        "capabilities": ["fixture.read"],
        "resources": [{"resourceId": "fixture-001", "scope": "metadata-read"}],
        "approverId": "synthetic-human",
        "approvedAt": NOW,
        "expiresAt": "2026-12-05T15:00:00Z",
        "nonce": "synthetic-nonce-000001",
    }
    policy = evaluate_policy(
        task, plan, registry, NOW,
        registry_verifier=lambda _: True,
    )
    return task, plan, approval, policy


class ApprovalLedgerAdapterTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.database_path = Path(self.temp_dir.name) / "integration.sqlite3"
        self.ledger = SQLiteSafetyLedger(self.database_path)
        self.task, self.plan, self.approval, self.policy = fixtures()

    def tearDown(self):
        self.temp_dir.cleanup()

    def verify(self, **overrides):
        options = {
            "approval": self.approval,
            "task": self.task,
            "plan": self.plan,
            "policy_decision": self.policy,
            "now": NOW,
            "ledger": self.ledger,
            "policy_decision_verifier": lambda _: True,
            "identity_verifier": lambda *_: True,
        }
        options.update(overrides)
        return verify_and_persist_approval(**options)

    def test_valid_approval_is_persisted_only_after_verification(self):
        result = self.verify()
        self.assertTrue(result["valid"])
        stored = self.ledger.get_approval(self.approval["approvalId"])
        self.assertIsNotNone(stored)
        self.assertEqual(stored["task_id"], self.task["taskId"])
        self.assertEqual(stored["plan_hash"], self.plan["planHash"])
        self.assertEqual(stored["capabilities_json"], '["fixture.read"]')
        self.assertEqual(
            stored["resources_json"],
            '[{"resourceId":"fixture-001","scope":"metadata-read"}]',
        )
        self.assertEqual(len(self.ledger.list_events("approval")), 1)
        self.assertEqual(len(self.ledger.list_events("approval", self.approval["approvalId"])), 1)

    def test_raw_nonce_is_not_persisted_in_database_or_audit_event(self):
        self.assertTrue(self.verify()["valid"])
        raw = self.approval["nonce"].encode("utf-8")
        self.assertNotIn(raw, self.database_path.read_bytes())
        event = self.ledger.list_events("approval")[0]
        self.assertNotIn(self.approval["nonce"], event["details_json"])

    def test_replay_after_reopen_is_rejected_without_second_record(self):
        self.assertTrue(self.verify()["valid"])
        reopened = SQLiteSafetyLedger(self.database_path)
        replay = verify_and_persist_approval(
            self.approval, self.task, self.plan, self.policy, NOW, reopened,
            policy_decision_verifier=lambda _: True,
            identity_verifier=lambda *_: True,
        )
        self.assertFalse(replay["valid"])
        self.assertEqual(
            replay["reasonCode"],
            "NONCE_ALREADY_USED_OR_RESERVATION_FAILED",
        )
        self.assertEqual(len(reopened.list_events("approval")), 1)

    def test_policy_attestation_failure_creates_no_ledger_record(self):
        result = self.verify(policy_decision_verifier=lambda _: False)
        self.assertEqual(result["reasonCode"], "POLICY_DECISION_NOT_AUTHENTIC")
        self.assertIsNone(self.ledger.get_approval(self.approval["approvalId"]))
        self.assertEqual(self.ledger.list_events(), [])

    def test_identity_failure_creates_no_ledger_record(self):
        result = self.verify(identity_verifier=lambda *_: False)
        self.assertEqual(result["reasonCode"], "IDENTITY_NOT_VERIFIED")
        self.assertIsNone(self.ledger.get_approval(self.approval["approvalId"]))
        self.assertEqual(self.ledger.list_events(), [])

    def test_task_plan_capability_and_resource_mismatches_do_not_persist(self):
        bad_task = dict(self.task, taskId="task_synthetic_other")
        bad_plan = dict(self.plan, taskId=bad_task["taskId"])
        bad_plan.pop("planHash", None)
        bad_plan["planHash"] = canonical_plan_hash(bad_plan)
        bad_policy = evaluate_policy(
            bad_task, bad_plan,
            [{
                "capability": "fixture.read",
                "status": "active",
                "evidenceExpiresAt": FRESH,
                "allowedOperations": ["fixture.read"],
                "allowedScopes": ["metadata-read"],
            }],
            NOW,
            registry_verifier=lambda _: True,
        )
        result = self.verify(task=bad_task, plan=bad_plan, policy_decision=bad_policy)
        self.assertEqual(result["reasonCode"], "APPROVAL_TASK_MISMATCH")
        self.assertIsNone(self.ledger.get_approval(self.approval["approvalId"]))

        bad_approval = dict(self.approval, capabilities=["fixture.write"])
        result = self.verify(approval=bad_approval)
        self.assertEqual(result["reasonCode"], "APPROVAL_CAPABILITY_MISMATCH")

        bad_approval = dict(
            self.approval,
            resources=[{"resourceId": "fixture-001", "scope": "content-read"}],
        )
        result = self.verify(approval=bad_approval)
        self.assertEqual(result["reasonCode"], "APPROVAL_RESOURCE_MISMATCH")
        self.assertEqual(self.ledger.list_events(), [])

    def test_expired_approval_does_not_persist(self):
        expired = dict(self.approval, expiresAt="2000-01-01T00:00:00Z")
        result = self.verify(approval=expired)
        self.assertEqual(result["reasonCode"], "APPROVAL_EXPIRED")
        self.assertEqual(self.ledger.list_events(), [])

    def test_missing_verification_adapters_fail_closed_without_writes(self):
        result = self.verify(identity_verifier=None)
        self.assertEqual(result["reasonCode"], "IDENTITY_VERIFIER_UNAVAILABLE")
        result = self.verify(policy_decision_verifier=None)
        self.assertEqual(result["reasonCode"], "POLICY_DECISION_VERIFIER_UNAVAILABLE")
        self.assertEqual(self.ledger.list_events(), [])

    def test_duplicate_nonce_with_new_approval_id_does_not_leave_partial_row(self):
        self.assertTrue(self.verify()["valid"])
        replay_approval = dict(
            self.approval,
            approvalId="approval_synthetic_002",
        )
        result = self.verify(approval=replay_approval)
        self.assertFalse(result["valid"])
        self.assertIsNone(self.ledger.get_approval("approval_synthetic_002"))
        self.assertEqual(len(self.ledger.list_events("approval")), 1)


if __name__ == "__main__":
    unittest.main(verbosity=2)
