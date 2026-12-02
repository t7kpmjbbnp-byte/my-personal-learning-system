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
node .\core-orchestrator.mjs plan .\examples\synthetic-task.json
# Review the planHash, then explicitly approve that exact plan:
node .\core-orchestrator.mjs run .\examples\synthetic-task.json .\examples\synthetic-fixture.json <planHash>
```

The final `check` command must report DENY.

## Runtime prototype

- `permission-gate.mjs`: default-deny capability evaluation; protected capabilities are always denied.
- `rea-adapter.mjs`: reports REA readiness without importing or launching the upstream package. Invocation is deliberately disabled.
- `core-orchestrator.mjs`: creates a deterministic review plan and SHA-256 fingerprint. External specialist cores remain blocked unless all readiness gates are verified. A separate allowlisted in-process action can inspect a synthetic JSON fixture and write a bounded report only after the exact plan hash is supplied as approval. It cannot execute shell commands, target code, network calls, or arbitrary plugins.
- `lab-manager.mjs`: creates a temporary synthetic-only fixture workspace. It does not copy the repository, learner data, secrets, or third-party code.
- `supervisor.mjs`: finite, approval-gated queue runner for synthetic fixture tasks only.
- `work-discovery.mjs`: derives a deterministic backlog from registry metadata.
- `work-repair.mjs`: applies one exact, idempotent repair to `.github/workflows/core-registry-validation.yml`: it adds only the missing syntax checks for `supervisor.mjs`, `work-discovery.mjs` and `work-executor.mjs`. It fails closed if the expected anchor is absent or duplicated.
- `work-executor.mjs`: automatically runs the allowlisted CI repair and then the fixed local regression suite. It uses no shell, network, arbitrary command, or production data access.
- `*.test.mjs`: contract and safety tests.

## Bounded work discovery and execution

Run from this directory:

```powershell
node .\work-discovery.mjs
node .\work-executor.mjs .\work-execution-report.json
```

Discovery identifies missing adapter, OS sandbox, and activation evidence for REA, GitNexus, and Graphify. Those tasks remain high/critical risk and require explicit human review. Two auto-executable tasks are allowlisted: `repair-core-registry-ci-syntax-checks` and `run-core-registry-regression-suite`. The repair may touch only the named workflow and inserts three fixed `node --check` lines after one exact anchor; it is idempotent and fails closed if the anchor is missing or duplicated. The test task invokes the current Node executable with `--test` against only the `*.test.mjs` files in this directory (excluding its own nested-run test), with a fixed 120-second timeout and no shell. CI runs the repair in its disposable checkout, validates the result, and stores the generated patch plus discovery/execution reports as artifacts. In CI, changes occur only in the disposable Actions checkout. If run locally, the repair updates that one allowlisted workflow in the current checkout; inspect the resulting diff before committing. It does not access the network, approve tasks, or activate a specialist.

## Supervisor queue: independent approvals and durable replay guard

The supervisor CLI requires three explicit files:

```powershell
node .\supervisor.mjs .\queue.json .\approvals.json .\execution-ledger.jsonl
```

- `queue.json` contains a `tasks` array. Each task has a stable unique `task.id` and a fixture path relative to the queue file's directory.
- `approvals.json` contains an `approvals` object keyed by task ID. The supervisor ignores any `approvalHash` embedded in the queue; only the separate approval file can supply the reviewed plan hash.
- `execution-ledger.jsonl` is a persistent local append-only claim ledger. A task ID is claimed before fixture loading and cannot execute again on later runs, even if a different plan hash is supplied.
- The ledger uses an exclusive lock file. Concurrent access, a stale/uncertain lock, or malformed ledger content fails closed. Do not delete a lock or ledger entry without inspecting whether a process may have crashed after claiming work.
- A crash after claim but before completion requires manual review; the design intentionally prefers at-most-once behavior to silent automatic retry. Use a new task ID only for a genuinely new task, not to bypass a prior claim.
- Keep the ledger in a private local directory outside version control. This is single-host file protection, not a distributed database or multi-host coordination service.

An approved queue without a configured durable claim function is blocked. This guard is mandatory for execution, not an optional warning.

## Current verified boundary

REA Agents 7.0.0 was statically inspected, but its adapter, process sandbox, and runtime are not verified. GitNexus and Graphify remain candidates; exact licenses, versions, and local runtime compatibility must be reviewed before approval.

Because no specialist core has a verified adapter + OS sandbox + human approval + active state, specialist execution remains `BLOCKED_NO_VERIFIED_CORE`. The built-in synthetic-fixture action is a narrow local execution path: review the plan hash, then pass that exact hash to `run`. It creates a temporary LAB, reads only the supplied synthetic JSON fixture, and writes an execution report. It is not an OS sandbox and does not make REA/GitNexus/Graphify executable.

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

## Scheduled bounded coordinator

After this branch is reviewed and merged to the default branch, the Core Registry workflow is scheduled daily at 08:00 Vietnam time and can also be started manually from GitHub Actions. It runs on a disposable Ubuntu runner and uploads a 14-day discovery/execution evidence artifact.

The scheduled job may only:
- Recompute the registry-derived proposal backlog.
- Apply the exact allowlisted CI syntax repair inside the disposable checkout if it is still needed.
- Run the fixed Core Registry regression suite.

It cannot create or approve tasks, open/merge pull requests, modify the default branch, call external models, install specialists, access learner records, or deploy the Worker. Adapter, OS sandbox, reviewer identity, integration and activation tasks remain blocked for explicit human review. This is a scheduled batch check, not a continuously running daemon or general autonomous coding agent.
