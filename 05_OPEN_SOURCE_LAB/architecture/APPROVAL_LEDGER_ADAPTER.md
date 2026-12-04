# Approval Verifier to SQLite Ledger Adapter — Synthetic Integration

**Status:** experimental contract/integration prototype only  
**Parent:** PR #267 (SQLite safety ledgers)  
**Scope:** connect the approval-verification decision path to atomic persistence of the complete approval binding.

## Flow

1. The verifier validates Approval, Task, Plan, and PolicyDecision contracts.
2. It checks the independent policy-decision verifier and requires the policy result to be allow.
3. It checks exact task, canonical plan hash, capabilities, resources, and approval time bounds.
4. It invokes the separately injected identity verifier.
5. Only after those checks does the verifier invoke the nonce-reservation callback.
6. The adapter checks the callback's approval ID and nonce against the verified object, then calls SQLiteSafetyLedger.reserve_approval(approval, now).
7. The ledger stores the full approval binding and nonce digest in one BEGIN IMMEDIATE transaction. A duplicate approval ID or nonce returns false; the verifier fails closed.

## Trust boundary

Synthetic callbacks do not establish production trust. The identity verifier and policy-decision verifier must be independently trustworthy before any real use. This adapter does not authenticate a human, verify signatures, provide an approval UI, establish consent, or validate registry provenance.

The callback stores the complete approval object only after verifier checks. It does not create an execution claim. claim_execution remains a separate record-only API and does not execute the operation.

## Tests

Synthetic tests cover successful full-binding persistence, duplicate replay, replay after database close/reopen, identity failure, policy denial, plan mismatch, and ledger reservation failure. The existing cross-platform workflow discovers all test_*.py files under this contracts directory.

No learner data, Topic State, Event Log, Notion, Dropbox, Worker, secrets, production app, or deployed service is accessed or modified. No merge or deployment is authorized.
