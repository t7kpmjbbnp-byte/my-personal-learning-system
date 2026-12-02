import json
import tempfile
import time
import unittest
from pathlib import Path
from contextlib import closing
from unittest.mock import patch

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
        self.assertFalse(self.queue.heartbeat(task_id, "worker-a"))
        with self.assertRaises(QueueError):
            self.queue.complete(task_id, "worker-a", {"report": "stale"})
        with self.assertRaises(QueueError):
            self.queue.fail(task_id, "worker-a", "stale failure")
        self.assertIsNone(self.queue.claim("worker-b"))
        self.assertEqual(self.queue.get(task_id)["status"], "failed")

    def test_expired_worker_cannot_mutate_reclaimed_lease(self):
        task_id = self.queue.enqueue("qa_reviewer", {"goal": "lease fencing"}, max_attempts=3)
        first = self.queue.claim("worker-old")
        with closing(self.queue._connect()) as db:
            db.execute("UPDATE tasks SET lease_until=? WHERE id=?", (time.time() - 1, task_id))
        second = self.queue.claim("worker-new")
        self.assertEqual(second["id"], task_id)
        self.assertEqual(second["attempt"], 2)
        with self.assertRaises(QueueError):
            self.queue.complete(task_id, "worker-old", {"report": "stale result"})
        with self.assertRaises(QueueError):
            self.queue.fail(task_id, "worker-old", "stale failure")
        self.assertFalse(self.queue.heartbeat(task_id, "worker-old"))
        current = self.queue.get(task_id)
        self.assertEqual(current["status"], "running")
        self.assertEqual(current["lease_owner"], "worker-new")
        self.queue.complete(task_id, "worker-new", {"report": "current owner"})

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
        (self.root / "gh").mkdir()
        (self.root / "gh" / "README.md").write_text("ordinary project docs", encoding="utf-8")

    def test_reads_repo_file(self):
        self.assertEqual(read_repo_file(self.root, "nested/code.py"), "print('safe')")
        self.assertEqual(read_repo_file(self.root, r"nested\code.py"), "print('safe')")

    def test_rejects_secret_and_path_traversal(self):
        with self.assertRaises(ValueError):
            read_repo_file(self.root, ".env")
        (self.root / ".ssh").mkdir()
        (self.root / ".ssh" / "id_ed25519").write_text("private", encoding="utf-8")
        (self.root / "secrets").mkdir()
        (self.root / "secrets" / "service.json").write_text("private", encoding="utf-8")
        (self.root / "credentials.json").write_text("private", encoding="utf-8")
        (self.root / "id_rsa").write_text("private", encoding="utf-8")
        (self.root / ".git-credentials").write_text("private", encoding="utf-8")
        (self.root / ".vault-token").write_text("private", encoding="utf-8")
        (self.root / ".config").mkdir()
        (self.root / ".config" / "gh").mkdir()
        (self.root / ".config" / "gh" / "hosts.yml").write_text("oauth_token: private", encoding="utf-8")
        (self.root / ".config" / "gcloud").mkdir()
        (self.root / ".config" / "gcloud" / "application_default_credentials.json").write_text("private", encoding="utf-8")
        for secret_path in (
            ".ssh/id_ed25519", "secrets/service.json", "credentials.json", "id_rsa",
            ".git-credentials", ".vault-token", ".config/gh/hosts.yml",
            ".config/gcloud/application_default_credentials.json"
        ):
            with self.subTest(path=secret_path), self.assertRaises(ValueError):
                read_repo_file(self.root, secret_path)
        outside = self.root.parent / "outside-secret.txt"
        outside.write_text("no", encoding="utf-8")
        self.addCleanup(lambda: outside.unlink(missing_ok=True))
        with self.assertRaises(ValueError):
            read_repo_file(self.root, "../outside-secret.txt")

    def test_rejects_intermediate_symlink_even_when_target_is_inside_workspace(self):
        target = self.root / "nested"
        alias = self.root / "linked"
        try:
            alias.symlink_to(target, target_is_directory=True)
        except (OSError, NotImplementedError) as exc:
            self.skipTest(f"symlinks unavailable: {exc}")
        with self.assertRaises(ValueError):
            read_repo_file(self.root, "linked/code.py")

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


class OllamaConfigurationTests(unittest.TestCase):
    def test_rejects_context_outside_supported_bounds(self):
        for value in (512, 9000, True, 2048.5):
            with self.subTest(value=value):
                with self.assertRaises(ValueError):
                    OllamaAgent(num_ctx=value)

    def test_chat_request_uses_selected_model_and_context_without_network(self):
        class FakeResponse:
            def __enter__(self):
                return self

            def __exit__(self, *_args):
                return False

            def read(self, _limit):
                return b'{"message":{"role":"assistant","content":"ok"}}'

        agent = OllamaAgent(model="qwen3:4b-lite", num_ctx=2048)
        with patch("local_agent_runtime.urlopen", return_value=FakeResponse()) as mocked:
            message = agent._chat([{"role": "user", "content": "hello"}])
        self.assertEqual(message["content"], "ok")
        request = mocked.call_args.args[0]
        body = json.loads(request.data.decode("utf-8"))
        self.assertEqual(body["model"], "qwen3:4b-lite")
        self.assertEqual(body["options"]["num_ctx"], 2048)
