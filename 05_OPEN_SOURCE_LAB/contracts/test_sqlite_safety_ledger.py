"""Synthetic durability, atomicity, replay, and recovery tests for SQLiteSafetyLedger."""
import copy
import sqlite3
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from sqlite_safety_ledger import SQLiteSafetyLedger

NOW = "2026-12-04T15:00:00Z"
LATER = "2026-12-04T15:01:00Z"


def approval_fixture():
    return {
        "schemaVersion": 1,
        "approvalId": "approval_synthetic_001",
        "taskId": "task_synthetic_001",
        "planHash": "sha256:" + "a" * 64,
        "capabilities": ["fixture.read"],
        "resources": [{"resourceId": "fixture-001", "scope": "metadata-read"}],
        "approverId": "synthetic-human",
        "approvedAt": NOW,
        "expiresAt": "2026-12-05T15:00:00Z",
        "nonce": "synthetic-nonce-000001",
    }


def claim_kwargs(**overrides):
    values = {
        "idempotency_key": "synthetic-idempotency-key-001",
        "approval_id": "approval_synthetic_001",
        "task_id": "task_synthetic_001",
        "plan_hash": "sha256:" + "a" * 64,
        "capability": "fixture.read",
        "resource_id": "fixture-001",
        "resource_scope": "metadata-read",
        "operation": "fixture.read",
        "now": NOW,
    }
    values.update(overrides)
    return values


class SQLiteSafetyLedgerTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.db_path = Path(self.temp_dir.name) / "safety-ledger.sqlite3"
        self.ledger = SQLiteSafetyLedger(self.db_path)

    def tearDown(self):
        self.temp_dir.cleanup()

    def reserve_fixture(self, ledger=None, approval=None):
        target = ledger or self.ledger
        return target.reserve_approval(approval or approval_fixture(), NOW)

    def test_approval_and_nonce_persist_after_close_and_reopen(self):
        approval = approval_fixture()
        self.assertTrue(self.reserve_fixture(approval=approval))
        reopened = SQLiteSafetyLedger(self.db_path)
        stored = reopened.get_approval(approval["approvalId"])
        self.assertIsNotNone(stored)
        self.assertEqual(stored["task_id"], approval["taskId"])
        self.assertEqual(stored["plan_hash"], approval["planHash"])
        self.assertNotIn(approval["nonce"], self.db_path.read_bytes().decode("latin1"))

    def test_duplicate_nonce_is_rejected_without_partial_approval_row(self):
        first = approval_fixture()
        self.assertTrue(self.reserve_fixture(approval=first))
        second = copy.deepcopy(first)
        second["approvalId"] = "approval_synthetic_002"
        self.assertFalse(self.reserve_fixture(approval=second))
        self.assertIsNone(self.ledger.get_approval(second["approvalId"]))
        self.assertEqual(len(self.ledger.list_events("approval")), 1)

    def test_duplicate_approval_id_is_rejected(self):
        self.assertTrue(self.reserve_fixture())
        duplicate = approval_fixture()
        duplicate["nonce"] = "synthetic-nonce-000002"
        self.assertFalse(self.reserve_fixture(approval=duplicate))
        self.assertEqual(len(self.ledger.list_events("approval")), 1)

    def test_expired_or_future_approval_is_rejected(self):
        expired = approval_fixture()
        expired["expiresAt"] = "2026-12-04T14:59:59Z"
        with self.assertRaises(ValueError):
            self.reserve_fixture(approval=expired)
        future = approval_fixture()
        future["approvedAt"] = "2026-12-04T15:00:01Z"
        with self.assertRaises(ValueError):
            self.reserve_fixture(approval=future)

    def test_claim_requires_exact_recorded_approval_binding(self):
        self.assertTrue(self.reserve_fixture())
        result = self.ledger.claim_execution(**claim_kwargs(plan_hash="sha256:" + "b" * 64))
        self.assertEqual(result["status"], "denied")
        self.assertEqual(result["reasonCode"], "APPROVAL_BINDING_MISMATCH")
        missing = self.ledger.claim_execution(**claim_kwargs(approval_id="approval_missing_001"))
        self.assertEqual(missing["reasonCode"], "APPROVAL_NOT_RECORDED")

    def test_idempotency_replay_survives_restart_and_never_creates_second_claim(self):
        self.assertTrue(self.reserve_fixture())
        first = self.ledger.claim_execution(**claim_kwargs())
        self.assertEqual(first["status"], "created")
        reopened = SQLiteSafetyLedger(self.db_path)
        replay = reopened.claim_execution(**claim_kwargs())
        self.assertEqual(replay["status"], "replay")
        self.assertEqual(replay["claim"]["claim_id"], first["claim"]["claim_id"])
        self.assertEqual(len(reopened.list_events("execution_claim")), 1)

    def test_reusing_idempotency_key_for_different_binding_is_conflict(self):
        self.assertTrue(self.reserve_fixture())
        self.assertEqual(self.ledger.claim_execution(**claim_kwargs())["status"], "created")
        conflict = self.ledger.claim_execution(
            **claim_kwargs(operation="fixture.write")
        )
        self.assertEqual(conflict["status"], "conflict")

    def test_claim_cannot_be_created_after_approval_expiry(self):
        self.assertTrue(self.reserve_fixture())
        result = self.ledger.claim_execution(**claim_kwargs(now="2026-12-06T00:00:00Z"))
        self.assertEqual(result["reasonCode"], "APPROVAL_EXPIRED")

    def test_concurrent_duplicate_claim_has_exactly_one_creation(self):
        self.assertTrue(self.reserve_fixture())
        with ThreadPoolExecutor(max_workers=8) as pool:
            results = list(pool.map(lambda _: self.ledger.claim_execution(**claim_kwargs()), range(8)))
        self.assertEqual(sum(item["status"] == "created" for item in results), 1)
        self.assertEqual(sum(item["status"] == "replay" for item in results), 7)
        self.assertEqual(len(self.ledger.list_events("execution_claim")), 1)

    def test_state_machine_and_terminal_claim_are_not_reopened(self):
        self.assertTrue(self.reserve_fixture())
        self.assertEqual(self.ledger.claim_execution(**claim_kwargs())["status"], "created")
        key = claim_kwargs()["idempotency_key"]
        self.assertFalse(self.ledger.finish_claim(key, "succeeded", LATER))
        self.assertTrue(self.ledger.start_claim(key, LATER))
        self.assertTrue(self.ledger.finish_claim(key, "succeeded", "2026-12-04T15:02:00Z"))
        self.assertFalse(self.ledger.start_claim(key, "2026-12-04T15:03:00Z"))
        self.assertFalse(self.ledger.finish_claim(key, "failed", "2026-12-04T15:03:00Z"))
        self.assertEqual(self.ledger.get_claim(key)["state"], "succeeded")

    def test_recovery_marks_claimed_and_running_as_uncertain(self):
        self.assertTrue(self.reserve_fixture())
        self.ledger.claim_execution(**claim_kwargs())
        running_key = "synthetic-idempotency-key-002"
        self.ledger.claim_execution(**claim_kwargs(idempotency_key=running_key))
        self.assertTrue(self.ledger.start_claim(running_key, LATER))
        self.assertEqual(self.ledger.recover_inflight("2026-12-04T15:02:00Z"), 2)
        self.assertEqual(self.ledger.get_claim(claim_kwargs()["idempotency_key"])["state"], "uncertain")
        self.assertEqual(self.ledger.get_claim(running_key)["state"], "uncertain")
        self.assertEqual(self.ledger.recover_inflight("2026-12-04T15:03:00Z"), 0)

    def test_append_only_tables_reject_update_and_delete(self):
        self.assertTrue(self.reserve_fixture())
        self.ledger.claim_execution(**claim_kwargs())
        connection = self.ledger._connect()
        try:
            with self.assertRaises(sqlite3.IntegrityError):
                connection.execute(
                    "UPDATE approval_records SET approver_id = 'forged' WHERE approval_id = ?",
                    ("approval_synthetic_001",),
                )
            with self.assertRaises(sqlite3.IntegrityError):
                connection.execute("DELETE FROM ledger_events")
            with self.assertRaises(sqlite3.IntegrityError):
                connection.execute(
                    "UPDATE execution_claims SET state = 'succeeded' WHERE idempotency_key = ?",
                    (claim_kwargs()["idempotency_key"],),
                )
        finally:
            connection.close()

    def test_raw_nonce_is_not_in_audit_events(self):
        approval = approval_fixture()
        self.assertTrue(self.reserve_fixture(approval=approval))
        event = self.ledger.list_events("approval")[0]
        self.assertNotIn(approval["nonce"], event["details_json"])
        self.assertNotIn(approval["nonce"], self.ledger.get_approval(approval["approvalId"])["nonce_hash"])


    def test_claim_rejects_capability_not_in_approval(self):
        self.assertTrue(self.reserve_fixture())
        result = self.ledger.claim_execution(
            **claim_kwargs(capability="fixture.write")
        )
        self.assertEqual(result["status"], "denied")
        self.assertEqual(result["reasonCode"], "CAPABILITY_NOT_APPROVED")

    def test_claim_rejects_resource_scope_not_in_approval(self):
        self.assertTrue(self.reserve_fixture())
        result = self.ledger.claim_execution(
            **claim_kwargs(resource_scope="content-read")
        )
        self.assertEqual(result["status"], "denied")
        self.assertEqual(result["reasonCode"], "RESOURCE_SCOPE_NOT_APPROVED")

    def test_unsupported_approval_schema_version_is_rejected(self):
        invalid = approval_fixture()
        invalid["schemaVersion"] = 2
        with self.assertRaises(ValueError):
            self.reserve_fixture(approval=invalid)



    def test_v2_approval_persists_policy_decision_binding_and_replay_after_reopen(self):
        approval = approval_fixture()
        approval.update({
            "schemaVersion": 2,
            "policyDecisionId": "decision_synthetic_001",
            "policyDecisionDigest": "sha256:" + "b" * 64,
        })
        self.assertTrue(self.reserve_fixture(approval=approval))
        reopened = SQLiteSafetyLedger(self.db_path)
        stored = reopened.get_approval(approval["approvalId"])
        self.assertEqual(stored["policy_decision_id"], approval["policyDecisionId"])
        self.assertEqual(stored["policy_decision_digest"], approval["policyDecisionDigest"])
        self.assertFalse(reopened.reserve_approval(approval, NOW))
        self.assertEqual(len(reopened.list_events("approval")), 1)

    def test_v2_approval_requires_both_policy_decision_bindings(self):
        for missing in ("policyDecisionId", "policyDecisionDigest"):
            approval = approval_fixture()
            approval["schemaVersion"] = 2
            approval["policyDecisionId"] = "decision_synthetic_001"
            approval["policyDecisionDigest"] = "sha256:" + "b" * 64
            approval.pop(missing)
            with self.subTest(missing=missing):
                with self.assertRaises(ValueError):
                    self.reserve_fixture(approval=approval)
        invalid = approval_fixture()
        invalid.update({
            "schemaVersion": 2,
            "policyDecisionId": "short",
            "policyDecisionDigest": "sha256:" + "b" * 64,
        })
        with self.assertRaises(ValueError):
            self.reserve_fixture(approval=invalid)

    def test_v1_database_migrates_without_losing_existing_approval(self):
        legacy_path = Path(self.temp_dir.name) / "legacy-v1.sqlite3"
        nonce_hash = __import__("hashlib").sha256(
            b"legacy-nonce-000001"
        ).hexdigest()
        connection = sqlite3.connect(legacy_path)
        try:
            connection.executescript("""
                CREATE TABLE ledger_meta (
                    singleton INTEGER PRIMARY KEY CHECK (singleton = 1),
                    schema_version INTEGER NOT NULL
                );
                INSERT INTO ledger_meta(singleton, schema_version) VALUES (1, 1);
                CREATE TABLE approval_records (
                    approval_id TEXT PRIMARY KEY, task_id TEXT NOT NULL,
                    plan_hash TEXT NOT NULL, capabilities_json TEXT NOT NULL,
                    resources_json TEXT NOT NULL, approver_id TEXT NOT NULL,
                    approved_at TEXT NOT NULL, expires_at TEXT NOT NULL,
                    nonce_hash TEXT NOT NULL UNIQUE, recorded_at TEXT NOT NULL
                );
            """)
            connection.execute("""
                INSERT INTO approval_records VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                "approval_legacy_001", "task_synthetic_001",
                "sha256:" + "a" * 64, '["fixture.read"]',
                '[{"resourceId":"fixture-001","scope":"metadata-read"}]',
                "legacy-human", NOW, "2026-12-05T15:00:00Z",
                nonce_hash, NOW,
            ))
            connection.commit()
        finally:
            connection.close()

        migrated = SQLiteSafetyLedger(legacy_path)
        stored = migrated.get_approval("approval_legacy_001")
        self.assertIsNotNone(stored)
        self.assertIsNone(stored["policy_decision_id"])
        self.assertIsNone(stored["policy_decision_digest"])
        check = sqlite3.connect(legacy_path)
        try:
            self.assertEqual(
                check.execute("SELECT schema_version FROM ledger_meta").fetchone()[0], 2
            )
            with self.assertRaises(sqlite3.IntegrityError):
                check.execute("""
                    INSERT INTO approval_records(
                        approval_id, task_id, plan_hash, capabilities_json,
                        resources_json, approver_id, approved_at, expires_at,
                        nonce_hash, recorded_at, policy_decision_id, policy_decision_digest
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, NULL)
                """, (
                    "approval_partial_v2", "task_synthetic_001",
                    "sha256:" + "c" * 64, '["fixture.read"]',
                    '[{"resourceId":"fixture-001","scope":"metadata-read"}]',
                    "synthetic-human", NOW, "2026-12-05T15:00:00Z",
                    __import__("hashlib").sha256(b"another-legacy-nonce-0001").hexdigest(),
                    NOW, "decision_synthetic_002",
                ))
            check.rollback()
        finally:
            check.close()

if __name__ == "__main__":
    unittest.main(verbosity=2)
