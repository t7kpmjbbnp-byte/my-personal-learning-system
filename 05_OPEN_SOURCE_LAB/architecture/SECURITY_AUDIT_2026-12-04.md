# Security audit — AI execution safety prototype (2026-12-04)

## Executive result

**Disposition: prototype-only; not approved for production execution.**

The reviewed chain establishes useful fail-closed contracts and a narrow synthetic read-only execution path. The current evidence supports deterministic contract behavior and local SQLite concurrency from threads and independent processes. It does not establish authenticated human approval, cryptographic policy provenance, OS-level isolation, tamper-evident audit, network-filesystem or multi-host durability, or safe execution of external side effects.

No production runtime, learner data, Notion records, Cloudflare Worker, secrets, or deployed services were changed during this audit.

## Scope reviewed

- Architecture and role boundaries: `SINGLE_COORDINATOR_BOUNDARIES.md`
- Versioned contracts: `agent-contracts.v1.schema.json`
- Permission Gate and Approval Verifier: `permission_gate_prototype.py`
- SQLite Approval / Execution Claim ledgers: `sqlite_safety_ledger.py`
- Approval-to-ledger adapter: `approval_ledger_adapter.py`
- Fixture-only executor: `fixture_executor_sandbox.py`
- Synthetic, adversarial, cross-platform, and independent-process CI tests in the same contracts directory
- Validation workflow: `.github/workflows/open-source-lab-validation.yml`

This was a source-and-test review, not a formal penetration test, cryptographic review, production deployment review, or operating-system sandbox assessment.

## Findings

### F-01 — No production trust roots or authenticated identity adapter

**Severity: Critical for production use; expected limitation of this prototype.**

The verifier intentionally accepts injected `policy_decision_verifier` and `identity_verifier` callbacks. Tests commonly inject lambdas that return `True`. Missing adapters fail closed, which is correct, but no production key management, signed policy-decision format, authenticated user session, revocation, or identity-provider integration exists.

The current identity callback receives `approverId`, `approvalId`, and `nonce`, rather than a signed approval envelope or canonical digest of the complete approval binding. A production adapter must prove that the authenticated approver approved the exact task ID, canonical plan hash, capability set, resource scopes, expiry, and nonce—not merely that an approval identifier or nonce exists.

**Required before production:** define a versioned signed approval envelope; bind the signature to a canonical digest of the complete approval payload; verify issuer, audience, approver identity, expiry, key status/revocation, and nonce; use a trusted authenticated approval channel. Do not substitute a boolean callback or client-provided identity.

### F-02 — SQLite triggers are not tamper-evident against the database owner

**Severity: High for audit integrity.**

The ledger creates triggers that reject ordinary UPDATE/DELETE operations on approval, nonce, event, and claim records. These controls protect against accidental mutation through the intended API. A process or operator with write access to the SQLite file can still alter the database, drop triggers, replace the file, or rewrite history.

The current event ledger is append-only by application convention and SQLite trigger, not a cryptographically verifiable append-only log. It has no signed hash chain, external checkpoint, independent replication, or restore-integrity verification.

**Required before production:** define the threat model and OS file permissions; add a tamper-evident event chain or signed checkpoints; export checkpoints to an independently controlled destination; test backup/restore and integrity verification. Do not describe the current SQLite file as immutable against its owner.

### F-03 — Fixture executor is not an OS security sandbox

**Severity: Critical for arbitrary or production operations; explicitly out of scope for the prototype.**

The executor runs in the same Python process as its caller. Its fixed `fixture.read` allowlist and the new exact built-in JSON-value validation reduce accidental execution through custom fixture objects, but they do not isolate a malicious module, compromised interpreter, or code already executing in the process.

**Required before any non-fixture operation:** use a separately isolated process/container or OS sandbox with a minimal filesystem view, no ambient credentials, restricted network, resource limits, syscall/process restrictions, and an independently enforced operation allowlist. Prove the isolation with adversarial tests. Do not label an in-process function a security boundary.

### F-04 — Exactly-once external side effects are not established

**Severity: High before adding write operations.**

The ledger can claim an idempotency key once and conservatively move in-flight claims to `uncertain`. This prevents the current executor from replaying a non-new claim. It cannot make a future external side effect and the SQLite state transition atomic. A crash after a remote side effect but before recording success remains ambiguous.

**Required before write-capable execution:** use downstream idempotency keys or a transactional outbox/receiver protocol, explicit reconciliation for uncertain outcomes, and tests that inject crashes before and after every side-effect boundary. Until then, keep operations read-only or synthetic.

### F-05 — Concurrency evidence is limited to same-host local SQLite

**Severity: Medium; evidence gap.**

PR #276 now adds six-process races for duplicate nonce reservation and idempotency-claim creation, each using independent SQLite connections. This is useful same-host process-level evidence. It does not prove network-filesystem behavior, multi-host coordination, power-loss durability, or recovery under storage corruption.

**Required before production:** retain the documented single-host/local-filesystem constraint; add crash/restart and backup/restore tests, storage-corruption recovery tests, and repeat concurrency tests on every supported deployment filesystem. Do not infer multi-host safety from local process tests.

### F-06 — Registry provenance and schema enforcement remain adapter-dependent

**Severity: High before production.**

The Permission Gate checks registry status, expiry, operations, and scopes and fails closed when the registry verifier is absent or false. The verifier callback is still an injected trust root, and the registry is not yet a signed, versioned, independently administered production registry. PR #275 adds a fail-closed rejection for duplicate capability identifiers; that closes the order-dependent last-record-wins behavior in this prototype, but does not authenticate registry provenance.

**Required before production:** version and schema-validate registry entries, verify signed provenance and issuer, define revocation and expiry, and bind the decision to an immutable registry snapshot/version digest.

### F-07 — UI end-to-end verification was not run by this CI workflow

**Severity: Low for this safety prototype; separate app-quality gap.**

The workflow's Playwright job is gated to a dedicated branch-name prefix and was skipped for these contract PRs. Contract CI therefore does not verify the SÁCH TRỜI UI, real device behavior, or the actual app-to-coordinator integration.

**Required before app integration:** run the dedicated Playwright workflow on its intended branch and test actual iPhone/laptop flows separately. Do not treat the skipped job as a pass.

## Positive controls observed

- Contracts use closed object shapes and schema versioning.
- Missing policy, identity, registry, or nonce adapters fail closed.
- Approval binding checks task, plan hash, capabilities, resources, and time window.
- SQLite uses transactions with `BEGIN IMMEDIATE`, uniqueness constraints, and conservative state transitions.
- Approval/nonce/event/claim records have ordinary SQL update/delete guards.
- Idempotency-key conflicts and replay are tested.
- In-flight claims are recovered as `uncertain`, not silently retried.
- The executor is currently limited to one synthetic read-only fixture operation.
- PR #275 rejects duplicate registry capability IDs instead of resolving conflicts by input order.
- PR #276 tests duplicate nonce and idempotency-claim races across six independent processes on one host.
- CI uses read-only repository permissions for the validation workflow and does not deploy.

## CI evidence at audit time

- PR #271 adversarial concurrency suite: 83 tests passed on Ubuntu and Windows.
- PR #272 policy binding / uncertain outcome suite: 87 tests passed on Ubuntu and Windows.
- PR #273 malformed-input / fixture validation suite: 93 tests passed on Ubuntu and Windows.
- PR #275 duplicate-registry rejection suite: 94 tests passed on Ubuntu and Windows.
- PR #276 independent-process SQLite concurrency suite: 96 tests passed on Ubuntu and Windows.
- Source Engine and metadata-only Dropbox watcher validation passed on the PR #273 run.
- Playwright universe smoke was skipped by the workflow path condition on these PRs.

These results are test evidence for the listed synthetic cases only; they are not a security certification.

## Release gates

Do not merge the stacked prototype chain as production authorization or enable autonomous execution. Before a reviewed integration PR can be considered, complete at minimum:

1. Production-grade signed approval and policy trust adapters.
2. Independent, authenticated human approval UX and revocation.
3. A separately isolated Executor with a documented threat model.
4. Tamper-evident audit and backup/restore verification.
5. Crash/restart, backup/restore, and storage-corruption recovery evidence beyond the now-passing same-host process concurrency tests.
6. Explicit uncertain-outcome reconciliation and downstream idempotency for any side effect.
7. Dedicated app-level integration and device tests.
8. Human security review of the final integrated diff.

## Current disposition

Keep PRs #264–#276 as Draft and unmerged. Continue only with isolated tests and documentation until the release gates above are met. No Worker, secrets, production learning data, or deployed application changes are authorized by this audit.
