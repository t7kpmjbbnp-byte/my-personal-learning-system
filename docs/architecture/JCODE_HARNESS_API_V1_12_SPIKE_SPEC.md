# JCode Harness API v1.12 — Swarm adapter spike specification

**Target source:** `1jehuang/jcode@57ef87ac5efc7c53a1b66b5b884ef4104798623e`  
**Base API:** Harness v1.11 (major 1, minor 11)  
**Proposed API:** Harness v1.12 (major 1, minor 12)  
**Status:** design only; no upstream fork or JCode source was modified  
**Compatibility rule:** additive minor-version extension; v1.11 clients continue unchanged

## 1. Objective and boundary

Expose the selected Rust JCode runtime's existing native Swarm operations through its stable versioned Harness API. Do not implement a second worker runtime.

- Orchestrator owns Task/Attempt lifecycle, project isolation, authorization policy, retries, deadlines, acceptance criteria, Verification Decisions and append-only Event Log.
- JCode owns native worker sessions, coordinator/member topology, worker lifecycle and native await watchers.
- JCode status/report is operational telemetry, not proof that an Orchestrator Task satisfies its acceptance criteria.
- Independent verifier remains the only authority that can accept evidence and complete an Orchestrator Task.

## 1A. Source audit — pinned Rust commit

Inspected the pinned source directly at `1jehuang/jcode@57ef87ac5efc7c53a1b66b5b884ef4104798623e` (commit title: `fix(ci): refresh Cargo.lock, clippy fixes, update jobs default test`). This section distinguishes the public Harness API from the internal protocol; they are not interchangeable.

### Public boundary actually present at the pinned commit

- `crates/jcode-harness-api/src/lib.rs` declares `API_VERSION_MAJOR = 1`, `API_VERSION_MINOR = 11`.
- `crates/jcode-harness-api/src/requests.rs` exposes `ApiRequest::RuntimeCommand`, not typed Swarm spawn/list/await/stop/report requests.
- `crates/jcode-harness-api/src/runtime_commands.rs` includes `RuntimeCommand::Swarm`; this is a runtime command, not a mutation API. In the runtime command handler, `Swarm` is processed as a status-only command.
- The public Harness API therefore does **not** expose the internal `CommSpawn`, `CommList`, `CommStop`, `CommReport`, or `CommAwaitMembers` request variants at this pinned revision.

### Internal protocol actually present

- `crates/jcode-protocol/src/wire.rs` contains typed internal requests `CommSpawn`, `CommList`, `CommStop`, `CommReport`, and `CommAwaitMembers`.
- Spawn accepts an optional `request_nonce`; the server derives a mutation key from coordinator session, action, swarm ID, lane, working directory, initial message, nonce, spawn mode, effort, model and label. The server returns `CommSpawnResponse.new_session_id`.
- The native mutation state in `server/swarm_mutation_state.rs` is persisted to local JSON state, but its final-response replay TTL is 30 seconds and pending-state TTL is 30 minutes. This is useful short-window duplicate suppression, not a durable Orchestrator idempotency contract across a long retry/audit horizon.
- Await state is separately persisted in `server/await_members_state.rs`; its final-state TTL is 6 hours and pending-state TTL is 24 hours. It derives a dependency ID from the persisted request key and creation timestamp. However, `CommAwaitMembersResponse` in `wire/events.rs` contains `completed`, `members`, `summary`, and `background_started`—not a typed `dependency_id`. The public tool's summary prose must not be treated as a typed transport field.
- `CommReportResponse` contains status/message and is operational output, not cryptographically authenticated evidence.
- Stop is a destructive coordinator-only internal operation targeting a worker session; it has no receipt-verification field in this internal request schema. The Orchestrator-side approval gate must therefore remain authoritative and must run before any stop request is sent.

### Compatibility decision

**NO-GO:** a real adapter cannot implement the current PR #290 contract by speaking only public Harness API v1.11. The internal protocol is an implementation detail and should not be treated as a stable external API.

**GO:** proceed with a bounded upstream v1.12 public-API spike on the pinned source. Additive minor-version negotiation and a capability such as `swarm_control_v1` are required. The spike must expose typed request/response variants and retain Orchestrator-owned authorization, idempotency and evidence verification. Do not connect the real daemon until the upstream API exists, is version-negotiated, and passes its own tests.

## 2. Version negotiation and capability

Keep `API_VERSION_MAJOR = 1`; increment `API_VERSION_MINOR` from 11 to 12.

The `Hello` request remains the first frame. `HelloOk.capabilities` must advertise `swarm_control_v1` only when all required request/response variants are implemented and authorization checks are active.

A client requiring Swarm control must fail closed if:
- negotiated major version is incompatible;
- server does not advertise `swarm_control_v1`;
- required response fields are absent;
- server returns an unknown lifecycle status where the adapter needs a terminal decision.

Do not infer capability from server version strings or the presence of an interactive TUI feature.

## 3. Typed requests

All requests are scoped to the attached coordinator session. The server resolves the coordinator's Swarm and authorizes the caller before touching members.

### 3.1 Spawn

```rust
SwarmSpawn {
    session_id: String,             // attached coordinator session
    idempotency_key: String,        // Orchestrator-generated opaque stable key
    request_digest: String,         // digest of canonical spawn request
    lane_id: Option<String>,
    working_dir: Option<String>,
    initial_message: String,
    spawn_mode: Option<String>,
    model: Option<String>,
    label: Option<String>,
}
```

The server computes/validates the canonical request digest itself. The idempotency key is unique within the coordinator scope. It must be durably mapped to the exact request digest and original result.

### 3.2 List members

```rust
SwarmListMembers { session_id: String }
```

Returns all members visible to the coordinator with opaque server-generated session IDs and typed lifecycle snapshots. Include at minimum:
- `session_id`
- `label`
- `status`
- `is_headless`
- `report_back_to_session_id`
- `latest_completion_report` (optional)

A missing member or stale snapshot is `unknown`, never completed.

### 3.3 Await members

```rust
SwarmAwaitMembers {
    session_id: String,
    idempotency_key: String,
    session_ids: Vec<String>,
    target_status: Vec<String>,
    mode: String,                   // all | any
    timeout_secs: u64,
    background: bool,
    notify: bool,
    wake: bool,
}
```

The response must carry the exact server-generated `dependency_id` as a typed field. The dependency ID must be scoped to the coordinator and await request; the client must not derive or parse it from summary prose.

### 3.4 Stop

```rust
SwarmStop {
    session_id: String,
    target_session: String,
    force: bool,
    approval_id: Option<String>,
}
```

Stop is destructive. The server validates coordinator ownership and any required approval/capability before dispatch. A stop response never implies task success.

### 3.5 Get report

```rust
SwarmGetReport {
    session_id: String,
    target_session: String,
}
```

Returns the latest structured report, if any, with report timestamp/version and exact target session. A JCode report is untrusted worker output until the Orchestrator independently validates provenance, bindings, digest, resource versions and policy.

## 4. Typed responses and events

Add response variants without changing existing v1.11 event serialization:

- `SwarmSpawned { coordinator_session_id, idempotency_key, request_digest, worker_session_id, lane_id, reused_existing }`
- `SwarmMembers { coordinator_session_id, members: Vec<SwarmMemberSnapshot> }`
- `SwarmAwaitStarted { coordinator_session_id, idempotency_key, dependency_id, deadline_unix_ms, members }`
- `SwarmAwaitFinished { coordinator_session_id, idempotency_key, dependency_id, completed, timed_out, members, summary }`
- `SwarmStopped { coordinator_session_id, target_session, stopped, final_status }`
- `SwarmReport { coordinator_session_id, target_session, report: Option<SwarmReportData> }`

`completed` and `timed_out` are mutually exclusive terminal outcomes. A background-start response is not a completion response. The server must publish a typed completion event on the same dependency ID when the watcher finalizes.

## 5. Durable idempotency and crash recovery

The inspected native Rust implementation accepts `request_nonce` for internal `CommSpawn` and persists mutation results, but the spawn/stop/assign mutation cache has a 30-second final-response replay TTL and 30-minute pending TTL. Await state is a separate persisted mechanism with 6-hour final-state and 24-hour pending-state TTLs. Neither mechanism supplies the full public Harness idempotency contract required here. This is insufficient as a long-horizon Orchestrator idempotency guarantee.

The v1.12 extension must:
1. Persist `(coordinator_session_id, idempotency_key, request_digest, worker_session_id, lane_id, created_at, status)` in durable JCode state.
2. Enforce a unique key within the coordinator scope.
3. On identical key + identical digest, return the original worker session ID without spawning again, including after daemon restart.
4. On identical key + different digest, return `IDEMPOTENCY_CONFLICT`.
5. Retain committed mappings for at least the Orchestrator's maximum retry/audit horizon; prefer explicit retention/garbage-collection policy over an implicit 30-second replay cache.
6. Persist an intent before spawning and a result after the native worker session is registered. On restart, reconcile intents against native Swarm membership before allowing a new spawn.
7. Never report success if the spawn outcome is indeterminate. Return a typed `IN_PROGRESS`/recoverable result and require reconciliation.

Await idempotency must similarly return the original dependency ID for the same request key and reject changed parameters.

## 6. Authorization and isolation

Every operation validates:
- caller is attached to the declared coordinator session;
- coordinator owns the target Swarm;
- each target worker belongs to that Swarm;
- worker session ID is not a foreign session or another project's session;
- stop capability is explicitly authorized;
- idempotency keys are scoped to coordinator/project and cannot be replayed cross-scope.

Do not expose arbitrary session transcript/context reads through this adapter. The minimum contract needs lifecycle snapshots and bounded reports only.

## 7. Error contract

Use typed stable error codes, at minimum:
- `UNSUPPORTED_CAPABILITY`
- `NOT_COORDINATOR`
- `FOREIGN_MEMBER`
- `UNKNOWN_MEMBER`
- `IDEMPOTENCY_CONFLICT`
- `REQUEST_IN_PROGRESS`
- `INVALID_LIFECYCLE_TRANSITION`
- `WAIT_NOT_FOUND`
- `WAIT_TIMED_OUT`
- `STOP_NOT_AUTHORIZED`

Transport loss is not worker failure and not task completion. An unknown or stale member state fails closed.

## 8. Required tests before adapter implementation

### Schema and compatibility
- v1.11 clients continue to handshake and use existing session APIs.
- v1.12 client negotiates `swarm_control_v1`.
- Missing capability and missing typed fields fail closed.
- Request/response JSON round trips and schema snapshots pass.

### Spawn
- Spawn returns exact server-generated session ID.
- Same key + same digest returns same ID with no second worker.
- Same key + changed digest returns conflict.
- Timeout after server-side spawn followed by client retry does not create a duplicate.
- Daemon restart between spawn intent and response is reconciled without duplicate spawn.
- Cross-coordinator key reuse is rejected.

### List/await
- List returns exact members and explicit unknown/stale states.
- Await returns typed dependency ID.
- Duplicate await returns same dependency ID.
- Completion and timeout produce distinct typed events.
- Restart resumes pending await; no duplicate terminal event.
- Cross-coordinator dependency/member access is rejected.

### Stop/report/security
- Stop requires authorization and reports the exact target/outcome.
- Stop never maps to Orchestrator Task success.
- Report is bound to exact worker session and marked untrusted.
- No transcript/context data is exposed by default.

### Platform
- Unix socket and Windows named-pipe transport compile and integration tests pass.
- No paid API, hosted service or external telemetry dependency is required.

## 9. Implementation sequencing

1. Create a dedicated fork of the pinned Rust source; preserve the exact base commit.
2. Implement the v1.12 schema, capability and bridge translation only.
3. Add durable spawn idempotency and typed await dependency ID.
4. Run the upstream Rust test suite, schema snapshots, Windows compile/tests and real local daemon integration tests.
5. Build a thin Orchestrator adapter over the public Harness API.
6. Add Orchestrator transactional outbox/reconciliation before enabling remote spawn in any real workflow.
7. Keep the adapter disabled by default until end-to-end evidence proves the complete lifecycle.

This document is a design proposal, not proof that the API exists or that a real JCode runtime has been connected.
