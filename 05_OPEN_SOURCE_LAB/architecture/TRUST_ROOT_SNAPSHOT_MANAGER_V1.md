# Trust Root & Snapshot Manager v1

**Status: synthetic prototype only. Not production trust infrastructure.**
**Parent:** Draft PR #278 (Signed Policy Decision + Registry Provenance).

## Trust hierarchy

- A bootstrap Trust Root public key is pinned out-of-band by the application/operator.
- The root signs versioned trust snapshots using a dedicated trust-root-signing purpose.
- A snapshot distributes subordinate public verification keys, each with a unique key ID, signing purpose, status and validity window.
- Supported subordinate purposes are registry-signing, policy-signing and approval-signing; purpose confusion is rejected.
- Private keys are never stored by this prototype. Tests use ephemeral Ed25519 keys.

## Snapshot contents and verification

A compact EdDSA JWS binds issuer, audience, snapshot ID, monotonic sequence, issue/not-before/expiry timestamps, exact payload and payload digest. The verifier checks the pinned root key ID and signature, canonical JSON/base64url, strict claim shape, issuer/audience, validity window and digest.

The payload contains:
- trustVersion;
- subordinate key records (keyId, purpose, status, public key, notBefore, signingNotAfter, notAfter);
- revoked key IDs;
- revoked artifact IDs.

Duplicate key IDs, unsupported purposes/statuses, malformed key material, invalid key lifetimes and duplicate/malformed revocation entries fail closed.

## Persistence and anti-rollback

TrustSnapshotManager stores the current snapshot and append-only sequence history in SQLite. Installation uses BEGIN IMMEDIATE, a unique sequence key, busy_timeout, WAL mode and synchronous=FULL. Every database connection is explicitly closed after each operation, including read paths, to avoid file-handle leaks on Windows. A lower sequence is rejected. Reinstalling the exact same sequence/digest is idempotent; the same sequence with a different digest conflicts. State survives process restart.

The test suite exercises independent processes racing to install different snapshots at the same sequence. This demonstrates local SQLite serialization under the tested environment only; it does not prove multi-host, network-filesystem, power-loss, backup/restore or adversarial database-owner safety.

## Rotation and revocation

Subordinate key rotation is represented by publishing a higher-sequence root-signed snapshot containing a new key ID and public key. The old key can be retained as verify-only until its verification window ends; new artifacts must be signed by the new active key. Key resolution requires the artifact's signed issuance time and rejects artifacts issued after `signingNotAfter`, even when the old public key remains available for verification until `notAfter`. Revocation is applied from the latest accepted snapshot to key IDs and artifact IDs; callers must check artifact revocation as well as key trust.

Bootstrap root rotation is deliberately not automated. It requires a separately authenticated operator ceremony to pin a new root key, with an independently reviewed transition procedure (for example, dual-control and out-of-band confirmation). Replacing the pin through an untrusted snapshot would defeat the root of trust.

## Explicit limitations

- The bootstrap root pin and issuer/audience configuration are trusted inputs supplied by the caller.
- No authenticated distribution channel, root-key custody, signer, KMS/HSM, hardware protection, key ceremony, independent approver or revocation feed exists.
- The local SQLite file is not tamper-evident against its owner; rows or the file can be altered by a sufficiently privileged local actor.
- No multi-host consensus, remote transactional store, backup/restore integrity, disaster recovery or formal cryptographic review is provided.
- The prototype is not wired into the Coordinator, Permission Gate, Approval Verifier or Executor.
- Passing tests is not a security certification and does not authorize production execution.
