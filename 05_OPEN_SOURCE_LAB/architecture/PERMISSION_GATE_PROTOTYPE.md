# Permission Gate and Approval Verifier — Synthetic Prototype

**Status:** experimental prototype; not production authorization  
**Parent:** PR #265 (versioned contracts)  
**Scope:** pure in-process evaluation of synthetic Task, Plan, Registry, PolicyDecision, and Approval objects.

## Components

- `permission_gate_prototype.py` — deterministic policy decision function. It validates Task/Plan contracts, checks task/plan identity and canonical plan hash, requires an independent registry-evidence verifier, verifies each requested capability against an active registry entry, rejects stale registry evidence, checks operation allowlists and resource scopes, and sends high/critical risk tasks to human review. Any reason code causes a deny or needs-review result; unknown capability and malformed input fail closed.
- `verify_approval` — separate verifier function. It requires an allow PolicyDecision and exact Task ID, canonical Plan hash, capability set, resource scopes, approval time window, and a successful injected identity verifier. It then requires an injected atomic nonce-reservation adapter.
- `test_permission_gate_prototype.py` — synthetic adversarial fixtures only.

## Trust boundaries

The two injected callbacks are interfaces, not implementations:

1. `registry_verifier(registry)` must authenticate registry provenance, integrity, and freshness. The current tests inject a synthetic verifier; they do not prove signed registry evidence or trusted provenance.
2. `policy_decision_verifier(policy_decision)` must authenticate an attestation from the independently operated Permission Gate. A JSON object with `decision: allow` is forgeable by itself; the current prototype does not define or verify production signatures/attestations.
3. `identity_verifier(approver_id, approval_id, nonce)` must be backed by a trusted authenticated approval channel. A non-empty `approverId`, a plan hash, a chat message, or a callback supplied by the Coordinator is not identity proof.
4. `reserve_nonce(approval_id, nonce)` must atomically reserve a nonce exactly once in a durable store. A read-then-write check is race-prone. The current tests use an in-memory set only and do not prove persistence or concurrent correctness.

Both callbacks are absent by default, and the verifier fails closed. The test callbacks are deliberately synthetic and must never be wired to real execution.

## Explicit non-capabilities

- No Executor, shell, filesystem writer, network client, plugin invocation, agent routing, scheduler, or side-effect API.
- No authentication provider, cryptographic signature verification, approval UI, durable approval/nonce store, distributed locking, OS sandbox, or process isolation.
- No production policy integration and no connection to LangGraph, Core Registry runtime, Notion, Dropbox, GitHub write actions, learner data, Cloudflare Worker, or secrets.
- No guarantee against a compromised Python process or malicious caller that controls the injected callbacks.

## Test contract

The CI suite exercises synthetic allow/deny/needs-review paths, malformed inputs, capability and operation allowlists, resource IDs and scopes, stale evidence, plan mutation, exact approval binding, expired approval, absent identity/nonce adapters, policy-deny override attempts, and nonce replay through a test adapter.

Passing these tests demonstrates only the tested pure-function behavior on the CI operating systems. It is not a security certification or production readiness signal.

## Next gates

Before any real integration, separately design and review:
- trusted user identity and authenticated approval UX;
- atomic durable approval and execution-claim storage with crash/restart and concurrency tests;
- independent policy configuration ownership and registry evidence provenance;
- OS-enforced executor isolation and narrow typed operations;
- red-team tests proving Coordinator and specialists cannot bypass policy or approval.

No production activation, merge, or deployment is authorized by this prototype.
