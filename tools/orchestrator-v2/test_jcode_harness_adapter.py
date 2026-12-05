import hashlib
import hmac
import json
import tempfile
import threading
import time
import unittest
from pathlib import Path

from approval_verifier import HmacApprovalVerifier, canonical_payload
from jcode_harness_adapter import (
    AdapterError, IdempotencyConflict, JCodeHarnessAdapter,
    SpawnOutbox, UnsupportedCapability,
)


class FakeJCodeV112:
    """In-memory fake transport; deliberately not a real JCode daemon."""
    def __init__(self):
        self.spawn_calls = 0
        self.members = {}
        self.crash_after_remote_spawn = False
        self.await_calls = 0
        self.waits = {}
        self.crash_after_remote_await = False
        self.stop_calls = 0
        self.fail_before_spawn_once = False
        self.fail_before_await_once = False
        self.spawn_lock = threading.Lock()
        self.concurrent_find_barrier = None
        self.await_lock = threading.Lock()
        self.concurrent_await_find_barrier = None
        self.spawn_failures_remaining = 0

    def hello(self):
        return {"api_version_major": 1, "api_version_minor": 12,
                "capabilities": ["swarm_control_v1"]}

    def list_members(self, request):
        return {"coordinator_session_id": request["coordinator_session_id"],
                "swarm_id": request["swarm_id"],
                "members": [{"worker_session_id": "worker-1", "status": "running",
                             "lane_id": "lane-a"}]}

    def stop(self, request):
        self.stop_calls += 1
        return {"coordinator_session_id": request["coordinator_session_id"],
                "swarm_id": request["swarm_id"], "status": "stop_requested"}

    def get_report(self, request):
        return {**request, "status": "running", "summary": "Diagnostic snapshot"}

    def find_spawn(self, coordinator_session_id, idempotency_key):
        result = self.members.get((coordinator_session_id, idempotency_key))
        if self.concurrent_find_barrier is not None:
            self.concurrent_find_barrier.wait(timeout=5)
        return result

    def find_await(self, coordinator_session_id, idempotency_key):
        result = self.waits.get((coordinator_session_id,idempotency_key))
        if self.concurrent_await_find_barrier is not None:
            self.concurrent_await_find_barrier.wait(timeout=5)
        return result

    def await_members(self, request):
        if self.fail_before_await_once:
            self.fail_before_await_once = False
            raise ConnectionError("simulated network failure before remote await registration")
        key = (request["coordinator_session_id"],request["idempotency_key"])
        with self.await_lock:
            result = self.waits.get(key)
            if result is None:
                self.await_calls += 1
                result = {"idempotency_key":request["idempotency_key"],
                          "request_digest":request["request_digest"],
                          "dependency_id":"dependency-" + str(self.await_calls),
                          "completed":False,"timed_out":False}
                self.waits[key] = result
        if self.crash_after_remote_await:
            self.crash_after_remote_await = False
            raise ConnectionError("simulated lost await response after remote registration")
        return result

    def spawn(self, request):
        if self.spawn_failures_remaining > 0:
            self.spawn_failures_remaining -= 1
            raise ConnectionError("simulated transient network failure before remote spawn commit")
        if self.fail_before_spawn_once:
            self.fail_before_spawn_once = False
            raise ConnectionError("simulated network failure before remote spawn commit")
        key = (request["coordinator_session_id"], request["idempotency_key"])
        with self.spawn_lock:
            result = self.members.get(key)
            if result is None:
                self.spawn_calls += 1
                result = {"idempotency_key": request["idempotency_key"],
                          "request_digest": request["request_digest"],
                          "worker_session_id": "jcode-session-" + str(self.spawn_calls),
                          "lane_id": "lane-a", "reused_existing": False}
                self.members[key] = result
        if self.crash_after_remote_spawn:
            self.crash_after_remote_spawn = False
            raise ConnectionError("simulated lost response after remote commit")
        return result


class AdapterContractTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.path = str(Path(self.tmp.name) / "outbox.sqlite")
        self.transport = FakeJCodeV112()
        self.outbox = SpawnOutbox(self.path)
        self.approval_key = b"z" * 32
        self.approval_verifier = HmacApprovalVerifier(
            {"trusted-issuer": {"key-1": self.approval_key}},
            expected_issuer="trusted-issuer",
            expected_audience="sach-troi-jcode-adapter",
            replay_db_path=str(Path(self.tmp.name) / "approval-replay.sqlite"),
        )
        self.adapter = JCodeHarnessAdapter(self.transport, self.outbox,
                                           approval_verifier=self.approval_verifier)
        self.request = {"lane_id": "lane-a", "working_dir": "/workspace",
                        "initial_message": "Execute bounded task", "spawn_mode": "headless"}

    def signed_approval(self, **changes):
        now = int(time.time())
        payload = {
            "iss": "trusted-issuer", "aud": "sach-troi-jcode-adapter",
            "kid": "key-1", "jti": "approval-jti-" + str(time.time_ns()),
            "approval_id": "approval-42", "action": "stop",
            "coordinator_session_id": "coord-1", "swarm_id": "swarm-1",
            "iat": now, "exp": now + 120,
        }
        payload.update(changes)
        signature = hmac.new(self.approval_key, canonical_payload(payload), hashlib.sha256).hexdigest()
        return {"alg": "HS256", "payload": payload, "signature": signature}
    def tearDown(self):
        self.approval_verifier.close()
        self.outbox.close()
        self.tmp.cleanup()

    def test_stop_fails_closed_without_trusted_verifier(self):
        adapter = JCodeHarnessAdapter(self.transport, self.outbox)
        approval = {"approved": True, "action": "stop", "approval_id": "approval-42",
                    "coordinator_session_id": "coord-1", "swarm_id": "swarm-1",
                    "signature_valid": True}
        with self.assertRaises(AdapterError):
            adapter.stop_swarm("coord-1", "swarm-1", approval)
        self.assertEqual(self.transport.stop_calls, 0)

    def test_stop_fails_closed_without_explicit_scope_bound_approval(self):
        with self.assertRaises(AdapterError):
            self.adapter.stop_swarm("coord-1", "swarm-1", {})
        self.assertEqual(self.transport.stop_calls, 0)

    def test_stop_accepts_explicit_approval_receipt_and_returns_bound_status(self):
        approval = self.signed_approval()
        result = self.adapter.stop_swarm("coord-1", "swarm-1", approval)
        self.assertEqual(result["status"], "stop_requested")
        self.assertEqual(self.transport.stop_calls, 1)

    def test_stop_rejects_unverified_receipt(self):
        approval = self.signed_approval()
        approval["signature"] = "00" * 32
        with self.assertRaises(AdapterError):
            self.adapter.stop_swarm("coord-1", "swarm-1", approval)
        self.assertEqual(self.transport.stop_calls, 0)

    def test_stop_rejects_approval_for_different_swarm(self):
        approval = self.signed_approval(swarm_id="other")
        with self.assertRaises(AdapterError):
            self.adapter.stop_swarm("coord-1", "swarm-1", approval)
        self.assertEqual(self.transport.stop_calls, 0)

    def test_report_is_untrusted_diagnostic_not_evidence(self):
        result = self.adapter.get_report("coord-1", "swarm-1", "worker-1")
        self.assertFalse(result["trusted_evidence"])

    def test_report_rejects_mismatched_worker_binding(self):
        class WrongWorker(FakeJCodeV112):
            def get_report(self, request):
                return {**request, "worker_session_id": "different", "status": "completed", "summary": "ok"}
        adapter = JCodeHarnessAdapter(WrongWorker(), self.outbox)
        with self.assertRaises(AdapterError):
            adapter.get_report("coord-1", "swarm-1", "worker-1")

    def test_list_members_returns_typed_informational_snapshot(self):
        result = self.adapter.list_members("coord-1", "swarm-1")
        self.assertEqual(result["members"][0]["worker_session_id"], "worker-1")
        self.assertTrue(result["informational_only"])

    def test_list_members_rejects_wrong_swarm_binding(self):
        class WrongSwarm(FakeJCodeV112):
            def list_members(self, request):
                return {"coordinator_session_id": request["coordinator_session_id"],
                        "swarm_id": "another-swarm", "members": []}
        adapter = JCodeHarnessAdapter(WrongSwarm(), self.outbox)
        with self.assertRaises(AdapterError):
            adapter.list_members("coord-1", "swarm-1")

    def test_list_members_rejects_duplicate_session_ids(self):
        class Duplicate(FakeJCodeV112):
            def list_members(self, request):
                member = {"worker_session_id": "worker-1", "status": "running"}
                return {"coordinator_session_id": request["coordinator_session_id"],
                        "swarm_id": request["swarm_id"], "members": [member, member]}
        adapter = JCodeHarnessAdapter(Duplicate(), self.outbox)
        with self.assertRaises(AdapterError):
            adapter.list_members("coord-1", "swarm-1")

    def test_spawn_persists_exact_server_session_and_is_idempotent(self):
        first = self.adapter.spawn("coord-1", "task-1-attempt-1-worker-1", self.request)
        second = self.adapter.spawn("coord-1", "task-1-attempt-1-worker-1", self.request)
        self.assertEqual(first["worker_session_id"], "jcode-session-1")
        self.assertEqual(second["worker_session_id"], first["worker_session_id"])
        self.assertEqual(self.transport.spawn_calls, 1)
        self.assertEqual(self.outbox.get("coord-1", "task-1-attempt-1-worker-1")["status"], "DISPATCHED")

    def test_crash_after_remote_spawn_recovers_without_duplicate(self):
        self.transport.crash_after_remote_spawn = True
        with self.assertRaises(ConnectionError):
            self.adapter.spawn("coord-1", "worker-key", self.request)
        row = self.outbox.get("coord-1", "worker-key")
        self.assertEqual(row["status"], "INTENT")
        self.outbox.close()

        self.outbox = SpawnOutbox(self.path)
        self.adapter = JCodeHarnessAdapter(self.transport, self.outbox)
        recovered = self.adapter.spawn("coord-1", "worker-key", self.request)
        self.assertEqual(recovered["worker_session_id"], "jcode-session-1")
        self.assertEqual(self.transport.spawn_calls, 1)
        self.assertEqual(self.outbox.get("coord-1", "worker-key")["status"], "DISPATCHED")

    def test_same_key_changed_request_fails_closed(self):
        self.adapter.spawn("coord-1", "stable-key", self.request)
        changed = dict(self.request, initial_message="different work")
        with self.assertRaises(IdempotencyConflict):
            self.adapter.spawn("coord-1", "stable-key", changed)
        self.assertEqual(self.transport.spawn_calls, 1)

    def test_idempotency_key_is_scoped_to_coordinator(self):
        self.adapter.spawn("coord-1", "same-key", self.request)
        self.adapter.spawn("coord-2", "same-key", self.request)
        self.assertEqual(self.transport.spawn_calls, 2)
        self.assertNotEqual(
            self.outbox.get("coord-1", "same-key")["worker_session_id"],
            self.outbox.get("coord-2", "same-key")["worker_session_id"]
        )

    def test_missing_v112_capability_is_rejected(self):
        class OldServer(FakeJCodeV112):
            def hello(self):
                return {"api_version_major": 1, "api_version_minor": 11, "capabilities": []}
        with self.assertRaises(UnsupportedCapability):
            JCodeHarnessAdapter(OldServer(), self.outbox)



    def test_await_returns_typed_dependency_id_and_is_idempotent(self):
        request = {"session_ids":["jcode-session-1"],"target_status":["completed"],
                   "mode":"all","timeout_secs":30,"background":True}
        first = self.adapter.await_members("coord-1","await-key",request)
        second = self.adapter.await_members("coord-1","await-key",request)
        self.assertEqual(first["dependency_id"],"dependency-1")
        self.assertEqual(second["dependency_id"],first["dependency_id"])
        self.assertEqual(self.transport.await_calls,1)
        self.assertEqual(self.outbox.get_await("coord-1","await-key")["status"],"REGISTERED")

    def test_await_restart_reconciles_lost_response_without_duplicate(self):
        request = {"session_ids":["jcode-session-1"],"mode":"all","timeout_secs":30}
        self.transport.crash_after_remote_await = True
        with self.assertRaises(ConnectionError):
            self.adapter.await_members("coord-1","await-restart",request)
        self.assertEqual(self.outbox.get_await("coord-1","await-restart")["status"],"INTENT")
        self.outbox.close()
        self.outbox = SpawnOutbox(self.path)
        self.adapter = JCodeHarnessAdapter(self.transport,self.outbox)
        result = self.adapter.await_members("coord-1","await-restart",request)
        self.assertEqual(result["dependency_id"],"dependency-1")
        self.assertEqual(self.transport.await_calls,1)

    def test_await_key_cannot_be_reused_with_changed_request(self):
        request = {"session_ids":["session-a"],"mode":"all","timeout_secs":30}
        self.adapter.await_members("coord-1","await-stable",request)
        with self.assertRaises(IdempotencyConflict):
            self.adapter.await_members("coord-1","await-stable",
                                       dict(request,timeout_secs=60))
        self.assertEqual(self.transport.await_calls,1)

    def test_await_rejects_ambiguous_terminal_flags(self):
        class Ambiguous(FakeJCodeV112):
            def await_members(self, request):
                result = super().await_members(request)
                return dict(result,completed=True,timed_out=True)
        adapter = JCodeHarnessAdapter(Ambiguous(),self.outbox)
        with self.assertRaises(AdapterError):
            adapter.await_members("coord-1","ambiguous",{"session_ids":["s1"]})

    def test_response_with_wrong_request_digest_is_rejected(self):
        class WrongDigest(FakeJCodeV112):
            def spawn(self, request):
                result = super().spawn(request)
                return dict(result, request_digest="sha256:" + "0" * 64)
        adapter = JCodeHarnessAdapter(WrongDigest(), self.outbox)
        with self.assertRaises(AdapterError):
            adapter.spawn("coord-1", "wrong-digest", self.request)
        self.assertEqual(self.outbox.get("coord-1", "wrong-digest")["status"], "INTENT")

    def test_missing_session_id_is_rejected_and_intent_retained(self):
        class Malformed(FakeJCodeV112):
            def spawn(self, request):
                return {"idempotency_key": request["idempotency_key"],
                        "request_digest": request["request_digest"]}
        adapter = JCodeHarnessAdapter(Malformed(), self.outbox)
        with self.assertRaises(AdapterError):
            adapter.spawn("coord-1", "bad-response", self.request)
        self.assertEqual(self.outbox.get("coord-1", "bad-response")["status"], "INTENT")


    def test_spawn_network_failure_before_remote_commit_retries_once(self):
        self.transport.fail_before_spawn_once = True
        with self.assertRaises(ConnectionError):
            self.adapter.spawn("coord-1", "precommit-key", self.request)
        self.assertEqual(self.outbox.get("coord-1", "precommit-key")["status"], "INTENT")
        result = self.adapter.spawn("coord-1", "precommit-key", self.request)
        self.assertEqual(result["worker_session_id"], "jcode-session-1")
        self.assertEqual(self.transport.spawn_calls, 1)

    def test_two_processes_concurrently_retry_same_spawn_key(self):
        second_outbox = SpawnOutbox(self.path)
        second_adapter = JCodeHarnessAdapter(self.transport, second_outbox)
        self.transport.concurrent_find_barrier = threading.Barrier(2)
        results, errors = [], []
        def run(adapter):
            try:
                results.append(adapter.spawn("coord-1", "concurrent-key", self.request))
            except Exception as exc:
                errors.append(exc)
        threads = [threading.Thread(target=run, args=(adapter,)) for adapter in (self.adapter, second_adapter)]
        for thread in threads: thread.start()
        for thread in threads: thread.join(timeout=10)
        self.transport.concurrent_find_barrier = None
        second_outbox.close()
        self.assertFalse(any(thread.is_alive() for thread in threads))
        self.assertEqual(errors, [])
        self.assertEqual(len(results), 2)
        self.assertEqual(results[0]["worker_session_id"], results[1]["worker_session_id"])
        self.assertEqual(self.transport.spawn_calls, 1)

    def test_await_network_failure_before_remote_registration_retries_once(self):
        request = {"session_ids": ["worker-1"], "mode": "all", "timeout_secs": 15}
        self.transport.fail_before_await_once = True
        with self.assertRaises(ConnectionError):
            self.adapter.await_members("coord-1", "await-precommit", request)
        self.assertEqual(self.outbox.get_await("coord-1", "await-precommit")["status"], "INTENT")
        result = self.adapter.await_members("coord-1", "await-precommit", request)
        self.assertEqual(result["dependency_id"], "dependency-1")
        self.assertEqual(self.transport.await_calls, 1)

    def test_await_restart_after_remote_commit_reuses_dependency_id(self):
        request = {"session_ids": ["worker-1"], "mode": "all", "timeout_secs": 15}
        self.transport.crash_after_remote_await = True
        with self.assertRaises(ConnectionError):
            self.adapter.await_members("coord-1", "await-durable-restart", request)
        self.outbox.close()
        self.outbox = SpawnOutbox(self.path)
        self.adapter = JCodeHarnessAdapter(self.transport, self.outbox)
        result = self.adapter.await_members("coord-1", "await-durable-restart", request)
        self.assertEqual(result["dependency_id"], "dependency-1")
        self.assertEqual(self.transport.await_calls, 1)

    def test_spawn_survives_repeated_transient_network_failures(self):
        self.transport.spawn_failures_remaining = 3
        for _ in range(3):
            with self.assertRaises(ConnectionError):
                self.adapter.spawn("coord-1", "transient-key", self.request)
            self.assertEqual(self.outbox.get("coord-1", "transient-key")["status"], "INTENT")
        result = self.adapter.spawn("coord-1", "transient-key", self.request)
        self.assertEqual(result["worker_session_id"], "jcode-session-1")
        self.assertEqual(self.transport.spawn_calls, 1)

    def test_two_adapters_concurrently_register_same_await(self):
        second_outbox = SpawnOutbox(self.path)
        second_adapter = JCodeHarnessAdapter(self.transport, second_outbox)
        request = {"session_ids": ["worker-1"], "mode": "all", "timeout_secs": 30}
        self.transport.concurrent_await_find_barrier = threading.Barrier(2)
        results, errors = [], []
        def run(adapter):
            try:
                results.append(adapter.await_members("coord-1", "await-concurrent", request))
            except Exception as exc:
                errors.append(exc)
        threads = [threading.Thread(target=run, args=(adapter,)) for adapter in (self.adapter, second_adapter)]
        for thread in threads: thread.start()
        for thread in threads: thread.join(timeout=10)
        self.transport.concurrent_await_find_barrier = None
        second_outbox.close()
        self.assertFalse(any(thread.is_alive() for thread in threads))
        self.assertEqual(errors, [])
        self.assertEqual(len(results), 2)
        self.assertEqual(results[0]["dependency_id"], results[1]["dependency_id"])
        self.assertEqual(self.transport.await_calls, 1)

if __name__ == "__main__":
    unittest.main()
