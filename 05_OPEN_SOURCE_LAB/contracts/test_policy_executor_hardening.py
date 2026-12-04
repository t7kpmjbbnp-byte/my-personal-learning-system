"""Regression tests for exact policy capability binding and uncertain outcomes."""
import tempfile
import unittest
from unittest.mock import patch
from pathlib import Path

from permission_gate_prototype import verify_approval
from sqlite_safety_ledger import SQLiteSafetyLedger
from fixture_executor_sandbox import execute_fixture_plan
from test_permission_gate_prototype import fixtures as policy_fixtures, NOW, synthetic_policy
from test_fixture_executor_sandbox import setup_case


class PolicyDecisionBindingTests(unittest.TestCase):
    def setUp(self):
        self.task, self.plan, self.registry, self.approval = policy_fixtures()
        self.policy = synthetic_policy(self.task, self.plan, self.registry, NOW)
        self.used = set()

    def verify(self, policy):
        return verify_approval(
            self.approval, self.task, self.plan, policy, NOW,
            policy_decision_verifier=lambda _: True,
            identity_verifier=lambda *_: True,
            reserve_nonce=lambda aid, nonce: False if nonce in self.used else not self.used.add(nonce),
        )

    def test_allow_decision_must_name_exact_plan_capabilities(self):
        altered = dict(self.policy, allowedCapabilities=[])
        self.assertEqual(
            self.verify(altered)["reasonCode"],
            "POLICY_ALLOWED_CAPABILITIES_MISMATCH",
        )

    def test_allow_decision_must_not_also_deny_plan_capability(self):
        altered = dict(self.policy, deniedCapabilities=["fixture.read"])
        self.assertEqual(
            self.verify(altered)["reasonCode"],
            "POLICY_CONTAINS_DENIED_CAPABILITIES",
        )

    def test_allow_decision_must_have_no_reason_codes(self):
        altered = dict(self.policy, reasonCodes=["POLICY_OVERRIDE"])
        self.assertEqual(
            self.verify(altered)["reasonCode"],
            "POLICY_DECISION_HAS_REASON_CODES",
        )


class ExecutorUncertainOutcomeTests(unittest.TestCase):
    def test_read_failure_with_failed_ledger_finalization_is_uncertain(self):
        with tempfile.TemporaryDirectory() as directory:
            task, plan, policy, approval, _ = setup_case()
            ledger = SQLiteSafetyLedger(Path(directory) / "ledger.sqlite3")

            class FinalizationFailureLedger:
                def __getattr__(self, name):
                    return getattr(ledger, name)
                def finish_claim(self, key, outcome, now):
                    return False

            identity = lambda approver, approval_id, nonce: (
                approver == "synthetic-human"
                and approval_id == approval["approvalId"]
                and nonce == approval["nonce"]
            )
            with patch(
                "fixture_executor_sandbox.deepcopy",
                side_effect=RuntimeError("injected synthetic fixture read failure"),
            ):
                result = execute_fixture_plan(
                    approval=approval, task=task, plan=plan,
                    policy_decision=policy, now=NOW,
                    idempotency_key="uncertain-read-failure-key-01",
                    ledger=FinalizationFailureLedger(),
                    fixture_data={"fixture-001": {"payload": "safe-json"}},
                    policy_decision_verifier=lambda _: True,
                    identity_verifier=identity,
                )
            self.assertEqual(result["status"], "uncertain")
            self.assertEqual(
                ledger.get_claim("uncertain-read-failure-key-01")["state"],
                "running",
            )


if __name__ == "__main__":
    unittest.main(verbosity=2)
