# Fixture Executor Sandbox — Synthetic Prototype

**Status:** isolated prototype; not production-ready  
**Parent:** PR #269 (Approval Verifier ↔ SQLite adapter)

## Allowed operation

The sandbox exposes exactly one operation: `fixture.read` with capability `fixture.read` and resource scope `metadata-read`. It reads a caller-supplied in-memory dictionary and returns a deep copy. It does not mutate the fixture store.

## Required sequence

1. Reject unsupported/multi-step plans, unsupported operation/capability/scope, and missing fixtures.
2. Verify the exact Approval against Task, canonical Plan hash, PolicyDecision, capabilities, resources, and time bounds.
3. Require independently injected policy-decision and identity verifiers.
4. Atomically reserve and persist the complete approval binding through SQLite.
5. Create a single-use execution claim bound to approval/task/plan/capability/resource/scope/operation.
6. Only a newly created claim may transition to running and enter the fixed in-memory fixture reader.
7. Mark the claim succeeded or failed. Replays and every non-created claim are never executed.

## Deliberate exclusions

No shell, subprocess, filesystem access, network, HTTP, plugins, arbitrary function registry, dynamic imports, model calls, scheduler, worker, OS sandbox, container, or production data access. This is a fixed in-process function, not a security boundary against malicious Python code in the same process.

The identity and policy verifiers are injected adapters. Synthetic test callbacks do not authenticate real users, establish consent, or prove production trust. SQLite is local-file storage and does not establish multi-host safety.

## Recovery and idempotency

A replayed approval is rejected by the nonce reservation. A replayed execution claim is never re-entered. If a process dies after claim creation or start, the existing recovery routine marks it `uncertain`; it is not automatically retried.

## Validation

The tests use temporary SQLite databases and synthetic fixtures only. They cover allowed execution, replay, non-allowlisted operations, multi-step plans, scope expansion, policy/identity denial, missing fixture, restart recovery, and read-only fixture behavior.

No learner data, Topic State, Event Log, Notion, Dropbox, Cloudflare Worker, secrets, production app, or deployment is accessed or modified. Draft PR only; no merge or deployment is authorized.
