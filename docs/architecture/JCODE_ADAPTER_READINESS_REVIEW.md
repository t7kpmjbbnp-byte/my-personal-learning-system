# JCode adapter readiness review

**Review date:** 2026-12-05  
**Scope:** Read-only architecture review after Orchestrator v2 restart/retry/Event Log tests  
**Decision:** **NO-GO for a real Swarm adapter today; GO for a bounded upstream API spike only after source/pin reconciliation.**  
**No upstream JCode source, runtime, GitHub permissions, production data, or deployment was changed.

## 1. Evidence inspected

- `docs/architecture/JCODE_SWARM_CONTROL_API_V1.md` on PR #281's base branch.
- `tools/orchestrator-simulator/README.md` and `orchestrator.py` on PR #281's base branch.
- `docs/engineering/JCODE_GITHUB_PILOT.md` on the repository default branch.
- `.github/workflows/jcode-readonly-pilot.yml` on the repository default branch.
- Orchestrator v2 implementation and signed-decision consumer on PR #289.

The existing design document explicitly describes the simulator as non-integrated and states that no upstream JCode fork/runtime integration has been created. The read-only pilot document says its workflow is proposed/not yet run and requires a successful Actions run plus JCode session evidence before claiming agent execution.

## 2. Source reconciliation — resolved

The two pinned repositories are **different products, not two forks of one codebase**:

| Property | Swarm contract source | Read-only pilot source |
|---|---|---|
| Repository | `1jehuang/jcode` | `cnjack/jcode` |
| Exact commit | `57ef87ac5efc7c53a1b66b5b884ef4104798623e` | `24aba5df9143c4dceb8a67cd9d86ce3b1a8fedac` |
| Implementation | Rust workspace; Cargo.toml package `jcode` v1.4.1 | Go module `github.com/cnjack/jcode`; Go 1.26 |
| Product description | High-performance coding agents; native server-managed Swarm | Terminal/browser/desktop coding agent; agent teams |
| License at pinned commit | MIT, copyright Jeremy Huang (2025) | MIT, copyright Jack (2026) |
| Relevant capability | Native Swarm protocol and worker lifecycle | Agent-team feature, separate Go runtime |

The commit metadata confirms different histories and different implementations. The first pin is a Rust Cargo workspace; the second is a Go module with a different dependency graph and CLI/product architecture. They must not be treated as interchangeable, compatible forks, or one vendor's version of the other.

**Canonical target for the SÁCH TRỜI Swarm adapter: `1jehuang/jcode`.** This is the source already named by the approved Swarm API contract and it is the repository whose source contains the native Swarm protocol. The `cnjack/jcode` read-only pilot is a separate experiment and is not evidence that the selected Rust Swarm runtime has been installed or tested. Keep that pilot isolated; do not silently retarget or combine it with the Rust adapter work.

Source evidence:
- [1jehuang/jcode pinned commit](https://github.com/1jehuang/jcode/commit/57ef87ac5efc7c53a1b66b5b884ef4104798623e)
- [1jehuang/jcode Cargo manifest](https://github.com/1jehuang/jcode/blob/57ef87ac5efc7c53a1b66b5b884ef4104798623e/Cargo.toml)
- [1jehuang/jcode license](https://github.com/1jehuang/jcode/blob/57ef87ac5efc7c53a1b66b5b884ef4104798623e/LICENSE)
- [cnjack/jcode pinned commit](https://github.com/cnjack/jcode/commit/24aba5df9143c4dceb8a67cd9d86ce3b1a8fedac)
- [cnjack/jcode Go module](https://github.com/cnjack/jcode/blob/24aba5df9143c4dceb8a67cd9d86ce3b1a8fedac/go.mod)
- [cnjack/jcode license](https://github.com/cnjack/jcode/blob/24aba5df9143c4dceb8a67cd9d86ce3b1a8fedac/LICENSE)

## 3. Verified API boundary at the selected Rust pin

Direct source inspection at `1jehuang/jcode@57ef87ac5efc7c53a1b66b5b884ef4104798623e` refines the earlier assessment:

| Surface | Verified source behavior | Adapter implication |
|---|---|---|
| Stable Harness API | `jcode-harness-api` declares API major 1, minor 11; versioned NDJSON Hello handshake; session create/attach/send/tool-result operations | Suitable transport/session foundation |
| Harness Swarm runtime command | `RuntimeCommand::Swarm` returns status/config/member data; it is status-oriented, not a typed spawn/list/await/stop command set | Not sufficient for lifecycle control |
| Internal Swarm protocol | Typed `CommSpawn`, `CommList`, `CommAwaitMembers`, `CommStop`, `CommReport`, and related requests exist in `jcode-protocol` | Native lifecycle exists, but is not exported as typed Harness requests |
| Spawn identity | `CommSpawn` accepts `request_nonce`; successful response returns server-generated `new_session_id` | Preserve exact server ID and test nonce dedupe |
| Mutation recovery | `swarm_mutation_state.rs` hashes coordinator + action + spawn parameters (including request nonce), persists final responses, and joins in-flight duplicate calls | Final-response replay TTL is only **30 seconds**; pending state TTL is **30 minutes**. This is not a durable long-term idempotency ledger |
| Await identity | Internal `CommAwaitMembersResponse` is typed (`completed`, member snapshots, summary, `background_started`) but has no `dependency_id`; await state derives/persists the dependency ID and the public tool summary carries it as prose | Add typed `dependency_id` to the Harness response; never parse prose |
| Worker reports | `CommReport` accepts structured status/message/validation/follow-up/tldr fields; `CommReportResponse` returns status/message | A report exists, but it is not automatically a cryptographically authenticated artifact |
| Windows transport | Harness bridge uses transport abstraction with Unix sockets and Windows named pipes | Preserve this abstraction and add Windows CI |

The gap is therefore **not absence of native Swarm functionality**. The gap is that the stable public Harness API v1.11 does not expose the internal typed lifecycle requests and responses. The approved proposal to add a minor-version API (v1.12) remains a reasonable path, subject to upstream source tests and compatibility review.

The native spawn replay implementation is useful but narrower than the Orchestrator needs: its mutation key includes the coordinator session, action, swarm ID, lane, working directory, initial message, request nonce, spawn mode, effort, model and label. Persisted final responses expire after 30 seconds; pending mutation records expire after 30 minutes. The adapter must not assume a timeout followed by a long restart is protected by that short replay cache. A v1.12 extension should accept the Orchestrator's stable idempotency key and persist the key-to-worker-session mapping for a retention period aligned with the Orchestrator's retry/audit horizon. Prove this with a daemon restart and a duplicate spawn test.

The native `request_nonce` and persisted mutation state are promising but must not be assumed to provide an Orchestrator-controlled idempotency key with the exact semantics required. Inspect how the nonce contributes to the mutation key, its persistence TTL, and crash behavior; then prove duplicate spawn after daemon restart against a real pinned runtime.

## 4. Integration risks in Orchestrator v2

The v2 core is deterministic, but its current `spawn()` method persists a worker after receiving worker/session identifiers; it does not call JCode. A production adapter must not simply call remote JCode and then write SQLite without a recovery protocol.

Required ordering and recovery design:

1. Persist a dispatch intent and stable idempotency key in an Orchestrator-owned transactional outbox.
2. Call JCode SwarmSpawn with that exact key.
3. Persist the exact returned session ID and lane ID, then append the dispatch-confirmed event.
4. On restart, reconcile pending outbox entries by repeating the same idempotent spawn request and/or listing coordinator members. Never create a new key merely because the client timed out.
5. Reconcile remote worker states through typed SwarmListMembers snapshots. Unknown or stale states fail closed; never infer completion from chat text.
6. Await through a typed dependency ID scoped to the same coordinator session. Persist the dependency ID before sleeping; restart resumes polling/waiting without duplicating the wait.
7. Retrieve a versioned report/artifact and validate its signature, exact task/attempt/worker/session bindings, artifact digest, resource versions and capability context before evidence submission.
8. Keep JCode lifecycle state separate from authoritative Task state. JCode says a session ended; the independent verifier decides whether evidence satisfies criteria.
9. Stop only through an explicit policy-approved capability. Stop/timeout/failure must never map to Task success.

Without an outbox/reconciliation mechanism, a crash between remote spawn and local persistence can create an orphan or duplicate worker. The current SQLite Event Log alone does not solve this distributed transaction.

## 5. Recommended adapter boundary

The concrete additive API proposal, request/response shapes, capability negotiation, durable idempotency requirements and acceptance tests are specified in [JCODE_HARNESS_API_V1_12_SPIKE_SPEC.md](JCODE_HARNESS_API_V1_12_SPIKE_SPEC.md).


Implement only after the upstream public API exposes typed, version-negotiated operations:

- `connect_and_negotiate(required_capabilities) -> session/client`
- `spawn(coordinator_session, idempotency_key, task_spec) -> {worker_session_id, lane_id}`
- `list_members(coordinator_session) -> typed_member_snapshots[]`
- `await_members(coordinator_session, session_ids, policy) -> {dependency_id, status}`
- `get_report(coordinator_session, worker_session_id) -> versioned_report`
- `stop(coordinator_session, worker_session_id, approved_capability) -> typed_stop_result`

Every method should return typed values/errors, preserve opaque server-generated IDs, apply deadlines, and be testable with a fake transport. The fake transport must not be presented as real JCode integration.

## 6. Minimum upstream acceptance gates

- Canonical source is resolved for the Swarm adapter: `1jehuang/jcode@57ef87ac5efc7c53a1b66b5b884ef4104798623e` (MIT). The separate `cnjack/jcode` pilot is not the target runtime.
- Add a public minor-version API with capability negotiation and typed Swarm operations, preserving existing API clients.
- Add typed `dependency_id`; remove any need to parse IDs from assistant prose.
- Extend/verify spawn dedupe beyond the native 30-second final-response TTL; prove idempotent spawn across client timeout, daemon restart and coordinator restart.
- Prove list/await/report/stop authorization and cross-session rejection.
- Prove wait completion and timeout are distinct and never set Orchestrator Task success.
- Run serialization, API compatibility, integration, crash/restart, duplicate request, and Windows named-pipe tests against a real JCode server.
- Produce a real run ID and retained session evidence. The current read-only Plan-mode pilot is not a Swarm integration test.

## 7. Decision

**Do not write a production JCode adapter against Harness API v1.11 yet.** Source reconciliation is now resolved: use the Rust `1jehuang/jcode` Swarm runtime; the Go `cnjack/jcode` pilot is a separate product and must not be used as runtime evidence. The next safe engineering step is a bounded API spike on a dedicated fork of the pinned Rust source: expose typed Swarm operations and dependency IDs through the versioned Harness API, then run compatibility, authorization, idempotency, restart and Windows transport tests. Keep Orchestrator v2 and the independent verifier runtime-agnostic until those gates pass. Keep Orchestrator v2 and the independent verifier runtime-agnostic until those gates pass.

No merge, upstream fork, JCode installation, production credential, learner-data access, or deployment was performed during this review.
