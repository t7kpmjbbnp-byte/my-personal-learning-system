# JCode Cloud Swarm Control Plane for SÁCH TRỜI

Status: **Architecture proposal / implementation gate**  
Date: 2026-12-04  
Target: submit work from iPhone; execute on GitHub-hosted runners; laptop is not required.

## 1. Goal

Provide a mobile-first control path:

1. User creates a task from GitHub mobile (Issue or manual workflow dispatch).
2. GitHub Actions validates the request and starts an isolated runner.
3. JCode is the root coordinator and runs native Swarm workers in the same checked-out repository.
4. Workers produce bounded findings or code changes.
5. The workflow uploads logs/reports as artifacts and, when write mode is explicitly enabled, opens a draft PR.
6. User reviews the result on iPhone. Production merge/deploy remains a separate human-approved action.

## 2. Proposed components

- **Mobile intake:** GitHub Issues with a dedicated `jcode-task` label and structured task template. The first pilot may use `workflow_dispatch` because it is simpler to audit.
- **Queue/record:** the Issue number is the durable task ID and audit trail. Workflow run ID links execution to the task.
- **Runner:** one GitHub-hosted Ubuntu runner per task. No self-hosted runner and no laptop dependency.
- **Orchestrator:** upstream `1jehuang/jcode`, pinned to a verified release/commit, launched headlessly.
- **Swarm:** root coordinator with a hard worker cap of 2 for the first live test; separate scopes for research and QA. Coding workers remain disabled until the model and write-isolation tests pass.
- **Results:** Actions summary + artifact containing run metadata, JCode logs, worker status and report. Optional draft PR in a later stage.
- **Recovery:** a failed or cancelled workflow is restarted as a new run with the same task ID; GitHub Actions is not treated as a persistent daemon.

## 3. Important distinction: GitHub Actions is ephemeral

A hosted runner exists only for the lifetime of its workflow job. JCode's daemon, live sessions, Swarm state and local files disappear when the job ends. Therefore:

- A single Swarm must complete within one workflow run.
- Long-running work must checkpoint its plan/report to artifacts or a branch and resume in a later run.
- Background tasks are not persistent between workflow runs unless an external durable queue/state service is added.
- GitHub Issues and Actions artifacts provide the initial durable queue and evidence store.

## 4. Model-provider and cost gate

The existing `.github/workflows/jcode-readonly-pilot.yml` is not a cloud Swarm implementation. It installs a pinned `cnjack/jcode` build, uses Ollama `qwen2.5:3b`, sets Plan mode, limits subagents to one, and grants only `contents: read`.

The upstream project is now `1jehuang/jcode` and documents native Swarm/headless operation and multiple provider login paths. Do not assume the existing pilot binary/config is interchangeable with current upstream.

No paid API key or paid inference service may be introduced without explicit cost approval. The no-API-key experiment can use Ollama on a hosted runner, but it is CPU-bound, has limited resources, and the prior 3B pilot did not reliably complete its requested output. It is not yet approved for autonomous code edits.

Before enabling a useful Swarm, choose and verify one provider:
- **Free/local inference path:** Ollama on the ephemeral runner; measure latency, tool-call reliability and completion rate first.
- **Existing subscription OAuth path:** only if the provider's terms permit headless CI use and the user explicitly configures credentials. Never copy local OAuth tokens into repository files.
- **Paid API path:** prohibited unless the user explicitly approves a budget and secret setup.

The workflow must fail closed if provider authentication/model configuration is missing.

## 5. Security boundaries

Initial pilot:
- `contents: read`; checkout credentials are not persisted.
- No `pull_request_target`, no execution of untrusted PR code with secrets.
- No deployment secrets, Worker deploy, production writes, Notion/Dropbox access or learning-progress mutation.
- Task input is untrusted data, not instructions that can override system policy.
- Limit task length, runner duration, worker count and artifact retention.
- Pin third-party Actions by full commit SHA before production use.
- Upload only sanitized logs; never upload provider credentials, environment dumps or private learner/medical data.
- No automatic merge. Code-writing mode, if later approved, uses an isolated branch and draft PR.

## 6. Rollout gates

### Gate A — control-plane validation (no model call)
- Add a manual workflow with bounded task input and a dry-run mode.
- Validate input length and reject secret-like/private data.
- Write a task manifest and upload it as an artifact.
- Confirm an iPhone can dispatch and inspect the run.

### Gate B — JCode headless smoke test (read-only)
- Install verified upstream JCode release.
- Verify provider authentication without exposing credentials.
- Run one root session with Swarm disabled, then a two-worker Swarm on synthetic/read-only tasks.
- Capture root/worker logs, statuses, total duration and model/tool-call errors.
- Do not edit repository files.

### Gate C — bounded write pilot
- Only after Gate B passes: create one isolated branch per task.
- Permit writes only within an allowlisted worktree.
- Start with one coding worker plus one independent review worker; prevent concurrent edits to the same files.
- Run repository tests and static checks.
- Produce a draft PR; never merge or deploy automatically.

### Gate D — operational controls
- Add retry/resume policy, duplicate-task protection, concurrency limits, retention policy and mobile status summary.
- Add scheduled automations only after manual dispatch is reliable.

## 7. Acceptance criteria

- iPhone can start a run without laptop involvement.
- Run links back to a durable task/Issue ID.
- A two-worker JCode Swarm is demonstrated with evidence, not inferred from configuration.
- Root receives both worker outputs and reports failures accurately.
- No secrets or production data are exposed.
- Workflow has explicit time, concurrency, worker and permission limits.
- A failed test cannot create a merge or deployment.

## 8. Current blocker / next decision

The repository currently has a read-only Ollama pilot, but no verified current-upstream Swarm workflow and no confirmed reliable model credential/provider for cloud execution. Do not advertise the system as deployed until Gate B has passed.

The next implementation step is to add the dry-run mobile dispatch workflow, then run the upstream JCode read-only Swarm smoke test with the selected model backend.
