# Approval Verifier + SQLite Ledger Integration

**Status:** synthetic integration test prototype  
**Parent:** PR #267 (SQLite Safety Ledgers)  
**Scope:** connect the existing fail-closed Approval Verifier to atomic persistence of the complete verified approval.

## Data flow

`verify_and_persist_approval()` wraps `verify_approval()` and supplies a narrow nonce-reservation callback. The callback is reached only after policy attestation, schema validation, task/plan binding, exact capability/resource matching, time-window checks, and identity verification have succeeded.

At callback time it checks the exact approval ID and nonce, then calls `SQLiteSafetyLedger.reserve_approval()`. The latter stores the approval binding, nonce digest, reservation row, and audit event in one `BEGIN IMMEDIATE` transaction. A duplicate nonce/approval fails closed without leaving a partial approval record.

The adapter deep-copies the mutable approval/task/plan/policy inputs before verification. The exact approval snapshot that passes validation is the one persisted.

## Test coverage

- Successful verification persists the full task/plan/capability/resource binding.
- Raw nonce is absent from database bytes and audit event payloads.
- Replayed approval after database close/reopen is rejected.
- Invalid policy attestation, failed identity verification, missing adapters, expired approval, and task/plan/capability/resource mismatch create no records.
- Reusing a nonce under a different approval ID creates no partial record.

## Trust and operational boundaries

- CI uses synthetic policy and identity callbacks only. They prove control flow and persistence wiring, not real authentication or cryptographic trust.
- The SQLite ledger is local-file persistence only; it is not a distributed coordinator or tamper-proof WORM store.
- No Executor or side-effect call is present. No production service imports or activates this adapter.
- No learner data, Topic State, Event Log, Notion, Dropbox, Cloudflare Worker, secrets, or deployed application is accessed or modified.
- PR is Draft and unmerged; no deployment is authorized.
