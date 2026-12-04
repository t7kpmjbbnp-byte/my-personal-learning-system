"""Synthetic trust snapshot tests; ephemeral Ed25519 keys only."""
import base64, multiprocessing, tempfile, unittest
from pathlib import Path
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from trust_root_snapshot_manager import TrustSnapshotManager, canonical_bytes, digest, verify_root_signed_snapshot, validate_snapshot_payload

NOW="2026-12-04T16:00:00Z"
ISSUER="sach-troi.synthetic-root"
AUDIENCE="sach-troi.synthetic-coordinator"

def b64(value):
    return base64.urlsafe_b64encode(value).rstrip(b"=").decode()

def public_b64(key):
    return b64(key.public_key().public_bytes(encoding=serialization.Encoding.Raw,
                                             format=serialization.PublicFormat.Raw))

def make_snapshot(key,payload,sequence,snapshot_id=None,expires_at="2026-12-05T16:00:00Z"):
    header={"alg":"EdDSA","kid":"bootstrap-root-v1","typ":"sach-troi-trust-snapshot+jws","v":1}
    claims={"schemaVersion":1,"issuer":ISSUER,"audience":AUDIENCE,
            "snapshotId":snapshot_id or f"trust-snapshot-{sequence}","sequence":sequence,
            "issuedAt":NOW,"notBefore":NOW,"expiresAt":expires_at,
            "payload":payload,"payloadDigest":digest(payload)}
    h,p=b64(canonical_bytes(header)),b64(canonical_bytes(claims))
    return h+"."+p+"."+b64(key.sign((h+"."+p).encode("ascii")))

def sample_payload(registry_key,policy_key):
    def record(kid,purpose,key):
        return {"keyId":kid,"purpose":purpose,"status":"active","publicKey":public_b64(key),
                "notBefore":"2026-01-01T00:00:00Z","signingNotAfter":"2026-12-31T00:00:00Z",
                "notAfter":"2027-01-01T00:00:00Z"}
    return {"trustVersion":"trust-v1",
            "keys":[record("registry-key-v1","registry-signing",registry_key),
                    record("policy-key-v1","policy-signing",policy_key)],
            "revokedKeyIds":[],"revokedArtifactIds":[]}

def make_manager(path,root):
    return TrustSnapshotManager(path,pinned_root_key_id="bootstrap-root-v1",
        pinned_root_public_key=public_b64(root),expected_issuer=ISSUER,expected_audience=AUDIENCE)

def install_worker(args):
    path,root_public,token=args
    instance=TrustSnapshotManager(path,pinned_root_key_id="bootstrap-root-v1",
        pinned_root_public_key=root_public,expected_issuer=ISSUER,expected_audience=AUDIENCE)
    return instance.install(token,NOW)

class TrustRootSnapshotManagerTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.db=str(Path(self.temp.name)/"trust.sqlite")
        self.root=Ed25519PrivateKey.generate()
        self.registry=Ed25519PrivateKey.generate()
        self.policy=Ed25519PrivateKey.generate()
        self.payload=sample_payload(self.registry,self.policy)
        self.token1=make_snapshot(self.root,self.payload,1)
        self.store=make_manager(self.db,self.root)
    def tearDown(self): self.temp.cleanup()

    def test_root_signature_installs_snapshot(self):
        self.assertTrue(self.store.install(self.token1,NOW)["accepted"])
        self.assertEqual(self.store.current(NOW)["sequence"],1)

    def test_restart_preserves_snapshot_and_high_water_mark(self):
        self.store.install(self.token1,NOW)
        reopened=make_manager(self.db,self.root)
        self.assertEqual(reopened.current(NOW)["sequence"],1)
        self.assertEqual(reopened.history()[0]["snapshotId"],"trust-snapshot-1")

    def test_lower_sequence_rejected_after_restart(self):
        self.store.install(self.token1,NOW)
        token2=make_snapshot(self.root,self.payload,2)
        self.assertTrue(self.store.install(token2,NOW)["accepted"])
        reopened=make_manager(self.db,self.root)
        self.assertEqual(reopened.install(self.token1,NOW)["reasonCode"],"TRUST_SNAPSHOT_ROLLBACK")

    def test_same_sequence_same_digest_is_idempotent(self):
        self.store.install(self.token1,NOW)
        self.assertEqual(self.store.install(self.token1,NOW)["reasonCode"],"ALREADY_INSTALLED")

    def test_same_sequence_different_payload_conflicts(self):
        self.store.install(self.token1,NOW)
        changed=dict(self.payload,trustVersion="trust-v2")
        token=make_snapshot(self.root,changed,1,"conflicting-snapshot")
        self.assertEqual(self.store.install(token,NOW)["reasonCode"],"TRUST_SEQUENCE_CONFLICT")

    def test_wrong_root_key_rejected(self):
        wrong=Ed25519PrivateKey.generate()
        result=verify_root_signed_snapshot(self.token1,NOW,pinned_root_key_id="bootstrap-root-v1",
            pinned_root_public_key=public_b64(wrong),expected_issuer=ISSUER,expected_audience=AUDIENCE)
        self.assertEqual(result["reasonCode"],"ROOT_SIGNATURE_INVALID")

    def test_wrong_root_key_id_rejected(self):
        result=verify_root_signed_snapshot(self.token1,NOW,pinned_root_key_id="different-root",
            pinned_root_public_key=public_b64(self.root),expected_issuer=ISSUER,expected_audience=AUDIENCE)
        self.assertEqual(result["reasonCode"],"ROOT_HEADER_MISMATCH")

    def test_revoked_key_cannot_be_resolved(self):
        payload=dict(self.payload,revokedKeyIds=["registry-key-v1"])
        self.store.install(make_snapshot(self.root,payload,1),NOW)
        self.assertEqual(self.store.key_for("registry-key-v1","registry-signing",NOW,artifact_issued_at=NOW)["reasonCode"],
                         "TRUST_KEY_REVOKED")

    def test_duplicate_public_key_across_roles_is_rejected(self):
        payload = sample_payload(self.registry, self.policy)
        payload["keys"].append({**payload["keys"][0], "keyId": "policy-key-alias",
                                "purpose": "policy-signing"})
        result = validate_snapshot_payload(payload)
        self.assertEqual(result["reasonCode"], "DUPLICATE_TRUST_PUBLIC_KEY")

    def test_wrong_purpose_key_cannot_be_resolved(self):
        self.store.install(self.token1,NOW)
        self.assertEqual(self.store.key_for("registry-key-v1","policy-signing",NOW,artifact_issued_at=NOW)["reasonCode"],
                         "TRUST_KEY_PURPOSE_MISMATCH")

    def test_key_rotation_adds_new_version_and_retires_old(self):
        self.store.install(self.token1,NOW)
        next_registry=Ed25519PrivateKey.generate()
        rotated=sample_payload(self.registry,self.policy)
        rotated["trustVersion"]="trust-v2"
        rotated["keys"][0]["status"]="verify-only"
        rotated["keys"][0]["notAfter"]="2027-02-01T00:00:00Z"
        rotated["keys"].append({**rotated["keys"][0],"keyId":"registry-key-v2",
                                "publicKey":public_b64(next_registry),"status":"active"})
        token=make_snapshot(self.root,rotated,2,expires_at="2027-02-02T00:00:00Z")
        self.assertTrue(self.store.install(token,NOW)["accepted"])
        self.assertTrue(self.store.key_for("registry-key-v2","registry-signing",NOW,artifact_issued_at=NOW)["accepted"])
        old_key=self.store.key_for("registry-key-v1","registry-signing",NOW,artifact_issued_at=NOW)
        self.assertTrue(old_key["accepted"])
        self.assertEqual(old_key["key"]["publicKey"],public_b64(self.registry))

    def test_verify_only_key_rejects_artifact_after_signing_window(self):
        self.store.install(self.token1,NOW)
        rotated=sample_payload(self.registry,self.policy)
        rotated["trustVersion"]="trust-v2"
        rotated["keys"][0]["status"]="verify-only"
        rotated["keys"][0]["notAfter"]="2027-02-01T00:00:00Z"
        token=make_snapshot(self.root,rotated,2,expires_at="2027-02-02T00:00:00Z")
        self.assertTrue(self.store.install(token,NOW)["accepted"])
        result=self.store.key_for("registry-key-v1","registry-signing",
            "2027-01-02T00:00:00Z",artifact_issued_at="2027-01-01T00:00:00Z")
        self.assertEqual(result["reasonCode"],"TRUST_KEY_SIGNING_WINDOW_CLOSED")

    def test_revoked_artifact_is_rejected(self):
        payload=dict(self.payload,revokedArtifactIds=["policy-decision-17"])
        self.store.install(make_snapshot(self.root,payload,1),NOW)
        self.assertEqual(self.store.artifact_is_revoked("policy-decision-17",NOW)["reasonCode"],
                         "TRUST_ARTIFACT_REVOKED")
        self.assertTrue(self.store.artifact_is_revoked("policy-decision-18",NOW)["accepted"])

    def test_malformed_payload_fails_closed(self):
        self.assertFalse(validate_snapshot_payload({"keys":[]})["accepted"])

    def test_unsigned_or_tampered_snapshot_rejected(self):
        altered=self.token1[:-1]+("A" if self.token1[-1]!="A" else "B")
        self.assertFalse(self.store.install(altered,NOW)["accepted"])

    def test_expired_snapshot_rejected_on_read(self):
        self.store.install(self.token1,NOW)
        self.assertEqual(self.store.current("2026-12-06T00:00:00Z")["reasonCode"],
                         "TRUST_SNAPSHOT_EXPIRED")

    def test_process_race_only_one_snapshot_at_same_sequence_wins(self):
        token_a=make_snapshot(self.root,self.payload,1,"race-a")
        payload_b=dict(self.payload,trustVersion="trust-race-b")
        token_b=make_snapshot(self.root,payload_b,1,"race-b")
        ctx=multiprocessing.get_context("spawn")
        with ctx.Pool(2) as pool:
            results=pool.map(install_worker,[(self.db,public_b64(self.root),token_a),
                                             (self.db,public_b64(self.root),token_b)])
        self.assertEqual(sum(1 for result in results if result["accepted"]),1)
        self.assertIn(self.store.current(NOW)["snapshotId"],{"race-a","race-b"})

if __name__=="__main__":
    unittest.main(verbosity=2)
