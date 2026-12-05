# Orchestrator v2 prototype

This directory contains an isolated, standard-library-only SQLite prototype for
the SÁCH TRỜI Task → Attempt → Worker → Evidence → Verification model.

## Run tests

```bash
python -m unittest -v
```

No network access, paid API, hosted database, cloud GPU, or real JCode runtime is
used. The test signature verifier is a test double only; it is not production
cryptography and must never be used to authorize real actions.

## Core invariants

- One Task may have multiple Workers within one Attempt.
- A Worker submission does not complete its Task.
- A Wait barrier uses WAIT_COMPLETED / WAIT_TIMED_OUT, never Task success states.
- Evidence binds Project, Task, Attempt, Worker, and exact JCode session.
- Artifact digests are recalculated from the supplied artifact payload.
- Signature verification and acceptance evaluation are injected, mandatory
  trust boundaries. Missing verifiers fail closed.
- Only an ACCEPTED independent verification may complete a Task.
- Retries create a new Attempt and preserve earlier evidence and verification.
- Idempotency binds the complete canonical request digest.
- SQLite Event Log blocks ordinary UPDATE and DELETE statements. This does not
  protect against an actor who can directly modify or replace the database file.

## Execution policies

- `ALL_REQUIRED`: every dispatched Worker must submit evidence; any failed,
  stopped, timed-out, or missing worker prevents acceptance.
- `ANY_ACCEPTED`: all dispatched workers must reach a terminal state before
  verification; the evaluator decides whether at least one valid result is enough.
- `QUORUM`: all dispatched workers must reach a terminal state and the number
  of workers with signature-valid evidence must meet `quorum_required`.

The prototype intentionally waits for all dispatched workers to become terminal
before verification, including ANY_ACCEPTED and QUORUM. This avoids marking a
Task complete while other workers remain active. A later adapter may implement
early cancellation only with explicit, tested semantics.

## Migration

`migrate_v1.py` reads a v1 SQLite database read-only and writes a new v2 file.
It refuses to overwrite an existing target, checks SQLite integrity, preserves
the original Event Log IDs and stores legacy task payloads, waits, and
idempotency records as opaque `legacy_records`. Legacy evidence is marked
`LEGACY_UNVERIFIED`; it is never promoted to trusted evidence.

Example:

```bash
python migrate_v1.py old.sqlite new-v2.sqlite
```

The source database is not modified. This migration is a prototype and must pass
the migration and rollback acceptance suite before any real user database is
considered.

## Security hardening in this draft

- Historical task success imports as `INCOMPLETE` when execution history exists;
  it cannot unlock dependent tasks without new v2 verification.
- Historical workers import as stopped, never revived as live runtime sessions.
- Attempt numbering uses the historical high-water mark and preserves retry limits.
- Legacy idempotency records use a composite project/key identity.
- Resource-version entries require unique resource IDs and explicit versions;
  capability-context digests must be SHA-256 formatted.
- Verification callbacks run outside write transactions; the exact snapshot is
  rechecked before committing a decision.
- `ANY_ACCEPTED` and `QUORUM` require per-worker criterion results, preventing
  partial results from different workers being combined into one passing result.

- Signed verifier requests are persisted per Attempt before dispatch to the
  independent verifier; the request record is append-only under ordinary SQL.
- The Orchestrator consumer verifies the signed decision, compares issuer,
  audience, project, task, attempt, plan, criteria, policy, nonce, evidence and
  resource digests, and checks worker/criterion acceptance semantics.
- Signature verification runs outside the write transaction. A fresh
  Task/Attempt/Worker/Evidence snapshot is compared under `BEGIN IMMEDIATE`;
  Task and Attempt transitions use conditional compare-and-swap updates.
- The signed decision envelope and request digest are retained in the append-only
  Event Log for audit. Replays cannot complete a Task that is no longer awaiting
  verification.
- A durable nonce ledger has a unique issuer/audience/nonce key and is written
  in the same SQLite transaction as the Verification Decision, evidence status,
  Task/Attempt transition and Event Log entry. A rollback releases the nonce;
  a committed decision permanently consumes it.
- Recovery tests simulate process termination after signature verification and
  an abort during the commit transaction, reopen the database, and confirm that
  no partial verification/nonce/event state survives and that safe retry works.
- A two-connection race test synchronizes independent SQLite connections at
  signature verification and confirms exactly one commit, one verification run,
  one consumed nonce and one terminal Event Log event.
- These controls are a local prototype. The registered request still must be
  created by a trusted Orchestrator path, and the injected signature verifier
  must be replaced by an authenticated production verifier before use.

## JCode adapter readiness

The post-recovery assessment is recorded in
`docs/architecture/JCODE_ADAPTER_READINESS_REVIEW.md`. The current decision is
NO-GO for a real Swarm adapter until the canonical upstream source/commit is
reconciled and typed, version-negotiated Swarm operations are publicly available.
The read-only Plan-mode pilot is not evidence of real Swarm integration.


## JCode Harness adapter contract (fake transport only)

- `jcode_harness_adapter.py` adds a local SQLite transactional outbox for
  coordinator-scoped spawn intents, canonical request digests and exact
  server-generated worker session IDs.
- Every retry reconciles the stable idempotency key with the remote server
  before attempting a spawn. The server must independently guarantee durable
  idempotency; client-side lookup alone cannot prevent concurrent duplicate
  dispatches.
- If the remote spawn commits but the response is lost, the outbox remains
  `INTENT`; after restart the adapter looks up the same key and records the
  original session without issuing another spawn.
- The adapter fails closed on Harness versions below 1.12, missing
  `swarm_control_v1`, changed request payloads under a reused key, and
  responses whose idempotency key, request digest or exact worker session ID
  are missing or mismatched.
- `test_jcode_harness_adapter.py` uses an in-memory fake transport. These tests
  validate the client/outbox contract only; they do not establish that the
  proposed Harness API exists, connect to a JCode daemon, or prove upstream
  server-side idempotency.
- Typed list-members is implemented against the proposed v1.12 fake-transport contract. Stop now fails closed unless an injected trusted approval verifier authenticates the receipt and exact action/coordinator/swarm scope; the unit-test verifier is only a test double, not production cryptography. Report remains untrusted diagnostic data. Real Unix/Windows daemon integration remains blocked on implementing and validating the upstream Rust Harness v1.12 API.

- Add a typed read-only `list_members` snapshot with strict coordinator/swarm binding, unique exact worker session IDs and required status fields. The result is marked informational-only and is not accepted as task-completion evidence.
- Add a separate durable await ledger: stable await key + canonical request
  digest maps to the exact typed `dependency_id`. Restart recovery reconciles
  the remote wait before creating another one; completion and timeout flags
  cannot both be true. No dependency ID is parsed from summary prose.


## Approval key management

The HMAC approval verifier is a local reference implementation only. Production destructive actions remain blocked pending asymmetric issuer/verifier separation, key lifecycle controls and a shared durable replay ledger. See [`JCODE_APPROVAL_KEY_MANAGEMENT_DESIGN.md`](../../docs/architecture/JCODE_APPROVAL_KEY_MANAGEMENT_DESIGN.md) for the production security gate.


## Optional Ed25519 verifier prototype

- `ed25519_approval_verifier.py` is isolated from the standard-library core and requires the separately pinned `requirements-approval-verifier.txt` extra.
- The verifier accepts issuer public keys only; the private signing key remains outside the adapter.
- Receipts are signed over canonical JSON and checked for issuer, audience, key ID, exact action/coordinator/swarm scope, issue/expiry bounds and signature validity.
- A SQLite WAL replay ledger consumes each `(issuer, jti)` once using `BEGIN IMMEDIATE`; the test suite covers restart persistence and a two-connection race.
- Run the optional suite from this directory after installing the extra:

```bash
python -m pip install --only-binary=:all: -r requirements-approval-verifier.txt
python -m unittest -v test_ed25519_approval_verifier.py
```

The normal Orchestrator test suite remains standard-library-only. The optional PyNaCl suite covers the RFC 8032 known-answer vector, signature and scope validation, replay after restart, concurrent replay, successful verifier injection into `JCodeHarnessAdapter.stop_swarm`, and fail-closed rejection before Stop dispatch. CI run #47528574927 passed all 8 optional tests on Ubuntu and Windows using binary wheels. The verifier is not selected by default or configured as a production trust service; its local SQLite ledger is not a multi-host replay service. Do not enable destructive production dispatch.
