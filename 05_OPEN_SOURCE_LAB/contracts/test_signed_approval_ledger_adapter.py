"""Synthetic signed-token to SQLite nonce-ledger adapter tests."""
import base64
import json
import tempfile
import unittest
from pathlib import Path
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from permission_gate_prototype import canonical_plan_hash
from sqlite_safety_ledger import SQLiteSafetyLedger
from signed_approval_ledger_adapter import verify_and_record_signed_approval

NOW = "2026-12-04T16:00:00Z"
ISSUER = "sach-troi.synthetic-approval-issuer"
AUDIENCE = "sach-troi.synthetic-executor"

def _b64(data):
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")

def _canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"),
                      ensure_ascii=False, allow_nan=False).encode("utf-8")

def _fixtures(private):
    task = {"schemaVersion": 1, "taskId": "task_adapter_001", "createdAt": NOW,
            "requestedBy": {"subjectId": "synthetic-requester", "channel": "human"},
            "goal": "Read a synthetic fixture", "requestedCapabilities": ["fixture.read"],
            "resources": [{"resourceId": "fixture-001", "scope": "metadata-read"}],
            "risk": "low"}
    plan = {"schemaVersion": 1, "taskId": task["taskId"], "planId": "plan_adapter_001",
            "createdAt": NOW, "steps": [{"stepId": "step_0001", "operation": "fixture.read",
            "capability": "fixture.read", "resourceId": "fixture-001",
            "inputDigest": "sha256:" + "a" * 64}]}
    plan["planHash"] = canonical_plan_hash(plan)
    approval = {"schemaVersion": 1, "approvalId": "approval_adapter_001",
                "taskId": task["taskId"], "planHash": plan["planHash"],
                "capabilities": ["fixture.read"],
                "resources": [{"resourceId": "fixture-001", "scope": "metadata-read"}],
                "approverId": "synthetic-approver", "approvedAt": NOW,
                "expiresAt": "2026-12-05T16:00:00Z",
                "nonce": "synthetic-nonce-adapter01"}
    claims = {"schemaVersion": 1, "issuer": ISSUER, "audience": AUDIENCE,
              "approvalId": approval["approvalId"], "approverId": approval["approverId"],
              "taskId": approval["taskId"], "planHash": approval["planHash"],
              "capabilities": approval["capabilities"], "resources": approval["resources"],
              "issuedAt": approval["approvedAt"], "notBefore": approval["approvedAt"],
              "expiresAt": approval["expiresAt"], "nonce": approval["nonce"]}
    header = {"alg": "EdDSA", "kid": "synthetic-adapter-key",
              "typ": "sach-troi-approval+jws", "v": 1}
    h, p = _b64(_canonical(header)), _b64(_canonical(claims))
    token = h + "." + p + "." + _b64(private.sign((h + "." + p).encode("ascii")))
    public = private.public_key().public_bytes(
        encoding=serialization.Encoding.Raw, format=serialization.PublicFormat.Raw)
    trust = {"issuer": ISSUER, "keys": {"synthetic-adapter-key": {
        "public_key": _b64(public), "status": "active",
        "not_before": "2026-01-01T00:00:00Z", "signing_not_after": "2026-12-31T00:00:00Z", "not_after": "2027-01-01T00:00:00Z"}}}
    return task, plan, approval, token, trust

class SignedApprovalLedgerAdapterTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.ledger = SQLiteSafetyLedger(Path(self.temp.name) / "signed-approval.sqlite3")
        self.private = Ed25519PrivateKey.generate()
        self.task, self.plan, self.approval, self.token, self.trust = _fixtures(self.private)

    def tearDown(self):
        self.temp.cleanup()

    def verify(self, token=None):
        return verify_and_record_signed_approval(
            self.token if token is None else token, self.approval, self.task,
            self.plan, NOW, self.ledger, trust_snapshot=self.trust,
            expected_issuer=ISSUER, expected_audience=AUDIENCE)

    def test_valid_signed_approval_is_atomically_persisted(self):
        result = self.verify()
        self.assertTrue(result["valid"])
        self.assertTrue(result["nonceReserved"])
        stored = self.ledger.get_approval(self.approval["approvalId"])
        self.assertEqual(stored["task_id"], self.task["taskId"])
        self.assertEqual(stored["plan_hash"], self.plan["planHash"])
        self.assertEqual(len(self.ledger.list_events("approval")), 1)

    def test_replay_is_rejected_without_duplicate_ledger_event(self):
        self.assertTrue(self.verify()["valid"])
        replay = self.verify()
        self.assertFalse(replay["valid"])
        self.assertEqual(replay["reasonCode"], "NONCE_ALREADY_USED_OR_RESERVATION_FAILED")
        self.assertEqual(len(self.ledger.list_events("approval")), 1)

    def test_invalid_signature_never_reaches_ledger(self):
        other = Ed25519PrivateKey.generate()
        task, plan, approval, forged, trust = _fixtures(other)
        result = verify_and_record_signed_approval(
            forged, approval, task, plan, NOW, self.ledger,
            trust_snapshot=self.trust, expected_issuer=ISSUER,
            expected_audience=AUDIENCE)
        self.assertFalse(result["valid"])
        self.assertEqual(result["reasonCode"], "SIGNATURE_INVALID")
        self.assertEqual(len(self.ledger.list_events("approval")), 0)

if __name__ == "__main__":
    unittest.main(verbosity=2)
