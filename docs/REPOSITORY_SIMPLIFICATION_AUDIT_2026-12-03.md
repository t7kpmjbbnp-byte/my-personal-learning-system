# Repository simplification audit — 2026-12-03

## Purpose

Reduce maintenance overhead without deleting learner data, losing history, or destabilizing the currently published learning app. This document records an evidence-based first-pass audit of `main`; it is not authorization to delete files, branches, workflows, or production data.

## Snapshot

- Audited branch: `main`
- Audited commit: `c9de8db9d2f5797b0d678a1b25821b3b086d849e`
- Main commit timestamp: 2026-12-03T00:52:10Z
- Recursive tree: 376 paths (directories and files combined)
- Branches: 231 (API pagination: 100 + 100 + 31; page 4 empty)
- Open pull requests at audit time: 9 (#240–#248)
- Workflow files: 24
- `03_KNOWLEDGE_GRAPH`: 29 direct entries, including multiple large HTML applications and prototypes.
- Largest observed app files: `universe.html` 234,764 bytes; `repository-registry.html` 66,121; `index.html` 68,534; `knowledge-map.html` 63,607; `gioi-thieu-sach-troi.html` 61,446.
- `03_KNOWLEDGE_GRAPH/index.html` contains extensive inline CSS and JavaScript plus a deferred `langgraph-app-bridge.js` script. This is a maintainability and regression-risk signal, not proof that the page is broken.

## Confirmed learner-flow gaps in main

Inspected `03_KNOWLEDGE_GRAPH/universe.html` at the audited commit:

1. The satellite assessment path asks the learner to enter at least 30 characters of evidence and then manually enter a mastery level from 0–5. The app therefore allows self-entered mastery instead of deriving mastery from a verified competency assessment. This conflicts with the intended exam-style MCQ learning design.
2. The separate question-practice flow explicitly labels its score as session-only, says it is not a verified competency score and is not saved to learning history. It also compares answers against OCR matches. This is not yet the end-to-end learning assessment the product needs.
3. The app has local state persistence with local backups and Cloud event/state sync code, but source inspection alone does not prove a complete real-user save/reload/two-device acceptance path.

These are source-level findings, not a claim that runtime tests were executed. They are the highest-priority product gaps to fix before adding more orchestration or AI features.

## Product-first decisions

### Keep and protect

1. The learner-facing entry point and knowledge-map route.
2. Learning state, Event Log, topic/lesson identity, mastery and forgetting rules.
3. Backup/restore and sync safety checks.
4. Source maps and source provenance for each learning galaxy.
5. Automated tests that protect these contracts and the actual mobile/desktop learning path.

### Freeze pending evidence

1. Agent orchestration benchmarks and optional Ollama workers.
2. LangGraph local bridge and isolated pilot workflows.
3. GitNexus and Graphify code-only pilots.
4. Prototype/showcase/architecture dashboards that are not required to learn a lesson.
5. OCR/source-intake automations that have not passed a real, approved source-to-reviewed-learning workflow.

Freeze means no new feature work or CI expansion; it does not mean delete. First identify imports, links, scheduled triggers, secrets, dependencies, and user-facing entry points.

### Review open PRs in dependency order

- #246 and dependent #248: inspect Event Log scope and round-trip compatibility before accepting either.
- #244: retain only if it proves galaxy-scoped progress/source isolation with meaningful regression coverage.
- #241 and #242: review source-link and curriculum truthfulness against actual source records.
- #245: test the tap-target repair on iPhone and desktop before acceptance.
- #243: keep draft/frozen; no learner-facing Ollama dependency without a real measured benefit.
- #247: keep only if the read-only Notion audit is repeatable and materially protects sync.
- #240: extract concise operational rules; avoid growing governance documentation without product acceptance value.

No PR is merged or closed by this audit.

## Immediate engineering sequence

1. Establish a reproducible baseline for the published app on iPhone-sized and desktop viewports.
2. Replace self-entered mastery with assessment-derived progression; make the MCQ answer, rationale/feedback, competency result and event history one coherent learner action.
3. Persist question-practice outcomes into the canonical learning history only after defining and testing the event contract; do not fabricate mastery from OCR match counts.
4. Trace one real lesson end-to-end: open lesson → answer MCQ → grade → append event → update mastery → reload → verify history.
5. Verify backup/restore and sync invariants with synthetic test records, without writing to production Notion or Cloudflare.
6. Separate presentation assets from oversized inline HTML only after browser tests prove no behavior changes.
7. Consolidate duplicate/experimental workflows after checking triggers and dependencies.
8. Archive obsolete branches only after proving they are merged, superseded, or safely recoverable. Do not rewrite shared history.

## Acceptance criteria

- A learner can complete a real lesson and see the result after reload.
- MCQ assessment, mastery change and Event Log are connected; OCR agreement alone never counts as verified mastery.
- Event Log records actual learning actions, not synthetic snapshot noise.
- Topic and lesson identity remain unambiguous across galaxies.
- Existing learner data and history remain intact.
- Backup can be parsed and restored in a test environment.
- The same core path passes on iPhone Safari and desktop Chromium.
- Every retained workflow has a named product/data-safety purpose; experimental workflows are opt-in and isolated.

## Safety boundary

This audit changes no learner data, Notion records, Cloudflare Worker, secrets, Pages deployment, or production runtime. Destructive branch/file cleanup and production deployment require a separate reviewed change with a recovery plan.
