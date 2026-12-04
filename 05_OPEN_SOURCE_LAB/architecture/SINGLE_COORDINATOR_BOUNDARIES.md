# SÁCH TRỜI — Single Coordinator and Execution Boundary Decision

**Status:** proposed architecture decision; draft only  
**Date:** 2026-12-04  
**Scope:** engineering/maintenance AI workflows. This does not redesign the learner-facing application or its learning data plane.

## Decision summary

SÁCH TRỜI will have **one workflow coordinator**. The selected candidate is **LangGraph**, subject to the remaining durability, security, and integration gates. The Core Registry is not a competing coordinator and must not own agent routing, workflow state transitions, or task scheduling.

The responsibilities are separated as follows:

1. **LangGraph — Coordinator:** owns workflow topology and run state; decomposes an approved request into bounded steps; invokes specialist adapters; handles retries/timeouts; pauses for review; resumes from a checkpoint; and assembles the final evidence report.
2. **Core Registry — Capability catalog:** describes available tools/specialists, versions, declared capabilities, platform support, evidence, and readiness. It is descriptive metadata, not an execution authority.
3. **Permission Gate — Policy decision point:** independently evaluates the exact requested action, resource, scope, risk, and current policy. Default deny. The coordinator cannot grant itself permissions or bypass this gate.
4. **Approval Verifier — Human authorization:** verifies a separate, explicit approval bound to the exact plan hash, task ID, requested capabilities, target scope, expiry, and one-time approval identity/nonce. A plan hash by itself is not proof of who approved it.
5. **Executor — Policy enforcement point:** executes only fixed, allowlisted operations after policy and approval checks. It does not plan, route agents, or broaden permissions.
6. **Evidence Ledger / Reporter — Audit:** records append-only task lifecycle events, policy decisions, approval references, execution outcomes, and artifact hashes. It must not record secrets, private source contents, patient data, or learner records.

No second agent framework is to be installed as a top-level orchestrator. Pydantic AI may be used as an optional typed specialist adapter when it materially improves schema validation. OpenAI Agents SDK, CrewAI, and Microsoft Agent Framework remain alternatives/specialist candidates, not parallel coordinators.

## Target control flow

```text
User / approved task intake
          |
          v
LangGraph Coordinator (single workflow owner)
          |
          +----> Core Registry: discover declared capabilities (read-only)
          |
          +----> Specialist adapters: propose structured results
          |
          v
Deterministic plan + exact resource/action scope
          |
          v
Permission Gate (default deny; independent decision)
          |
          +---- DENY / NEEDS_REVIEW ---> stop, explain, record
          |
          v
Approval Verifier (separate human approval)
          |
          +---- invalid / expired / mismatched ---> stop, record
          |
          v
Executor (fixed allowlist; no arbitrary shell/network)
          |
          v
Evidence Ledger + result artifacts
          |
          v
LangGraph resumes, validates outputs, and reports
```

The Coordinator may ask for a policy decision but cannot edit the policy, mark its own plan approved, mint an approval, or call the Executor around the gate. Specialists return proposals; they do not receive broader privileges merely because the Coordinator selected them.

## Responsibility matrix

| Concern | Single owner | Explicitly not owned by |
|---|---|---|
| Workflow graph, task state, branch/retry/pause/resume | LangGraph Coordinator | Core Registry, specialist agents, Executor |
| Tool/specialist inventory and readiness evidence | Core Registry | LangGraph runtime, Executor |
| Capability/risk/resource authorization | Permission Gate | Coordinator, specialist, task manifest |
| Human approval identity and exact-plan authorization | Approval Verifier / trusted approval channel | plan hash alone, Coordinator state |
| Actual side effects | Executor | Coordinator and specialists |
| Durable execution claims and replay protection | Evidence Ledger / execution ledger | in-memory graph state |
| Final synthesis and user-facing status | LangGraph Coordinator | independent policy decision |

## Mapping from the current Core Registry prototype

The current implementation contains useful safety primitives, but its names and responsibilities overlap:

- `cores.json`: retain as capability catalog; add explicit capability metadata and evidence freshness as a later, separately reviewed change.
- `permissions.json` + `permission-gate.mjs`: retain as policy input/evaluator. It must become an enforced boundary, not merely an advisory calculation.
- `core-orchestrator.mjs`: **do not expand as a second coordinator.** Its plan/hash and synthetic fixture action are legacy prototype functions. In a later migration, split pure plan validation/fingerprinting from the allowlisted executor; keep a compatibility wrapper only as long as tests require it.
- `supervisor.mjs`: treat as a finite synthetic-fixture queue test harness, not an autonomous supervisor/coordinator for production work.
- `work-discovery.mjs`: keep as deterministic backlog discovery; it does not schedule or authorize work.
- `work-executor.mjs` / `work-repair.mjs`: keep the fixed, narrowly allowlisted CI maintenance operation; do not generalize into arbitrary command execution.
- Scheduled Core Registry workflow: describe it as a **bounded scheduled validation/batch job**, not a continuously running coordinator or autonomous agent.

The current Core Registry README correctly warns that its policy evaluator is not an OS sandbox, process isolation, authentication system, or enforcement hook. That limitation remains a hard blocker for any real specialist execution.

## Security and authority invariants

1. Default deny. Unknown capabilities, stale evidence, missing adapters, missing sandbox proof, ambiguous targets, and policy errors block execution.
2. Separate proposal from authorization. A task file, agent message, graph state, or plan hash cannot authorize itself.
3. Approval is exact and single-use: task ID + canonical plan hash + action/capability set + target/resource scope + expiry + approver identity + unique nonce. Any plan mutation invalidates approval.
4. Approval is verified outside the Coordinator's mutable state. Do not claim authenticated approval until the actual trusted identity mechanism is implemented and tested.
5. Executor accepts only a narrow typed operation allowlist. No arbitrary shell, unrestricted filesystem, arbitrary URL/network, plugin loading, dependency installation, or self-modifying execution.
6. Enforce least privilege at the runtime boundary: read-only GitHub token by default; ephemeral isolated runner for CI tasks; explicit path/resource allowlists; timeouts, output limits, and bounded retries.
7. Replay protection must be durable and fail closed. An uncertain claim or crash requires review; never silently re-run a side effect.
8. Evidence records task IDs, plan/approval hashes, policy decision, tool/version, timestamps, exit state, and artifact hashes. Redact credentials and sensitive payloads.
9. A Coordinator outage or checkpoint loss must not cause duplicate side effects. The Executor/ledger is authoritative for whether a side effect was claimed or completed.
10. No AI workflow may mutate Topic State, Event Log, mastery brightness, forgetting counts, learning history, question banks, canonical medical sources, Notion learning records, Cloudflare Worker, secrets, or production deployment under this architecture decision.

## State ownership and recovery

- LangGraph owns the orchestration state: current node, task progress, specialist outputs, pending review, and resume point.
- The approval store owns approval records and their validity.
- The execution ledger owns one-time claims and side-effect completion state.
- The Core Registry owns tool metadata and verification evidence.
- These stores are not interchangeable. A LangGraph checkpoint is not an approval record; an approval record is not an execution claim; a registry entry is not proof that a tool is safe to run.
- The existing SQLite close/reopen benchmark is useful synthetic evidence, but does not establish production durability, multi-process concurrency, backup/restore, cross-host recovery, or mobile synchronization.

## Phased migration (no production activation implied)

### Phase A — Documentation and contract
- Accept this ownership model.
- Define versioned schemas for Task, Plan, PolicyDecision, Approval, ExecutionClaim, ExecutionResult, and EvidenceEvent.
- Mark the old `core-orchestrator` name as legacy in documentation; do not break existing CLI/tests yet.
- Clarify the scheduled workflow is a bounded batch validator, not a coordinator.

### Phase B — Synthetic contract tests
- Test allow/deny, unknown capability, scope mismatch, stale registry evidence, plan mutation after approval, expired approval, duplicate nonce, replayed task ID, timeout, partial failure, and process restart.
- Verify that LangGraph cannot invoke an Executor without a valid independent authorization result.
- Run offline deterministic fixtures on Windows and Ubuntu; no live model/API calls or private data.
- Include a negative test proving that a fake `approved: true` field inside graph state/task JSON is ignored.

### Phase C — Enforcement prototype
- Split catalog, policy decision, approval verification, durable claim, and fixed executor into independently testable modules.
- Demonstrate OS-level process/filesystem/network boundaries on the actual intended execution host. In-process checks alone are insufficient.
- Keep execution synthetic-only until the boundary is independently reviewed.

### Phase D — Human-reviewed integration proposal
- Only after Phases A–C pass, submit a separate PR for the smallest real read-only engineering task.
- Require owner approval, a rollback plan, and evidence from the exact target host.
- Any write-capable task, learner-data access, Notion mutation, secret change, Worker deployment, merge, or production action requires its own explicit authorization.

## Acceptance criteria

- Exactly one component owns workflow routing and lifecycle: LangGraph.
- Core Registry contains no second task scheduler/agent router.
- Every side effect is rejected unless policy and separate human approval both pass.
- A plan change, expired approval, missing identity, stale capability evidence, or replay attempt fails closed.
- Executor cannot run arbitrary shell/network or access protected learner/production resources.
- Process restart does not duplicate an already claimed side effect.
- Windows and Ubuntu synthetic tests pass, and reports clearly separate tested behavior from untested production claims.
- Existing learning data, source files, Worker, secrets, app runtime, and active PRs remain unchanged.

## Current status and explicit non-actions

This document is an architecture proposal only. It does not implement or activate LangGraph, specialist agents, a new executor, OS sandboxing, authentication, or production persistence. It does not alter learner data, Notion, Dropbox, Cloudflare Worker, secrets, active workflows, or existing PRs. PR #263 remains untouched and in Draft. No merge or deployment is authorized by this document.
