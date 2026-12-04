# SQLite Approval and Execution-Claim Ledgers — Synthetic Prototype

**Status:** experimental, local-only persistence prototype  
**Parent:** PR #266 (Permission Gate and Approval Verifier)  
**Dependency:** Python standard library only (`sqlite3`); no runtime package installation  
**Scope:** durable recording of synthetic approval bindings, nonce reservations, execution claims, and audit events. It does not execute work.

## Data model

- `approval_records`: immutable approval binding (approval ID, task ID, plan hash, capability set, resource scopes, approver label, timestamps, and a SHA-256 digest of the nonce). The raw nonce is not stored.
- `nonce_reservations`: unique nonce digest and approval ID. The approval record and nonce reservation are inserted in one `BEGIN IMMEDIATE` transaction.
- `execution_claims`: one claim per idempotency key, bound to an existing approval, task, plan hash, approved capability, approved resource ID/scope, and an operation label. Reusing the same key with the same binding returns `replay`; reusing it with a different binding returns `conflict`.
- `ledger_events`: append-only event records for approval reservation and claim state transitions. Event details intentionally omit raw nonce and operation input payloads.

## State and crash behavior

`claimed → running → succeeded | failed | uncertain | blocked`

- Only the declared state transitions are accepted by SQLite triggers.
- Identity fields on claims cannot be updated; claim rows cannot be deleted.
- Approval, nonce-reservation, and audit-event rows reject update/delete operations.
- `recover_inflight(now)` moves any remaining `claimed` or `running` claim to `uncertain`. It never automatically retries work. An uncertain claim requires human reconciliation before any future system could consider another attempt.
- Claim creation is a ledger write only. The operation label is recorded, not authorized or checked against a production operation allowlist. A separate trusted policy/plan verifier must validate the operation before any future executor could act. There is no executor, callback, shell, network, plugin, file writer, or side effect.

## Atomicity and local durability

- Each mutating operation uses a fresh SQLite connection and `BEGIN IMMEDIATE` to serialize writers before checking uniqueness and applying changes.
- `busy_timeout` is configured and `synchronous=FULL` is requested.
- The CI test suite uses a temporary file-backed database, closes/reopens it, checks duplicate nonce atomicity, exercises concurrent same-key claims from independent connections in threads, and verifies crash-recovery state transitions.
- SQLite is intended here for one trusted local host and local filesystem. Do not put this database on a network share or treat it as a distributed/multi-host coordination service.
- These tests do not prove power-loss durability on every filesystem, multiprocess/multi-host correctness, backup/restore, corruption recovery, or tamper resistance against an administrator who can edit the database file.

## Trust boundaries and limitations

1. `reserve_approval` assumes the supplied approval has already passed independent policy-attestation and identity verification. It validates shape and time bounds but does not authenticate a human, verify a cryptographic signature, or establish consent.
2. A nonce digest prevents the raw nonce from being stored, but SHA-256 hashing is not a signature or identity proof.
3. SQLite triggers provide application-level immutability constraints, not a tamper-proof WORM ledger. A privileged database owner can replace or alter the file.
4. The prototype does not yet connect the ledger to `verify_approval`; a future integration must pass an adapter that atomically persists the complete approval binding, not merely reserve a nonce in isolation.
5. No production Executor, OS sandbox, authenticated approval UX, durable external identity provider, distributed lock, or production policy/registry attestation exists.

## Safety

No learner records, Topic State, Event Log, question bank, Notion, Dropbox, Cloudflare Worker, secrets, production app, or deployed service are read or modified. No merge or deployment is authorized by this prototype.
