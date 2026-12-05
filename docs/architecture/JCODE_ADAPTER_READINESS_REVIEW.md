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

## 2. Important source/pin inconsistency

Two different JCode source coordinates are currently recorded:

| Location | Recorded source |
|---|---|
| Swarm API design contract | `1jehuang/jcode@57ef87ac5efc7c53a1b66b5b884ef4104798623e` |
| Read-only pilot installer | `cnjack/jcode@24aba5df9143c4dceb8a67cd9d86ce3b1a8fedac` |

These references may represent related upstream/fork histories, but the repository evidence reviewed here does not establish that they are the same source lineage or expose identical Harness/Swarm APIs. Do not build or claim compatibility against both implicitly. First select the canonical upstream repository, record its license and exact immutable commit, and re-run API/source inspection against that commit.

## 3. Adapter capability assessment

| Required capability | Current evidence | Assessment |
|---|---|---|
| Harness session create/attach/send | Design contract records stable Harness API v1.11 operations | Existing base for a client transport; not yet integrated |
| Typed Swarm spawn/list/await/stop/report | Design contract says these are internal protocol operations, not exposed as typed public Harness operations at the reviewed pin | **Blocking gap** |
| Server-generated worker session IDs | Existing internal spawn path is described as returning an ID | Reuse exact server ID; never synthesize it |
| Spawn idempotency | Design contract proposes passing an Orchestrator-generated idempotency key and deduplicating at JCode | Not yet demonstrated against a real JCode server |
| Typed wait dependency ID | Design contract says current public tool path places dependency ID in human-readable summary text | **Blocking gap**; adapter must not parse prose |
| Worker lifecycle and reports | Design contract proposes typed member snapshots and persisted completion reports | Not yet proven through a public typed API |
| Project/coordinator authorization | Contract requires coordinator-session scoping and ownership checks | Not implemented or independently tested against a real runtime |
| Stop authorization | Contract treats stop as destructive and policy-gated | Requires explicit capability/approval adapter |
| Windows transport | Contract describes NDJSON and named-pipe transport support | Must compile/test against the selected pinned source |
| Runtime evidence | Pilot is plan-mode/read-only and marked not yet run | No real Swarm runtime evidence |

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

Implement only after the upstream public API exposes typed, version-negotiated operations:

- `connect_and_negotiate(required_capabilities) -> session/client`
- `spawn(coordinator_session, idempotency_key, task_spec) -> {worker_session_id, lane_id}`
- `list_members(coordinator_session) -> typed_member_snapshots[]`
- `await_members(coordinator_session, session_ids, policy) -> {dependency_id, status}`
- `get_report(coordinator_session, worker_session_id) -> versioned_report`
- `stop(coordinator_session, worker_session_id, approved_capability) -> typed_stop_result`

Every method should return typed values/errors, preserve opaque server-generated IDs, apply deadlines, and be testable with a fake transport. The fake transport must not be presented as real JCode integration.

## 6. Minimum upstream acceptance gates

- Resolve the canonical upstream/fork and immutable source commit; inspect license and maintenance status.
- Add a public minor-version API with capability negotiation and typed Swarm operations, preserving existing API clients.
- Add typed `dependency_id`; remove any need to parse IDs from assistant prose.
- Prove idempotent spawn across client timeout/restart and coordinator restart.
- Prove list/await/report/stop authorization and cross-session rejection.
- Prove wait completion and timeout are distinct and never set Orchestrator Task success.
- Run serialization, API compatibility, integration, crash/restart, duplicate request, and Windows named-pipe tests against a real JCode server.
- Produce a real run ID and retained session evidence. The current read-only Plan-mode pilot is not a Swarm integration test.

## 7. Decision

**Do not write a production JCode adapter against the current public API.** The typed Swarm boundary and source pin are not sufficiently established. The next safe engineering step is a source-reconciliation/API spike on a dedicated JCode fork or upstream PR, followed by an adapter fake-transport contract suite. Keep Orchestrator v2 and the independent verifier runtime-agnostic until those gates pass.

No merge, upstream fork, JCode installation, production credential, learner-data access, or deployment was performed during this review.
