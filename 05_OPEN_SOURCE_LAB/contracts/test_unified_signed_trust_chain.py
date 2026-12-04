"""End-to-end synthetic Root -> Registry -> Policy -> Approval -> Gate tests."""
import base64
import copy
import json
import tempfile
import unittest
from pathlib import Path

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from permission_gate_prototype import canonical_plan_hash
from signed_policy_registry_trust import canonical_bytes, digest, verify_signed_policy_and_registry
from trust_root_snapshot_manager import TrustSnapshotManager
from unified_signed_trust_chain import verify_unified_trust_chain
from sqlite_safety_ledger import SQLiteSafetyLedger
from signed_approval_v2_ledger_adapter import verify_and_record_signed_approval_v2

NOW = "2026-12-04T16:00:00Z"
AUD = "sach-troi.synthetic-coordinator"
ROOT_ISS = "sach-troi.synthetic-trust-root"
REG_ISS = "sach-troi.synthetic-registry-authority"
POL_ISS = "sach-troi.synthetic-policy-authority"
APP_ISS = "sach-troi.synthetic-approval-authority"


def b64(value):
    return base64.urlsafe_b64encode(value).rstrip(b"=").decode("ascii")


def raw_public(key):
    return b64(key.public_key().public_bytes(
        encoding=serialization.Encoding.Raw,
        format=serialization.PublicFormat.Raw))


def make_jws(key, header, claims):
    h, p = b64(canonical_bytes(header)), b64(canonical_bytes(claims))
    return h + "." + p + "." + b64(key.sign((h + "." + p).encode("ascii")))


def make_root_snapshot(root_key, payload, sequence=1):
    claims = {
        "schemaVersion": 1, "issuer": ROOT_ISS, "audience": AUD,
        "snapshotId": "trust-snapshot-" + str(sequence), "sequence": sequence,
        "issuedAt": NOW, "notBefore": NOW, "expiresAt": "2026-12-06T00:00:00Z",
        "payload": payload, "payloadDigest": digest(payload),
    }
    return make_jws(root_key, {
        "alg": "EdDSA", "kid": "bootstrap-root-v1",
        "typ": "sach-troi-trust-snapshot+jws", "v": 1,
    }, claims)


def make_artifact(key, kind, kid, issuer, payload, artifact_id, sequence=1):
    typ = ("sach-troi-registry+jws" if kind == "registry" else
           "sach-troi-policy-decision+jws")
    claims = {
        "schemaVersion": 1, "issuer": issuer, "audience": AUD,
        "artifactId": artifact_id, "issuedAt": NOW, "notBefore": NOW,
        "expiresAt": "2026-12-05T16:00:00Z", "sequence": sequence,
        "payload": payload, "payloadDigest": digest(payload),
    }
    return make_jws(key, {"alg": "EdDSA", "kid": kid, "typ": typ, "v": 1}, claims)


def fixtures():
    task = {
        "schemaVersion": 1, "taskId": "task_chain_0001", "createdAt": NOW,
        "requestedBy": {"subjectId": "synthetic-user", "channel": "human"},
        "goal": "Read synthetic fixture", "requestedCapabilities": ["fixture.read"],
        "resources": [{"resourceId": "fixture-001", "scope": "metadata-read"}],
        "risk": "low",
    }
    plan = {
        "schemaVersion": 1, "taskId": task["taskId"], "planId": "plan_chain_0001",
        "createdAt": NOW, "steps": [{
            "stepId": "step_0001", "operation": "fixture.read",
            "capability": "fixture.read", "resourceId": "fixture-001",
            "inputDigest": "sha256:" + "a" * 64,
        }],
    }
    plan["planHash"] = canonical_plan_hash(plan)
    approval = {
        "schemaVersion": 1, "approvalId": "approval_chain_0001",
        "taskId": task["taskId"], "planHash": plan["planHash"],
        "capabilities": ["fixture.read"],
        "resources": [{"resourceId": "fixture-001", "scope": "metadata-read"}],
        "approverId": "synthetic-approver", "approvedAt": NOW,
        "expiresAt": "2026-12-05T16:00:00Z",
        "nonce": "synthetic-nonce-chain-0001",
    }
    registry = {
        "registryVersion": "registry-v1",
        "capabilities": [{
            "capability": "fixture.read", "status": "active",
            "allowedOperations": ["fixture.read"],
            "allowedScopes": ["metadata-read"],
            "evidenceExpiresAt": "2026-12-06T00:00:00Z",
        }],
    }
    bundle = {"policyVersion": "policy-v1",
              "rules": {"default": "deny", "highRisk": "review"}}
    return task, plan, approval, registry, bundle


class UnifiedSignedTrustChainTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Ed25519PrivateKey.generate()
        self.registry_key = Ed25519PrivateKey.generate()
        self.policy_key = Ed25519PrivateKey.generate()
        self.approval_key = Ed25519PrivateKey.generate()
        self.task, self.plan, self.approval, self.registry, self.bundle = fixtures()
        payload = {
            "trustVersion": "trust-v1",
            "keys": [
                {"keyId": "registry-k1", "purpose": "registry-signing",
                 "status": "active", "publicKey": raw_public(self.registry_key),
                 "notBefore": "2026-01-01T00:00:00Z",
                 "signingNotAfter": "2027-01-01T00:00:00Z",
                 "notAfter": "2027-02-01T00:00:00Z"},
                {"keyId": "policy-k1", "purpose": "policy-signing",
                 "status": "active", "publicKey": raw_public(self.policy_key),
                 "notBefore": "2026-01-01T00:00:00Z",
                 "signingNotAfter": "2027-01-01T00:00:00Z",
                 "notAfter": "2027-02-01T00:00:00Z"},
                {"keyId": "approval-k1", "purpose": "approval-signing",
                 "status": "active", "publicKey": raw_public(self.approval_key),
                 "notBefore": "2026-01-01T00:00:00Z",
                 "signingNotAfter": "2027-01-01T00:00:00Z",
                 "notAfter": "2027-02-01T00:00:00Z"},
            ],
            "revokedKeyIds": [], "revokedArtifactIds": [],
        }
        self.manager = TrustSnapshotManager(
            Path(self.temp.name) / "chain.sqlite",
            pinned_root_key_id="bootstrap-root-v1",
            pinned_root_public_key=raw_public(self.root),
            expected_issuer=ROOT_ISS, expected_audience=AUD,
        )
        self.assertTrue(self.manager.install(make_root_snapshot(self.root, payload), NOW)["accepted"])
        self.registry_token = make_artifact(
            self.registry_key, "registry", "registry-k1", REG_ISS,
            self.registry, "registry-snapshot-chain-1", 7)
        policy_payload = {
            "decisionId": "decision_chain_0001", "taskId": self.task["taskId"],
            "planHash": self.plan["planHash"], "decision": "allow",
            "policyVersion": "policy-v1", "policyBundleDigest": digest(self.bundle),
            "registrySnapshotDigest": digest(self.registry),
            "allowedCapabilities": ["fixture.read"], "deniedCapabilities": [],
            "reasonCodes": [], "evaluatedAt": NOW,
        }
        self.policy_payload_digest = digest(policy_payload)
        self.policy_token = make_artifact(
            self.policy_key, "policy", "policy-k1", POL_ISS,
            policy_payload, "policy-decision-chain-1")
        self.approval.update({
            "schemaVersion": 2,
            "policyDecisionId": policy_payload["decisionId"],
            "policyDecisionDigest": self.policy_payload_digest,
        })
        approval_claims = {
            "schemaVersion": 2, "issuer": APP_ISS, "audience": AUD,
            "approvalId": self.approval["approvalId"],
            "approverId": self.approval["approverId"],
            "taskId": self.approval["taskId"], "planHash": self.approval["planHash"],
            "capabilities": self.approval["capabilities"],
            "resources": self.approval["resources"],
            "issuedAt": NOW, "notBefore": NOW,
            "expiresAt": self.approval["expiresAt"], "nonce": self.approval["nonce"],
            "policyDecisionId": self.approval["policyDecisionId"],
            "policyDecisionDigest": self.approval["policyDecisionDigest"],
        }
        self.approval_token = make_jws(self.approval_key, {
            "alg": "EdDSA", "kid": "approval-k1",
            "typ": "sach-troi-approval-v2+jws", "v": 2,
        }, approval_claims)
        self.nonces = set()

    def verify(self, **changes):
        args = {
            "manager": self.manager, "registry_token": self.registry_token,
            "policy_token": self.policy_token, "approval_token": self.approval_token,
            "approval": self.approval, "task": self.task, "plan": self.plan,
            "policy_bundle": self.bundle, "now": NOW,
            "registry_issuer": REG_ISS, "policy_issuer": POL_ISS,
            "approval_issuer": APP_ISS, "audience": AUD,
            "identity_verifier": lambda approver, approval_id, nonce: approver == "synthetic-approver",
            "reserve_nonce": lambda approval_id, nonce: (
                False if nonce in self.nonces else not self.nonces.add(nonce)),
            "minimum_registry_sequence": 7,
        }
        args.update(changes)
        return verify_unified_trust_chain(**args)

    def test_complete_root_to_gate_chain_passes(self):
        result = self.verify()
        self.assertTrue(result["valid"], result)
        self.assertEqual(result["reasonCode"], "ROOT_REGISTRY_POLICY_APPROVAL_GATE_VERIFIED")
        self.assertEqual(result["execution"], "NOT_PERFORMED")
        self.assertEqual(set(result["verifiedKeyIds"]), {"registry", "policy", "approval"})

    def test_policy_decision_id_is_cryptographically_bound(self):
        changed = copy.deepcopy(self.approval)
        changed["policyDecisionId"] = "decision_substituted_0002"
        result = self.verify(approval=changed)
        self.assertFalse(result["valid"])
        self.assertIn("POLICY_DECISION_ID_MISMATCH", result["reasonCode"])

    def test_policy_decision_digest_is_cryptographically_bound(self):
        changed = copy.deepcopy(self.approval)
        changed["policyDecisionDigest"] = "sha256:" + "f" * 64
        result = self.verify(approval=changed)
        self.assertFalse(result["valid"])
        self.assertIn("POLICY_DECISION_DIGEST_MISMATCH", result["reasonCode"])

    def test_approval_token_cannot_be_replayed_against_replacement_policy(self):
        replacement_payload = {
            "decisionId": "decision_replacement_0002",
            "taskId": self.task["taskId"], "planHash": self.plan["planHash"],
            "decision": "allow", "policyVersion": "policy-v1",
            "policyBundleDigest": digest(self.bundle),
            "registrySnapshotDigest": digest(self.registry),
            "allowedCapabilities": ["fixture.read"], "deniedCapabilities": [],
            "reasonCodes": [], "evaluatedAt": NOW,
        }
        replacement = make_artifact(
            self.policy_key, "policy", "policy-k1", POL_ISS,
            replacement_payload, "policy-decision-replacement-2")
        result = self.verify(policy_token=replacement)
        self.assertFalse(result["valid"])
        self.assertIn("POLICY_DECISION_ID_MISMATCH", result["reasonCode"])

    def test_registry_key_cannot_be_reused_for_policy_role(self):
        payload = self.manager.current(NOW)["payload"]
        payload["keys"][1]["publicKey"] = payload["keys"][0]["publicKey"]
        token = make_root_snapshot(self.root, payload, 2)
        installed = self.manager.install(token, NOW)
        self.assertFalse(installed["accepted"])
        self.assertEqual(installed["reasonCode"], "DUPLICATE_TRUST_PUBLIC_KEY")

    def test_revoked_policy_artifact_fails_before_policy_verification(self):
        payload = self.manager.current(NOW)["payload"]
        payload["revokedArtifactIds"] = ["policy-decision-chain-1"]
        self.assertTrue(self.manager.install(make_root_snapshot(self.root, payload, 2), NOW)["accepted"])
        result = self.verify()
        self.assertFalse(result["valid"])
        self.assertIn("TRUST_CHAIN_TRUST_ARTIFACT_REVOKED", result["reasonCode"])

    def test_root_snapshot_revokes_signed_approval(self):
        payload = self.manager.current(NOW)["payload"]
        payload["revokedArtifactIds"] = ["approval_chain_0001"]
        self.assertTrue(self.manager.install(make_root_snapshot(self.root, payload, 2), NOW)["accepted"])
        result = self.verify()
        self.assertFalse(result["valid"])
        self.assertEqual(result["reasonCode"], "TRUST_CHAIN_TRUST_ARTIFACT_REVOKED")

    def _install_revocation_and_reopen(self, *, revoked_keys=None, revoked_artifacts=None):
        payload = copy.deepcopy(self.manager.current(NOW)["payload"])
        payload["revokedKeyIds"] = list(revoked_keys or [])
        payload["revokedArtifactIds"] = list(revoked_artifacts or [])
        token = make_root_snapshot(self.root, payload, sequence=2)
        installed = self.manager.install(token, NOW)
        self.assertTrue(installed["accepted"], installed)
        # Recreate the manager from the same file-backed database, simulating
        # a process restart rather than reusing in-memory object state.
        self.manager = TrustSnapshotManager(
            Path(self.temp.name) / "chain.sqlite",
            pinned_root_key_id="bootstrap-root-v1",
            pinned_root_public_key=raw_public(self.root),
            expected_issuer=ROOT_ISS, expected_audience=AUD,
        )
        self.assertEqual(self.manager.current(NOW)["sequence"], 2)

    def test_approval_revocation_survives_manager_restart(self):
        self._install_revocation_and_reopen(
            revoked_artifacts=["approval_chain_0001"])
        result = self.verify()
        self.assertFalse(result["valid"])
        self.assertEqual(result["reasonCode"], "TRUST_CHAIN_TRUST_ARTIFACT_REVOKED")

    def test_policy_revocation_survives_manager_restart(self):
        self._install_revocation_and_reopen(
            revoked_artifacts=["policy-decision-chain-1"])
        result = self.verify()
        self.assertFalse(result["valid"])
        self.assertEqual(result["reasonCode"], "TRUST_CHAIN_TRUST_ARTIFACT_REVOKED")

    def test_approval_signing_key_revocation_survives_manager_restart(self):
        self._install_revocation_and_reopen(revoked_keys=["approval-k1"])
        result = self.verify()
        self.assertFalse(result["valid"])
        self.assertEqual(result["reasonCode"], "TRUST_CHAIN_TRUST_KEY_REVOKED")

    def test_policy_signing_key_revocation_survives_manager_restart(self):
        self._install_revocation_and_reopen(revoked_keys=["policy-k1"])
        result = self.verify()
        self.assertFalse(result["valid"])
        self.assertEqual(result["reasonCode"], "TRUST_CHAIN_TRUST_KEY_REVOKED")

    def test_v2_approval_nonce_replay_is_rejected_after_ledger_reopen(self):
        from sqlite_safety_ledger import SQLiteSafetyLedger
        ledger_path = Path(self.temp.name) / "approval-v2-replay.sqlite"
        # The existing generic ledger stores the common approval binding and
        # nonce digest. The signed v2 verifier independently checks the
        # policyDecisionId and policyDecisionDigest before this callback.
        ledger_approval = {k: v for k, v in self.approval.items()
                           if k not in {"policyDecisionId", "policyDecisionDigest"}}
        ledger_approval["schemaVersion"] = 1
        first_ledger = SQLiteSafetyLedger(ledger_path)

        def reserve_first(approval_id, nonce):
            return (approval_id == self.approval["approvalId"]
                    and nonce == self.approval["nonce"]
                    and first_ledger.reserve_approval(ledger_approval, NOW))

        first = self.verify(reserve_nonce=reserve_first)
        self.assertTrue(first["valid"], first)

        # Reopen from disk; the second verifier call must not rely on the
        # original process's in-memory nonce set.
        reopened_ledger = SQLiteSafetyLedger(ledger_path)

        def reserve_after_restart(approval_id, nonce):
            return (approval_id == self.approval["approvalId"]
                    and nonce == self.approval["nonce"]
                    and reopened_ledger.reserve_approval(ledger_approval, NOW))

        replay = self.verify(reserve_nonce=reserve_after_restart)
        self.assertFalse(replay["valid"])
        self.assertEqual(
            replay["reasonCode"],
            "PERMISSION_GATE_NONCE_ALREADY_USED_OR_RESERVATION_FAILED",
        )
        self.assertEqual(len(reopened_ledger.list_events("approval")), 1)

    def test_wrong_root_signature_cannot_replace_snapshot(self):
        payload = self.manager.current(NOW)["payload"]
        attacker = Ed25519PrivateKey.generate()
        forged = make_root_snapshot(attacker, payload, 2)
        self.assertFalse(self.manager.install(forged, NOW)["accepted"])
        self.assertEqual(self.manager.current(NOW)["sequence"], 1)

    def test_missing_identity_adapter_fails_closed(self):
        result = self.verify(identity_verifier=None)
        self.assertEqual(result["reasonCode"], "IDENTITY_VERIFIER_UNAVAILABLE")

    def test_missing_nonce_adapter_fails_closed(self):
        result = self.verify(reserve_nonce=None)
        self.assertEqual(result["reasonCode"], "NONCE_RESERVATION_UNAVAILABLE")

    def test_nonce_replay_is_rejected(self):
        self.assertTrue(self.verify()["valid"])
        result = self.verify()
        self.assertFalse(result["valid"])
        self.assertEqual(result["reasonCode"], "PERMISSION_GATE_NONCE_ALREADY_USED_OR_RESERVATION_FAILED")

    def test_policy_signature_failure_fails_closed(self):
        attacker = Ed25519PrivateKey.generate()
        token = make_artifact(attacker, "policy", "policy-k1", POL_ISS,
                              {"not": "the signed decision"}, "forged-policy")
        result = self.verify(policy_token=token)
        self.assertFalse(result["valid"])

    def test_task_substitution_fails_closed(self):
        changed = copy.deepcopy(self.task)
        changed["taskId"] = "task_chain_0002"
        result = self.verify(task=changed)
        self.assertFalse(result["valid"])

    def test_approval_scope_expansion_fails_closed(self):
        changed = copy.deepcopy(self.approval)
        changed["resources"][0]["scope"] = "workspace-write"
        result = self.verify(approval=changed)
        self.assertFalse(result["valid"])

    def test_approval_signature_fails_closed(self):
        changed = self.approval_token[:-1] + ("A" if self.approval_token[-1] != "A" else "B")
        result = self.verify(approval_token=changed)
        self.assertFalse(result["valid"])

    def test_registry_sequence_floor_is_enforced(self):
        result = self.verify(minimum_registry_sequence=8)
        self.assertFalse(result["valid"])
        self.assertIn("REGISTRY_ROLLBACK", result["reasonCode"])

    def test_wrong_identity_is_rejected(self):
        result = self.verify(identity_verifier=lambda *_: False)
        self.assertEqual(result["reasonCode"], "PERMISSION_GATE_IDENTITY_NOT_VERIFIED")

    def test_wrong_approval_key_role_fails_closed(self):
        payload = self.manager.current(NOW)["payload"]
        payload["keys"][2]["purpose"] = "policy-signing"
        self.assertTrue(self.manager.install(make_root_snapshot(self.root, payload, 2), NOW)["accepted"])
        result = self.verify()
        self.assertIn("TRUST_KEY_PURPOSE_MISMATCH", result["reasonCode"])



    def test_signed_approval_v2_ledger_adapter_persists_policy_binding_and_replay(self):
        ledger = SQLiteSafetyLedger(Path(self.temp.name) / "approval-v2-ledger.sqlite3")
        args = {
            "manager": self.manager,
            "registry_token": self.registry_token,
            "policy_token": self.policy_token,
            "approval_token": self.approval_token,
            "approval": self.approval,
            "task": self.task,
            "plan": self.plan,
            "policy_bundle": self.bundle,
            "now": NOW,
            "registry_issuer": REG_ISS,
            "policy_issuer": POL_ISS,
            "approval_issuer": APP_ISS,
            "audience": AUD,
            "identity_verifier": lambda approver, approval_id, nonce: (
                approver == "synthetic-approver"
                and approval_id == self.approval["approvalId"]
                and nonce == self.approval["nonce"]
            ),
            "minimum_registry_sequence": 7,
        }
        first = verify_and_record_signed_approval_v2(ledger=ledger, **args)
        self.assertTrue(first["valid"], first)
        self.assertEqual(first["ledger"], "SQLITE_APPROVAL_V2_RECORDED")
        stored = ledger.get_approval(self.approval["approvalId"])
        self.assertEqual(stored["policy_decision_id"], self.approval["policyDecisionId"])
        self.assertEqual(stored["policy_decision_digest"], self.approval["policyDecisionDigest"])

        reopened = SQLiteSafetyLedger(Path(self.temp.name) / "approval-v2-ledger.sqlite3")
        replay = verify_and_record_signed_approval_v2(ledger=reopened, **args)
        self.assertFalse(replay["valid"])
        self.assertIn("NONCE_ALREADY_USED_OR_RESERVATION_FAILED", replay["reasonCode"])
        persisted = reopened.get_approval(self.approval["approvalId"])
        self.assertEqual(persisted["policy_decision_id"], self.approval["policyDecisionId"])
        self.assertEqual(persisted["policy_decision_digest"], self.approval["policyDecisionDigest"])
        self.assertEqual(len(reopened.list_events("approval")), 1)

    def test_signed_approval_v2_adapter_rejects_v1_before_ledger_write(self):
        ledger = SQLiteSafetyLedger(Path(self.temp.name) / "approval-v1-rejected.sqlite3")
        with self.assertRaises(ValueError):
            verify_and_record_signed_approval_v2(
                ledger=ledger, approval={"schemaVersion": 1}, now=NOW,
                manager=self.manager, registry_token=self.registry_token,
                policy_token=self.policy_token, approval_token=self.approval_token,
                task=self.task, plan=self.plan, policy_bundle=self.bundle,
                registry_issuer=REG_ISS, policy_issuer=POL_ISS,
                approval_issuer=APP_ISS, audience=AUD,
                identity_verifier=lambda *_: True,
            )
        self.assertEqual(ledger.list_events("approval"), [])

if __name__ == "__main__":
    unittest.main(verbosity=2)
