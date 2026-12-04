"""Synthetic Ed25519 trust tests; ephemeral keys only."""
import base64, copy, json, unittest
from pathlib import Path
from jsonschema import Draft202012Validator, FormatChecker
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from permission_gate_prototype import canonical_plan_hash
from signed_policy_registry_trust import (
    canonical_bytes,digest,verify_signed_registry_snapshot,
    verify_signed_policy_decision,verify_signed_policy_and_registry)

NOW="2026-12-04T16:00:00Z"
AUD="sach-troi.synthetic-coordinator"
REG_ISS="sach-troi.synthetic-registry-authority"
POL_ISS="sach-troi.synthetic-policy-authority"

def b64(x): return base64.urlsafe_b64encode(x).rstrip(b"=").decode()
def make_token(key,kind,kid,issuer,payload,artifact_id,sequence=1):
    typ="sach-troi-registry+jws" if kind=="registry" else "sach-troi-policy-decision+jws"
    header={"alg":"EdDSA","kid":kid,"typ":typ,"v":1}
    claims={"schemaVersion":1,"issuer":issuer,"audience":AUD,"artifactId":artifact_id,
            "issuedAt":NOW,"notBefore":NOW,"expiresAt":"2026-12-05T16:00:00Z",
            "sequence":sequence,"payload":payload,"payloadDigest":digest(payload)}
    h,p=b64(canonical_bytes(header)),b64(canonical_bytes(claims))
    return h+"."+p+"."+b64(key.sign((h+"."+p).encode()))

def fixtures():
    task={"schemaVersion":1,"taskId":"task_trust_0001","createdAt":NOW,
          "requestedBy":{"subjectId":"synthetic-user","channel":"human"},
          "goal":"Read synthetic fixture","requestedCapabilities":["fixture.read"],
          "resources":[{"resourceId":"fixture-001","scope":"metadata-read"}],"risk":"low"}
    plan={"schemaVersion":1,"taskId":task["taskId"],"planId":"plan_trust_0001",
          "createdAt":NOW,"steps":[{"stepId":"step_0001","operation":"fixture.read",
          "capability":"fixture.read","resourceId":"fixture-001",
          "inputDigest":"sha256:"+"a"*64}]}
    plan["planHash"]=canonical_plan_hash(plan)
    registry={"registryVersion":"2026.12.04.1","capabilities":[{
        "capability":"fixture.read","status":"active","allowedOperations":["fixture.read"],
        "allowedScopes":["metadata-read"],"evidenceExpiresAt":"2026-12-06T00:00:00Z"}]}
    bundle={"policyVersion":"policy-v1","rules":{"default":"deny","highRisk":"review"}}
    return task,plan,registry,bundle

class SignedPolicyRegistryTrustTests(unittest.TestCase):
    def setUp(self):
        self.rkey=Ed25519PrivateKey.generate()
        self.pkey=Ed25519PrivateKey.generate()
        self.task,self.plan,self.registry,self.bundle=fixtures()
        self.rtrust=self.trust(self.rkey,"registry-key","registry-signing",REG_ISS)
        self.ptrust=self.trust(self.pkey,"policy-key","policy-signing",POL_ISS)
        self.rtoken=make_token(self.rkey,"registry","registry-key",REG_ISS,
                               self.registry,"registry-snapshot-001",4)
        self.rverified=verify_signed_registry_snapshot(
            self.rtoken,NOW,trust_snapshot=self.rtrust,expected_issuer=REG_ISS,
            expected_audience=AUD,minimum_sequence=4)
        self.policy_payload={"decisionId":"decision_0001","taskId":self.task["taskId"],
            "planHash":self.plan["planHash"],"decision":"allow","policyVersion":"policy-v1",
            "policyBundleDigest":digest(self.bundle),
            "registrySnapshotDigest":digest(self.registry),
            "allowedCapabilities":["fixture.read"],"deniedCapabilities":[],
            "reasonCodes":[],"evaluatedAt":NOW}
        self.ptoken=make_token(self.pkey,"policy","policy-key",POL_ISS,
                               self.policy_payload,"policy-decision-001")

    def trust(self,key,kid,purpose,issuer):
        raw=key.public_key().public_bytes(encoding=serialization.Encoding.Raw,
                                          format=serialization.PublicFormat.Raw)
        return {"issuer":issuer,"keys":{kid:{"public_key":b64(raw),"purpose":purpose,
            "status":"active","not_before":"2026-01-01T00:00:00Z",
            "signing_not_after":"2026-12-31T00:00:00Z",
            "not_after":"2027-01-01T00:00:00Z"}}}

    def verify_all(self,**kw):
        return verify_signed_policy_and_registry(
            kw.get("policy_token",self.ptoken),kw.get("registry_token",self.rtoken),
            kw.get("task",self.task),kw.get("plan",self.plan),
            kw.get("policy_bundle",self.bundle),NOW,
            registry_trust=kw.get("registry_trust",self.rtrust),
            policy_trust=kw.get("policy_trust",self.ptrust),
            registry_issuer=REG_ISS,policy_issuer=POL_ISS,audience=AUD,
            minimum_registry_sequence=kw.get("minimum_registry_sequence",4))

    def test_signed_registry_and_policy_are_both_verified(self):
        self.assertTrue(self.verify_all()["valid"])

    def test_wrong_key_cannot_forge_registry(self):
        other=Ed25519PrivateKey.generate()
        token=make_token(other,"registry","registry-key",REG_ISS,self.registry,"forged",4)
        result=self.verify_all(registry_token=token)
        self.assertEqual(result["reasonCode"],"REGISTRY_SIGNATURE_INVALID")

    def test_registry_key_with_wrong_purpose_is_rejected(self):
        trust=copy.deepcopy(self.rtrust)
        trust["keys"]["registry-key"]["purpose"]="policy-signing"
        result=verify_signed_registry_snapshot(self.rtoken,NOW,trust_snapshot=trust,
            expected_issuer=REG_ISS,expected_audience=AUD)
        self.assertEqual(result["reasonCode"],"UNTRUSTED_KEY_OR_WRONG_PURPOSE")

    def test_registry_duplicate_capability_is_rejected(self):
        reg=copy.deepcopy(self.registry); reg["capabilities"].append(copy.deepcopy(reg["capabilities"][0]))
        token=make_token(self.rkey,"registry","registry-key",REG_ISS,reg,"duplicate",5)
        result=verify_signed_registry_snapshot(token,NOW,trust_snapshot=self.rtrust,
            expected_issuer=REG_ISS,expected_audience=AUD)
        self.assertEqual(result["reasonCode"],"DUPLICATE_OR_INVALID_CAPABILITY")

    def test_registry_rollback_is_rejected(self):
        result=verify_signed_registry_snapshot(self.rtoken,NOW,trust_snapshot=self.rtrust,
            expected_issuer=REG_ISS,expected_audience=AUD,minimum_sequence=5)
        self.assertEqual(result["reasonCode"],"REGISTRY_ROLLBACK")

    def test_registry_stale_evidence_is_rejected(self):
        reg=copy.deepcopy(self.registry)
        reg["capabilities"][0]["evidenceExpiresAt"]="2020-01-01T00:00:00Z"
        token=make_token(self.rkey,"registry","registry-key",REG_ISS,reg,"stale",5)
        result=verify_signed_registry_snapshot(token,NOW,trust_snapshot=self.rtrust,
            expected_issuer=REG_ISS,expected_audience=AUD)
        self.assertEqual(result["reasonCode"],"STALE_CAPABILITY_EVIDENCE")

    def test_policy_cannot_be_signed_by_registry_key(self):
        token=make_token(self.rkey,"policy","registry-key",POL_ISS,
                         self.policy_payload,"wrong-authority")
        result=self.verify_all(policy_token=token)
        self.assertEqual(result["reasonCode"],"UNTRUSTED_KEY_OR_WRONG_PURPOSE")

    def test_policy_registry_digest_substitution_is_rejected(self):
        payload=copy.deepcopy(self.policy_payload)
        payload["registrySnapshotDigest"]="sha256:"+"0"*64
        token=make_token(self.pkey,"policy","policy-key",POL_ISS,payload,"substitution")
        self.assertEqual(self.verify_all(policy_token=token)["reasonCode"],
                         "POLICY_REGISTRY_BINDING_MISMATCH")

    def test_policy_bundle_mutation_is_rejected(self):
        bundle=copy.deepcopy(self.bundle); bundle["rules"]["default"]="allow"
        self.assertEqual(self.verify_all(policy_bundle=bundle)["reasonCode"],
                         "POLICY_BUNDLE_DIGEST_MISMATCH")

    def test_plan_substitution_is_rejected(self):
        plan=copy.deepcopy(self.plan); plan["steps"][0]["inputDigest"]="sha256:"+"b"*64
        self.assertEqual(self.verify_all(plan=plan)["reasonCode"],
                         "POLICY_PLAN_HASH_MISMATCH")

    def test_policy_capability_expansion_is_rejected(self):
        payload=copy.deepcopy(self.policy_payload)
        payload["allowedCapabilities"].append("fixture.write")
        token=make_token(self.pkey,"policy","policy-key",POL_ISS,payload,"expanded")
        self.assertEqual(self.verify_all(policy_token=token)["reasonCode"],
                         "POLICY_CAPABILITY_BINDING_MISMATCH")

    def test_policy_deny_cannot_be_overridden(self):
        payload=copy.deepcopy(self.policy_payload); payload["decision"]="deny"
        token=make_token(self.pkey,"policy","policy-key",POL_ISS,payload,"deny")
        self.assertEqual(self.verify_all(policy_token=token)["reasonCode"],"POLICY_NOT_ALLOW")

    def test_revoked_policy_decision_is_rejected(self):
        result=verify_signed_policy_decision(self.ptoken,self.task,self.plan,
            self.rtoken,self.bundle,NOW,registry_trust=self.rtrust,
            trust_snapshot=self.ptrust,expected_registry_issuer=REG_ISS,
            expected_issuer=POL_ISS,expected_audience=AUD,
            revoked_decision_ids={"policy-decision-001"})
        self.assertEqual(result["reasonCode"],"ARTIFACT_REVOKED")

    def test_registry_disabled_capability_is_rejected(self):
        reg=copy.deepcopy(self.registry); reg["capabilities"][0]["status"]="disabled"
        token=make_token(self.rkey,"registry","registry-key",REG_ISS,reg,"disabled",5)
        verified=verify_signed_registry_snapshot(token,NOW,trust_snapshot=self.rtrust,
            expected_issuer=REG_ISS,expected_audience=AUD)
        payload=copy.deepcopy(self.policy_payload)
        payload["registrySnapshotDigest"]=digest(reg)
        policy_token=make_token(self.pkey,"policy","policy-key",POL_ISS,
                                payload,"policy-for-disabled-registry")
        policy=verify_signed_policy_decision(policy_token,self.task,self.plan,
            token,self.bundle,NOW,registry_trust=self.rtrust,
            trust_snapshot=self.ptrust,expected_registry_issuer=REG_ISS,
            expected_issuer=POL_ISS,expected_audience=AUD)
        self.assertEqual(policy["reasonCode"],"CAPABILITY_NOT_ACTIVE_IN_SIGNED_REGISTRY")

    def test_artifact_payload_schemas_are_valid_and_match_fixtures(self):
        schema=json.loads(Path(__file__).with_name("trust-artifacts.v1.schema.json").read_text(encoding="utf-8"))
        Draft202012Validator.check_schema(schema)
        Draft202012Validator({"$schema":schema["$schema"],"$ref":"#/$defs/RegistryPayload","$defs":schema["$defs"]},
                             format_checker=FormatChecker()).validate(self.registry)
        Draft202012Validator({"$schema":schema["$schema"],"$ref":"#/$defs/PolicyDecisionPayload","$defs":schema["$defs"]},
                             format_checker=FormatChecker()).validate(self.policy_payload)

    def test_malformed_registry_evidence_timestamp_fails_closed(self):
        reg=copy.deepcopy(self.registry)
        reg["capabilities"][0]["evidenceExpiresAt"]={"not":"a timestamp"}
        token=make_token(self.rkey,"registry","registry-key",REG_ISS,reg,"bad-expiry",5)
        result=verify_signed_registry_snapshot(token,NOW,trust_snapshot=self.rtrust,
            expected_issuer=REG_ISS,expected_audience=AUD)
        self.assertFalse(result["valid"])
        self.assertEqual(result["reasonCode"],"INVALID_EVIDENCE_EXPIRY")

if __name__=="__main__":
    unittest.main(verbosity=2)
