"""Adversarial malformed-input tests for fail-closed prototypes."""
import tempfile
import unittest
from pathlib import Path

from permission_gate_prototype import evaluate_policy
from sqlite_safety_ledger import SQLiteSafetyLedger
from fixture_executor_sandbox import execute_fixture_plan
from test_permission_gate_prototype import fixtures as policy_fixtures, NOW, synthetic_policy
from test_fixture_executor_sandbox import setup_case


class PermissionGateMalformedInputTests(unittest.TestCase):
    def test_null_task_resources_returns_deny_instead_of_raising(self):
        task, plan, registry, _ = policy_fixtures()
        task["resources"] = None
        result = evaluate_policy(
            task, plan, registry, NOW, registry_verifier=lambda _: True
        )
        self.assertEqual(result["decision"], "deny")
        self.assertIn("INVALID_TASK_RESOURCES", result["reasonCodes"])

    def test_malformed_registry_operations_returns_deny_instead_of_raising(self):
        task, plan, registry, _ = policy_fixtures()
        registry[0]["allowedOperations"] = None
        result = evaluate_policy(
            task, plan, registry, NOW, registry_verifier=lambda _: True
        )
        self.assertEqual(result["decision"], "deny")
        self.assertIn("INVALID_REGISTRY_OPERATIONS", result["reasonCodes"])

    def test_malformed_registry_scopes_returns_deny_instead_of_raising(self):
        task, plan, registry, _ = policy_fixtures()
        registry[0]["allowedScopes"] = None
        result = evaluate_policy(
            task, plan, registry, NOW, registry_verifier=lambda _: True
        )
        self.assertEqual(result["decision"], "deny")
        self.assertIn("INVALID_REGISTRY_SCOPES", result["reasonCodes"])


    def test_duplicate_registry_capability_is_rejected_not_last_write_wins(self):
        task, plan, registry, _ = policy_fixtures()
        conflicting = dict(registry[0])
        conflicting["allowedOperations"] = ["fixture.delete"]
        registry.append(conflicting)
        result = evaluate_policy(
            task, plan, registry, NOW, registry_verifier=lambda _: True
        )
        self.assertEqual(result["decision"], "deny")
        self.assertIn("DUPLICATE_REGISTRY_CAPABILITY", result["reasonCodes"])
        self.assertEqual(result["allowedCapabilities"], [])


class FixtureExecutorInputTests(unittest.TestCase):
    def run_with(self, *, fixture_data=None, task=None):
        task0, plan, policy, approval, fixtures = setup_case()
        with tempfile.TemporaryDirectory() as directory:
            ledger = SQLiteSafetyLedger(Path(directory) / "ledger.sqlite3")
            result = execute_fixture_plan(
                approval=approval,
                task=task0 if task is None else task,
                plan=plan,
                policy_decision=policy,
                now=NOW,
                idempotency_key="malformed-input-test-key-01",
                ledger=ledger,
                fixture_data=fixtures if fixture_data is None else fixture_data,
                policy_decision_verifier=lambda _: True,
                identity_verifier=lambda *_: True,
            )
            approval_was_recorded = ledger.get_approval(approval["approvalId"]) is not None
            return result, approval_was_recorded

    def test_null_task_resources_is_denied_without_exception(self):
        task, _, _, _, _ = setup_case()
        task["resources"] = None
        result, approval_was_recorded = self.run_with(task=task)
        self.assertEqual(result["reasonCode"], "INVALID_TASK_RESOURCES")
        self.assertFalse(approval_was_recorded)

    def test_custom_dict_subclass_is_rejected_before_lookup(self):
        class ExecutableDict(dict):
            def __getitem__(self, key):
                raise AssertionError("custom lookup must never execute")

        result, approval_was_recorded = self.run_with(
            fixture_data=ExecutableDict({"fixture-001": {"safe": True}})
        )
        self.assertEqual(result["reasonCode"], "INVALID_FIXTURE_STORE")
        self.assertFalse(approval_was_recorded)

    def test_custom_nested_object_is_rejected_before_deepcopy(self):
        class ExecutableValue:
            def __deepcopy__(self, memo):
                raise AssertionError("custom deepcopy must never execute")

        result, approval_was_recorded = self.run_with(
            fixture_data={"fixture-001": {"value": ExecutableValue()}}
        )
        self.assertEqual(result["reasonCode"], "INVALID_FIXTURE_STORE")
        self.assertFalse(approval_was_recorded)


if __name__ == "__main__":
    unittest.main(verbosity=2)
