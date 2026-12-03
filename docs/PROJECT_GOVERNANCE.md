# SÁCH TRỜI — Project Governance and P0 Audit

**Audit timestamp:** 2026-12-02 12:26–12:28 UTC  
**Repository:** `t7kpmjbbnp-byte/my-personal-learning-system`  
**Default branch:** `main`  
**Audited main SHA:** `c1ba4b967fc73cc88b6ded2794abcbeaf7b047dd`  
**Task-ID:** `ST-P0-AUDIT-001`  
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
| Branches | 220 across 3 API pages at the initial 12:26 UTC snapshot |
| Open pull requests | 1: [#239](https://github.com/t7kpmjbbnp-byte/my-personal-learning-system/pull/239) at the initial 12:26 UTC snapshot |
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
- [x] Repeatable audit script passes its unit tests and workflow on this PR: 10/10 tests passed.
- [x] Generated audit artifact confirms branch classifications against fetched refs.
- [ ] Independent review confirms no destructive or production-data paths were added.

P0 remains **in review** until independent review and owner/assignee decision are complete. Do not report it as fully accepted before then.

## 7. First automated CI audit evidence

**Workflow run:** [#46882650914](https://github.com/t7kpmjbbnp-byte/my-personal-learning-system/actions/runs/46882650914)  
**Head SHA:** `75f42fc067fcc8ec914ac5d670b31c25673a010e`  
**Generated:** `2026-12-02T12:35:54.180Z`  
**Artifact:** `sach-troi-project-governance-report`, ID `15604166046`, 30-day retention.

All relevant jobs passed:
- `project-governance-audit`: SUCCESS; all 10 governance tests passed; JSON report uploaded.
- `validate (ubuntu-latest)`: SUCCESS.
- `validate (windows-latest)`: SUCCESS.
- `bounded-coordinator`: SKIPPED by its existing schedule/manual-only condition; this is expected and no specialist agent was launched.

The automated report includes the new P0 branch and PR, so its live totals differ from the earlier pre-PR snapshot:

| Automated observation | Result |
|---|---:|
| Branches | 221 |
| Open PRs | 2 (#239 and #240) |
| Open issues | 18 |
| Branches with open PRs | 2 |
| Branches associated with closed, unmerged PRs | 44 |
| Branches contained in main | 8 |
| Unlinked branches requiring review | 166 |
| Default branch | 1 |
| Duplicate open PR head/base pairs | 0 |

No branch was classified as a stale candidate in this run. The 166 unlinked branches and 44 closed-PR branches are review queues, not deletion candidates. The audit is deliberately conservative.

The initial report exposed a parser gap for Markdown-formatted Task-IDs. The parser and regression test were corrected; the final follow-up report now confirms **zero missing Task-IDs, zero duplicate Task-IDs, zero duplicate open PRs, and four missing-assignee findings only**. Existing engineering Issues #204–#205 and #220–#223 now carry stable Task-IDs; #205 also has explicit acceptance criteria. Four engineering tasks remain unassigned (#205, #220, #221, #222). These are intentionally not assigned to the repository owner or a fictitious AI agent without an explicit ownership decision.

### Follow-up required
1. Re-run the audit after the issue metadata updates and confirm duplicate Task-ID count remains zero.
2. Have the repository owner select an accountable assignee for #205, #220, #221 and #222, or explicitly document why each is blocked.
3. Obtain independent review of PR #240. No merge or cleanup is implied.



### Final follow-up CI verification

**Workflow run:** [#46884130262](https://github.com/t7kpmjbbnp-byte/my-personal-learning-system/actions/runs/46884130262)  
**Head SHA:** `fab4d347d21be30c7a32324514414cae6744bc79`  
**Generated:** `2026-12-02T12:44:34.785Z`  
**Artifact:** `sach-troi-project-governance-report`, ID `15605050284`.

- Governance audit: SUCCESS.
- Governance tests: **10/10 passed**, including a portable Windows CLI entrypoint regression.
- Core Registry validation: Ubuntu SUCCESS and Windows SUCCESS.
- Bounded coordinator: SKIPPED by design (schedule/manual-only).
- Final metadata finding: one missing accountable assignee only — #222. Issues #205, #220 and #221 now have the repository owner as their GitHub assignee; #222 remains queued and unassigned.
- Duplicate Task-IDs: 0.
- Duplicate open PR head/base pairs: 0.
- No stale candidates were auto-created; 166 unlinked branches and 44 branches associated with closed unmerged PRs remain manual review queues.
- Report safety flags confirm read-only operation, no GitHub mutation, no learner-data mutation, no deploy and no branch deletion.


## 8. Follow-up status after Visual Lab integration — 2026-12-02 12:49 UTC

- PR #239 (isolated Visual Lab prototype) was merged to `main` at `d78af7d860db52cdb328c5d8bd555715aae418c0` after all required CI checks passed: 18/18 Chromium tests, 10/10 iPhone 13 WebKit-emulation tests, Galaxy Data Isolation Validation and Open Source Lab validation.
- GitHub Pages deployment for that merge completed successfully: [run #46884887053](https://github.com/t7kpmjbbnp-byte/my-personal-learning-system/actions/runs/46884887053). This deploy publishes only the isolated prototype path; no Worker or learner-data deployment/write was performed.
- The prototype is not yet accepted as the replacement for the production universe UI and has not been physically tested on an iPhone.
- P0 audit run #46884448481 (12:46 UTC, before #239 merged) found 221 branches, 2 open PRs, 18 open issues, no duplicate Task-IDs/open PR pairs, and one remaining engineering metadata gap: Issue #222 lacks an accountable assignee. A fresh audit after the #239 merge is still required to update the live PR/branch inventory.
- PR #240 is ready for review. Its latest verified CI at 12:46 UTC passed 10/10 governance tests plus Ubuntu and Windows validation. Independent review remains the only explicit PR acceptance gate; no review or agent session is fabricated.


## 9. Ownership-cardinality regression follow-up — 2026-12-02 15:04 UTC

A review of the governance contract found that the audit reported missing assignees but did not flag issues with multiple assignees, despite the rule requiring exactly one accountable owner. The audit now reports `multiple-accountable-assignees` when more than one GitHub assignee is present, with a regression test.

- Follow-up head: `113ab3679daf68f1dcf5613264c1d3748f9cc90f`.
- Governance tests: **11 passed, 0 failed**.
- Ubuntu validation: SUCCESS.
- Windows validation: SUCCESS.
- Governance report artifact: [#15620251566](https://github.com/t7kpmjbbnp-byte/my-personal-learning-system/actions/runs/46909873499/artifacts/15620251566).
- Workflow: [#46909873499](https://github.com/t7kpmjbbnp-byte/my-personal-learning-system/actions/runs/46909873499), SUCCESS.
- The report remains read-only. No issues, PRs, branches, learner data, Notion, Worker, secrets or deployments were modified by the audit.

The independent review gate remains open; this follow-up does not constitute independent human approval.
