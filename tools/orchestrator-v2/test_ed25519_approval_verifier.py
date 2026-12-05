"""Optional Ed25519 verifier tests, including the adapter stop authorization boundary."""
import importlib.util
import tempfile
import threading
import unittest
from pathlib import Path

NACL_AVAILABLE = importlib.util.find_spec("nacl") is not None
if NACL_AVAILABLE:
    from nacl.signing import SigningKey, VerifyKey
    from ed25519_approval_verifier import (
        Ed25519ApprovalVerifier, canonical_payload,
    )



@unittest.skipUnless(NACL_AVAILABLE, "install optional PyNaCl extra to run Ed25519 tests")
class Ed25519ApprovalVerifierTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.db = str(Path(self.temp.name) / "replay.sqlite")
        self.now = 1_800_000_000
        self.signing_key = SigningKey.generate()
        self.public_key = bytes(self.signing_key.verify_key)
        self.verifier = self.make_verifier()

    def tearDown(self):
        self.verifier.close()
        self.temp.cleanup()

    def make_verifier(self):
        return Ed25519ApprovalVerifier(
            {"trusted-issuer": {"key-1": self.public_key}},
            expected_issuer="trusted-issuer",
            expected_audience="sach-troi-orchestrator",
            replay_db_path=self.db,
            clock=lambda: self.now,
        )

    def payload(self, **changes):
        value = {
            "iss": "trusted-issuer", "aud": "sach-troi-orchestrator",
            "kid": "key-1", "jti": "jti-001", "approval_id": "approval-001",
            "action": "stop", "coordinator_session_id": "coord-1",
            "swarm_id": "swarm-1", "iat": self.now - 1, "exp": self.now + 120,
        }
        value.update(changes)
        return value

    def receipt(self, payload=None):
        payload = payload or self.payload()
        signature = self.signing_key.sign(canonical_payload(payload)).signature
        return {"alg": "Ed25519", "payload": payload, "signature": signature.hex()}

    @property
    def scope(self):
        return {
            "action": "stop",
            "coordinator_session_id": "coord-1",
            "swarm_id": "swarm-1",
        }

    def test_valid_receipt_accepted_once(self):
        self.assertTrue(self.verifier.verify(self.receipt(), self.scope))
        self.assertFalse(self.verifier(self.receipt(), self.scope))

    def test_rfc8032_ed25519_test_vector_1(self):
        public_key = bytes.fromhex(
            "d75a980182b10ab7d54bfed3c964073a0ee172f3daa62325af021a68f707511a"
        )
        signature = bytes.fromhex(
            "e5564300c360ac729086e2cc806e828a84877f1eb8e5d974d873e06522490155"
            "5fb8821590a33bacc61e39701cf9b46bd25bf5f0595bbe24655141438e7a100b"
        )
        self.assertEqual(VerifyKey(public_key).verify(b"", signature), b"")

    def test_ed25519_verifier_injected_into_adapter_stop_boundary(self):
        from jcode_harness_adapter import JCodeHarnessAdapter, SpawnOutbox

        class StopTransport:
            def __init__(self):
                self.stop_calls = 0
            def hello(self):
                return {"api_version_major": 1, "api_version_minor": 12,
                        "capabilities": ["swarm_control_v1"]}
            def stop(self, request):
                self.stop_calls += 1
                return {"coordinator_session_id": request["coordinator_session_id"],
                        "swarm_id": request["swarm_id"], "status": "stop_requested"}

        transport = StopTransport()
        outbox = SpawnOutbox(str(Path(self.temp.name) / "adapter.sqlite"))
        adapter = JCodeHarnessAdapter(transport, outbox, approval_verifier=self.verifier)
        try:
            result = adapter.stop_swarm("coord-1", "swarm-1", self.receipt())
            self.assertEqual(result["status"], "stop_requested")
            self.assertEqual(transport.stop_calls, 1)
        finally:
            outbox.close()

    def test_invalid_ed25519_receipt_never_dispatches_adapter_stop(self):
        from jcode_harness_adapter import AdapterError, JCodeHarnessAdapter, SpawnOutbox

        class StopTransport:
            def __init__(self):
                self.stop_calls = 0
            def hello(self):
                return {"api_version_major": 1, "api_version_minor": 12,
                        "capabilities": ["swarm_control_v1"]}
            def stop(self, request):
                self.stop_calls += 1
                return {"coordinator_session_id": request["coordinator_session_id"],
                        "swarm_id": request["swarm_id"], "status": "stop_requested"}

        transport = StopTransport()
        outbox = SpawnOutbox(str(Path(self.temp.name) / "adapter-invalid.sqlite"))
        adapter = JCodeHarnessAdapter(transport, outbox, approval_verifier=self.verifier)
        try:
            receipt = self.receipt()
            receipt["signature"] = "00" * 64
            with self.assertRaises(AdapterError):
                adapter.stop_swarm("coord-1", "swarm-1", receipt)
            self.assertEqual(transport.stop_calls, 0)
        finally:
            outbox.close()

    def test_signature_and_payload_mutation_rejected(self):
        receipt = self.receipt()
        receipt["signature"] = "00" * 64
        self.assertFalse(self.verifier(receipt, self.scope))
        mutated = self.receipt()
        mutated["payload"]["swarm_id"] = "other"
        self.assertFalse(self.verifier(mutated, self.scope))

    def test_scope_issuer_audience_and_time_rejected(self):
        self.assertFalse(self.verifier(self.receipt(), {
            **self.scope, "swarm_id": "other"
        }))
        self.assertFalse(self.verifier(self.receipt(self.payload(aud="other")), self.scope))
        self.assertFalse(self.verifier(self.receipt(self.payload(iss="other")), self.scope))
        self.assertFalse(self.verifier(self.receipt(self.payload(exp=self.now - 1)), self.scope))
        self.assertFalse(self.verifier(self.receipt(self.payload(iat=self.now + 60)), self.scope))

    def test_replay_persists_after_verifier_restart(self):
        self.assertTrue(self.verifier(self.receipt(), self.scope))
        self.verifier.close()
        self.verifier = self.make_verifier()
        self.assertFalse(self.verifier(self.receipt(), self.scope))

    def test_concurrent_replay_has_exactly_one_winner(self):
        self.verifier.close()
        verifiers = [self.make_verifier(), self.make_verifier()]
        receipt = self.receipt()
        barrier = threading.Barrier(2)
        results = []
        def attempt(verifier):
            barrier.wait()
            results.append(verifier(receipt, self.scope))
        threads = [threading.Thread(target=attempt, args=(v,)) for v in verifiers]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join()
        for verifier in verifiers:
            verifier.close()
        self.verifier = self.make_verifier()
        self.assertEqual(sorted(results), [False, True])


if __name__ == "__main__":
    unittest.main()
