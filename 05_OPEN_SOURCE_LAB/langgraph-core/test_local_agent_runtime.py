import json
import tempfile
import time
import unittest
from pathlib import Path
from contextlib import closing

from local_agent_runtime import (
    LocalAgentWorker, OllamaAgent, QueueError, TaskQueue, read_repo_file,
)


class QueueTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.queue = TaskQueue(Path(self.tmp.name) / "queue.sqlite3", lease_seconds=30)

    def test_claim_heartbeat_complete_and_result_readback(self):
        task_id = self.queue.enqueue("repository_auditor", {"goal": "inspect README"})
        task = self.queue.claim("worker-a")
        self.assertEqual(task["id"], task_id)
        self.assertEqual(task["attempt"], 1)
        self.assertTrue(self.queue.heartbeat(task_id, "worker-a"))
        with self.assertRaises(QueueError):
            self.queue.complete(task_id, "worker-b", {"report": "wrong owner"})
        self.queue.complete(task_id, "worker-a", {"report": "reviewed"})
        saved = self.queue.get(task_id)
        self.assertEqual(saved["status"], "completed")
        self.assertEqual(saved["result"]["report"], "reviewed")

    def test_retry_limit_and_expired_lease(self):
        task_id = self.queue.enqueue("qa_reviewer", {"goal": "check tests"}, max_attempts=1)
        claimed = self.queue.claim("worker-a")
        self.assertEqual(claimed["id"], task_id)
        with closing(self.queue._connect()) as db:
            db.execute("UPDATE tasks SET lease_until=? WHERE id=?", (time.time() - 1, task_id))
        self.assertIsNone(self.queue.claim("worker-b"))
        self.assertEqual(self.queue.get(task_id)["status"], "failed")

    def test_failed_task_requeues_until_attempt_limit(self):
        task_id = self.queue.enqueue("qa_reviewer", {"goal": "inspect"}, max_attempts=2)
        first = self.queue.claim("worker-a")
        self.queue.fail(task_id, "worker-a", "temporary model error")
        second = self.queue.claim("worker-b")
        self.assertEqual(second["attempt"], 2)
        self.queue.fail(task_id, "worker-b", "model error again")
        self.assertEqual(self.queue.get(task_id)["status"], "failed")

    def test_rejects_unknown_roles(self):
        with self.assertRaises(QueueError):
            self.queue.enqueue("deployment_agent", {})

    def test_rejects_oversized_task_payload(self):
        with self.assertRaises(QueueError):
            self.queue.enqueue("qa_reviewer", {"notes": "x" * 17000})


class ReadOnlyToolTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        (self.root / "README.md").write_text("hello", encoding="utf-8")
        (self.root / ".env").write_text("SECRET=value", encoding="utf-8")
        (self.root / "nested").mkdir()
        (self.root / "nested" / "code.py").write_text("print('safe')", encoding="utf-8")

    def test_reads_repo_file(self):
        self.assertEqual(read_repo_file(self.root, "nested/code.py"), "print('safe')")

    def test_rejects_secret_and_path_traversal(self):
        with self.assertRaises(ValueError):
            read_repo_file(self.root, ".env")
        outside = self.root.parent / "outside-secret.txt"
        outside.write_text("no", encoding="utf-8")
        self.addCleanup(lambda: outside.unlink(missing_ok=True))
        with self.assertRaises((ValueError, OSError)):
            read_repo_file(self.root, "../outside-secret.txt")

    def test_worker_claims_task_and_calls_agent(self):
        class FakeAgent:
            def run(self, task, workspace):
                self.asserted = (task["role"], task["payload"]["goal"], Path(workspace))
                return {"report": "synthetic test result", "tests_run": False}

        queue = TaskQueue(self.root / "worker.sqlite3")
        task_id = queue.enqueue("repository_auditor", {"goal": "read-only test"})
        fake = FakeAgent()
        worker = LocalAgentWorker(queue, fake, self.root)
        self.assertEqual(worker.run_once(), task_id)
        self.assertEqual(fake.asserted[1], "read-only test")
        self.assertEqual(queue.get(task_id)["status"], "completed")


if __name__ == "__main__":
    unittest.main()
