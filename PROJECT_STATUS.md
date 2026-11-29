# PROJECT_STATUS.md
# My Personal Learning System — Project Status

> Last checked: 2026-11-27
> Repository: `t7kpmjbbnp-byte/my-personal-learning-system`
> Branch checked: `main`
> This is a snapshot of repository evidence, not a claim that every external service has been inspected.

## 1. Executive summary

The repository contains a working documentation and learning-record structure, a Knowledge Graph data set and read-only viewer, GitHub Actions workflows, and a NotebookLM-to-GitHub Source Bridge with an integrity ledger for the 35-page PDF **CLS Tiêu hóa**.

The main outstanding data-preservation task is the source capture: the PDF itself is not stored in this repository, and its page-level ledger shows **0/35 verified pages**. The Source Bridge documentation correctly describes the process as semi-automatic, not a live NotebookLM integration.

## 2. Verified repository components

| Component | Evidence in `main` | Status | Notes |
|---|---|---|---|
| Core learning framework | `00_SYSTEM/` | present | Learning rules, Socratic tutor, session template, assessment framework |
| Subject knowledge base | `01_SUBJECTS/NOI_CO_SO_RHM_CTUMP/` | present | Notes, questions, clinical cases, sources, topic map, vocabulary |
| Progress tracking | `02_PROGRESS/` | present | Current state, learning log, mistakes, review history |
| Knowledge Graph data | `03_KNOWLEDGE_GRAPH/nodes.json`, `relationships.json` | present | 10 nodes and 10 relationships |
| Knowledge Graph viewer | `03_KNOWLEDGE_GRAPH/index.html` | present | Read-only HTML viewer |
| Pages deployment workflow | `.github/workflows/knowledge-graph-pages.yml` | configured | Workflow deploys only `03_KNOWLEDGE_GRAPH/`; actual Pages deployment success was not checked in this audit |
| Learning update workflow | `.github/workflows/learning-update.yml` | present | Triggered by newly opened issues with title prefix `[LEARNING UPDATE]`; requires metadata and four sections |
| NotebookLM Source Bridge | `04_SOURCE_BRIDGE/` | present | Register, templates, records folder, integrity tracking |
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
| Notebook | `Nội cơ sở – RHM – CTUMP` is recorded in `04_SOURCE_BRIDGE/SOURCE_REGISTER.md`; full NotebookLM inventory has not been checked |
| Source | `SRC-001 — CLS Tiêu hóa`, learner-reported PDF, 35 pages, text and images |
| Original PDF in this repository | **Not present** in the inspected recursive repository tree |
| Original location | Learner's device; exact path/link not recorded |
| Redistribution permission | Not confirmed; repository is public, so do not upload the complete PDF without permission |
| Page-level integrity ledger | `04_SOURCE_BRIDGE/integrity/SRC-001-CLS-Tieu-hoa.md` |
| Verified pages | **0/35** |
| Pending pages | **35/35** |
| NotebookLM note | One known note was reported; complete content not yet captured/compared |
| Prompts, answers, citations, annotations | Partial or not yet captured and verified |

**Interpretation:** the integrity ledger and source metadata are present, but they are not the original PDF and do not mean the source has been archived. Keep the PDF in its original permitted storage; capture page text, figures, tables, citations, and learning outputs with traceable page references.

## 5. Learning record snapshot

Issue #12 is open and records one simulated learning case about ascites and spontaneous bacterial peritonitis (SBP). It records correct calculation/identification of SAAG 1.8 g/dL and ascitic PMN 600 cells/mm³, plus correct answers on two follow-up questions. The issue explicitly leaves mastery as UNKNOWN because one case is insufficient evidence of independent mastery.

Next educational review proposed in Issue #12: use a new case to reassess SAAG, PMN interpretation, and the priority management step without hints.

## 6. Automation and integration boundaries

- GitHub learning-update automation exists and writes validated issue sections into progress and subject files.
- Knowledge Graph Pages deployment automation exists.
- The Source Bridge documentation states that NotebookLM is **not directly connected** to GitHub or ChatGPT. Captures require learner transfer or a supported export.
- Do not describe the NotebookLM → GitHub → ChatGPT workflow as fully automatic or as having live access to the user's NotebookLM account.

## 7. Next actions (recommended order)

1. **Complete SRC-001 capture:** obtain the PDF through a supported upload/export path, confirm permissions, and inspect all 35 pages including images, tables, and diagrams. Update the ledger only with page-level evidence.
2. **Complete NotebookLM inventory:** check the notebook's full source list, saved notes, useful chats, prompts, answers, and citations; update the source register with exact titles and capture states.
3. **Verify GitHub Pages deployment:** inspect the latest workflow run and confirm the deployed graph viewer opens correctly.
4. **Run a new learning reassessment:** use a different ascites/SBP case after the proposed review interval; update mastery only when evidence supports it.
5. **Keep this status file current:** update it after verifiable repository or workflow changes, retaining dated notes where useful.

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
