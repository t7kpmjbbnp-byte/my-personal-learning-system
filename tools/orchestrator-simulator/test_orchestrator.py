import sqlite3
import tempfile
import unittest
from pathlib import Path
from orchestrator import Orchestrator, OrchestrationError


class OrchestratorTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.path = Path(self.tmp.name) / "orchestrator.sqlite"
        self.o = Orchestrator(self.path)
        self.o.create_project("p1")
        self.o.create_project("p2")
        self.o.create_task("p1", "t1", "Task one", max_attempts=2)
        self.o.create_task("p1", "t2", "Task two")
        self.o.create_task("p2", "foreign-task", "Foreign task")

    def tearDown(self):
        self.o.close()
        self.tmp.cleanup()

    def start_worker(self, wid="w1", sid="session_real_1", task="t1", key="key-1"):
        self.o.spawn("p1", task, wid, sid, key)
        self.o.start("p1", wid)

    def test_single_worker_requires_evidence_and_verification(self):
        self.start_worker()
        with self.assertRaises(OrchestrationError):
            self.o.complete_worker("p1", "w1", {"ok": True}, {})
        self.o.complete_worker("p1", "w1", {"ok": True}, {"test": "passed"})
        self.assertEqual(self.o.task("p1", "t1")["status"], "VERIFYING")
        self.o.verify("p1", "t1", True)
        self.assertEqual(self.o.task("p1", "t1")["status"], "COMPLETED")

    def test_two_workers_wait_for_all(self):
        self.start_worker()
        self.o.spawn("p1", "t2", "w2", "session_real_2", "key-2")
        self.o.start("p1", "w2")
        self.o.register_wait("p1", "coordinator", ["w1", "w2"], "await_1")
        self.assertEqual(self.o.poll_wait("p1", "await_1"), "PENDING")
        self.o.complete_worker("p1", "w1", {}, {"report": "one"})
        self.assertEqual(self.o.poll_wait("p1", "await_1"), "PENDING")
        self.o.complete_worker("p1", "w2", {}, {"report": "two"})
        self.assertEqual(self.o.poll_wait("p1", "await_1"), "COMPLETED")

    def test_fake_worker_id_rejected(self):
        with self.assertRaises(OrchestrationError):
            self.o.register_wait("p1", "coordinator", ["session_a"], "await_fake")

    def test_cross_project_worker_rejected(self):
        self.o.spawn("p2", "foreign-task", "foreign-worker", "foreign-session", "k")
        with self.assertRaises(OrchestrationError):
            self.o.register_wait("p1", "coordinator", ["foreign-worker"], "await_cross")

    def test_wait_timeout(self):
        self.start_worker()
        self.o.register_wait("p1", "coordinator", ["w1"], "await_timeout", timeout=1)
        self.assertEqual(self.o.poll_wait("p1", "await_timeout", now=10**12), "TIMED_OUT")

    def test_idempotent_spawn(self):
        a = self.o.spawn("p1", "t1", "w1", "session_real_1", "same-key")
        b = self.o.spawn("p1", "t1", "w1", "session_real_1", "same-key")
        self.assertEqual(a, b)
        self.assertEqual(self.o.event_count("p1"), 5)

    def test_idempotency_key_conflict(self):
        self.o.spawn("p1", "t1", "w1", "session_real_1", "same-key")
        with self.assertRaises(OrchestrationError):
            self.o.spawn("p1", "t1", "w2", "session_real_2", "same-key")

    def test_invalid_state_transition(self):
        with self.assertRaises(OrchestrationError):
            self.o.verify("p1", "t1", True)

    def test_dependency_blocks_early_dispatch(self):
        self.o.add_dependency("p1", "t2", "t1")
        with self.assertRaises(OrchestrationError):
            self.o.spawn("p1", "t2", "w2", "session_2", "k2")
        self.assertEqual(self.o.refresh_ready("p1", "t2"), "PENDING")

    def test_dependency_releases_after_verified_parent(self):
        self.o.add_dependency("p1", "t2", "t1")
        self.start_worker()
        self.o.complete_worker("p1", "w1", {}, {"report": "ok"})
        self.o.verify("p1", "t1", True)
        self.assertEqual(self.o.refresh_ready("p1", "t2"), "READY")

    def test_dependency_cycle_rejected(self):
        self.o.add_dependency("p1", "t2", "t1")
        with self.assertRaises(OrchestrationError):
            self.o.add_dependency("p1", "t1", "t2")

    def test_retry_within_limit(self):
        self.start_worker()
        self.o.fail("p1", "w1", "simulated failure")
        self.o.retry("p1", "t1")
        self.assertEqual(self.o.task("p1", "t1")["status"], "PENDING")

    def test_retry_limit_enforced(self):
        self.start_worker()
        self.o.fail("p1", "w1", "first failure")
        self.o.retry("p1", "t1")
        self.o.spawn("p1", "t1", "w2", "session_real_2", "key-2")
        self.o.start("p1", "w2")
        self.o.fail("p1", "w2", "second failure")
        with self.assertRaises(OrchestrationError):
            self.o.retry("p1", "t1")

    def test_sqlite_reopen_preserves_state_and_events(self):
        self.start_worker()
        count = self.o.event_count("p1")
        self.o.close()
        self.o = Orchestrator(self.path)
        self.assertEqual(self.o.task("p1", "t1")["status"], "RUNNING")
        self.assertEqual(self.o.event_count("p1"), count)

    def test_project_isolation(self):
        self.o.spawn("p2", "foreign-task", "foreign-worker", "foreign-session", "foreign-key")
        with self.assertRaises(OrchestrationError):
            self.o.worker("p1", "foreign-worker")

    def test_event_log_is_append_only(self):
        with self.assertRaises(sqlite3.IntegrityError):
            self.o.db.execute("UPDATE events SET event_type='ALTERED' WHERE event_id=1")
        with self.assertRaises(sqlite3.IntegrityError):
            self.o.db.execute("DELETE FROM events WHERE event_id=1")


if __name__ == "__main__":
    import sqlite3
    unittest.main(verbosity=2)
