# SÁCH TRỜI — AI Team Operating System

**Task-ID:** `ST-AGENT-TEAM-001`  
**Status:** Proposed / implementation in progress  
**Repository:** `t7kpmjbbnp-byte/my-personal-learning-system`  
**Base branch:** `main`  
**Working branch:** `feat/jcode-cloud-swarm-control-plane`

## 1. Objective

Create a reliable, low-cost AI engineering team that can accept a goal from the owner, decompose it, execute parallel work, communicate, test, integrate, retain verified lessons, and improve its operating process over time.

The team is not considered operational merely because a workflow is green or a model returns a report. Operational readiness requires evidence of real worker sessions, real task execution, test results, failure handling, and durable learning.

## 2. Runtime facts and constraints

The current pinned upstream JCode source is `1jehuang/jcode@57ef87ac5efc7c53a1b66b5b884ef4104798623e` (release v1.4.0 in the tested runner).

Verified from the pinned source documentation:
- Native Swarm supports multiple agents in one repository, direct messages, broadcasts, lifecycle status, and automatic worker-output delivery to the coordinator.
- The pinned `docs/SWARM_ARCHITECTURE.md` specifies **root-only spawning** and one-level fan-out. Workers cannot spawn another generation in this pinned runtime. Do not design a nested hierarchy until a later pinned version is verified to support it.
- The coordinator owns the shared plan and final integration. Workers execute bounded scopes and report results.
- Project-level `.jcode/swarm-prompt.md` is a supported way to guide Swarm routing without rebuilding JCode.
- GitHub-hosted runners are ephemeral. Any knowledge needed in future runs must be committed through reviewed repository files or explicitly uploaded artifacts; local runner memory is not durable.

The first two cloud attempts installed Ollama, Qwen3 4B, and JCode v1.4.0, but failed at provider model discovery with HTTP 401 `Missing bearer authentication in header`. The native worker-spawn step was skipped both times. Therefore **no successful JCode Swarm execution is yet verified**.

## 3. Team topology

One root coordinator plus up to five concurrent specialist workers. This matches the root-only fan-out contract of the pinned JCode runtime.

| Role | Owns | Required tangible output |
|---|---|---|
| Root Coordinator / Chief Engineer | Goal decomposition, task assignment, dependency management, integration, final acceptance | Approved plan, worker assignments, integrated PR/report |
| Systems Architect | Cross-module design, interfaces, dependency boundaries | Design or architecture change with acceptance criteria |
| Learning Engine Engineer | Mastery lights, Event Log, forgetting/relearning, Socratic Tutor | Scoped code change and tests preserving learner records |
| Product/UI Engineer | Galaxy UX, 3D scene behavior, iPhone/Windows usability | UI implementation and interaction/viewport tests |
| Platform/Integration Engineer | JCode runtime, Actions, provider, sync adapters | Reproducible runtime/workflow and diagnostics |
| QA & Reliability Engineer | Test automation, regressions, reliability, evidence | Tests run, machine-readable results, failure/recovery checks |
| Knowledge Curator (on demand) | Verified lessons, decisions, reusable playbooks | Append-only memory proposal with evidence |

The root chooses only the roles needed for a task. Avoid spawning agents for the sake of headcount. Every worker must own an executable deliverable; avoid report-only reviewer/auditor/scout roles.

## 4. Standard workflow

1. **Intake:** Convert the owner's request into a goal, Task-ID, allowed paths, forbidden paths, acceptance criteria, budget and safety limits.
2. **Plan:** Root identifies dependencies and separates independent work.
3. **Spawn:** Root creates native worker sessions with unique labels and explicit task scopes.
4. **Execute:** Workers produce code, tests, documentation, or artifacts. They communicate conflicts directly and keep their scope bounded.
5. **Integrate:** Root reconciles outputs, resolves overlap, runs the complete relevant test suite, and checks the diff.
6. **Verify:** QA confirms acceptance criteria against real run/session evidence. A claim without evidence remains unverified.
7. **Retrospective:** Root records root cause, what worked, what failed, and the next experiment.
8. **Learn:** Propose append-only lessons and regression tests. Only reviewed and merged lessons become durable shared memory.
9. **Handover:** Produce a concise Vietnamese report with PR, run IDs, artifacts, test results, blockers, and next owner/action.

## 5. Durable team memory

Use repository files as the durable source of truth because cloud runners are temporary:

- `docs/agent-memory/LESSONS.md` — append-only lessons from verified runs.
- `docs/agent-memory/DECISIONS.md` — dated decisions, rationale, alternatives, and approval status.
- `docs/agent-memory/PLAYBOOKS/` — repeatable procedures with prerequisites, commands, expected outputs, and known failure modes.

Rules:
- Never store API keys, tokens, personal health information, patient information, private learner records, or raw sensitive logs.
- Label entries `verified`, `hypothesis`, or `proposed`.
- Include source run/PR/commit references and dates.
- Never rewrite a historical failure into a success. Corrections are new dated entries.
- Keep temporary task notes in the PR/artifact; promote only reusable, verified lessons.
- Do not let agents autonomously edit their own system prompt or permission model. Prompt changes are proposals reviewed like code.

## 6. Self-improvement mechanism

The team improves through a controlled engineering loop, not unrestricted self-modification:

`Execute → Measure → Diagnose → Propose → Regression test → Human review → Merge → Reuse`

Examples:
- Provider authentication failure → add a direct endpoint preflight and a test that proves the Authorization header reaches the local model endpoint.
- Worker spawn failure → capture actual Swarm tool events and verify worker session IDs, task labels, completion states, and outputs.
- Repeated integration conflicts → narrow file ownership and add worktree isolation only when justified.
- Incorrect learning-state mutation → add append-only event tests and backup/restore checks before any authorized write path.

The team may autonomously inspect, test, diagnose, and propose improvements within the task scope. It may not elevate its own permissions, bypass review, change production data, deploy, or merge.

## 7. Acceptance gates

### Gate A — Provider readiness
- Local Ollama endpoint responds directly.
- JCode provider discovery passes.
- A real chat completion succeeds.
- A tool-call round trip succeeds.
- No paid API or paid inference is used.

### Gate B — Native Swarm readiness
- Root creates at least three real worker sessions with distinct task labels.
- Evidence includes worker session IDs and actual spawn/tool events.
- Workers execute separate bounded tasks and return outputs.
- Root receives all outputs and integrates them.
- No role-play or simulated worker output is accepted.

### Gate C — Team capability
- A synthetic repository task is decomposed into parallel work.
- At least one worker produces a code or test artifact and another produces an independent implementation/test artifact.
- QA runs relevant checks and records actual pass/fail results.
- Root identifies a real failure or improvement opportunity and adds a regression check.
- Repository changes remain on a feature branch and are proposed through a PR.

### Gate D — Learning persistence
- A verified lesson is written to the candidate memory file.
- A subsequent fresh runner can retrieve and apply that lesson.
- No secrets, user-private data, or fabricated learning progress is stored.

### Gate E — Human-controlled release
- Human reviews the PR and evidence.
- Merge, production data changes, authentication changes, and Worker deployment remain explicit approval gates.

## 8. Current blockers and next actions

1. Diagnose why JCode v1.4.0's OpenAI-compatible provider discovery request reaches an endpoint without a Bearer header, despite the provider profile reporting a stored credential.
2. Add a direct `curl --noproxy '*'` preflight against `/v1/models` to distinguish endpoint behavior from JCode credential injection.
3. Re-run provider discovery, chat, and tool-call checks before attempting Swarm again.
4. Run a three-worker native Swarm smoke test with real worker session IDs and distinct deliverables.
5. Only after Gates A–D pass, connect the iPhone task-intake workflow to the native Swarm runner.

## 9. Safety boundaries

- No paid API, paid hosted model, or new recurring service without explicit budget approval.
- No deployment of the Cloudflare Worker.
- No writes to Topic State, Event Log, Notion learning records, or production data during synthetic tests.
- No auto-merge, direct push to `main`, branch deletion, issue closure, secret rotation, or permission escalation.
- Keep all code changes scoped to a feature branch and submit a draft PR until the owner accepts the result.
