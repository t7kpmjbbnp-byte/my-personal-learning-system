# Signed Approval Protocol v1 — synthetic prototype

**Status: design and synthetic verifier only. Not approved for production.**

## Security profile

Use compact JWS with Ed25519 (EdDSA). The protected header is exactly:
- alg = EdDSA
- kid = trusted signing-key identifier
- typ = sach-troi-approval+jws
- v = 1

Reject unsecured JWTs, algorithm negotiation, embedded keys, jku, x5u,
detached payloads, unknown header members, duplicate JSON members and
non-canonical JSON/base64url. The signature covers the protected header and
exact claims bytes.

## Signed claims and exact binding

The payload binds issuer, audience, approvalId, approverId, Task ID, canonical
Plan hash, exact capability set, exact resource ID/scope/version set, issue
time, not-before time, expiry and one-time nonce. The verifier compares every
claim against Task, Plan and Approval; it recomputes the Plan hash. Substitution,
expansion or mismatch is rejected. No wildcard resource scope is defined.

## Trust snapshot and key lifecycle

The verifier receives an explicit trust snapshot from its caller. Each key
record contains a base64url-encoded raw Ed25519 public key, status,
not_before, signing_not_after and not_after timestamps. The signing cutoff
must not exceed the verification cutoff. Tokens issued at or after the signing
cutoff are rejected even when the key remains verify-only for older tokens.
Only active and verify-only keys are accepted.
Unknown, malformed, revoked or out-of-window keys fail closed.

Rotation:
1. Publish the next public key in an independently authenticated trust
   snapshot before signing with its new unique kid.
2. Switch the signer to the new private key.
3. Set the previous key's signing_not_after to the rotation instant, then keep
   it verify-only until its bounded not_after verification deadline for
   approvals already issued under it.
4. Remove the old key after those approvals expire.
5. On suspected compromise, revoke the key immediately; all its approvals fail.

This prototype accepts an independently supplied revoked approval-ID set.
Production needs a freshness-bounded authenticated revocation feed or online
status service; stale or unavailable trust/revocation state must deny.

## Verification and execution boundary

1. Parse strict compact JWS and enforce canonical encodings.
2. Enforce the fixed header profile and trusted kid.
3. Verify Ed25519 signature before trusting claims.
4. Validate claims, issuer, audience, key status and key validity.
5. Enforce not-before, expiry, issue time and approval revocation.
6. Compare approver, approval ID, Task ID, recomputed Plan hash, exact
   capabilities, resources, timestamps and nonce.
7. Only after success does the synthetic signed-approval ledger adapter atomically
   reserve the nonce in the existing SQLite ledger.

A valid signature alone is not authorization to execute. The Permission Gate,
Approval Verifier, atomic nonce ledger and Executor remain separate controls.

## Trust and identity caveats

The trust snapshot must be authenticated and integrity-protected by a separate
trust-management channel. Tests inject an in-memory snapshot and ephemeral
private key only. This is not a production KMS/HSM, identity provider, login
session, approval UI or revocation service.

The signed approverId is only a subject claim authenticated by the trusted
issuer. Production must establish how the issuer authenticates a human,
confirms explicit approval, handles account recovery and maps the subject to
an authorized principal. A valid signature alone does not prove that a real
human knowingly approved an action.

## Non-goals and release gates

No real identity provider, private-key storage, secrets, KMS/HSM, policy
signature, registry provenance, nonce persistence, executor, shell, network,
plugin, filesystem write, learner data, Notion record, Worker or deployment
is integrated. Before production: independent cryptographic review, trust
root distribution, key custody/rotation/revocation runbooks, clock policy,
durable nonce reservation, tamper-evident audit, threat model and recovery
tests.

Passing synthetic tests is evidence for this implementation and fixtures only,
not a formal cryptographic review or production security certification.
