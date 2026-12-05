import unittest

from independent_verifier import IndependentVerifier, VerificationError, digest


class IndependentVerifierContractTests(unittest.TestCase):
    def setUp(self):
        self.nonces = set()
        self.resources = {"doc-1": "v7"}
        self.verifier = IndependentVerifier(
            verifier_id="verifier-test-1", issuer="sach-troi", audience="orchestrator-v2",
            signature_verifier=lambda envelope, payload, trust: envelope["signature"].get("value") == "valid",
            trust_snapshot_verifier=lambda trust: trust.get("authenticated") is True,
            policy_verifier=lambda policy, trust: policy.get("signature_valid") is True,
            worker_identity_resolver=lambda worker_id, session_id, request: session_id == "session-" + worker_id,
            resource_resolver=lambda resource_id: self.resources.get(resource_id),
            nonce_reserver=self.reserve_nonce,
            decision_signer=lambda payload: {"algorithm": "TEST-ONLY", "key_id": "test-signer", "value": "signed-test"},
            max_request_age=300, clock_skew=5)
        self.payloads = [{"report": "worker-a"}, {"report": "worker-b"}]
        self.evidence = [
            {"envelope": self.envelope("ev-a", "worker-a", self.payloads[0]), "payload": self.payloads[0]},
            {"envelope": self.envelope("ev-b", "worker-b", self.payloads[1]), "payload": self.payloads[1]},
        ]
        self.request = {
            "issuer": "sach-troi", "audience": "orchestrator-v2",
            "project_id": "p1", "task_id": "t1", "attempt_id": "a1",
            "plan_hash": "sha256:plan", "criteria_digest": "sha256:criteria",
            "policy_digest": "sha256:policy", "nonce": "nonce-001",
            "issued_at": 1000, "expires_at": 1100,
            "capabilities": ["repo.read"],
            "resources": [{"resource_id": "doc-1", "version": "v7"}],
            "evidence_refs": [
                {"evidence_id": "ev-a", "artifact_digest": digest(self.payloads[0])},
                {"evidence_id": "ev-b", "artifact_digest": digest(self.payloads[1])},
            ],
            "required_worker_ids": ["worker-a", "worker-b"],
            "execution_policy": "ANY_ACCEPTED", "quorum_required": None}
        self.policy = {
            "decision": "ALLOW", "signature_valid": True, "plan_hash": "sha256:plan", "policy_digest": "sha256:policy",
            "project_id": "p1", "task_id": "t1", "attempt_id": "a1",
            "capabilities": ["repo.read"], "resources": [{"resource_id": "doc-1", "version": "v7"}],
            "execution_policy": "ANY_ACCEPTED", "quorum_required": None}
        self.trust = {
            "authenticated": True, "issuer": "sach-troi", "audience": "orchestrator-v2",
            "sequence": 4, "issued_at": 900, "expires_at": 1200, "max_age": 500,
            "revoked_key_ids": []}

    def reserve_nonce(self, issuer, nonce, request_digest):
        key = (issuer, nonce)
        if key in self.nonces:
            return False
        self.nonces.add(key)
        return True

    def envelope(self, evidence_id, worker_id, payload):
        return {
            "evidence_id": evidence_id, "project_id": "p1", "task_id": "t1",
            "attempt_id": "a1", "worker_id": worker_id,
            "worker_session_id": "session-" + worker_id,
            "signature": {"algorithm": "TEST-ONLY", "key_id": "worker-key", "value": "valid"}}

    def evaluate(self, request, evidence):
        return {
            "criterion_ids": ["c1", "c2"],
            "worker_results": [
                {"worker_id": "worker-a", "criteria_results": [
                    {"criterion_id": "c1", "outcome": "PASS"},
                    {"criterion_id": "c2", "outcome": "PASS"}]},
                {"worker_id": "worker-b", "criteria_results": [
                    {"criterion_id": "c1", "outcome": "FAIL"},
                    {"criterion_id": "c2", "outcome": "PASS"}]}]}

    def run_verify(self, **kwargs):
        return self.verifier.verify(self.request, self.evidence, self.policy, self.trust,
                                    self.evaluate, now=1000, **kwargs)

    def test_valid_bundle_returns_signed_bound_accept_decision(self):
        result = self.run_verify()
        self.assertEqual(result["payload"]["decision"], "ACCEPTED")
        self.assertEqual(result["payload"]["passed_worker_ids"], ["worker-a"])
        self.assertEqual(result["payload"]["task_id"], "t1")
        self.assertEqual(result["signature"]["key_id"], "test-signer")

    def test_cross_worker_partial_criteria_cannot_be_combined(self):
        def split_evaluator(request, evidence):
            return {"criterion_ids": ["c1", "c2"], "worker_results": [
                {"worker_id": "worker-a", "criteria_results": [
                    {"criterion_id": "c1", "outcome": "PASS"}, {"criterion_id": "c2", "outcome": "FAIL"}]},
                {"worker_id": "worker-b", "criteria_results": [
                    {"criterion_id": "c1", "outcome": "FAIL"}, {"criterion_id": "c2", "outcome": "PASS"}]}]}
        result = self.verifier.verify(self.request, self.evidence, self.policy, self.trust,
                                      split_evaluator, now=1000)
        self.assertEqual(result["payload"]["decision"], "REJECTED")

    def test_replay_is_rejected(self):
        self.run_verify()
        with self.assertRaisesRegex(VerificationError, "replay"):
            self.run_verify()

    def test_artifact_tampering_is_rejected(self):
        self.evidence[0]["payload"] = {"report": "tampered"}
        with self.assertRaisesRegex(VerificationError, "digest mismatch"):
            self.run_verify()

    def test_wrong_attempt_binding_is_rejected(self):
        self.evidence[0]["envelope"]["attempt_id"] = "other-attempt"
        with self.assertRaisesRegex(VerificationError, "binding mismatch"):
            self.run_verify()

    def test_invalid_worker_signature_is_rejected(self):
        self.evidence[1]["envelope"]["signature"]["value"] = "forged"
        with self.assertRaisesRegex(VerificationError, "signature"):
            self.run_verify()

    def test_revoked_worker_key_is_rejected(self):
        self.trust["revoked_key_ids"] = ["worker-key"]
        with self.assertRaisesRegex(VerificationError, "revoked"):
            self.run_verify()

    def test_stale_trust_snapshot_is_rejected(self):
        self.trust["max_age"] = 20
        with self.assertRaisesRegex(VerificationError, "stale"):
            self.run_verify()

    def test_resource_version_drift_is_rejected(self):
        self.resources["doc-1"] = "v8"
        with self.assertRaisesRegex(VerificationError, "version changed"):
            self.run_verify()

    def test_policy_capability_widening_is_rejected(self):
        self.policy["capabilities"] = ["repo.read", "repo.write"]
        with self.assertRaisesRegex(VerificationError, "capability set"):
            self.run_verify()

    def test_expired_request_is_rejected(self):
        self.request["issued_at"] = 800
        self.request["expires_at"] = 900
        with self.assertRaisesRegex(VerificationError, "expired"):
            self.run_verify()

    def test_wrong_audience_is_rejected(self):
        self.request["audience"] = "another-service"
        with self.assertRaisesRegex(VerificationError, "audience"):
            self.run_verify()

    def test_unauthenticated_trust_snapshot_is_rejected(self):
        self.trust["authenticated"] = False
        with self.assertRaisesRegex(VerificationError, "trust snapshot signature"):
            self.run_verify()

    def test_unsigned_policy_decision_is_rejected(self):
        self.policy["signature_valid"] = False
        with self.assertRaisesRegex(VerificationError, "policy decision signature"):
            self.run_verify()

    def test_unverified_worker_session_is_rejected(self):
        self.evidence[0]["envelope"]["worker_session_id"] = "spoofed-session"
        with self.assertRaisesRegex(VerificationError, "worker/session identity"):
            self.run_verify()

    def test_all_required_policy_rejects_one_failed_worker(self):
        self.request["execution_policy"] = "ALL_REQUIRED"
        self.policy["execution_policy"] = "ALL_REQUIRED"
        result = self.run_verify()
        self.assertEqual(result["payload"]["decision"], "REJECTED")

    def test_quorum_policy_counts_distinct_workers(self):
        self.request["execution_policy"] = "QUORUM"
        self.request["quorum_required"] = 2
        self.policy["execution_policy"] = "QUORUM"
        self.policy["quorum_required"] = 2
        result = self.run_verify()
        self.assertEqual(result["payload"]["decision"], "INCOMPLETE")

    def test_evidence_from_unrequested_worker_is_rejected(self):
        self.evidence[0]["envelope"]["worker_id"] = "intruder"
        with self.assertRaisesRegex(VerificationError, "outside required worker"):
            self.run_verify()


if __name__ == "__main__":
    unittest.main(verbosity=2)
