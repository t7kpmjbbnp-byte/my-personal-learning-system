"""Synthetic Ed25519 signed-approval protocol tests; no real identities or keys."""
import base64
import copy
import json
import unittest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from jsonschema import Draft202012Validator, FormatChecker
from permission_gate_prototype import canonical_plan_hash
from signed_approval_protocol import verify_signed_approval

NOW = "2026-12-04T16:00:00Z"
ISSUER = "sach-troi.synthetic-approval-issuer"
AUDIENCE = "sach-troi.synthetic-executor"

def b64(data):
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")

def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"),
                      ensure_ascii=False, allow_nan=False).encode("utf-8")

def fixtures():
    task = {"schemaVersion": 1, "taskId": "task_signed_001", "createdAt": NOW,
            "requestedBy": {"subjectId": "synthetic-requester", "channel": "human"},
            "goal": "Read synthetic fixture", "requestedCapabilities": ["fixture.read"],
            "resources": [{"resourceId": "fixture-001", "scope": "metadata-read"}],
            "risk": "low"}
    plan = {"schemaVersion": 1, "taskId": task["taskId"], "planId": "plan_signed_001",
            "createdAt": NOW, "steps": [{"stepId": "step_0001", "operation": "fixture.read",
            "capability": "fixture.read", "resourceId": "fixture-001",
            "inputDigest": "sha256:" + "a" * 64}]}
    plan["planHash"] = canonical_plan_hash(plan)
    approval = {"schemaVersion": 1, "approvalId": "approval_signed_001",
                "taskId": task["taskId"], "planHash": plan["planHash"],
                "capabilities": ["fixture.read"],
                "resources": [{"resourceId": "fixture-001", "scope": "metadata-read"}],
                "approverId": "synthetic-approver", "approvedAt": NOW,
                "expiresAt": "2026-12-05T16:00:00Z",
                "nonce": "synthetic-nonce-000001"}
    return task, plan, approval

def token_for(private_key, approval, kid="synthetic-ed25519-2026"):
    claims = {"schemaVersion": 1, "issuer": ISSUER, "audience": AUDIENCE,
              "approvalId": approval["approvalId"], "approverId": approval["approverId"],
              "taskId": approval["taskId"], "planHash": approval["planHash"],
              "capabilities": approval["capabilities"], "resources": approval["resources"],
              "issuedAt": approval["approvedAt"], "notBefore": approval["approvedAt"],
              "expiresAt": approval["expiresAt"], "nonce": approval["nonce"]}
    header = {"alg": "EdDSA", "kid": kid, "typ": "sach-troi-approval+jws", "v": 1}
    h, p = b64(canonical(header)), b64(canonical(claims))
    signing_input = (h + "." + p).encode("ascii")
    return h + "." + p + "." + b64(private_key.sign(signing_input))

class SignedApprovalProtocolTests(unittest.TestCase):
    def setUp(self):
        self.task, self.plan, self.approval = fixtures()
        self.private = Ed25519PrivateKey.generate()
        public = self.private.public_key().public_bytes(
            encoding=serialization.Encoding.Raw, format=serialization.PublicFormat.Raw)
        self.trust = {"issuer": ISSUER, "keys": {"synthetic-ed25519-2026": {
            "public_key": b64(public), "status": "active",
            "not_before": "2026-01-01T00:00:00Z",
            "signing_not_after": "2026-12-31T00:00:00Z",
            "not_after": "2027-01-01T00:00:00Z"}}}
        self.token = token_for(self.private, self.approval)

    def verify(self, token=None, approval=None, task=None, plan=None, **kw):
        return verify_signed_approval(
            self.token if token is None else token,
            self.approval if approval is None else approval,
            self.task if task is None else task,
            self.plan if plan is None else plan, NOW,
            trust_snapshot=kw.pop("trust_snapshot", self.trust),
            expected_issuer=kw.pop("expected_issuer", ISSUER),
            expected_audience=kw.pop("expected_audience", AUDIENCE), **kw)

    def test_valid_ed25519_signature_and_binding(self):
        self.assertTrue(self.verify()["valid"])

    def test_missing_trust_snapshot_fails_closed(self):
        self.assertEqual(self.verify(trust_snapshot=None)["reasonCode"], "TRUST_SNAPSHOT_UNAVAILABLE")

    def test_wrong_signing_key_fails(self):
        other = Ed25519PrivateKey.generate()
        self.assertEqual(self.verify(token=token_for(other, self.approval))["reasonCode"], "SIGNATURE_INVALID")

    def test_unknown_kid_fails(self):
        self.assertEqual(self.verify(token=token_for(self.private, self.approval, "unknown") )["reasonCode"], "UNTRUSTED_KEY")

    def test_revoked_key_fails(self):
        trust = copy.deepcopy(self.trust)
        trust["keys"]["synthetic-ed25519-2026"]["status"] = "revoked"
        self.assertEqual(self.verify(trust_snapshot=trust)["reasonCode"], "KEY_REVOKED")

    def test_verify_only_key_accepts_existing_valid_token(self):
        trust = copy.deepcopy(self.trust)
        trust["keys"]["synthetic-ed25519-2026"]["status"] = "verify-only"
        self.assertTrue(self.verify(trust_snapshot=trust)["valid"])

    def test_audience_mismatch_fails(self):
        self.assertEqual(self.verify(expected_audience="other")["reasonCode"], "AUDIENCE_MISMATCH")

    def test_issuer_mismatch_fails(self):
        self.assertEqual(self.verify(expected_issuer="other")["reasonCode"], "TRUST_ISSUER_MISMATCH")

    def test_task_substitution_fails(self):
        task = copy.deepcopy(self.task)
        task["taskId"] = "task_other_0001"
        self.assertEqual(self.verify(task=task)["reasonCode"], "TASK_MISMATCH")

    def test_plan_mutation_fails(self):
        plan = copy.deepcopy(self.plan)
        plan["steps"][0]["inputDigest"] = "sha256:" + "b" * 64
        self.assertEqual(self.verify(plan=plan)["reasonCode"], "PLAN_HASH_NOT_CANONICAL")

    def test_capability_expansion_fails(self):
        approval = copy.deepcopy(self.approval)
        approval["capabilities"].append("fixture.write")
        self.assertEqual(self.verify(approval=approval)["reasonCode"], "CAPABILITY_BINDING_MISMATCH")

    def test_resource_scope_expansion_fails(self):
        approval = copy.deepcopy(self.approval)
        approval["resources"][0]["scope"] = "workspace-write"
        self.assertEqual(self.verify(approval=approval)["reasonCode"], "APPROVAL_RESOURCE_MISMATCH")

    def test_approver_substitution_fails(self):
        approval = copy.deepcopy(self.approval)
        approval["approverId"] = "different-human"
        self.assertEqual(self.verify(approval=approval)["reasonCode"], "APPROVER_ID_MISMATCH")

    def test_nonce_substitution_fails(self):
        approval = copy.deepcopy(self.approval)
        approval["nonce"] = "synthetic-nonce-000002"
        self.assertEqual(self.verify(approval=approval)["reasonCode"], "NONCE_BINDING_MISMATCH")

    def test_expired_token_fails(self):
        result = verify_signed_approval(self.token, self.approval, self.task, self.plan,
            "2026-12-06T00:00:00Z", trust_snapshot=self.trust,
            expected_issuer=ISSUER, expected_audience=AUDIENCE)
        self.assertEqual(result["reasonCode"], "APPROVAL_EXPIRED")

    def test_revoked_approval_fails(self):
        self.assertEqual(self.verify(revoked_approval_ids={"approval_signed_001"})["reasonCode"], "APPROVAL_REVOKED")

    def test_malformed_token_fails_closed(self):
        self.assertFalse(self.verify(token="not.a.valid-token").get("valid", False))
        self.assertFalse(self.verify(token="a.b.c.d").get("valid", False))

    def test_key_validity_window_is_enforced(self):
        trust = copy.deepcopy(self.trust)
        trust["keys"]["synthetic-ed25519-2026"]["not_after"] = "2026-12-04T15:59:59Z"
        self.assertEqual(self.verify(trust_snapshot=trust)["reasonCode"], "KEY_OUTSIDE_VALIDITY")

    def test_claims_schema_is_valid_and_accepts_the_signed_claim_shape(self):
        from pathlib import Path
        schema = json.loads(Path(__file__).with_name("signed-approval.v1.schema.json").read_text(encoding="utf-8"))
        Draft202012Validator.check_schema(schema)
        approval = self.approval
        claims = {"schemaVersion": 1, "issuer": ISSUER, "audience": AUDIENCE,
                  "approvalId": approval["approvalId"], "approverId": approval["approverId"],
                  "taskId": approval["taskId"], "planHash": approval["planHash"],
                  "capabilities": approval["capabilities"], "resources": approval["resources"],
                  "issuedAt": approval["approvedAt"], "notBefore": approval["approvedAt"],
                  "expiresAt": approval["expiresAt"], "nonce": approval["nonce"]}
        Draft202012Validator(schema, format_checker=FormatChecker()).validate(claims)

    def test_v2_schema_requires_exact_policy_decision_binding(self):
        from pathlib import Path
        schema = json.loads(Path(__file__).with_name("signed-approval.v2.schema.json").read_text(encoding="utf-8"))
        Draft202012Validator.check_schema(schema)
        claims = {
            "schemaVersion": 2, "issuer": ISSUER, "audience": AUDIENCE,
            "approvalId": self.approval["approvalId"],
            "approverId": self.approval["approverId"],
            "taskId": self.approval["taskId"], "planHash": self.approval["planHash"],
            "capabilities": self.approval["capabilities"],
            "resources": self.approval["resources"],
            "issuedAt": self.approval["approvedAt"], "notBefore": self.approval["approvedAt"],
            "expiresAt": self.approval["expiresAt"], "nonce": self.approval["nonce"],
            "policyDecisionId": "decision_schema_0001",
            "policyDecisionDigest": "sha256:" + "a" * 64,
        }
        Draft202012Validator(schema, format_checker=FormatChecker()).validate(claims)
        for field in ("policyDecisionId", "policyDecisionDigest"):
            invalid = dict(claims)
            invalid.pop(field)
            with self.assertRaises(Exception):
                Draft202012Validator(schema, format_checker=FormatChecker()).validate(invalid)

    def test_future_not_before_fails(self):
        claims = {"schemaVersion": 1, "issuer": ISSUER, "audience": AUDIENCE,
                  "approvalId": self.approval["approvalId"], "approverId": self.approval["approverId"],
                  "taskId": self.approval["taskId"], "planHash": self.approval["planHash"],
                  "capabilities": self.approval["capabilities"], "resources": self.approval["resources"],
                  "issuedAt": self.approval["approvedAt"], "notBefore": "2026-12-05T00:00:00Z",
                  "expiresAt": self.approval["expiresAt"], "nonce": self.approval["nonce"]}
        header = {"alg": "EdDSA", "kid": "synthetic-ed25519-2026", "typ": "sach-troi-approval+jws", "v": 1}
        h, p = b64(canonical(header)), b64(canonical(claims))
        token = h + "." + p + "." + b64(self.private.sign((h + "." + p).encode("ascii")))
        self.assertEqual(self.verify(token=token)["reasonCode"], "TOKEN_NOT_YET_VALID")

    def test_verify_only_key_rejects_approvals_issued_after_signing_cutoff(self):
        trust = copy.deepcopy(self.trust)
        record = trust["keys"]["synthetic-ed25519-2026"]
        record["status"] = "verify-only"
        record["signing_not_after"] = "2026-12-04T15:59:59Z"
        self.assertEqual(self.verify(trust_snapshot=trust)["reasonCode"],
                         "KEY_NOT_VALID_AT_ISSUANCE")

if __name__ == "__main__":
    unittest.main(verbosity=2)
