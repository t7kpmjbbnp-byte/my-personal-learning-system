import test from "node:test";
import assert from "node:assert/strict";
import { evaluateB2ObjectLockPolicy, verifySigstoreKeylessEvidence } from "./provider-security-contract.mjs";

const NOW = new Date("2026-12-05T10:00:00.000Z");
const DIGEST = "a".repeat(64);
const b2Bucket = () => ({ objectLockEnabled: true, defaultRetention: { mode: "COMPLIANCE", days: 2555 }, governanceBypassAllowed: false });
const b2Object = () => ({ objectLockMode: "COMPLIANCE", retainUntil: "2034-02-22T10:00:00.000Z", contentSha256: DIGEST, retentionBypassUsed: false });

class FakeImmutableB2 {
  #objects = new Map();
  async put(id, body, metadata, { ifNoneMatch } = {}) {
    if (ifNoneMatch !== "*") throw new Error("create_only_precondition_required");
    if (this.#objects.has(id)) throw new Error("object_already_exists");
    const policy = evaluateB2ObjectLockPolicy(metadata.bucket, metadata.object, NOW);
    if (!policy.valid) throw new Error(policy.failures.join(","));
    this.#objects.set(id, { body, metadata: structuredClone(metadata) });
    return { created: true, id };
  }
  async overwrite() { throw new Error("object_already_exists"); }
  async delete(id, now = NOW) {
    const stored = this.#objects.get(id);
    if (!stored) return false;
    if (stored.metadata.object.objectLockMode === "COMPLIANCE" && Date.parse(stored.metadata.object.retainUntil) > now.getTime()) {
      throw new Error("compliance_retention_active");
    }
    this.#objects.delete(id);
    return true;
  }
  get(id) { return this.#objects.get(id); }
}

test("B2 policy accepts only bucket-level and object-level COMPLIANCE retention", () => {
  assert.deepEqual(evaluateB2ObjectLockPolicy(b2Bucket(), b2Object(), NOW), { valid: true, failures: [] });
});
test("B2 rejects a bucket without Object Lock or without COMPLIANCE default retention", () => {
  const noLock = b2Bucket(); noLock.objectLockEnabled = false;
  assert.ok(evaluateB2ObjectLockPolicy(noLock, b2Object(), NOW).failures.includes("bucket_object_lock_not_enabled"));
  const governance = b2Bucket(); governance.defaultRetention.mode = "GOVERNANCE";
  assert.ok(evaluateB2ObjectLockPolicy(governance, b2Object(), NOW).failures.includes("default_retention_not_compliance"));
});
test("B2 rejects invalid retention duration, bypass and expired object retention", () => {
  const tooLong = b2Bucket(); tooLong.defaultRetention.days = 3001;
  assert.ok(evaluateB2ObjectLockPolicy(tooLong, b2Object(), NOW).failures.includes("default_retention_days_out_of_range"));
  const bypass = b2Object(); bypass.retentionBypassUsed = true;
  assert.ok(evaluateB2ObjectLockPolicy(b2Bucket(), bypass, NOW).failures.includes("retention_bypass_detected"));
  const expired = b2Object(); expired.retainUntil = "2026-12-04T10:00:00.000Z";
  assert.ok(evaluateB2ObjectLockPolicy(b2Bucket(), expired, NOW).failures.includes("object_retention_expired"));
  const shortened = b2Object(); shortened.retainUntil = "2030-01-01T00:00:00.000Z";
  assert.ok(evaluateB2ObjectLockPolicy(b2Bucket(), shortened, NOW).failures.includes("object_retention_shorter_than_bucket_default"));
  const bypassConfig = b2Bucket(); bypassConfig.governanceBypassAllowed = true;
  assert.ok(evaluateB2ObjectLockPolicy(bypassConfig, b2Object(), NOW).failures.includes("governance_bypass_must_be_disabled"));
});
test("fake B2 adapter enforces create-only writes and blocks overwrite/delete during COMPLIANCE retention", async () => {
  const store = new FakeImmutableB2();
  const metadata = { bucket: b2Bucket(), object: b2Object() };
  await store.put("checkpoints/1.json", "{\"synthetic\":true}", metadata, { ifNoneMatch: "*" });
  await assert.rejects(() => store.put("checkpoints/1.json", "{\"rewritten\":true}", metadata, { ifNoneMatch: "*" }), /object_already_exists/);
  await assert.rejects(() => store.overwrite("checkpoints/1.json"), /object_already_exists/);
  await assert.rejects(() => store.delete("checkpoints/1.json"), /compliance_retention_active/);
  assert.equal(store.get("checkpoints/1.json").body, "{\"synthetic\":true}");
});

const expected = {
  issuer: "https://token.actions.githubusercontent.com",
  identity: "https://github.com/example-org/example-repo/.github/workflows/checkpoint.yml@refs/heads/main",
  workflowRef: "example-org/example-repo/.github/workflows/checkpoint.yml@refs/heads/main",
  artifactSha256: DIGEST
};
const evidence = () => ({
  bundleVersion: "0.1", artifactSha256: DIGEST, signature: "SYNTHETIC_SIGNATURE_NOT_REAL",
  certificate: {
    issuer: expected.issuer, identity: expected.identity, workflowRef: expected.workflowRef,
    notBefore: "2026-12-05T09:00:00.000Z", notAfter: "2026-12-05T10:10:00.000Z"
  },
  rekor: {
    integratedTime: Math.floor(Date.parse("2026-12-05T09:30:00.000Z") / 1000),
    logIndex: 123, logId: "SYNTHETIC_REKOR_LOG_ID", inclusionProof: { hash: "SYNTHETIC_PROOF" }
  }
});
const verifiers = {
  verifyCertificateChain: async () => true,
  verifyArtifactSignature: async () => true,
  verifyRekorInclusion: async () => true
};

test("Sigstore policy accepts synthetic evidence only after all three independent checks", async () => {
  const result = await verifySigstoreKeylessEvidence(evidence(), expected, verifiers);
  assert.equal(result.valid, true); assert.equal(result.identity, expected.identity); assert.equal(result.rekorLogIndex, 123);
});
test("Sigstore rejects wrong issuer, identity and workflow ref", async () => {
  const wrongIssuer = evidence(); wrongIssuer.certificate.issuer = "https://attacker.invalid";
  assert.equal((await verifySigstoreKeylessEvidence(wrongIssuer, expected, verifiers)).reason, "certificate_issuer_mismatch");
  const wrongIdentity = evidence(); wrongIdentity.certificate.identity = "https://github.com/attacker/repo/.github/workflows/evil.yml@refs/heads/main";
  assert.equal((await verifySigstoreKeylessEvidence(wrongIdentity, expected, verifiers)).reason, "certificate_identity_mismatch");
  const wrongWorkflow = evidence(); wrongWorkflow.certificate.workflowRef = "example-org/example-repo/.github/workflows/other.yml@refs/heads/main";
  assert.equal((await verifySigstoreKeylessEvidence(wrongWorkflow, expected, verifiers)).reason, "workflow_ref_mismatch");
});
test("Sigstore rejects digest substitution, invalid certificate time and missing Rekor proof", async () => {
  const changedDigest = evidence(); changedDigest.artifactSha256 = "b".repeat(64);
  assert.equal((await verifySigstoreKeylessEvidence(changedDigest, expected, verifiers)).reason, "artifact_digest_mismatch");
  const badTime = evidence(); badTime.rekor.integratedTime = Math.floor(Date.parse("2026-12-05T11:00:00.000Z") / 1000);
  assert.equal((await verifySigstoreKeylessEvidence(badTime, expected, verifiers)).reason, "rekor_time_outside_certificate_validity");
  const noProof = evidence(); delete noProof.rekor.inclusionProof;
  assert.equal((await verifySigstoreKeylessEvidence(noProof, expected, verifiers)).reason, "rekor_inclusion_evidence_missing");
});
test("Sigstore fails closed when any independent cryptographic verifier rejects", async () => {
  assert.equal((await verifySigstoreKeylessEvidence(evidence(), expected, { ...verifiers, verifyCertificateChain: async () => false })).reason, "certificate_chain_invalid");
  assert.equal((await verifySigstoreKeylessEvidence(evidence(), expected, { ...verifiers, verifyArtifactSignature: async () => false })).reason, "artifact_signature_invalid");
  assert.equal((await verifySigstoreKeylessEvidence(evidence(), expected, { ...verifiers, verifyRekorInclusion: async () => false })).reason, "rekor_inclusion_invalid");
});
test("Sigstore does not trust booleans embedded in evidence or missing verifier callbacks", async () => {
  const forged = evidence(); forged.certificateChainValid = true; forged.signatureValid = true; forged.rekorInclusionValid = true;
  assert.equal((await verifySigstoreKeylessEvidence(forged, expected, {})).reason, "independent_verifiers_required");
});
test("Sigstore rejects malformed policy inputs and unsupported bundle versions", async () => {
  assert.equal((await verifySigstoreKeylessEvidence(evidence(), { ...expected, artifactSha256: "not-a-digest" }, verifiers)).reason, "expected_identity_policy_invalid");
  assert.equal((await verifySigstoreKeylessEvidence(evidence(), { ...expected, workflowRef: "" }, verifiers)).reason, "expected_identity_policy_invalid");
  const unsupported = evidence(); unsupported.bundleVersion = "9.9";
  assert.equal((await verifySigstoreKeylessEvidence(unsupported, expected, verifiers)).reason, "bundle_version_unsupported");
});
