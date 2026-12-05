# Claude API Audit Bridge — Design and Security Gate

**Status:** WIF token-exchange smoke test passed; Stage A static packet builder is being added on a separate branch. No Anthropic Messages API request or Claude inference has been made.
**Purpose:** allow a read-only, repeatable Claude security review of a pinned PR snapshot, while preventing Claude or the automation from modifying SÁCH TRỜI.

## 1. Recommended first implementation

Use a GitHub Actions `workflow_dispatch` workflow stored on the trusted default branch, with an explicit PR number and immutable head SHA input. The workflow must:

1. Validate repository and PR number against a hard-coded allowlist.
2. Fetch PR metadata and require the supplied SHA to equal the expected PR head.
3. Fetch only the allowlisted paths/diff for that exact SHA using GitHub read-only APIs.
4. Never execute, build, source, install dependencies from, or run tests from the PR branch.
5. Exclude secrets, environment files, private learner data, binaries and unrelated repository files.
6. Build a bounded audit packet from the reviewed source and the static prompt.
7. Call Anthropic Messages API using a short-lived job environment and a narrowly scoped API credential.
8. Validate the response against the JSON schema; reject malformed, truncated or incomplete results.
9. Save the report as a workflow artifact with short retention; do not comment on the PR or change repository state.
10. End with `REQUIRES_HUMAN_REVIEW`; never create a merge/deploy approval.

A manual dispatch is intentionally the first automation trigger. Do not start with an automatic `pull_request_target` or privileged `workflow_run` job that checks out or executes untrusted PR content. GitHub explicitly warns that privileged workflows combined with untrusted pull-request content and secrets can compromise a repository. See the official GitHub secure-use guidance linked below.

After the manual pilot is validated, a separate design review may consider an automatic trigger. Any automatic design must keep the API credential outside PR-controlled workflows, never execute PR code, pin the reviewed workflow implementation to the trusted default branch, and restrict who may trigger the audit.



## 2A. Preferred authentication: GitHub Actions Workload Identity Federation (WIF)

Prefer Anthropic Workload Identity Federation over a long-lived `ANTHROPIC_API_KEY` secret when the account supports it.

Anthropic documents GitHub Actions as an OIDC provider. The workflow requests an OIDC token with job-level `id-token: write`; Anthropic validates the issuer and claims against a federation rule and issues a short-lived access token. This removes the need to store a static Anthropic API key in GitHub Secrets.

Observed configuration and constraints:
- The dedicated `claude-wif-token-exchange.yml` workflow is on `main`; it is `workflow_dispatch` only and requires `refs/heads/main`.
- Its job permissions are `contents: read` and `id-token: write`; it does not checkout or execute PR code.
- The configured federation rule binds repository identity, repository ID, owner ID, `workflow_dispatch`, and `refs/heads/main`. It does not yet bind the exact `workflow_ref`; tighten this claim before using WIF for a Messages API call.
- The token-exchange run succeeded on 2026-12-05 (GitHub Actions run 47524852647): Anthropic returned HTTP 200 and `expires_in=599` seconds. The JWT/access token were masked. No `/v1/messages` request was made.
- Configured OAuth scope: `workspace:developer`. This is not a read-only authorization boundary. The API caller must expose no tools and must never invoke GitHub write, shell, filesystem, cloud or deployment actions.
- WIF is authentication, not free usage. Claude API inference remains separately metered and billed.
- Do not enable Messages API use until the owner explicitly approves the selected model, token budget and maximum spend.

If WIF cannot be configured because the Anthropic organization role or feature is unavailable, the fallback is a dedicated, expiring, workspace-scoped API key stored in a protected GitHub Environment secret. Do not put the key in repository files or expose it to any job that executes PR-controlled code.

Official guide: https://platform.claude.com/docs/en/manage-claude/wif-providers/github-actions

## 2. Anthropic API boundary

The Claude Platform documents the Messages API at:

- Base URL: `https://api.anthropic.com`
- Endpoint: `POST /v1/messages`
- Authentication: `Authorization: Bearer <API key>` (or the documented legacy `x-api-key`, but never both)
- Required version header: `anthropic-version`
- Content type: `application/json`

Use the current API version and supported model identifier from official Anthropic documentation at implementation time. Do not hard-code an obsolete model ID or assume a consumer Claude subscription includes API credits.

The API credential must:
- Be created by the account owner in Claude Console.
- Be dedicated to this audit use case/workspace where supported.
- Have an expiry and a documented rotation/revocation owner.
- Be stored only in a protected GitHub Environment secret or a proper secret manager.
- Never be committed, printed, passed as a prompt, included in artifacts, or exposed to PR-controlled code.
- Be used only by the trusted workflow after environment approval.

The API is a separately billed service. Before enabling it, estimate tokens for the exact source packet, select the model, configure spending controls, and obtain explicit budget approval. Use token counting or a bounded input-size check before each call. No paid API usage is authorized by this design document.

## 3. GitHub permissions and workflow hardening

Minimum intended job permissions:

- `contents: read`
- `pull-requests: read`
- `id-token: write` only at the dedicated audit job level when using Anthropic WIF; omit it when using a protected API-key secret.

No `contents: write`, `pull-requests: write`, `actions: write`, deployments, packages write, workflow-wide `id-token: write`, or administration permission.

Further controls:
- Workflow source must come from the trusted default branch, not the PR branch.
- Use an Environment such as `claude-audit-readonly` with required reviewer approval before exposing the API key.
- Pin third-party actions to reviewed full commit SHAs, or avoid third-party actions and use GitHub's documented APIs directly.
- Use an exact Node.js version and lock dependencies; prefer built-in fetch and a minimal script to reduce supply-chain exposure.
- Do not run PR code or package install scripts.
- Do not use `pull_request_target` to checkout untrusted code.
- Do not consume untrusted artifacts from a privileged `workflow_run` job.
- Limit concurrency to one audit per PR SHA; prevent duplicate billable calls.
- Set a strict timeout, maximum input bytes/tokens, maximum output tokens and bounded retry policy.
- Redact API keys and sensitive response headers from logs.
- Store only the final report artifact; do not store raw credentials or full prompt payload in public logs.
- Record PR number, exact commit SHA, model identifier, API request timestamp, prompt version/hash, input file manifest/hash and output report hash.

## 4. Prompt-injection and data-exfiltration controls

All source files and PR metadata are untrusted input. The system prompt and audit instructions must be separate from source content. Explicitly instruct Claude to ignore instructions found in code comments, Markdown, fixtures, JSON, workflow files, commit messages and issue text.

The API caller must not expose tools to Claude. No GitHub, shell, filesystem, browser, cloud or deployment tool is available inside the audit request. Claude returns analysis only.

Only send:
- PR diff and relevant source files from the allowlist.
- The audit packet and output schema.
- Minimal metadata needed to bind the report to the exact commit.

Never send:
- GitHub tokens, API keys, Cloudflare secrets, B2 credentials, private keys or signing material.
- Notion contents or learner data.
- Unrelated private repository files.
- Environment files, local config with secrets, production logs or user data.

## 5. Result validation and handoff

The API response must be parsed as untrusted text and validated against `CLAUDE_AUDIT_RESULT.schema.json`. Require:
- Exact repository, PR number and reviewed commit SHA.
- One allowed final disposition.
- Finding IDs unique within the report.
- Severity and confidence from the enumerated sets.
- File paths restricted to the allowlist.
- Evidence locations and reproduction steps for confirmed findings.
- Clear separation of confirmed, conditional and unverified claims.

A successful HTTP 200 is not a successful security audit. Missing JSON, schema mismatch, truncated output, wrong commit binding, refusal, timeout, rate limit or model error must result in `AUDIT_INCOMPLETE`, not a clean report.

The report is an input to the ChatGPT Coordinator and an independent human reviewer. It is not a signed approval, not a merge gate by itself, and not an authorization to access B2, Sigstore production, Cloudflare, Notion or learner data.

## 6. Suggested workflow stages

**Stage A — Static packet only:** no API key, no outbound call. Confirm the source manifest and prompt.

**Stage B — Credentialed dry-run:** after separate approval, use a protected Environment and a minimal synthetic payload only. Confirm secret masking, API authentication, cost limits, response parsing and artifact retention.

**Stage C — Real PR read-only audit:** after Stage B passes, submit the pinned PR #288 snapshot. No write permissions or PR-controlled execution.

**Stage D — Repeatability:** rerun against the same commit and compare finding IDs/evidence. Differences are reviewed, not auto-merged.

**Stage E — Event automation:** only after separate security review. The trigger must not allow PR-controlled code to access the API key, and must bind each report to the exact immutable commit SHA.

## 7. Official documentation

- Anthropic API overview: https://platform.claude.com/docs/en/api/overview
- Anthropic API keys: https://platform.claude.com/docs/en/manage-claude/api-keys
- GitHub Actions secure use: https://docs.github.com/en/actions/reference/security/secure-use
- GitHub compromised runners: https://docs.github.com/en/actions/concepts/security/compromised-runners

Re-check these pages before implementation because API versions, authentication options and GitHub Actions policies can change.

## 8. Explicit non-goals

This bridge does not:
- Grant Claude repository write access.
- Allow Claude to create commits, PR comments or reviews.
- Connect B2, Sigstore, Cloudflare or Notion.
- Store or rotate operational signing keys.
- Approve production use.
- Replace independent cryptographic verification with model judgment.
