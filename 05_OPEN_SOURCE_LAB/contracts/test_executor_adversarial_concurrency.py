"""Adversarial concurrency and fault-injection tests for fixture executor.

All workers use independent SQLiteSafetyLedger instances against a temporary
local database. Fixtures and identity/policy adapters are synthetic only.
"""
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
import tempfile
import unittest
from pathlib import Path

from sqlite_safety_ledger import SQLiteSafetyLedger
from fixture_executor_sandbox import execute_fixture_plan
from test_fixture_executor_sandbox import NOW, setup_case


class AdversarialExecutorConcurrencyTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.db = Path(self.temp.name) / "concurrency.sqlite3"
        self.task, self.plan, self.policy, self.base_approval, self.fixtures = setup_case()

    def tearDown(self):
        self.temp.cleanup()

    def approval_for(self, index):
        approval = dict(self.base_approval)
        approval["approvalId"] = f"approval_parallel_{index:04d}"
        approval["nonce"] = f"parallel-nonce-{index:08d}"
        return approval

    def run_one(self, index, barrier):
        approval = self.approval_for(index)
        ledger = SQLiteSafetyLedger(self.db, timeout_seconds=15)
        identity = lambda approver, approval_id, nonce: (
            approver == "synthetic-human"
            and approval_id == approval["approvalId"]
            and nonce == approval["nonce"]
        )
        barrier.wait(timeout=15)
        return execute_fixture_plan(
            approval=approval, task=self.task, plan=self.plan,
            policy_decision=self.policy, now=NOW,
            idempotency_key="parallel-single-execution-key-001",
            ledger=ledger, fixture_data=self.fixtures,
            policy_decision_verifier=lambda _: True,
            identity_verifier=identity,
        )

    def test_many_distinct_approvals_racing_one_idempotency_key_execute_once(self):
        workers = 8
        barrier = Barrier(workers)
        with ThreadPoolExecutor(max_workers=workers) as pool:
            results = list(pool.map(lambda i: self.run_one(i, barrier), range(workers)))

        succeeded = [item for item in results if item.get("status") == "succeeded"]
        self.assertEqual(len(succeeded), 1, results)
        self.assertEqual(succeeded[0]["result"], {"label": "synthetic-only", "value": 42})
        ledger = SQLiteSafetyLedger(self.db)
        claim = ledger.get_claim("parallel-single-execution-key-001")
        self.assertEqual(claim["state"], "succeeded")
        self.assertEqual(len(ledger.list_events("execution_claim")), 3)
        self.assertEqual(len(ledger.list_events("approval")), workers)
        self.assertEqual(sum(item.get("status") == "conflict" for item in results), workers - 1)

    def test_simultaneous_replay_of_same_nonce_has_exactly_one_reservation(self):
        workers = 8
        approval = self.approval_for(99)
        barrier = Barrier(workers)

        def reserve(_):
            ledger = SQLiteSafetyLedger(self.db, timeout_seconds=15)
            barrier.wait(timeout=15)
            return ledger.reserve_approval(approval, NOW)

        with ThreadPoolExecutor(max_workers=workers) as pool:
            outcomes = list(pool.map(reserve, range(workers)))
        self.assertEqual(outcomes.count(True), 1, outcomes)
        self.assertEqual(outcomes.count(False), workers - 1, outcomes)
        ledger = SQLiteSafetyLedger(self.db)
        self.assertEqual(len(ledger.list_events("approval")), 1)

    def test_start_failure_leaves_claim_non_executable_and_recoverable(self):
        approval = self.approval_for(101)
        ledger = SQLiteSafetyLedger(self.db)

        class StartFailLedger:
            def __getattr__(self, name):
                return getattr(ledger, name)
            def start_claim(self, key, now):
                return False

        result = execute_fixture_plan(
            approval=approval, task=self.task, plan=self.plan,
            policy_decision=self.policy, now=NOW,
            idempotency_key="fault-start-execution-key-001",
            ledger=StartFailLedger(), fixture_data=self.fixtures,
            policy_decision_verifier=lambda _: True,
            identity_verifier=lambda approver, aid, nonce: (
                approver == "synthetic-human" and aid == approval["approvalId"]
                and nonce == approval["nonce"]
            ),
        )
        self.assertEqual(result["status"], "blocked")
        self.assertEqual(ledger.get_claim("fault-start-execution-key-001")["state"], "claimed")
        self.assertEqual(ledger.recover_inflight(NOW), 1)
        self.assertEqual(ledger.get_claim("fault-start-execution-key-001")["state"], "uncertain")

    def test_finish_failure_reports_uncertain_and_recovery_prevents_reentry(self):
        approval = self.approval_for(102)
        ledger = SQLiteSafetyLedger(self.db)

        class FinishFailLedger:
            def __getattr__(self, name):
                return getattr(ledger, name)
            def finish_claim(self, key, outcome, now):
                return False

        result = execute_fixture_plan(
            approval=approval, task=self.task, plan=self.plan,
            policy_decision=self.policy, now=NOW,
            idempotency_key="fault-finish-execution-key-01",
            ledger=FinishFailLedger(), fixture_data=self.fixtures,
            policy_decision_verifier=lambda _: True,
            identity_verifier=lambda approver, aid, nonce: (
                approver == "synthetic-human" and aid == approval["approvalId"]
                and nonce == approval["nonce"]
            ),
        )
        self.assertEqual(result["status"], "uncertain")
        self.assertEqual(ledger.get_claim("fault-finish-execution-key-01")["state"], "running")
        self.assertEqual(ledger.recover_inflight(NOW), 1)
        self.assertEqual(ledger.get_claim("fault-finish-execution-key-01")["state"], "uncertain")

    def test_claim_identity_cannot_be_rebound_by_replay(self):
        approval = self.approval_for(103)
        ledger = SQLiteSafetyLedger(self.db)
        self.assertTrue(ledger.reserve_approval(approval, NOW))
        first = ledger.claim_execution(
            idempotency_key="immutable-claim-key-000001",
            approval_id=approval["approvalId"], task_id=self.task["taskId"],
            plan_hash=self.plan["planHash"], capability="fixture.read",
            resource_id="fixture-001", resource_scope="metadata-read",
            operation="fixture.read", now=NOW,
        )
        self.assertEqual(first["status"], "created")
        rebound = ledger.claim_execution(
            idempotency_key="immutable-claim-key-000001",
            approval_id=approval["approvalId"], task_id=self.task["taskId"],
            plan_hash=self.plan["planHash"], capability="fixture.read",
            resource_id="fixture-001", resource_scope="metadata-read",
            operation="fixture.write", now=NOW,
        )
        self.assertEqual(rebound["status"], "conflict")
        self.assertEqual(rebound["claim"]["operation"], "fixture.read")


if __name__ == "__main__":
    unittest.main(verbosity=2)
