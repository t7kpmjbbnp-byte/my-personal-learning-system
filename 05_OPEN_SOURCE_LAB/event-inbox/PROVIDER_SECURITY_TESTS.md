# Provider Security Test Harness — B2 Object Lock + Sigstore Keyless

**Status:** synthetic contract tests only. No provider account, credentials, network calls, live bucket, signing identity, or SÁCH TRỜI access is used.

## Purpose

Exercise fail-closed security requirements before granting any external provider access to SÁCH TRỜI. The tests run with Node.js built-ins and synthetic data. They are not an integration test against Backblaze B2 or Sigstore production services and do not certify provider configuration.

## B2 Object Lock test scope

The contract requires:

- Bucket Object Lock enabled.
- Default retention in **COMPLIANCE** mode, with a valid duration (1–3000 days for this policy).
- No governance-bypass setting accepted by the local policy.
- Each checkpoint object reports COMPLIANCE mode and a future retainUntil.
- Object digest metadata is valid SHA-256 when supplied.
- Writes use create-only semantics (If-None-Match: *); an existing checkpoint ID cannot be replaced.
- Delete is denied while COMPLIANCE retention is active.

The fake adapter is in-memory. It tests expected policy behavior, not B2 API semantics, bucket creation, versioning, lifecycle rules, account permissions, or actual WORM guarantees. The real B2 API adapter must later be checked against current official documentation and a separately approved disposable test bucket.

## Sigstore keyless test scope

The normalized evidence policy requires:

- Exact OIDC issuer, certificate identity/SAN and workflow ref allowlists.
- Certificate validity interval and Rekor integrated time consistency.
- A valid artifact SHA-256 matching the independently expected checkpoint digest.
- Signature material and Rekor log index/log ID/inclusion proof presence.
- Three separately injected verifiers must each return exactly true: certificate chain, artifact signature, and Rekor inclusion proof.
- Wrong issuer/identity/workflow, digest substitution, invalid time, absent proof, missing verifier, or any failed cryptographic stage is rejected.

The test fixture uses synthetic signature/proof strings. It does not parse a real Sigstore bundle, validate Fulcio certificate chains, implement DSSE/in-toto verification, calculate a Merkle inclusion proof, or connect to Rekor. The production adapter must use official Sigstore verification libraries and be tested against captured, non-sensitive public test fixtures before any identity is trusted.

## Threats and explicit limits

- A correctly signed artifact does not prove the GitHub workflow itself is benign. A compromised allowed workflow/repository can still produce an identity that matches policy.
- Pinning only a repository identity is insufficient. Production policy must bind issuer, exact workflow path, protected branch or immutable ref, repository owner/name, and expected artifact digest.
- Rekor inclusion evidence must be cryptographically verified against a trusted log key/checkpoint; checking that fields merely exist is not enough.
- B2 COMPLIANCE retention is not the same as independent administration. Account ownership, credentials, bucket policy, recovery and monitoring remain separate concerns.
- No provider credentials may be placed in this PR, GitHub Actions secrets, local files, or test fixtures during this phase.

## Run

```bash
node --test 05_OPEN_SOURCE_LAB/event-inbox/provider-security-contract.test.mjs
```

## Exit criteria before live integration

1. All synthetic tests pass.
2. An independent reviewer approves the exact B2 API adapter and Sigstore bundle-verification implementation.
3. A disposable provider test environment is explicitly approved, with least-privilege credentials and no access to SÁCH TRỜI production data.
4. Negative tests demonstrate overwrite/delete denial, retention-policy inspection, certificate identity rejection, signature rejection, and Rekor inclusion rejection against real provider-generated fixtures.
5. Key ownership, rotation, revocation, recovery, audit and independent verifier trust-root distribution are documented.
6. Only after a separate explicit approval may any production provider credential, bucket, signing identity or SÁCH TRỜI integration be created.

**Current decision: NOT READY for provider access or production integration.**


## Follow-up hardening

The B2 policy also rejects an object retention deadline shorter than the configured bucket default retention period. This is a conservative checkpoint policy for this project; the live adapter must still read back the provider's effective retention metadata rather than infer it from the request. The test suite includes shortened-retention and bypass-configuration negative cases.

