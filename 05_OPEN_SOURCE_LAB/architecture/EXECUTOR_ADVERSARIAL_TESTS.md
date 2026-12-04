# Adversarial Executor Concurrency and Fault Tests

**Status:** synthetic-only validation suite; stacked on the fixture executor prototype.

## Threat cases exercised

- Eight independent SQLite connections race with distinct approvals/nonces but one shared idempotency key. Exactly one may create and complete the claim; the other requests must observe conflict and must not enter the fixture reader.
- Eight independent connections race to reserve the same approval nonce. Exactly one reservation may succeed.
- Start-transition failure leaves a claim in `claimed`; recovery must mark it `uncertain`, never execute it.
- Finish-transition failure is reported as `uncertain`; recovery conservatively marks the still-running claim `uncertain`.
- An existing idempotency key cannot be rebound to a different operation.

The tests use thread concurrency and multiple SQLite connections to one temporary local database. They do not prove multi-process, multi-host, network-filesystem, power-loss, or production workload guarantees. They do not constitute a formal security proof.

No learner data, external service, production database, secrets, deployment, or real executor is involved.
