# Signed Approval v2 — SQLite Ledger Adapter (synthetic prototype)

## Purpose

Persist the exact Approval v2 binding only after the unified signed trust-chain verifier has authenticated the Registry, Policy Decision, Approval JWS, and the injected approver identity check.

The persisted Approval v2 record includes:

- approval ID, approver ID, Task ID, canonical Plan hash;
- exact capabilities and resource scopes;
- approval time window and a SHA-256 digest of the nonce (never the raw nonce);
- `policyDecisionId` and `policyDecisionDigest` from the Approval v2 record whose signed JWS was verified against the signed Policy Decision.

## Migration

SQLite ledger schema v2 adds nullable `policy_decision_id` and `policy_decision_digest` columns. Existing schema-v1 approvals are preserved and migrated with both fields NULL. New Approval v1 records remain supported with NULL policy-decision fields. Approval v2 records require both fields and validate the ID and SHA-256 digest format. A partial binding is rejected.

The migration is additive and preserves existing approval rows, nonce reservations, execution claims, and ledger events. The schema version is advanced only after both columns are present.

## Verification and atomic write

`verify_and_record_signed_approval_v2` owns the nonce callback; callers cannot override it. The unified verifier performs signature, trust-root, Registry, Policy, Approval v2, Task, Plan, capability, resource, expiry, revocation, and identity checks before invoking the callback. The callback checks the exact approval ID and nonce and then calls `SQLiteSafetyLedger.reserve_approval`, which atomically inserts the immutable approval row, nonce digest reservation, and audit event in one SQLite transaction.

Replay after process/database reopen is rejected. The ledger stores the policy-decision ID and digest as immutable columns and includes them in the approval-reserved audit event. The raw nonce is not stored.

## Limits

- This is synthetic contract and adapter testing, not production authorization.
- Trust roots, signing keys, identity verification, trust distribution, and revocation remain prototype/injected inputs.
- SQLite on local storage is not tamper-evident against its file owner and does not establish network-filesystem or multi-host safety.
- No KMS/HSM, production identity provider, approval UI, Executor, shell, network, plugin invocation, production data, secrets, Worker changes, or deployment.
