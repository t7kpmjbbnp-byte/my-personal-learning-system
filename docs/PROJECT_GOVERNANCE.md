# SÁCH TRỜI — Project Governance and P0 Audit

**Audit timestamp:** 2026-12-02 12:26–12:28 UTC  
**Repository:** `t7kpmjbbnp-byte/my-personal-learning-system`  
**Default branch:** `main`  
**Audited main SHA:** `c1ba4b967fc73cc88b6ded2794abcbeaf7b047dd`  
**P0 tracking:** [Issue #220](https://github.com/t7kpmjbbnp-byte/my-personal-learning-system/issues/220)  
**Coordination hub:** [Issue #205](https://github.com/t7kpmjbbnp-byte/my-personal-learning-system/issues/205)

## 1. Source-of-truth decision

Do not create a second editable task database.

- **GitHub Issues** are the authoritative task records (scope, accountable assignee, acceptance criteria, blockers, status).
- **GitHub Pull Requests** are the authoritative implementation/review records (head/base, diff, reviewers, checks, merge state).
- **GitHub Actions** are the authoritative automated test evidence.
- **`main`** is the current integrated product state.
- **`05_OPEN_SOURCE_LAB/core-registry`** remains the registry of specialist tools/cores and their permission/readiness state; it is not a duplicate project-task registry.
- **`03_KNOWLEDGE_GRAPH/repository-registry.html`** remains the component/tool catalog UI; it is not the authoritative branch/issue ledger.
- **Issue #205** remains the cross-workstream coordination hub. **Issue #220** remains the P0 audit task. Do not open duplicate P0 issues.

## 2. Snapshot findings (read-only)

| Item | Verified result |
|---|---|
| Main HEAD | `c1ba4b967fc73cc88b6ded2794abcbeaf7b047dd` |
| Main latest commit | `2026-12-02T12:22:40Z`, “fix: bound local Source Engine resource usage” |
| Branches | 220 across 3 API pages |
| Open pull requests | 1: [#239](https://github.com/t7kpmjbbnp-byte/my-personal-learning-system/pull/239) |
| Open issues | 18 total: 6 engineering/co-ordination records and 12 learning-update/test records |
| P0–P3 issues | #220, #221, #222, #223 already exist |
| Cross-workstream hub | #205 exists; no assignee |
| Main branch API flag | `protected=false` in branch response |
| Protection/ruleset verification | Not confirmed: branch-protection endpoint returned HTTP 403 to the connected GitHub integration |
| Specialist agent execution | No verifiable agent session/run evidence was available; do not mark work as agent-executed |

### Branch distribution by prefix

| Prefix | Count |
|---|---:|
| `fix/` | 79 |
| `feat/` | 74 |
| `integration/` | 23 |
| `docs/` | 11 |
| `test/` | 12 |
| Other prefixes | 21 |
| **Total** | **220** |

The 220 branches are an inventory count, not 220 confirmed stale branches. Branch names alone do not establish freshness, merge status, or duplication. The audit workflow computes local ancestry and last-commit age, then marks only old, unmerged, unlinked branches as **stale candidates** for human review. It never deletes branches.

### PR status corrections for Issue #205

| PR | Latest verified state | Governance action |
|---|---|---|
| #238 | Merged 2026-12-02 12:22:40 UTC | Treat bounded Source Engine intake as integrated |
| #239 | Open, targets `main` | Keep under normal review; do not assume accepted |
| #182 | Closed, not merged | Retain branch/history; do not describe as open |
| #196 | Closed, not merged | Retain branch/history; do not describe as open |
| #202 | Closed, not merged | Device-acceptance work remains unaccepted unless separately evidenced |
| #203 | Merged | Performance assessment document integrated |
| #206 | Merged | Cosmic lobby lifecycle changes integrated |

These are status observations, not authorization to delete branches or close related issues.

### Existing engineering backlog (avoid duplicates)

| Issue | Scope | Current governance note |
|---|---|---|
| #220 | P0 repository/PR/branch/CI audit | This document and audit workflow implement repeatable evidence capture; update this issue with PR/check evidence |
| #221 | P1 Learning Engine/Event Log | Existing task; do not create another P1 |
| #222 | P2 independent digestive symptom galaxy | Existing task; preserve CLS data |
| #223 | P3–P4 3D/OCR baseline | Existing task; require real device/environment evidence |
| #204 | iPhone + Windows performance audit | Already assigned to repository owner; assignment is not proof of agent execution |
| #205 | Integration/orchestration | Keep as coordination hub; refresh stale PR state |

The remaining open learning-update/test issues (#1–#12) are not engineering backlog items and must not be auto-closed or reclassified as duplicates by this governance tool.

## 3. Agent/task operating contract

Every new engineering task must have:

1. A stable unique `Task-ID` (for example `ST-P1-LEARNING-001`).
2. Exactly one accountable GitHub assignee. Additional contributors may be mentioned, but ownership is singular.
3. Explicit scope and allowed paths; explicitly list forbidden paths/data when relevant.
4. A concrete deliverable and acceptance criteria that can be checked.
5. Required test commands and expected evidence (CI run URL, artifact, commit, screenshots/device details where appropriate).
6. A named base branch and a dedicated work branch.
7. A blocker/decision field and a next action.
8. Independent reviewer/merge gate. The implementer is not the sole acceptance authority for high-risk changes.

A task is **not agent-executed** unless a real agent session/run identifier and its output are linked. Creating an Issue, assigning a human, creating a branch, or opening a PR is not evidence of agent execution.

### Allowed lifecycle

`proposed → ready → assigned → in_progress → review → accepted`

Alternative terminal/intermediate states: `blocked`, `duplicate_of:#N`, `superseded_by:#N`, `rejected`.

Do not silently infer `accepted` from a merged PR. Acceptance requires the task's criteria and required evidence to be satisfied.

## 4. Safety and non-destructive rules

- Default to read-only audit. No automatic branch deletion, issue closure, PR closure, merge, rebase, force-push, deploy, or permission change.
- Never change Topic State, Event Log, learning achievements/history, source maps, Notion records, Cloudflare Worker configuration, secrets, or production data as part of P0.
- No automatic task assignment to an AI agent unless the platform exposes a verifiable agent execution/session capability.
- No paid API/service or new runtime dependency.
- Do not call a branch stale solely because it is old; the report uses a **stale candidate** label and requires human review.
- Do not call two tasks duplicates solely because their titles or paths look similar. Require exact duplicate Task-ID, duplicate open PR head/base, or explicit human confirmation.
- Workflow permissions are read-only: `contents: read`, `issues: read`, `pull-requests: read`.

## 5. Repeatable audit

Run locally after fetching all remote branches:

```bash
git fetch origin '+refs/heads/*:refs/remotes/origin/*'
GITHUB_REPOSITORY=owner/repo GITHUB_TOKEN=<read-only-token> node scripts/project-governance-audit.mjs project-governance-report.json
node --test scripts/project-governance-audit.test.mjs
```

The scheduled/manual GitHub Actions workflow performs the same read-only inventory and uploads a JSON report artifact. The report is a timestamped observation, not a second task database.

## 6. Acceptance criteria for P0

- [x] Existing P0/P1/P2/P3 tasks and coordination hub identified; no duplicate P0 issue created.
- [x] Branch, issue, PR and recent workflow state inspected against live GitHub API.
- [x] Stale PR status in #205 identified for correction.
- [x] Agent ownership/execution is not fabricated.
- [ ] Repeatable audit script passes its unit tests and workflow on this PR.
- [ ] Generated audit artifact confirms branch classifications against fetched refs.
- [ ] Independent review confirms no destructive or production-data paths were added.

P0 remains **in review** until the final three checks are satisfied. Do not report it as fully accepted before then.
