import copy
import sqlite3
import tempfile
import threading
import unittest
from pathlib import Path

from orchestrator import OrchestratorV2, OrchestrationError, digest_json
from signed_decision_consumer import consume_verification_decision, register_verification_request


class SignedDecisionConsumerTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.db_path = str(Path(self.tmp.name) / "v2.sqlite")
        self.o = OrchestratorV2(self.db_path)
        self.o.create_project("p1")
        self.criteria = [{"criterion_id": "c1", "description": "valid"}]
        self.o.create_task("p1", "t1", "signed decision test", self.criteria)
        pairs = [("w1", "s1", "k1"), ("w2", "s2", "k2")]
        for wid, sid, key in pairs:
            self.o.spawn("p1", "t1", wid, sid, "coord", key, {"worker": wid})
        for wid, sid, _key in pairs:
            self.o.start("p1", wid)
        for wid, sid, _key in pairs:
            worker = self.o._worker("p1", wid)
            artifact = {"result": wid}
            envelope = {
                "schema_version": "1.0", "evidence_id": "ev-" + wid,
                "project_id": "p1", "task_id": "t1", "attempt_id": worker["attempt_id"],
                "worker_id": wid, "worker_session_id": sid,
                "artifact": {"content_digest": digest_json(artifact)},
                "provenance": {"runtime_id": "test", "capability_context_digest": "sha256:" + "a" * 64},
                "resource_versions": [],
                "signature": {"algorithm": "test", "key_id": "worker-key", "value": "worker-signature"},
            }
            self.o.submit_evidence("p1", wid, envelope, artifact)
        self.task = self.o.task("p1", "t1")
        self.workers = self.o.workers_for_attempt("p1", "t1")
        self.evidence = [dict(r) for r in self.o.db.execute(
            "SELECT * FROM evidence_artifacts WHERE project_id='p1' ORDER BY evidence_id")]
        self.request = {
            "issuer": "sach-troi-verifier", "audience": "sach-troi-orchestrator",
            "project_id": "p1", "task_id": "t1", "attempt_id": self.task["active_attempt_id"],
            "plan_hash": "sha256:" + "b" * 64,
            "criteria_digest": digest_json(self.criteria),
            "policy_digest": "sha256:" + "c" * 64, "nonce": "nonce-001",
            "issued_at": 1000, "expires_at": 2000, "capabilities": [],
            "resources": [],
            "evidence_refs": [{"evidence_id": r["evidence_id"], "artifact_digest": r["artifact_digest"]}
                              for r in self.evidence],
            "required_worker_ids": ["w1", "w2"], "execution_policy": "ALL_REQUIRED",
            "quorum_required": None,
        }
        register_verification_request(self.o, "p1", "t1", self.request)
        self.payload = {
            "schema_version": "independent-verification-decision-v1",
            "verifier_id": "independent-verifier-1", "issuer": self.request["issuer"],
            "audience": self.request["audience"], "issued_at": 1100, "expires_at": 1200,
            "project_id": "p1", "task_id": "t1", "attempt_id": self.task["active_attempt_id"],
            "plan_hash": self.request["plan_hash"], "criteria_digest": self.request["criteria_digest"],
            "policy_digest": self.request["policy_digest"], "request_digest": digest_json(self.request),
            "evidence_digest": digest_json(sorted(
                [{"evidence_id": r["evidence_id"], "artifact_digest": r["artifact_digest"]}
                 for r in self.evidence], key=lambda x: x["evidence_id"])),
            "resource_digest": digest_json([]), "decision": "ACCEPTED",
            "passed_worker_ids": ["w1", "w2"], "criterion_ids": ["c1"], "nonce": self.request["nonce"],
        }
        self.signed = {"payload": copy.deepcopy(self.payload),
                       "signature": {"algorithm": "test", "key_id": "verifier-key",
                                     "value": digest_json(self.payload)}}

    def tearDown(self):
        self.o.close()
        self.tmp.cleanup()

    def signature_verifier(self, payload, signature):
        return signature.get("value") == digest_json(payload)

    def consume(self, signed=None, request=None, verifier=None):
        return consume_verification_decision(
            self.o, "p1", "t1", self.request if request is None else request,
            self.signed if signed is None else signed,
            self.signature_verifier if verifier is None else verifier, now=1150)

    def test_valid_signed_decision_completes_task_and_attempt(self):
        result = self.consume()
        self.assertEqual(result["decision"], "ACCEPTED")
        self.assertEqual(self.o.task("p1", "t1")["status"], "COMPLETED")
        attempt = self.o.db.execute("SELECT status FROM task_attempts WHERE attempt_id=?",
                                    (self.task["active_attempt_id"],)).fetchone()[0]
        self.assertEqual(attempt, "COMPLETED")
        self.assertEqual(self.o.event_count("p1"), 11)
        self.assertEqual(self.o.db.execute(
            "SELECT COUNT(*) FROM consumed_verification_nonces").fetchone()[0], 1)

    def test_registered_request_is_immutable_and_append_only(self):
        attempt_id = self.task["active_attempt_id"]
        with self.assertRaises(sqlite3.IntegrityError):
            self.o.db.execute(
                "UPDATE legacy_records SET payload_json='{}' "
                "WHERE source_table='signed_verification_requests' AND record_key=?",
                (attempt_id,))
        with self.assertRaises(sqlite3.IntegrityError):
            self.o.db.execute(
                "DELETE FROM legacy_records WHERE source_table='signed_verification_requests' AND record_key=?",
                (attempt_id,))
        changed = copy.deepcopy(self.request)
        changed["nonce"] = "replacement-nonce"
        from signed_decision_consumer import register_verification_request
        with self.assertRaisesRegex(OrchestrationError, "immutable"):
            register_verification_request(self.o, "p1", "t1", changed)

    def test_tampered_payload_or_signature_fails_closed(self):
        signed = copy.deepcopy(self.signed)
        signed["payload"]["plan_hash"] = "sha256:" + "d" * 64
        with self.assertRaisesRegex(OrchestrationError, "signature is invalid"):
            self.consume(signed=signed)
        self.assertEqual(self.o.task("p1", "t1")["status"], "COLLECTING")

    def test_wrong_binding_is_rejected_even_with_valid_signature(self):
        for field, value in [
            ("project_id", "p2"), ("task_id", "other-task"),
            ("attempt_id", "att_wrong"), ("plan_hash", "sha256:" + "d" * 64),
            ("evidence_digest", "sha256:" + "e" * 64),
            ("resource_digest", "sha256:" + "f" * 64),
        ]:
            with self.subTest(field=field):
                signed = copy.deepcopy(self.signed)
                signed["payload"][field] = value
                signed["signature"]["value"] = digest_json(signed["payload"])
                with self.assertRaises(OrchestrationError):
                    self.consume(signed=signed)
                self.assertEqual(self.o.task("p1", "t1")["status"], "COLLECTING")

    def test_request_plan_policy_and_nonce_are_bound(self):
        for field, value in [("plan_hash", "sha256:" + "d" * 64),
                             ("policy_digest", "sha256:" + "e" * 64),
                             ("nonce", "nonce-other")]:
            with self.subTest(field=field):
                request = copy.deepcopy(self.request)
                request[field] = value
                with self.assertRaises(OrchestrationError):
                    self.consume(request=request)
        self.assertEqual(self.o.task("p1", "t1")["status"], "COLLECTING")

    def test_expired_decision_is_rejected(self):
        signed = copy.deepcopy(self.signed)
        signed["payload"]["expires_at"] = 1100
        signed["signature"]["value"] = digest_json(signed["payload"])
        with self.assertRaisesRegex(OrchestrationError, "not currently valid"):
            self.consume(signed=signed)

    def test_replay_after_commit_is_rejected(self):
        self.consume()
        with self.assertRaisesRegex(OrchestrationError, "not awaiting"):
            self.consume()

    def test_nonce_and_completion_roll_back_together_on_commit_failure(self):
        self.o.db.execute("""
            CREATE TRIGGER fail_task_completion BEFORE UPDATE ON tasks
            WHEN NEW.status='COMPLETED'
            BEGIN SELECT RAISE(ABORT,'simulated process crash during commit'); END
        """)
        with self.assertRaisesRegex(sqlite3.IntegrityError, "simulated process crash"):
            self.consume()
        self.assertEqual(self.o.task("p1", "t1")["status"], "COLLECTING")
        self.assertEqual(self.o.db.execute("SELECT COUNT(*) FROM verification_runs").fetchone()[0], 0)
        self.assertEqual(self.o.db.execute("SELECT COUNT(*) FROM consumed_verification_nonces").fetchone()[0], 0)
        self.assertEqual(self.o.db.execute(
            "SELECT COUNT(*) FROM events WHERE event_type='VERIFICATION_ACCEPTED'").fetchone()[0], 0)

        # Reopen as after process restart; remove the injected failure and replay safely.
        self.o.close()
        self.o = OrchestratorV2(self.db_path)
        self.o.db.execute("DROP TRIGGER fail_task_completion")
        result = self.consume()
        self.assertEqual(result["task_status"], "COMPLETED")
        self.assertEqual(self.o.db.execute("SELECT COUNT(*) FROM consumed_verification_nonces").fetchone()[0], 1)

    def test_crash_after_signature_check_before_commit_is_recoverable(self):
        def crash_after_signature(payload, signature):
            self.assertTrue(self.signature_verifier(payload, signature))
            raise SystemExit("simulated process termination before transaction")
        with self.assertRaisesRegex(SystemExit, "simulated process termination"):
            self.consume(verifier=crash_after_signature)
        self.assertEqual(self.o.task("p1", "t1")["status"], "COLLECTING")
        self.assertEqual(self.o.db.execute("SELECT COUNT(*) FROM consumed_verification_nonces").fetchone()[0], 0)
        self.o.close()
        self.o = OrchestratorV2(self.db_path)
        result = self.consume()
        self.assertEqual(result["task_status"], "COMPLETED")

    def test_two_independent_connections_cannot_double_commit_same_decision(self):
        self.o.close()
        barrier = threading.Barrier(2)
        successes, failures = [], []
        def synchronized_verifier(payload, signature):
            barrier.wait(timeout=5)
            return signature.get("value") == digest_json(payload)
        def run():
            db = None
            try:
                # Each contender opens its own SQLite connection in its own thread.
                db = OrchestratorV2(self.db_path)
                result = consume_verification_decision(
                    db, "p1", "t1", self.request, self.signed,
                    synchronized_verifier, now=1150)
                successes.append(result)
            except Exception as exc:
                failures.append(exc)
            finally:
                if db is not None:
                    db.close()
        threads = [threading.Thread(target=run) for _ in range(2)]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join(timeout=10)
        self.assertTrue(all(not thread.is_alive() for thread in threads))
        self.assertEqual(len(successes), 1, f"successes={successes!r}; failures={failures!r}")
        self.assertEqual(len(failures), 1, f"successes={successes!r}; failures={failures!r}")
        self.assertIsInstance(failures[0], OrchestrationError)
        self.o = OrchestratorV2(self.db_path)
        self.assertEqual(self.o.task("p1", "t1")["status"], "COMPLETED")
        self.assertEqual(self.o.db.execute("SELECT COUNT(*) FROM verification_runs").fetchone()[0], 1)
        self.assertEqual(self.o.db.execute("SELECT COUNT(*) FROM consumed_verification_nonces").fetchone()[0], 1)
        self.assertEqual(self.o.db.execute(
            "SELECT COUNT(*) FROM events WHERE event_type='VERIFICATION_ACCEPTED'").fetchone()[0], 1)

    def test_task_mutation_during_signature_verification_blocks_commit(self):
        def racing_verifier(payload, signature):
            valid = self.signature_verifier(payload, signature)
            self.o.db.execute("UPDATE tasks SET name='raced' WHERE task_id='t1'")
            return valid
        with self.assertRaisesRegex(OrchestrationError, "snapshot changed"):
            self.consume(verifier=racing_verifier)
        self.assertEqual(self.o.task("p1", "t1")["status"], "COLLECTING")
        self.assertEqual(self.o.task("p1", "t1")["name"], "raced")
        self.assertEqual(self.o.db.execute("SELECT COUNT(*) FROM verification_runs").fetchone()[0], 0)

    def test_active_attempt_change_during_verification_blocks_commit(self):
        def racing_verifier(payload, signature):
            valid = self.signature_verifier(payload, signature)
            self.o.db.execute("UPDATE tasks SET active_attempt_id='att_raced' WHERE task_id='t1'")
            return valid
        with self.assertRaisesRegex(OrchestrationError, "snapshot changed"):
            self.consume(verifier=racing_verifier)
        self.assertEqual(self.o.task("p1", "t1")["status"], "COLLECTING")
        self.assertEqual(self.o.db.execute("SELECT COUNT(*) FROM verification_runs").fetchone()[0], 0)


if __name__ == "__main__":
    unittest.main(verbosity=2)
