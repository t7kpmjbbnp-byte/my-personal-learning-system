"""Adversarial tests for the fixture-only executor sandbox."""
import tempfile
import unittest
from pathlib import Path

from permission_gate_prototype import canonical_plan_hash, evaluate_policy
from sqlite_safety_ledger import SQLiteSafetyLedger
from fixture_executor_sandbox import execute_fixture_plan

NOW = "2026-12-04T15:00:00Z"
FRESH = "2026-12-06T00:00:00Z"


def setup_case():
    task = {
        "schemaVersion": 1, "taskId": "task_synthetic_001", "createdAt": NOW,
        "requestedBy": {"subjectId": "synthetic-user", "channel": "human"},
        "goal": "Read a synthetic fixture", "requestedCapabilities": ["fixture.read"],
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
    policy = evaluate_policy(task, plan, registry, NOW, registry_verifier=lambda _: True)
    approval = {
        "schemaVersion": 1, "approvalId": "approval_synthetic_001",
        "taskId": task["taskId"], "planHash": plan["planHash"],
        "capabilities": ["fixture.read"],
        "resources": [{"resourceId": "fixture-001", "scope": "metadata-read"}],
        "approverId": "synthetic-human", "approvedAt": NOW,
        "expiresAt": "2026-12-05T15:00:00Z", "nonce": "synthetic-nonce-000001",
    }
    fixtures = {"fixture-001": {"label": "synthetic-only", "value": 42}}
    return task, plan, policy, approval, fixtures


class FixtureExecutorSandboxTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.ledger = SQLiteSafetyLedger(Path(self.temp.name) / "sandbox.sqlite3")
        self.task, self.plan, self.policy, self.approval, self.fixtures = setup_case()
        self.identity = lambda approver, approval_id, nonce: (
            approver == "synthetic-human"
            and approval_id == self.approval["approvalId"]
            and nonce == self.approval["nonce"]
        )

    def tearDown(self):
        self.temp.cleanup()

    def run_sandbox(self, **overrides):
        args = dict(
            approval=self.approval, task=self.task, plan=self.plan,
            policy_decision=self.policy, now=NOW,
            idempotency_key="sandbox-run-key-000001", ledger=self.ledger,
            fixture_data=self.fixtures,
            policy_decision_verifier=lambda _: True,
            identity_verifier=self.identity,
        )
        args.update(overrides)
        return execute_fixture_plan(**args)

    def test_exact_approved_fixture_read_succeeds_and_claim_is_terminal(self):
        result = self.run_sandbox()
        self.assertEqual(result["status"], "succeeded")
        self.assertEqual(result["result"], {"label": "synthetic-only", "value": 42})
        self.assertEqual(result["claim"]["state"], "succeeded")
        self.assertEqual(len(self.ledger.list_events("execution_claim")), 3)

    def test_replay_never_executes_twice(self):
        first = self.run_sandbox()
        replay = self.run_sandbox()
        self.assertEqual(first["status"], "succeeded")
        self.assertEqual(replay["status"], "denied")
        self.assertEqual(replay["reasonCode"], "NONCE_ALREADY_USED_OR_RESERVATION_FAILED")
        self.assertEqual(len(self.ledger.list_events("execution_claim")), 3)

    def test_non_allowlisted_operation_is_rejected_before_approval_reservation(self):
        changed = dict(self.plan)
        changed["steps"] = [dict(self.plan["steps"][0], operation="shell.exec")]
        changed["planHash"] = canonical_plan_hash(changed)
        result = self.run_sandbox(plan=changed)
        self.assertEqual(result["reasonCode"], "OPERATION_NOT_IN_SANDBOX_ALLOWLIST")
        self.assertIsNone(self.ledger.get_approval(self.approval["approvalId"]))

    def test_multi_step_plan_is_rejected(self):
        changed = dict(self.plan)
        changed["steps"] = self.plan["steps"] * 2
        result = self.run_sandbox(plan=changed)
        self.assertEqual(result["reasonCode"], "SANDBOX_REQUIRES_ONE_STEP")
        self.assertIsNone(self.ledger.get_approval(self.approval["approvalId"]))

    def test_scope_expansion_is_rejected(self):
        changed_task = dict(self.task)
        changed_task["resources"] = [{"resourceId": "fixture-001", "scope": "write"}]
        result = self.run_sandbox(task=changed_task)
        self.assertEqual(result["reasonCode"], "RESOURCE_SCOPE_NOT_IN_SANDBOX_ALLOWLIST")

    def test_policy_deny_never_creates_claim(self):
        denied = dict(self.policy)
        denied["decision"] = "deny"
        result = self.run_sandbox(policy_decision=denied)
        self.assertEqual(result["status"], "denied")
        self.assertIsNone(self.ledger.get_claim("sandbox-run-key-000001"))
        self.assertEqual(self.ledger.list_events("execution_claim"), [])

    def test_identity_failure_never_creates_claim(self):
        result = self.run_sandbox(identity_verifier=lambda *_: False)
        self.assertEqual(result["reasonCode"], "IDENTITY_NOT_VERIFIED")
        self.assertIsNone(self.ledger.get_claim("sandbox-run-key-000001"))

    def test_missing_fixture_does_not_reserve_approval_or_claim(self):
        result = self.run_sandbox(fixture_data={})
        self.assertEqual(result["reasonCode"], "FIXTURE_NOT_FOUND")
        self.assertIsNone(self.ledger.get_approval(self.approval["approvalId"]))
        self.assertIsNone(self.ledger.get_claim("sandbox-run-key-000001"))

    def test_restart_recovery_marks_inflight_claim_uncertain_and_blocks_replay(self):
        # Record and start a claim without completing it, simulating process death.
        from approval_ledger_adapter import verify_and_record_approval
        verified = verify_and_record_approval(
            self.approval, self.task, self.plan, self.policy, NOW, self.ledger,
            policy_decision_verifier=lambda _: True, identity_verifier=self.identity,
        )
        self.assertTrue(verified["valid"])
        self.ledger.claim_execution(
            idempotency_key="sandbox-run-key-000001",
            approval_id=self.approval["approvalId"], task_id=self.task["taskId"],
            plan_hash=self.plan["planHash"], capability="fixture.read",
            resource_id="fixture-001", resource_scope="metadata-read",
            operation="fixture.read", now=NOW,
        )
        self.assertTrue(self.ledger.start_claim("sandbox-run-key-000001", NOW))
        reopened = SQLiteSafetyLedger(self.ledger.database_path)
        self.assertEqual(reopened.recover_inflight(NOW), 1)
        self.assertEqual(reopened.get_claim("sandbox-run-key-000001")["state"], "uncertain")
        replay = self.run_sandbox(ledger=reopened)
        self.assertEqual(replay["status"], "denied")
        self.assertEqual(replay["reasonCode"], "NONCE_ALREADY_USED_OR_RESERVATION_FAILED")
        self.assertEqual(reopened.get_claim("sandbox-run-key-000001")["state"], "uncertain")

    def test_fixture_data_is_read_only_and_return_is_detached(self):
        result = self.run_sandbox()
        result["result"]["value"] = 999
        self.assertEqual(self.fixtures["fixture-001"]["value"], 42)


if __name__ == "__main__":
    unittest.main(verbosity=2)
