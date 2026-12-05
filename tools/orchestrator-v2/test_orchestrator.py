import tempfile
import unittest
from pathlib import Path

from orchestrator import OrchestratorV2, OrchestrationError, digest_json


class OrchestratorV2Tests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.db_path = str(Path(self.tmp.name) / "v2.sqlite")
        self.o = OrchestratorV2(self.db_path)
        self.o.create_project("p1")
        self.o.create_project("p2")
        self.criteria = [{"criterion_id": "c1", "description": "result is valid"}]
        self.o.create_task("p1", "t1", "Parallel task", self.criteria, max_attempts=2)
        self.o.create_task("p1", "t2", "Dependent task", self.criteria)
        self.o.create_task("p2", "foreign", "Foreign task", self.criteria)

    def tearDown(self):
        self.o.close()
        self.tmp.cleanup()

    def spawn(self, worker, session, key, request=None, task="t1", project="p1"):
        return self.o.spawn(project, task, worker, session, "coord-1", key, request or {"prompt": worker})

    def start_pair(self):
        self.spawn("w1", "s1", "k1")
        self.spawn("w2", "s2", "k2")
        self.o.start("p1", "w1")
        self.o.start("p1", "w2")

    def submit(self, worker, session, evidence_id):
        payload = {"report": evidence_id, "passed": True}
        worker_row = self.o._worker("p1", worker)
        envelope = {
            "schema_version": "1.0",
            "evidence_id": evidence_id,
            "project_id": "p1",
            "task_id": "t1",
            "attempt_id": worker_row["attempt_id"],
            "worker_id": worker,
            "worker_session_id": session,
            "artifact": {"type": "test_report", "content_digest": digest_json(payload)},
            "provenance": {"runtime_id": "test-runtime", "capability_context_digest": "sha256:" + ("a" * 64)},
            "resource_versions": [],
            "signature": {"algorithm": "test-only", "key_id": "test-key", "value": "test-signature"}
        }
        self.o.submit_evidence("p1", worker, envelope, payload)

    def evaluator(self, task, workers, evidence):
        return {"criteria_results": [{
            "criterion_id": "c1", "outcome": "PASS",
            "evidence_ids": [item["evidence_id"] for item in evidence]
        }]}

    def verify(self):
        return self.o.verify_attempt("p1", "t1", lambda envelope: True,
                                     self.evaluator, "test-verifier")

    def test_dependency_gates_dispatch_until_parent_verified(self):
        self.o.add_dependency("p1", "t2", "t1")
        with self.assertRaises(OrchestrationError):
            self.spawn("w2", "s2", "k2", task="t2")
        self.start_pair()
        self.submit("w1", "s1", "ev1")
        self.submit("w2", "s2", "ev2")
        self.verify()
        self.spawn("w3", "s3", "k3", task="t2")

    def test_dependency_cycle_is_rejected(self):
        self.o.add_dependency("p1", "t2", "t1")
        with self.assertRaises(OrchestrationError):
            self.o.add_dependency("p1", "t1", "t2")

    def test_two_workers_can_run_same_task(self):
        self.start_pair()
        self.assertEqual(len(self.o.workers_for_attempt("p1", "t1")), 2)
        self.assertEqual(self.o.task("p1", "t1")["status"], "RUNNING")

    def test_first_worker_submission_does_not_complete_task(self):
        self.start_pair()
        self.submit("w1", "s1", "ev1")
        self.assertEqual(self.o.task("p1", "t1")["status"], "COLLECTING")
        with self.assertRaises(OrchestrationError):
            self.verify()

    def test_cannot_add_worker_after_collection_begins(self):
        self.start_pair()
        self.submit("w1", "s1", "ev1")
        with self.assertRaises(OrchestrationError):
            self.spawn("w3", "s3", "k3")

    def test_one_worker_can_submit_multiple_artifacts(self):
        self.start_pair()
        self.submit("w1", "s1", "ev1")
        self.submit("w1", "s1", "ev1b")
        self.submit("w2", "s2", "ev2")
        self.assertEqual(self.o.db.execute(
            "SELECT COUNT(*) FROM evidence_artifacts WHERE worker_id='w1'").fetchone()[0], 2)

    def test_task_completes_only_after_independent_verification(self):
        self.start_pair()
        self.submit("w1", "s1", "ev1")
        self.submit("w2", "s2", "ev2")
        result = self.verify()
        self.assertEqual(result["decision"], "ACCEPTED")
        self.assertEqual(self.o.task("p1", "t1")["status"], "COMPLETED")

    def test_failed_worker_blocks_all_required_policy(self):
        self.start_pair()
        self.submit("w1", "s1", "ev1")
        self.o.fail_worker("p1", "w2", "WORKER_ERROR")
        result = self.verify()
        self.assertEqual(result["decision"], "REJECTED")
        self.assertEqual(self.o.task("p1", "t1")["status"], "FAILED")

    def test_invalid_signature_cannot_satisfy_criteria(self):
        self.start_pair()
        self.submit("w1", "s1", "ev1")
        self.submit("w2", "s2", "ev2")
        result = self.o.verify_attempt("p1", "t1", lambda envelope: False,
                                       self.evaluator, "test-verifier")
        self.assertEqual(result["decision"], "INCOMPLETE")

    def test_evidence_binding_and_digest_are_enforced(self):
        self.spawn("w1", "s1", "k1")
        self.o.start("p1", "w1")
        payload = {"report": "x"}
        row = self.o._worker("p1", "w1")
        envelope = {
            "schema_version": "1.0", "evidence_id": "ev1", "project_id": "p1",
            "task_id": "t1", "attempt_id": row["attempt_id"], "worker_id": "w1",
            "worker_session_id": "s1",
            "artifact": {"content_digest": "sha256:wrong"},
            "provenance": {"runtime_id": "test-runtime", "capability_context_digest": "sha256:" + ("a" * 64)},
            "resource_versions": [], "signature": {"algorithm": "test", "key_id": "test", "value": "test"}
        }
        with self.assertRaises(OrchestrationError):
            self.o.submit_evidence("p1", "w1", envelope, payload)

    def test_idempotency_binds_full_request_digest(self):
        self.spawn("w1", "s1", "k1", {"prompt": "same"})
        self.assertEqual(self.spawn("w1", "s1", "k1", {"prompt": "same"}), "w1")
        with self.assertRaises(OrchestrationError):
            self.spawn("w1", "s1", "k1", {"prompt": "different"})

    def test_cross_project_worker_is_rejected(self):
        self.spawn("foreign-worker", "foreign-session", "fk", task="foreign", project="p2")
        with self.assertRaises(OrchestrationError):
            self.o.register_wait("p1", self.o._worker("p2", "foreign-worker")["attempt_id"],
                                 "coord-1", ["foreign-worker"], "wait-cross")

    def test_stopping_one_worker_does_not_cancel_task(self):
        self.start_pair()
        self.o.stop_worker("p1", "w1")
        self.assertEqual(self.o.task("p1", "t1")["status"], "RUNNING")
        self.assertEqual(self.o._worker("p1", "w2")["status"], "RUNNING")

    def test_retry_preserves_prior_attempt_and_evidence(self):
        self.start_pair()
        self.submit("w1", "s1", "ev1")
        self.submit("w2", "s2", "ev2")
        self.o.verify_attempt("p1", "t1", lambda envelope: True,
                              lambda task, workers, evidence: {"criteria_results": [
                                  {"criterion_id": "c1", "outcome": "FAIL",
                                   "evidence_ids": [item["evidence_id"] for item in evidence]}]},
                              "test-verifier")
        old_attempt = self.o.task("p1", "t1")["active_attempt_id"]
        old_count = self.o.db.execute("SELECT COUNT(*) FROM evidence_artifacts WHERE attempt_id=?",
                                      (old_attempt,)).fetchone()[0]
        self.o.retry("p1", "t1")
        self.spawn("w3", "s3", "k3")
        new_attempt = self.o.task("p1", "t1")["active_attempt_id"]
        self.assertNotEqual(old_attempt, new_attempt)
        self.assertEqual(old_count, 2)
        self.assertEqual(self.o.db.execute("SELECT COUNT(*) FROM evidence_artifacts WHERE attempt_id=?",
                                           (old_attempt,)).fetchone()[0], 2)

    def test_worker_timeout_does_not_complete_task(self):
        self.start_pair()
        self.o.timeout_worker("p1", "w1")
        self.o.timeout_worker("p1", "w2")
        self.assertEqual(self.o.task("p1", "t1")["status"], "COLLECTING")
        result = self.verify()
        self.assertEqual(result["decision"], "REJECTED")
        self.assertEqual(self.o.task("p1", "t1")["status"], "FAILED")

    def test_wait_barrier_is_not_task_success(self):
        self.start_pair()
        self.o.register_wait("p1", self.o._worker("p1", "w1")["attempt_id"],
                             "coord-1", ["w1", "w2"], "wait1")
        self.o.fail_worker("p1", "w1", "ERR")
        self.o.fail_worker("p1", "w2", "ERR")
        self.assertEqual(self.o.poll_wait("p1", "wait1"), "WAIT_COMPLETED")
        self.assertEqual(self.o.task("p1", "t1")["status"], "COLLECTING")

    def test_wait_rejects_wrong_coordinator(self):
        self.start_pair()
        with self.assertRaises(OrchestrationError):
            self.o.register_wait("p1", self.o._worker("p1", "w1")["attempt_id"],
                                 "different-coordinator", ["w1"], "wait-bad")

    def test_any_accepted_requires_one_worker_to_pass_every_criterion(self):
        criteria=[{"criterion_id":"c1"},{"criterion_id":"c2"}]
        self.o.create_task("p1","any-task","Any",criteria,execution_policy="ANY_ACCEPTED")
        pairs=[("aw1","as1","ak1"),("aw2","as2","ak2")]
        for wid,sid,key in pairs:
            self.o.spawn("p1","any-task",wid,sid,"coord-1",key,{"id":wid})
        for wid,sid,key in pairs: self.o.start("p1",wid)
        for wid,sid,key in pairs:
            payload={"id":wid}; row=self.o._worker("p1",wid)
            env={"schema_version":"1.0","evidence_id":"ev-"+wid,"project_id":"p1","task_id":"any-task",
                 "attempt_id":row["attempt_id"],"worker_id":wid,"worker_session_id":sid,
                 "artifact":{"content_digest":digest_json(payload)},
                 "provenance":{"runtime_id":"test","capability_context_digest":"sha256:"+("b"*64)},
                 "resource_versions":[],"signature":{"algorithm":"test","key_id":"k","value":"v"}}
            self.o.submit_evidence("p1",wid,env,payload)
        def evaluator(task,workers,evidence):
            return {"worker_results":[
              {"worker_id":"aw1","criteria_results":[{"criterion_id":"c1","outcome":"PASS","evidence_ids":["ev-aw1"]},{"criterion_id":"c2","outcome":"FAIL","evidence_ids":["ev-aw1"]}]},
              {"worker_id":"aw2","criteria_results":[{"criterion_id":"c1","outcome":"FAIL","evidence_ids":["ev-aw2"]},{"criterion_id":"c2","outcome":"PASS","evidence_ids":["ev-aw2"]}]}]}
        result=self.o.verify_attempt("p1","any-task",lambda e:True,evaluator,"test")
        self.assertEqual(result["decision"],"REJECTED")

    def test_quorum_counts_workers_not_artifact_count(self):
        self.o.create_task("p1","q-task","Quorum",[{"criterion_id":"c1"}],execution_policy="QUORUM",quorum_required=2)
        pairs=[(f"qw{i}",f"qs{i}",f"qk{i}") for i in range(3)]
        for i,(wid,sid,key) in enumerate(pairs):
            self.o.spawn("p1","q-task",wid,sid,"coord-1",key,{"i":i})
        for wid,sid,key in pairs: self.o.start("p1",wid)
        for i,(wid,sid,key) in enumerate(pairs):
            payload={"worker":wid}; row=self.o._worker("p1",wid)
            env={"schema_version":"1.0","evidence_id":f"qev{i}","project_id":"p1","task_id":"q-task",
                 "attempt_id":row["attempt_id"],"worker_id":wid,"worker_session_id":sid,
                 "artifact":{"content_digest":digest_json(payload)},
                 "provenance":{"runtime_id":"test","capability_context_digest":"sha256:"+("c"*64)},
                 "resource_versions":[],"signature":{"algorithm":"test","key_id":"k","value":"v"}}
            self.o.submit_evidence("p1",wid,env,payload)
        def evaluator(task,workers,evidence):
            return {"worker_results":[
              {"worker_id":"qw0","criteria_results":[{"criterion_id":"c1","outcome":"PASS","evidence_ids":["qev0"]}]},
              {"worker_id":"qw1","criteria_results":[{"criterion_id":"c1","outcome":"PASS","evidence_ids":["qev1"]}]},
              {"worker_id":"qw2","criteria_results":[{"criterion_id":"c1","outcome":"FAIL","evidence_ids":["qev2"]}]}]}
        self.assertEqual(self.o.verify_attempt("p1","q-task",lambda e:True,evaluator,"test")["decision"],"ACCEPTED")

    def test_verifier_callback_runs_outside_transaction(self):
        self.start_pair(); self.submit("w1","s1","ev1"); self.submit("w2","s2","ev2")
        def verifier(envelope):
            self.assertFalse(self.o.db.in_transaction)
            return True
        self.assertEqual(self.o.verify_attempt("p1","t1",verifier,self.evaluator,"test")["decision"],"ACCEPTED")

    def test_resource_versions_require_id_and_version(self):
        self.spawn("w1","s1","k1"); self.o.start("p1","w1")
        payload={"x":1}; row=self.o._worker("p1","w1")
        env={"schema_version":"1.0","evidence_id":"ev-bad","project_id":"p1","task_id":"t1",
             "attempt_id":row["attempt_id"],"worker_id":"w1","worker_session_id":"s1",
             "artifact":{"content_digest":digest_json(payload)},
             "provenance":{"runtime_id":"test","capability_context_digest":"sha256:"+("d"*64)},
             "resource_versions":[{"resource_id":"file-a"}],
             "signature":{"algorithm":"test","key_id":"k","value":"v"}}
        with self.assertRaises(OrchestrationError):
            self.o.submit_evidence("p1","w1",env,payload)

    def test_malformed_evaluator_ids_fail_closed(self):
        self.start_pair(); self.submit("w1","s1","ev1"); self.submit("w2","s2","ev2")
        def malformed(task,workers,evidence):
            return {"criteria_results":[{"criterion_id":["not","hashable"],"outcome":"PASS","evidence_ids":["ev1"]}]}
        result=self.o.verify_attempt("p1","t1",lambda e:True,malformed,"test")
        self.assertEqual(result["decision"],"INCOMPLETE")

    def test_event_log_is_append_only(self):
        with self.assertRaises(Exception):
            self.o.db.execute("UPDATE events SET event_type='tampered' WHERE event_id=1")


if __name__ == "__main__":
    unittest.main(verbosity=2)
