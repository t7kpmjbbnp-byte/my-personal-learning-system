# JCode on GitHub — read-only Ollama pilot

**Task-ID:** ST-ORCH-001 (tracked through the existing orchestration hub, Issue #205)  
**Status:** pilot workflow proposed; not yet run  
**Branch:** `feat/jcode-ollama-github-readonly-pilot-20261203`

## Purpose

Test whether JCode can inspect the SÁCH TRỜI repository from a GitHub-hosted runner without requiring the owner's Windows laptop to run the coding agent and without using a paid model API.

## Graphify code intelligence in the pilot

Before JCode starts, the workflow installs the pinned Graphify CLI and builds a
code-only graph outside the checkout. JCode receives the absolute graph path
through GRAPHIFY_GRAPH_PATH and is instructed to use query, explain, path and
affected for navigation before reading the exact source files and tests.

This deliberately uses local CLI subprocesses instead of MCP: it keeps the
pilot read-only and avoids another daemon/configuration layer. The graph, HTML,
operational-check logs and report are uploaded with the JCode evidence. This
integration is not yet an end-to-end JCode acceptance result until the manual
workflow run proves that JCode actually invokes Graphify and uses the returned
source locations correctly.

## Design

- GitHub Actions `workflow_dispatch` only; no push, pull-request, or scheduled trigger.
- A temporary GitHub-hosted Ubuntu runner installs Ollama and pulls `qwen2.5:3b`.
- The workflow verifies that the model returns a native tool call before launching JCode.
- JCode is installed from the upstream installer script pinned to source commit `24aba5df9143c4dceb8a67cd9d86ce3b1a8fedac`; the installer verifies the downloaded release binary with its published SHA-256 file.
- JCode connects to the runner-local Ollama OpenAI-compatible endpoint and runs in `plan` mode.
- The workflow gives the job only `contents: read`; checkout credentials are not persisted.
- JCode output, session evidence (when present), and Ollama diagnostics are uploaded as a 7-day artifact.
- The workflow fails if the checked-out repository has any changed or untracked files after the run.

## Cost and runtime

- No OpenAI/Anthropic API key or paid model endpoint is configured.
- Standard GitHub-hosted runners are free for public repositories under GitHub's current Actions policy.
- The runner is temporary, not a persistent JCode web server.
- Ollama and the model are downloaded into the runner on each cold run; this costs time and bandwidth but does not install anything on the owner's laptop or persist model weights in the repository.
- GitHub may change its runner and usage policies; check account billing settings before expanding the workflow.

## Safety limits

- This is a read-only proof of connectivity and repository inspection, not an autonomous coding workflow.
- Do not add write permissions, commit/push steps, PR creation, deployments, or learner-data access to this pilot.
- Do not use the workflow input for secrets, patient information, private learner records, or unpublished materials. The repository is public, and workflow logs/artifacts may be visible to people with repository access.
- Plan mode is intended to restrict JCode to read-only tools. The post-run Git status check is an additional guard, not a substitute for a stronger OS sandbox.
- The workflow does not access Notion, Cloudflare Worker, Dropbox, private files, or local laptop services.
- Do not describe JCode as agent-executed until a successful run has a verifiable GitHub Actions run ID and JCode session evidence.

## How to run after this PR is reviewed and merged

1. Open the repository's **Actions** tab.
2. Select **JCode read-only Ollama pilot**.
3. Select **Run workflow** and keep the default task for the first run.
4. Open the run and inspect the JCode output and `jcode-readonly-pilot-evidence` artifact.
5. Confirm the run used `ollama/qwen2.5:3b`, Plan mode, returned tool calls, and left the checkout unchanged.

## Acceptance criteria

- [ ] Workflow syntax and repository CI pass.
- [ ] Graphify code graph builds successfully and is uploaded with the JCode evidence.
- [ ] JCode invokes a relevant Graphify query, reads the returned source locations, and uses path/affected when dependency or impact analysis is required.
- [ ] Manual workflow run completes successfully on the public GitHub-hosted runner.
- [ ] Ollama model tool-call probe passes.
- [ ] JCode completes a real read-only repository inspection and returns a useful plan.
- [ ] Session/run evidence is retained in the artifact.
- [ ] Checkout remains unchanged.
- [ ] Independent review confirms the workflow has no write permissions, no secret exposure, and no production-data/deployment path.

A successful CI check on the workflow file alone does not satisfy the runtime acceptance criteria.
