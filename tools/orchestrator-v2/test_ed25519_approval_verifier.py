"""Tests for the optional Ed25519 verifier (install its requirements file)."""
import importlib.util
import tempfile
import threading
import unittest
from pathlib import Path

NACL_AVAILABLE = importlib.util.find_spec("nacl") is not None
if NACL_AVAILABLE:
    from nacl.signing import SigningKey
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
            "action": "stop_swarm", "coordinator_session_id": "coord-1",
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
            "action": "stop_swarm",
            "coordinator_session_id": "coord-1",
            "swarm_id": "swarm-1",
        }

    def test_valid_receipt_accepted_once(self):
        self.assertTrue(self.verifier.verify(self.receipt(), self.scope))
        self.assertFalse(self.verifier(self.receipt(), self.scope))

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
