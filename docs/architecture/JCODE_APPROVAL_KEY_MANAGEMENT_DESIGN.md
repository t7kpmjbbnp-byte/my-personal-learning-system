# Approval signing and key-management design

**Status:** design review only; no production key issuer, signing key, daemon integration, or deployment exists.

## 1. Current reference implementation

`approval_verifier.py` currently implements HMAC-SHA256 using Python's standard library. It verifies canonical JSON, issuer/audience, key ID, action/coordinator/swarm scope, issue/expiry bounds, and a durable one-use JTI ledger.

This is useful as a local reference and testable fail-closed boundary. It is not an adequate separation-of-duties design for a distributed approval service: every verifier that holds the shared HMAC secret can also mint valid approvals. Compromise of any verifier therefore compromises the issuer's signing authority.

Do not describe the current HMAC verifier as production-ready or connect it to a real destructive JCode operation.

## 2. Preferred production direction: Ed25519 signatures

Use an asymmetric signature scheme for the production approval receipt:

- Approval issuer holds the Ed25519 private key and is the only component allowed to mint receipts.
- Orchestrator/adapter receives only trusted public keys and verifies signatures.
- Receipt carries an explicit algorithm identifier, issuer, audience, key ID, unique JTI, approval ID, action, coordinator session, swarm, issued-at and expiry.
- Sign a canonical, versioned byte representation. Reject duplicate JSON keys, unknown critical fields, malformed encodings, unsupported algorithms and non-canonical payloads.
- Compare the complete expected scope; never accept a partial action scope.
- Bind approval to one exact action and target. A stop approval must not authorize another worker, swarm, coordinator, project or operation.

Ed25519 is preferred here because it provides issuer/verifier key separation and has compact signatures. The exact implementation library remains a dependency decision, not an assumption.

## 3. Dependency decision gate

Before adding a package, inspect the repository's actual dependency manifests, supported Python versions, Windows/Linux CI matrix, packaging policy and license constraints. Candidate implementations to evaluate include:

- `cryptography` (Ed25519 API): broad ecosystem adoption; verify supported Python/platform wheels and dependency footprint.
- `PyNaCl` (Ed25519): mature libsodium binding; verify native-wheel availability and packaging implications.

Do not silently add either dependency. Record the selected package/version, license, supported platforms, minimum Python version, transitive dependencies and reproducible installation path. If a dependency cannot be installed reproducibly on both the user's Windows laptop and CI, stop and reassess rather than falling back to home-grown cryptography.

The current standard-library HMAC implementation may remain as a clearly labelled test/reference implementation, but production configuration must not silently select it.

## 4. Key lifecycle and operational controls

A production issuer/verifier deployment must define all of the following before enabling destructive actions:

1. **Provisioning:** generate private keys in a trusted environment; never commit keys, write them into source files, or expose them to worker processes.
2. **Storage:** keep private keys in an OS-protected secret store or dedicated signing service. The verifier receives public keys only.
3. **Rotation:** support overlapping key IDs during a bounded migration window; issue with one active key and verify only explicitly trusted active/retiring keys.
4. **Revocation:** publish a trusted key-revocation mechanism and define cache/propagation bounds. Unknown, revoked or retired-out-of-policy keys fail closed.
5. **Receipt lifetime:** use short expiry, bounded clock skew, and explicit issuer/audience. Keep receipt lifetime shorter than the operational approval window.
6. **Replay:** consume `(issuer, jti)` atomically with the authorization decision. The replay ledger must be durable, backed up, access-controlled and protected against rollback/replacement. A multi-host deployment requires a shared transactional replay store; per-process SQLite is not sufficient.
7. **Audit:** append issuer, key ID, approval ID, JTI, action, exact scope, decision and timestamp to a tamper-evident audit trail. Never log private keys or bearer secrets.
8. **Failure policy:** key service outage, replay-store outage, stale revocation data, clock uncertainty, malformed receipt or ambiguous scope means no destructive dispatch.
9. **Recovery:** restore replay state and key metadata together. If replay-ledger integrity cannot be established after restore, disable destructive operations until reconciled.
10. **Human approval:** approval UI must display the exact target and consequence. An approval is not a generic permission token.

## 5. Required verification tests

- Valid Ed25519 receipt accepted once; exact replay rejected after process restart.
- Invalid signature, altered payload, duplicate JSON keys and non-canonical payload rejected.
- Wrong issuer/audience/key ID, revoked key, unsupported algorithm and expired/future receipt rejected.
- Wrong action, coordinator, swarm, project or target worker rejected even with a valid signature.
- Concurrent attempts across independent verifier processes produce exactly one replay-ledger winner.
- Replay-store outage, stale key metadata, key rotation and rollback recovery fail closed.
- Private signing key is absent from adapter configuration, worker environment, repository and logs.
- Windows and Linux CI run the same cryptographic test vectors.

## 6. Go-live checklist

Production destructive dispatch remains **NO-GO** until:
- an independently operated issuer signs approvals;
- verifier-only public-key distribution and rotation/revocation are implemented;
- asymmetric verification is integrated and tested;
- replay protection is durable across all verifier instances;
- exact-scope approval UX and audit are reviewed;
- the real JCode Harness API exposes the required typed operation and authorization boundary;
- an end-to-end staging test proves no dispatch occurs on any failure path.

Until then, the current HMAC code is a reference/test boundary only. No real `stop_swarm` request has been sent.
