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


## 3A. Dependency evaluation — 2026-12-05

The Orchestrator adapter currently imports only Python standard-library modules. Its exact-head GitHub Actions job uses CPython 3.12 and runs `python -m unittest -v`; the repository's unrelated LangGraph environment has a separate requirements file and is not an appropriate dependency source for this adapter.

### Candidate comparison

| Candidate | Ed25519 | Python/platform evidence | License | Assessment |
|---|---|---|---|---|
| PyNaCl 1.6.2 | Yes, via libsodium | PyPI metadata states Python >=3.8; project documents binary wheels for Windows and Linux, with bundled libsodium | Apache-2.0 | Preferred candidate for an isolated adapter extra |
| cryptography 51.0.1 | Yes | Python >=3.9; current installation docs list Windows 64-bit and Linux platforms, and wheels are published | Apache-2.0 OR BSD-3-Clause (verify exact release metadata before redistribution) | Strong alternative; broader package surface than required |

Evidence reviewed:
- PyNaCl package metadata and wheel/platform notes: https://pypi.org/project/PyNaCl/ and https://pynacl.readthedocs.io/en/latest/
- PyNaCl project package metadata: https://github.com/pyca/pynacl/blob/main/pyproject.toml
- cryptography package metadata: https://pypi.org/project/cryptography/
- cryptography supported-platform installation matrix: https://cryptography.io/en/stable/installation/

### Decision

**Preferred for the next isolated prototype: PyNaCl 1.6.2**, pinned exactly, installed only by an optional approval-verifier dependency file. Keep the Orchestrator core and fake-transport adapter standard-library-only. Do not add PyNaCl to a global/root requirements file.

Reasons:
- It directly exposes Ed25519 signing and verification through libsodium.
- The documented Windows/Linux wheel strategy reduces the need for local native compilation.
- Python >=3.8 is compatible with the observed CPython 3.12 CI runtime.
- Apache-2.0 is compatible with the project's open-source direction, subject to normal license notice retention.

This is a candidate selection, not yet an integration result. No dependency has been installed in the user's environment, no wheel has been tested on the user's Windows laptop, and no Ed25519 verifier has been connected to Stop. The next engineering change should add a separate optional dependency file, a standalone verifier module and a dedicated CI job that installs the pinned package on Windows and Ubuntu. The default standard-library test job must continue to pass without installing PyNaCl.

### Acceptance gate for that prototype

- Pin PyNaCl 1.6.2 and record the package hash(es) used by CI before production packaging.
- Install from binary wheels on Windows x64 and Ubuntu x64 using CPython 3.12; fail the job if a source build is attempted.
- Test a published Ed25519 test vector, valid/invalid signatures, payload mutation, issuer/audience/scope mismatch, expiry, replay after restart and concurrent replay.
- Verify that the issuer private key is never loaded by the adapter; only public verification keys are accepted.
- Keep the HMAC reference verifier isolated and label it non-production.
- Do not enable real Stop dispatch until the issuer, key distribution, revocation, durable shared replay ledger and JCode v1.12 API gates in this document are met.


## 3B. Ed25519 verifier prototype — 2026-12-05

An isolated prototype has now been added at `tools/orchestrator-v2/ed25519_approval_verifier.py`, with the optional pinned dependency in `requirements-approval-verifier.txt` and tests in `test_ed25519_approval_verifier.py`.

Implemented in this prototype:
- PyNaCl `VerifyKey` only; constructor accepts public-key bytes and has no private-key/signing path.
- Strict receipt envelope (`alg`, `payload`, `signature`) and canonical JSON signature verification.
- Required issuer, audience, key ID, JTI, approval ID, action, coordinator, swarm, issued-at and expiry claims.
- Complete expected action/coordinator/swarm scope matching, bounded clock skew and maximum receipt lifetime.
- SQLite WAL + FULL synchronous replay ledger, unique `(issuer, jti)`, and transactional single-use consumption.
- Tests for valid/invalid signatures, signed-payload mutation, issuer/audience/scope/time rejection, replay after verifier restart, and concurrent replay through independent SQLite connections.

The adapter retains an injected verifier boundary and does not import or select a verifier implementation itself. The Ed25519 verifier conforms to that callable contract, and the optional suite exercises injection into `JCodeHarnessAdapter.stop_swarm` using a fake transport. It also checks that an invalid signature never dispatches Stop and verifies the RFC 8032 Ed25519 test vector 1.

**Cross-platform acceptance passed:** PR #290 exact head `24e031c3e20628e2a9bacb81f655a93dad267a5b`, workflow run #47528574927 succeeded. The core suite passed 104 tests (8 optional tests skipped because the core job intentionally has no PyNaCl dependency). The optional PyNaCl 1.6.2 suite passed all 8 tests on Ubuntu and Windows; both jobs installed binary wheels only. The current code is still a prototype: the adapter does not select/configure a production trust service, the replay ledger is local SQLite rather than a shared multi-host service, and key issuance, rotation, revocation and operational recovery remain open go-live requirements.

The earlier standalone workflow was removed after its push runs completed without creating jobs. Cross-platform validation now runs through the conditional Ubuntu/Windows job in the existing Orchestrator workflow on the PR base branch.
