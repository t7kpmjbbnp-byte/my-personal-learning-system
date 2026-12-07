# PROJECT_STATUS.md
# My Personal Learning System — Project Status

> Last checked: 2026-11-27
> Repository: `t7kpmjbbnp-byte/my-personal-learning-system`
> Branch checked: `main`
> This is a snapshot of repository evidence, not a claim that every external service has been inspected.

## 1. Executive summary

The repository contains a working documentation and learning-record structure, a Knowledge Graph data set and read-only viewer, GitHub Actions workflows, and a Source Archive with an integrity ledger for the 35-page PDF **CLS Tiêu hóa**.

SRC-001 page-level source verification is now complete: all 35 pages of the original PDF were visually checked against the original. The PDF is retained in Notion/Library and is intentionally not stored in this public repository. Medical-content validation remains a separate open task.

## 2. Verified repository components

| Component | Evidence in `main` | Status | Notes |
|---|---|---|---|
| Core learning framework | `00_SYSTEM/` | present | Learning rules, Socratic tutor, session template, assessment framework |
| Subject knowledge base | `01_SUBJECTS/NOI_CO_SO_RHM_CTUMP/` | present | Notes, questions, clinical cases, sources, topic map, vocabulary |
| Progress tracking | `02_PROGRESS/` | present | Current state, learning log, mistakes, review history |
| Knowledge Graph data | `03_KNOWLEDGE_GRAPH/nodes.json`, `relationships.json` | present | 10 nodes and 10 relationships |
| Knowledge Graph viewer | `03_KNOWLEDGE_GRAPH/index.html` | present | Read-only HTML viewer |
| Pages deployment workflow | `.github/workflows/knowledge-graph-pages.yml` | configured | Workflow deploys only `03_KNOWLEDGE_GRAPH/`; actual Pages deployment success was not checked in this audit |
| Legacy Learning Update | `.github/workflows/learning-update.yml` | paused | Public Issues are for technical triage only. Save progress in the learning app; do not post personal learning data, clinical cases, or backups in Issues. |
| Source Archive | `04_SOURCE_BRIDGE/` | present | Register, templates, records folder, integrity tracking |
| Recovery guide | `SYSTEM_RECOVERY.md` | present | Recovery and handover instructions |

## 3. Knowledge Graph snapshot

- Nodes: **10** (verified by reading `03_KNOWLEDGE_GRAPH/nodes.json`).
- Relationships: **10** (verified by reading `03_KNOWLEDGE_GRAPH/relationships.json`).
- Current graph scope: the ascites/SBP learning case documented in Issue #12.
- All 10 nodes currently use `learning_status: introduced`; this indicates the concepts appeared in a learning record, not that the learner has mastered them.
- Issue #12 is titled **[LEARNING UPDATE] Nội khoa – Dịch báng và SBP**. Its learning record says mastery remains **UNKNOWN** and recommends later reassessment.
- The graph workflow is configured to publish only the graph folder. Deployment success and the live Pages URL were not verified in this status check.

## 4. Source Archive — critical outstanding work

| Item | Verified state |
|---|---|
| Source catalog | SRC-001 is registered in `04_SOURCE_BRIDGE/SOURCE_REGISTER.md` and the Notion source catalog |
| Source | `SRC-001 — CLS Tiêu hóa`, learner-reported PDF, 35 pages, text and images |
| Original PDF in this repository | **Not present** in the inspected recursive repository tree |
| Original location | Notion source record and learner Library; exact local device path not recorded |
| Redistribution permission | Not confirmed; repository is public, so do not upload the complete PDF without permission |
| Page-level integrity ledger | `04_SOURCE_BRIDGE/integrity/SRC-001-CLS-Tieu-hoa.md` |
| Verified pages | **35/35 visually checked (2026-11-29)** |
| Pending pages | **0/35** |
| Supplementary notes | Not part of the page-level verification; only add learner-supplied material with provenance |
| Prompts, answers, citations, annotations | Partial or not yet captured and verified |

**Interpretation:** the original PDF is retained in the Notion source record and the learner's Library; it is not committed to this public repository. The 35/35 result confirms visual page review, not medical validation or redistribution permission.

## 5. Learning record snapshot

Issue #12 is open and records one simulated learning case about ascites and spontaneous bacterial peritonitis (SBP). It records correct calculation/identification of SAAG 1.8 g/dL and ascitic PMN 600 cells/mm³, plus correct answers on two follow-up questions. The issue explicitly leaves mastery as UNKNOWN because one case is insufficient evidence of independent mastery.

Next educational review proposed in Issue #12: use a new case to reassess SAAG, PMN interpretation, and the priority management step without hints.

## 6. Automation and integration boundaries

- GitHub learning-update automation exists and writes validated issue sections into progress and subject files.
- Knowledge Graph Pages deployment automation exists.
- The Source Archive is maintained through Notion, permitted original storage, and versioned GitHub metadata. No third-party notebook integration is part of the current workflow.
- Do not describe source capture as an automatic third-party integration; only learner-provided or explicitly connected sources may be used.

## 7. Next actions (recommended order)

1. Review flagged SRC-001 clinical statements and laboratory values with an instructor or authoritative current sources; do not alter the original PDF.
2. Continue figure-by-figure caption enrichment only where it adds learning value and remains traceable to the PDF page.
3. Keep actual learning reassessment separate from source verification; update mastery only when learner evidence supports it.
4. Keep this status file current after verifiable repository or workflow changes.

## 8. Status vocabulary

- **Verified:** directly inspected in the repository or source.
- **Reported:** stated by the learner or a prior conversation, not independently checked.
- **In progress:** partial artifacts exist and outstanding work remains.
- **Configured:** workflow/configuration file exists; successful execution is not implied.
- **Unknown:** not enough evidence to determine the state.

---
For recovery instructions, see [SYSTEM_RECOVERY.md](SYSTEM_RECOVERY.md).

## 9. SÁCH TRỜI Cloud gate audit — 2026-11-29

This addendum supersedes older deployment/authentication statements above where they conflict.

### Verified application deployment
- Owner login is now present on the Knowledge Graph landing page (`03_KNOWLEDGE_GRAPH/index.html`).
- The map page (`03_KNOWLEDGE_GRAPH/universe.html`) redirects to the landing page when the tab has no `sach_troi_session` token.
- The login flow uses the Cloudflare Worker `POST /auth/login`, then performs read-only checks against `GET /v1/states` and `GET /v1/events`; it does not write learning records.
- The map and landing-page inline JavaScript syntax checks passed in the implementation audit.
- GitHub Pages deployment run [#46254592081](https://github.com/t7kpmjbbnp-byte/my-personal-learning-system/actions/runs/46254592081) completed successfully for commit `ea73a31e8ed532375c35e85a960614ed04e6d483`.

### Cloud sync implementation status
- The Worker implementation and sync client remain on draft PR [#14](https://github.com/t7kpmjbbnp-byte/my-personal-learning-system/pull/14), not merged to `main`.
- The separate read-only session-auth experiment PR [#15](https://github.com/t7kpmjbbnp-byte/my-personal-learning-system/pull/15) is also still open/draft and is superseded in direction by the owner-password login implementation on the landing page; do not merge it without reconciling duplicate auth UI.
- The sync contract PR [#16](https://github.com/t7kpmjbbnp-byte/my-personal-learning-system/pull/16) remains open/draft. Its safety requirements remain applicable.
- Manual-only Worker deployment hardening PR [#33](https://github.com/t7kpmjbbnp-byte/my-personal-learning-system/pull/33) has a passing GitHub Actions test run [#46251523671](https://github.com/t7kpmjbbnp-byte/my-personal-learning-system/actions/runs/46251523671), but is still draft and has not been merged. The Worker deployment workflow on the feature branch still includes a push trigger until that change is integrated.
- The deployed Worker health endpoint was previously observed returning `ok: true`. A health response alone does not prove Notion access or sync correctness.
- No authenticated production read/write acceptance test, first migration, or two-device acceptance test is confirmed in this audit.

### Mandatory release gates — do not bypass
1. Merge/reconcile the manual-only deployment workflow hardening before any further Worker code changes can trigger automatic deployment.
2. Verify the live owner login and authenticated read-only Notion access from the actual browser session.
3. Export a fresh JSON backup from each device and verify the files are parseable before any import or remote write.
4. Run acceptance tests with synthetic/test records: pagination, duplicate event retry, stale revision conflict, partial event/snapshot failure recovery, and full-record round trip including unknown fields.
5. Verify laptop-to-iPhone and iPhone-to-laptop behavior before declaring cross-device sync production-ready.

**Current release decision:** login-gated Pages UI is deployed; Cloud sync remains NOT approved for production use. No Notion learning data was written as part of this audit.
### Follow-up after the 11:00 UTC audit
- PR #33 was marked ready after its passing CI check and squash-merged into `feat/sach-troi-cloud-sync` as commit `3f24843e54e45d4693296ab9bb9c19af122e9cee`.
- The feature-branch Worker deployment workflow was re-read after the merge: it now has only `workflow_dispatch` and requires `inputs.confirm`; the push trigger is absent.
- Post-merge sync test run [#46255095362](https://github.com/t7kpmjbbnp-byte/my-personal-learning-system/actions/runs/46255095362) completed successfully.
- PR #14 remains draft and GitHub currently reports it as not mergeable against `main`; its sync implementation has not been merged. Resolve the branch divergence and re-run tests before considering it for review.
- This follow-up did not dispatch the Worker deployment workflow and did not write to Notion.

## 10. First owner sync verification and Event Log correction — 2026-11-29

- Owner completed the first browser sync. A read-only query of the two Notion data sources confirmed 17 Topic State rows and 17 Event Log rows, all updated at 2026-11-29 11:05 UTC and associated with one device ID.
- All 17 Event Log rows were labeled `Điều chỉnh cấp`, with before/after level both 0 and evidence `Đồng bộ tiến trình SÁCH TRỜI giữa các thiết bị`. These are initial snapshot-sync artifacts, not actual learning actions. They were left intact; no rows were deleted or rewritten.
- Root cause: the initial client `postTopicSnapshot()` used `POST /v1/events` to persist a snapshot, which necessarily appended an Event Log row.
- Fix PR [#37](https://github.com/t7kpmjbbnp-byte/my-personal-learning-system/pull/37) was merged into `feat/sach-troi-cloud-sync` as `e62e401933c93b727e1321f6c663868ab586a761`. It adds authenticated, revision-checked, idempotent `POST /v1/state` for snapshot-only writes; the client now uses it for Topic State while `/v1/events` remains reserved for actual activity events. A regression test verifies snapshot-only writes do not append Event Log rows.
- PR #37 checks passed in [run #46255744494](https://github.com/t7kpmjbbnp-byte/my-personal-learning-system/actions/runs/46255744494); the feature-branch push test [run #46255789150](https://github.com/t7kpmjbbnp-byte/my-personal-learning-system/actions/runs/46255789150) also completed successfully.
- The live Worker has NOT been deployed with `POST /v1/state`; this fix is only on the feature branch pending release. Do not run another sync against the current production Worker until the corrected Worker and Pages client are released together.
- Existing 17 initial-sync Event Log artifacts are preserved. They should be retained or explicitly archived by a deliberate data-cleanup migration only after backup and owner review; do not silently delete them.

## 11. Branch reconciliation and release checkpoint — 2026-11-29

- Reconciled the cloud-sync feature branch with the latest `main` commit in merge commit [`30d3335094081c35d6bf98f1ff405b0b54631d60`](https://github.com/t7kpmjbbnp-byte/my-personal-learning-system/commit/30d3335094081c35d6bf98f1ff405b0b54631d60). The feature branch is now 0 commits behind `main`.
- The reconciliation preserves the owner login lobby, the direct-map `sach_troi_session` guard, current map code, and the feature branch's more complete manual-only Worker deployment workflow (including runtime-secret upload and preflight checks). The static JavaScript validation workflow is also present.
- Post-reconciliation Worker/API and app tests passed in [run #46256321908](https://github.com/t7kpmjbbnp-byte/my-personal-learning-system/actions/runs/46256321908); landing/map JavaScript syntax validation passed in [run #46256321938](https://github.com/t7kpmjbbnp-byte/my-personal-learning-system/actions/runs/46256321938).
- PR [#14](https://github.com/t7kpmjbbnp-byte/my-personal-learning-system/pull/14) is now reported mergeable by GitHub but remains **Draft** and unmerged. It must stay unmerged until the corrected Worker is explicitly deployed and synthetic acceptance checks pass.
- No Worker deployment was triggered by branch reconciliation. No new Notion rows were written or deleted; the 17 initial-sync Event Log artifacts remain preserved.
- Production release still requires explicit owner approval for the manual Worker deployment, successful secret/configuration preflight, synthetic `POST /v1/state` acceptance tests, fresh parseable JSON backups from both devices, and laptop↔iPhone acceptance tests before declaring sync complete.

## 12. Worker release and client merge checkpoint — 2026-11-29 11:35 UTC

- Owner confirmed fresh JSON backups from both laptop and iPhone before continuing.
- Manual Worker deployment run [#46257132788](https://github.com/t7kpmjbbnp-byte/my-personal-learning-system/actions/runs/46257132788) completed successfully from feature commit `a2090c734e34d9cf625db9c30eef609881adef87`. Deployed Worker version: `a6deb320-1125-4afa-989f-c43133eed845`.
- Deployment logs confirm all three runtime secrets were uploaded, `/health` returned `{"ok":true}`, invalid owner login returned 401, and unauthenticated protected reads returned 401. Deployment smoke checks made no Notion learning-data writes.
- PR [#41](https://github.com/t7kpmjbbnp-byte/my-personal-learning-system/pull/41) was merged into the cloud-sync feature branch. It hardens backup safety: verifies the local recovery copy, invokes the JSON download directly from sync, and requires owner confirmation that the file is present before cloud requests.
- Added synthetic API regression coverage for snapshot-only Topic State writes, transient Notion write failure and retry recovery, duplicate request idempotency, and stale revision conflict. Test run [#46257875329](https://github.com/t7kpmjbbnp-byte/my-personal-learning-system/actions/runs/46257875329) passed; the embedded app syntax validation also passed.
- PR [#14](https://github.com/t7kpmjbbnp-byte/my-personal-learning-system/pull/14) was marked ready and squash-merged to `main` as `4a3c5befb69d6ed16b0fe286c35ad3a751876562`. The matching Pages client is now part of `main`.
- Initial Pages deploy attempts exposed an upstream artifact-visibility race in `actions/deploy-pages` when upload and deployment ran in the same job. The workflow was hardened by splitting artifact upload and deployment into separate dependent jobs and granting the deploy job artifact-read permission. Fresh Pages run [#46258102115](https://github.com/t7kpmjbbnp-byte/my-personal-learning-system/actions/runs/46258102115) completed successfully (build and deploy jobs both green).
- The main-branch sync test run [#46257920536](https://github.com/t7kpmjbbnp-byte/my-personal-learning-system/actions/runs/46257920536) passed.
- Do not declare cross-device sync production-ready yet. After Pages is deployed, verify owner login and the corrected snapshot route, then run owner-reviewed laptop → iPhone and iPhone → laptop tests. Keep the 17 initial-sync Event Log artifacts unchanged.

## 12. Snapshot retry integrity hardening — 2026-11-29

- PR [#44](https://github.com/t7kpmjbbnp-byte/my-personal-learning-system/pull/44) was reviewed and squash-merged into `feat/sach-troi-cloud-sync` as commit `ae2f39aebd6a5f73f163eda3c5f9f844846fccfa`.
- `stateSnapshotMatches()` now refuses to classify a retry as a duplicate success when the stored snapshot payload is invalid or unavailable. It still compares the full state, timestamp, device, and payload before accepting a duplicate.
- Added synthetic API regression coverage that reuses one request ID with changed level, timestamp, device, or nested payload; each altered retry must return HTTP 409 and must not cause a second Notion write.
- GitHub Actions run [#46258887336](https://github.com/t7kpmjbbnp-byte/my-personal-learning-system/actions/runs/46258887336) completed successfully. The `test` job passed Worker/API tests and embedded app JavaScript syntax validation.
- This PR targets the cloud-sync feature branch, not `main`. It has not been deployed to the production Worker. Tests use a synthetic Notion stub; no production Notion rows were read or changed by this PR.
- Release gates remain: finish reviewing the accumulated feature branch, run production-safe synthetic acceptance against the deployed candidate only after explicit deployment approval, and complete laptop↔iPhone acceptance before declaring cross-device sync production-ready.

## 13. Pages deployment workflow reconciliation — 2026-11-29

- Preserved the successful `main` GitHub Pages workflow on the cloud-sync feature branch: artifact build/upload and Pages deployment remain separate dependent jobs, and the deploy job retains `actions: read` permission.
- Retained the landing-page republish marker so the integrated branch continues to trigger the published owner-login/client release when merged.
- This branch-only reconciliation does not deploy the Worker, does not change production Notion data, and does not declare laptop↔iPhone acceptance complete.
- Successful reference Pages deployment: [run #46258102115](https://github.com/t7kpmjbbnp-byte/my-personal-learning-system/actions/runs/46258102115).


## 11. Superseding project status — 2026-11-29

This dated addendum supersedes older snapshots above wherever they conflict.

### Source archive
- SRC-001 — CLS Tiêu hóa: **35/35 pages visually checked** against the original PDF on 2026-11-29.
- The original PDF remains in the Notion source record and learner Library; it is not stored in the public GitHub repository.
- The Notion source record now shows 35 verified pages. The GitHub page-level ledger is aligned in this maintenance branch.
- This confirms page review only. It does not certify medical accuracy, current laboratory reference intervals, or redistribution rights. Page 27 prothrombin wording remains subject to local-laboratory/instructor confirmation; other values on pages 25–34 have been compared with external references; local CTUMP laboratory intervals and instructor intent still need confirmation. Schilling has been identified as historical/obsolete in current routine practice; confirm the course's intended learning objective.

### SÁCH TRỜI engineering
- PR #14, #16, #50, #51, #52, and #55 are merged to main; PR #15 was closed without merge as obsolete.
- PR #52 main commit: `a5aadd49d9ed233137718fa87ee8741c25b71831`; CI and GitHub Pages deployment succeeded.
- The Worker was deployed earlier with health/auth smoke checks. The current Notion row counts and authenticated read access were not independently re-queried in this review.
- The owner confirmed the laptop ↔ iPhone acceptance. Do not repeat that acceptance without a concrete regression.
- A prior owner-side audit recorded 17 Topic State and 17 Event Log rows from the initial snapshot-sync flow; those were identified as sync artifacts, not genuine learning actions. Do not assume the data sources are empty or infer current row counts.
- Production learning-data migration/write remains a separate approval gate. Preserve backups and do not seed or fabricate learning data.

### Tooling boundary
- The current architecture uses Notion, GitHub, and ChatGPT. No third-party notebook integration is required.
- Worker deployment remains manual-only and must not be triggered without explicit owner confirmation.
