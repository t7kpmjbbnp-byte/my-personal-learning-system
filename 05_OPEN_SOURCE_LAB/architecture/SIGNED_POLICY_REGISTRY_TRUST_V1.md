# Signed Policy Decision + Registry Provenance v1

**Status: synthetic verifier prototype only. Not production authorization.**
**Parent:** Draft PR #277 Signed Approval Protocol v1.

## Independent authorities

The Registry Authority and Policy Authority use distinct signing-key purposes:
- `registry-signing` signs versioned capability registry snapshots.
- `policy-signing` signs policy decisions.
A key trusted for one purpose cannot sign artifacts of the other purpose. Both authorities are separate from the Coordinator and Executor.

## Registry snapshot

A registry JWS binds issuer, audience, artifact ID, sequence, issue/not-before/expiry, payload digest and the exact registry payload. Each capability record contains status, exact operation allowlist, exact resource-scope allowlist and evidence expiry. Duplicate capability IDs, malformed entries, stale evidence, disabled capabilities, wrong-purpose keys and invalid signatures fail closed.

The caller supplies a minimum accepted sequence. The verifier rejects lower sequence numbers. Production must persist and atomically advance this high-water mark in trusted durable state; an in-memory caller-supplied integer does not prevent rollback across restarts or hosts.

## Signed policy decision

A separate policy-authority JWS binds:
- exact Task ID and recomputed canonical Plan hash;
- allow/deny/needs-review result;
- policy version and digest of the exact policy bundle;
- digest of the exact signed registry snapshot;
- exact allowed and denied capability sets and reason codes;
- evaluation time, issuer, audience, artifact ID and validity window.

An allow decision is accepted only if there are no denied capabilities or reason codes, allowed capabilities exactly equal those used by the Plan, the policy bundle digest matches the caller-supplied bundle, and every Plan operation/resource scope is permitted by the verified signed registry snapshot.

## Verification order

1. Verify registry JWS signature against a trust snapshot and registry-signing key purpose.
2. Validate registry payload, freshness, sequence floor, and capability uniqueness.
3. Verify policy JWS signature against a separately supplied trust snapshot and policy-signing key purpose.
4. Bind policy decision to Task, canonical Plan hash, exact registry snapshot digest and exact policy bundle digest.
5. Recheck each planned capability, operation, resource and scope against the signed registry.
6. Only a clean allow result may be passed to the separate signed-approval verifier from PR #277.

A signed policy decision is not user approval. A signed registry does not authorize execution. The signed approval protocol remains a separate gate.

## Rotation, revocation and anti-rollback

Each trusted key record carries purpose, status, not_before, signing_not_after and not_after. Retired verify-only keys may validate artifacts issued before signing_not_after, up to not_after. Revoked keys and revoked artifact IDs are rejected.

Production requires authenticated and freshness-bounded trust distribution, independent key custody, revocation feed, durable sequence high-water mark, and incident procedures. The prototype accepts trust snapshots, revocation sets and sequence floors as caller inputs; it does not implement their persistence or authentication.

## Non-goals

No production signer, KMS/HSM, identity provider, policy deployment service, registry publisher, trusted distribution channel, durable anti-rollback store, Coordinator integration, Executor, shell, network, plugins, learner data, Notion, Worker, secrets or deployment is included. Tests use ephemeral Ed25519 keys and synthetic fixtures only.

Passing tests is not a cryptographic audit or production security certification.
