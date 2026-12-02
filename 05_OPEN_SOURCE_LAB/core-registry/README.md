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
# Review the planHash, then explicitly approve that exact plan:
node .\\core-orchestrator.mjs run .\\examples\\synthetic-task.json .\\examples\\synthetic-fixture.json <planHash>
```

The final `check` command must report DENY.

## Runtime prototype

- `permission-gate.mjs`: default-deny capability evaluation; protected capabilities are always denied.
- `rea-adapter.mjs`: reports REA readiness without importing or launching the upstream package. Invocation is deliberately disabled.
- `core-orchestrator.mjs`: creates a deterministic review plan and SHA-256 fingerprint. External specialist cores remain blocked unless all readiness gates are verified. A separate allowlisted in-process action can inspect a synthetic JSON fixture and write a bounded report only after the exact plan hash is supplied as approval. It cannot execute shell commands, target code, network calls, or arbitrary plugins.
- `lab-manager.mjs`: creates a temporary synthetic-only fixture workspace. It does not copy the repository, learner data, secrets, or third-party code.
- `*.test.mjs`: contract and safety tests.


### Approved queue supervisor

The finite supervisor can process up to 50 fixture-only tasks in order. It does not poll for work, approve tasks, invoke specialist cores, or access the main repository. Every task must carry the exact SHA-256 `planHash` reviewed by a human.

PowerShell example (run from `05_OPEN_SOURCE_LAB`):

```powershell
Set-Location .\core-registry
node .\core-orchestrator.mjs plan .\examples\synthetic-task.json | Set-Content .\examples\plan.json
$plan = Get-Content .\examples\plan.json -Raw | ConvertFrom-Json
@{ tasks = @(@{ task = (Get-Content .\examples\synthetic-task.json -Raw | ConvertFrom-Json); fixture = "synthetic-fixture.json" }) } |
  ConvertTo-Json -Depth 10 | Set-Content .\examples\queue.json
@{ approvals = @{ "synthetic-repository-review" = $plan.planHash } } |
  ConvertTo-Json -Depth 5 | Set-Content .\examples\approvals.json
node .\supervisor.mjs .\examples\queue.json .\examples\approvals.json
```

Review `plan.json` before creating `approvals.json`; creating that approval file is the human approval step. The supervisor writes its event log and execution report under the operating system temporary directory. This example only reads the explicitly synthetic fixture.


### Work discovery (proposal-only)

Run `node .\\work-discovery.mjs` from this directory to inspect the Core Registry metadata and produce a deterministic backlog of missing adapter, sandbox, activation-review, and test-evidence work. The discovery process is local and dependency-free. It does not call the network, edit repository files, start processes, approve tasks, or activate a specialist. Every result is a proposal requiring human review; critical/high-risk work is never auto-executable.

## Current verified boundary

REA Agents 7.0.0 was statically inspected, but its adapter, process sandbox, and runtime are not verified. GitNexus and Graphify remain candidates; exact licenses, versions, and local runtime compatibility must be reviewed before approval.

Because no specialist core has a verified adapter + OS sandbox + human approval + active state, specialist execution remains `BLOCKED_NO_VERIFIED_CORE`. The built-in synthetic-fixture action is a real but deliberately narrow local execution path: review the plan hash, then pass that exact hash to `run`. It creates a temporary LAB, reads only the supplied synthetic JSON fixture, and writes an execution report. It is not an OS sandbox and does not make REA/GitNexus/Graphify executable.

## Permission boundary

Allowed in the initial policy:
- Read an isolated LAB workspace.
- Write one fixed execution report inside the temporary synthetic LAB, through the allowlisted local action only; no general file writer is exposed.

Denied by default:
- Read or write the main repository through an automated core.
- Network access, target-code execution, dependency installation.
- Modify learning records, Topic State, Event Log, question bank, Notion, Worker, secrets, or production deployment.

**Important:** policy evaluation is not an OS sandbox, process isolation, authentication system, or enforcement hook. The synthetic LAB manager creates a fresh temporary fixture area; it does not clone the repository. The local executor is a fixed allowlist operation, not a general-purpose agent or shell executor.

## State lifecycle

`discovered → evaluated → lab_pending → testing → verified → approved → active`

No automatic transition to `approved` or `active`. Do not activate REA, GitNexus, or Graphify until upstream license review, platform tests, an independently verified sandbox, and human approval are complete.

## Explicit exclusions

No changes to the learner-facing app, Topic State, Event Log, question bank, Notion, Cloudflare Worker, secrets, authentication, or production deployment. No paid API or third-party runtime dependency was added.
