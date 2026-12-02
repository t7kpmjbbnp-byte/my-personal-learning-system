# SÁCH TRỜI Core Registry v1

A dependency-free, Node.js standard-library registry and safety-first planning prototype for engineering tools and specialist cores. This remains separate from the learner-facing application and the existing Repository Registry dashboard.

## Requirements and cost

- Node.js 22 or newer.
- No npm install, external package, model/API key, hosted service, or paid dependency.
- Tests run in free GitHub Actions on Windows and Ubuntu.

## Registry commands

From this directory:

```powershell
node .\core-registry.mjs list
node .\core-registry.mjs validate
node .\core-registry.mjs check rea readLab
node .\core-registry.mjs check rea network
node --test
node .\\core-orchestrator.mjs plan .\\examples\\synthetic-task.json
```

The final `check` command must report DENY.

## Runtime prototype

- `permission-gate.mjs`: default-deny capability evaluation; protected capabilities are always denied.
- `rea-adapter.mjs`: reports REA readiness without importing or launching the upstream package. Invocation is deliberately disabled.
- `core-orchestrator.mjs`: creates a deterministic review plan and SHA-256 plan fingerprint. It selects only cores whose adapter, sandbox, approval, and active flags are all verified. It never executes a plan.
- `lab-manager.mjs`: creates a temporary synthetic-only fixture workspace. It does not copy the repository, learner data, secrets, or third-party code.
- `*.test.mjs`: contract and safety tests.

## Current verified boundary

REA Agents 7.0.0 was statically inspected, but its adapter, process sandbox, and runtime are not verified. GitNexus and Graphify remain candidates; exact licenses, versions, and local runtime compatibility must be reviewed before approval.

Because no core has a verified adapter + OS sandbox + human approval + active state, the orchestrator must currently return `BLOCKED_NO_VERIFIED_CORE`. This is expected fail-closed behavior, not a successful autonomous execution.

## Permission boundary

Allowed in the initial policy:
- Read an isolated LAB workspace.
- Write reports under an isolated LAB reports directory (policy declaration only; no general file writer is enabled).

Denied by default:
- Read or write the main repository through an automated core.
- Network access, target-code execution, dependency installation.
- Modify learning records, Topic State, Event Log, question bank, Notion, Worker, secrets, or production deployment.

**Important:** policy evaluation is not an OS sandbox, process isolation, authentication system, or enforcement hook. The synthetic LAB manager creates a fresh temporary fixture area; it does not clone the repository. No tool executor is connected.

## State lifecycle

`discovered → evaluated → lab_pending → testing → verified → approved → active`

No automatic transition to `approved` or `active`. Do not activate REA, GitNexus, or Graphify until upstream license review, platform tests, an independently verified sandbox, and human approval are complete.

## Explicit exclusions

No changes to the learner-facing app, Topic State, Event Log, question bank, Notion, Cloudflare Worker, secrets, authentication, or production deployment. No paid API or third-party runtime dependency was added.
