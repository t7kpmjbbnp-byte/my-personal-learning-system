import hashlib
import hmac
import json
import sqlite3
import tempfile
import threading
import unittest
from pathlib import Path

from approval_verifier import HmacApprovalVerifier, ApprovalVerificationError, canonical_payload


class ApprovalVerifierTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.path = str(Path(self.tmp.name) / "replay.sqlite")
        self.now = 1_800_000_000
        self.key = b"k" * 32
        self.verifier = HmacApprovalVerifier(
            {"trusted-issuer": {"key-2026": self.key}},
            expected_issuer="trusted-issuer",
            expected_audience="sach-troi-jcode-adapter",
            replay_db_path=self.path,
            clock=lambda: self.now,
        )
        self.scope = {
            "action": "stop",
            "coordinator_session_id": "coord-1",
            "swarm_id": "swarm-1",
        }

    def tearDown(self):
        self.verifier.close()
        self.tmp.cleanup()

    def receipt(self, **changes):
        payload = {
            "iss": "trusted-issuer",
            "aud": "sach-troi-jcode-adapter",
            "kid": "key-2026",
            "jti": "nonce-unique-1",
            "approval_id": "approval-42",
            "action": "stop",
            "coordinator_session_id": "coord-1",
            "swarm_id": "swarm-1",
            "iat": self.now,
            "exp": self.now + 120,
        }
        payload.update(changes)
        signature = hmac.new(self.key, canonical_payload(payload), hashlib.sha256).hexdigest()
        return {"alg": "HS256", "payload": payload, "signature": signature}

    def test_accepts_valid_scoped_receipt_once(self):
        self.assertTrue(self.verifier.verify(self.receipt(), self.scope))
        with self.assertRaises(ApprovalVerificationError):
            self.verifier.verify(self.receipt(), self.scope)

    def test_rejects_bad_signature(self):
        receipt = self.receipt()
        receipt["signature"] = "00" * 32
        with self.assertRaises(ApprovalVerificationError):
            self.verifier.verify(receipt, self.scope)

    def test_rejects_wrong_scope_even_if_signed(self):
        with self.assertRaises(ApprovalVerificationError):
            self.verifier.verify(self.receipt(swarm_id="other"), self.scope)

    def test_rejects_wrong_issuer_and_audience(self):
        with self.assertRaises(ApprovalVerificationError):
            self.verifier.verify(self.receipt(iss="attacker"), self.scope)
        with self.assertRaises(ApprovalVerificationError):
            self.verifier.verify(self.receipt(aud="other-service"), self.scope)

    def test_rejects_expired_future_and_excessive_lifetime(self):
        with self.assertRaises(ApprovalVerificationError):
            self.verifier.verify(self.receipt(exp=self.now - 1), self.scope)
        with self.assertRaises(ApprovalVerificationError):
            self.verifier.verify(self.receipt(iat=self.now + 60), self.scope)
        with self.assertRaises(ApprovalVerificationError):
            self.verifier.verify(self.receipt(exp=self.now + 301), self.scope)

    def test_rejects_unknown_key_and_weak_key(self):
        with self.assertRaises(ApprovalVerificationError):
            self.verifier.verify(self.receipt(kid="unknown"), self.scope)
        weak = HmacApprovalVerifier(
            {"trusted-issuer": {"weak": b"x" * 8}},
            expected_issuer="trusted-issuer",
            expected_audience="sach-troi-jcode-adapter",
            replay_db_path=str(Path(self.tmp.name) / "weak.sqlite"),
            clock=lambda: self.now,
        )
        try:
            with self.assertRaises(ApprovalVerificationError):
                weak.verify(self.receipt(kid="weak"), self.scope)
        finally:
            weak.close()

    def test_replay_ledger_survives_verifier_restart(self):
        receipt = self.receipt()
        self.assertTrue(self.verifier.verify(receipt, self.scope))
        self.verifier.close()
        self.verifier = HmacApprovalVerifier(
            {"trusted-issuer": {"key-2026": self.key}},
            expected_issuer="trusted-issuer",
            expected_audience="sach-troi-jcode-adapter",
            replay_db_path=self.path,
            clock=lambda: self.now,
        )
        with self.assertRaises(ApprovalVerificationError):
            self.verifier.verify(receipt, self.scope)

    def test_replay_store_failure_fails_closed_without_masking_error(self):
        self.verifier.db.close()
        self.assertFalse(self.verifier(self.receipt(), self.scope))
        # Re-open a harmless connection so tearDown can close the verifier.
        self.verifier.db = sqlite3.connect(":memory:")

    def test_keyring_is_snapshotted_at_construction(self):
        keys = {"trusted-issuer": {"key-2026": self.key}}
        verifier = HmacApprovalVerifier(
            keys,
            expected_issuer="trusted-issuer",
            expected_audience="sach-troi-jcode-adapter",
            replay_db_path=str(Path(self.tmp.name) / "snapshot.sqlite"),
            clock=lambda: self.now,
        )
        keys["trusted-issuer"]["key-2026"] = b"z" * 32
        try:
            self.assertTrue(verifier.verify(self.receipt(jti="snapshot-key"), self.scope))
        finally:
            verifier.close()

    def test_concurrent_replay_has_exactly_one_winner(self):
        receipt = self.receipt()
        second = HmacApprovalVerifier(
            {"trusted-issuer": {"key-2026": self.key}},
            expected_issuer="trusted-issuer",
            expected_audience="sach-troi-jcode-adapter",
            replay_db_path=self.path,
            clock=lambda: self.now,
        )
        results = []
        def run(verifier):
            try:
                results.append(verifier.verify(receipt, self.scope))
            except ApprovalVerificationError:
                results.append(False)
        threads = [
            threading.Thread(target=run, args=(self.verifier,)),
            threading.Thread(target=run, args=(second,)),
        ]
        try:
            for thread in threads: thread.start()
            for thread in threads: thread.join(timeout=5)
            self.assertFalse(any(thread.is_alive() for thread in threads))
            self.assertEqual(results.count(True), 1)
            self.assertEqual(results.count(False), 1)
        finally:
            second.close()


if __name__ == "__main__":
    unittest.main()
