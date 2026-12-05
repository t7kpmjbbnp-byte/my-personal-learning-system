/**
 * Provider-neutral security gates for B2 Object Lock and Sigstore keyless.
 * No SDK, credentials, network client, or provider dependency is used.
 */
const SHA256 = /^[a-f0-9]{64}$/;
const ISO_DATE = (value) => typeof value === "string" && Number.isFinite(Date.parse(value));

export function evaluateB2ObjectLockPolicy(bucket, object, now = new Date()) {
  const failures = [];
  if (!bucket || bucket.objectLockEnabled !== true) failures.push("bucket_object_lock_not_enabled");
  const retention = bucket?.defaultRetention;
  if (!retention || retention.mode !== "COMPLIANCE") failures.push("default_retention_not_compliance");
  if (!Number.isInteger(retention?.days) || retention.days < 1 || retention.days > 3000) failures.push("default_retention_days_out_of_range");
  if (bucket?.governanceBypassAllowed === true) failures.push("governance_bypass_must_be_disabled");
  if (!object || object.objectLockMode !== "COMPLIANCE") failures.push("object_retention_not_compliance");
  if (!ISO_DATE(object?.retainUntil)) failures.push("object_retain_until_invalid");
  else if (Date.parse(object.retainUntil) <= now.getTime()) failures.push("object_retention_expired");
  else if (Number.isInteger(retention?.days) && Date.parse(object.retainUntil) < now.getTime() + retention.days * 86400000) failures.push("object_retention_shorter_than_bucket_default");
  if (object?.retentionBypassUsed === true) failures.push("retention_bypass_detected");
  if (object?.contentSha256 && !SHA256.test(object.contentSha256)) failures.push("object_digest_invalid");
  return { valid: failures.length === 0, failures };
}

/**
 * Fail-closed verifier for a normalized Sigstore keyless evidence envelope.
 * The three callbacks MUST use separately reviewed official Sigstore tooling.
 */
export async function verifySigstoreKeylessEvidence(evidence, expected, verifiers) {
  const fail = (reason) => ({ valid: false, reason });
  if (!evidence || evidence.bundleVersion !== "0.1") return fail("bundle_version_unsupported");
  if (!expected || !/^https:\/\//.test(expected.issuer ?? "") ||
      typeof expected.identity !== "string" || !expected.identity ||
      typeof expected.workflowRef !== "string" || !expected.workflowRef ||
      !SHA256.test(expected.artifactSha256 ?? "")) return fail("expected_identity_policy_invalid");

  const cert = evidence.certificate;
  const rekor = evidence.rekor;
  if (!cert || cert.issuer !== expected.issuer) return fail("certificate_issuer_mismatch");
  if (cert.identity !== expected.identity) return fail("certificate_identity_mismatch");
  if (cert.workflowRef !== expected.workflowRef) return fail("workflow_ref_mismatch");
  if (!ISO_DATE(cert.notBefore) || !ISO_DATE(cert.notAfter) ||
      Date.parse(cert.notBefore) >= Date.parse(cert.notAfter)) return fail("certificate_validity_invalid");
  if (!Number.isSafeInteger(rekor?.integratedTime) || rekor.integratedTime <= 0) return fail("rekor_integrated_time_invalid");
  const integratedMs = rekor.integratedTime * 1000;
  if (integratedMs < Date.parse(cert.notBefore) || integratedMs > Date.parse(cert.notAfter)) {
    return fail("rekor_time_outside_certificate_validity");
  }
  if (!Number.isSafeInteger(rekor.logIndex) || rekor.logIndex < 0 ||
      typeof rekor.logId !== "string" || !rekor.logId ||
      typeof rekor.inclusionProof !== "object" || rekor.inclusionProof === null) {
    return fail("rekor_inclusion_evidence_missing");
  }
  if (evidence.artifactSha256 !== expected.artifactSha256) return fail("artifact_digest_mismatch");
  if (typeof evidence.signature !== "string" || !evidence.signature) return fail("signature_missing");
  if (typeof verifiers?.verifyCertificateChain !== "function" ||
      typeof verifiers?.verifyArtifactSignature !== "function" ||
      typeof verifiers?.verifyRekorInclusion !== "function") return fail("independent_verifiers_required");

  if (await verifiers.verifyCertificateChain(cert, evidence) !== true) return fail("certificate_chain_invalid");
  if (await verifiers.verifyArtifactSignature(evidence, expected.artifactSha256) !== true) return fail("artifact_signature_invalid");
  if (await verifiers.verifyRekorInclusion(rekor, evidence) !== true) return fail("rekor_inclusion_invalid");
  return {
    valid: true, identity: cert.identity, issuer: cert.issuer,
    workflowRef: cert.workflowRef, artifactSha256: evidence.artifactSha256,
    rekorLogIndex: rekor.logIndex
  };
}
