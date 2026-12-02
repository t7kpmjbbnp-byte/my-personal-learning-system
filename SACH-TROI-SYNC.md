# SÁCH TRỜI — Cross-device sync contract

Version: 1.1
Updated: 2026-11-28
Canonical workspace: Notion page "SÁCH TRỜI – CỔNG ĐỒNG BỘ ĐA THIẾT BỊ"
Canonical page: https://app.notion.com/p/4265a63d7bde81838ac3c6bdeb88d489

## Authority by data type

- Notion is the canonical source for the teaching charter, knowledge records, source documents, learning progress, and decisions.
- ChatGPT Library stores a versioned Markdown bootstrap pack. It is a snapshot, not a live database. If stale, refresh it from Notion.
- This GitHub repository is authoritative only for application source code, build/deployment history, and public-safe technical documentation.
- Chat history and model memory are supporting context, never the sole source of truth.

## Session start protocol

When the user says "MỞ SÁCH" or "ĐỒNG BỘ SÁCH TRỜI":

1. Read the Notion sync hub and its linked architecture, source register, notes/analysis, learning log, and current project status.
2. Read the latest ChatGPT Library sync pack if available.
3. Check the GitHub default branch and latest relevant commit for application work.
4. Report the actual version/date read, what is confirmed, what is uncertain, and any conflicts.
5. Do not claim a source was read if it was inaccessible. Do not infer missing progress.
6. Continue only after the current state is clear.

## Teaching invariants

- Teach through active recall and Socratic prompting; use short, focused questions and hints before giving a full explanation.
- Distinguish answer-quality score (0–5) from the universe light level (0–5).
- A light level changes only with demonstrated learning, not opening or clicking a planet.
- Learners can choose learning branches; do not force a linear route.
- Keep source text, learning interpretation, external enrichment, and learner answers/errors distinct.
- For source material, preserve original files and page-level provenance. OCR/extraction success is not equivalent to visual verification.

## Universe model

- A learning map/branch is a star system; the cross-map overview is a galaxy.
- Parent planets represent major knowledge systems; subtopics/lessons are represented by planets and satellites according to the current map design.
- Light levels: 0 not opened / relearn; 1 basic foundation; 2 recall and explain core ideas; 3 connect and distinguish; 4 apply; 5 stable mastery and flexible transfer.
- Each topic progresses independently.
- A confirmed forgetting event reduces one level, never below 0. More than three forgetting events (from the fourth onward) returns the topic to level 0 and marks it for relearning. Relearning plus a passed check restarts at level 1.
- Preserve event history; never silently overwrite it.

## Conflict and write-back protocol

- Do not edit the same record concurrently on multiple devices.
- Write learning outcomes to the Notion learning log; source analysis to the notes/analysis database; source metadata to the source register; decisions to the architecture/sync hub.
- Commit application changes to GitHub and record commit SHA plus verification status in Notion.
- After Notion changes, produce a new versioned Library pack. Do not claim automatic Notion ↔ Library ↔ GitHub synchronization.
- If sources disagree, pause writes, preserve all versions, compare timestamps and authority by data type, document the resolution, then resume.
- Never delete source documents or learning history as part of routine synchronization.

## Current known limitations (2026-11-28)

- No verified background sync between Notion, ChatGPT Library, and GitHub.
- No verified cross-device sync of app progress currently stored in browser local storage.
- Full 35/35-page visual verification of the CLS Digestive source has not been completed.
- iPhone touch behavior and scene transitions still require real-device verification.
- A new ChatGPT session must be explicitly instructed to read the sync hub and pack; it is not guaranteed to load all project context automatically.

## Start command

"ĐỒNG BỘ SÁCH TRỜI"

Read the sources, report version and evidence, identify gaps, and only then continue.


## Progress sync data model (v1.2, 2026-11-28)

Notion databases created under the canonical learning architecture page:

- Topic snapshot: https://app.notion.com/p/4265a63d7bde815aa76be4d2b33f9df1
  - data source: `collection://4265a63d-7bde-81e5-b46c-000bd7c29125`
- Append-only event log: https://app.notion.com/p/4265a63d7bde8165aa92d6e30e8502b9
  - data source: `collection://4265a63d-7bde-81aa-932a-000bc27e497e`

The current app file is `03_KNOWLEDGE_GRAPH/universe.html`. Its `load()`, `save()`, `rec()`, and `setRec()` functions still use browser localStorage. JSON export/import is a manual single-device backup, not cross-device synchronization.

### Sync safety requirements

- Stable `Topic ID` is the record key; display names are not keys.
- Append a uniquely identified event for each learning, assessment, recall, forgetting, relearning, or level-change action.
- Update the topic snapshot with a monotonically increasing revision; never overwrite the append-only event history.
- Keep answer-quality score (0–5) separate from universe light level (0–5).
- Fourth and subsequent confirmed forgetting events reset the topic to level 0 and mark it for relearning; relearning plus a passed check restarts at level 1.
- First cloud import must preview and back up local data before upload. A stale revision must never blindly overwrite a newer cloud revision.
- Offline writes require a retry queue and visible sync status.

### Backend security gate

GitHub Pages is a static frontend. Never embed a Notion integration token, Supabase service-role key, or other server secret in public HTML/JavaScript. Automatic sync requires an authenticated backend (for example, a Cloudflare Worker or Supabase Edge Function) with secrets stored server-side and account authorization configured by the owner. No backend endpoint or credentials have been verified yet; therefore the app's current localStorage behavior remains unchanged and automatic sync is NOT implemented.

### Acceptance tests

1. A progress event written on device A appears on device B after authentication and sync.
2. Event IDs are unique and events preserve timestamp, topic ID, type, before/after level, evidence, and device.
3. Offline events retry without loss or duplication.
4. Revision conflicts are surfaced and merged safely, never silently overwritten.
5. Backup/restore and schema migration are tested.
6. Two independent browsers/devices pass the above checks before sync is declared complete.


## Cloud sync implementation scaffold (v1.2, 2026-11-28)

A draft Cloudflare Worker has been added under `sync-worker/` on branch `feat/sach-troi-cloud-sync` and is proposed in draft PR #14:
https://github.com/t7kpmjbbnp-byte/my-personal-learning-system/pull/14

- Worker code: `sync-worker/src/index.js`
- Wrangler config: `sync-worker/wrangler.jsonc`
- Setup/security notes: `sync-worker/README.md`
- Worker calls the Notion API using server-side secrets; no Notion token or app access token is committed.
- Intended endpoints: `GET /health`, `GET /v1/state`, `GET /v1/events`, `POST /v1/events`.
- App integration, deployment, live API verification, data migration, and two-device tests are NOT done.

Live Notion schema was fetched and checked. Property names/types align with the scaffold's intended field mapping (Topic ID title in snapshot; Topic ID text in event log; allowed event/status select options match). Notion integration access has not yet been granted or tested.

Important known engineering gaps before production:
- Worker event creation and snapshot update are sequential, not transactional; reconciliation is needed for partial failure.
- Event listing currently requests one page (max 100); implement cursor pagination before long-term use.
- App bearer token is a shared secret and requires secure private configuration on both devices; consider a stronger per-user login/session design before broad exposure.
- Confirm Notion API version and data_source query/parent compatibility in the live Worker environment.


## Append-only app activity events (v1.3, 2026-11-29)

The Knowledge Universe app now appends a per-topic `events` array for newly confirmed learning actions. Each event has:

- `eventId`: unique event identifier (UUID where supported; collision-resistant fallback otherwise).
- `occurredAt`: ISO-8601 timestamp.
- `topicId`: stable curriculum topic ID.
- `type`: `study`, `assessment`, `recall`, `needs_review`, `forget`, or `satellite_assessment`.
- `beforeLevel` / `afterLevel`: parent-topic level before and after the action.
- `details`: action-specific evidence, evaluator/method, review interval, or satellite lesson details. Satellite-level before/after values are separately recorded in `details.lessonBeforeLevel` and `details.lessonAfterLevel`.

The event array is stored inside each topic record, so the existing topic snapshot and sync payload preserve it without a separate Notion write path. JSON backup/export/import also carries these events.

### Backward compatibility and provenance

- Existing records without `events` remain valid; the array is created only when a new action is explicitly confirmed.
- No historical event is fabricated from aggregate fields such as `studiedAt`, `history`, `assessments`, or `reviewHistory`. Those legacy fields remain intact.
- Events are append-only in the app UI flow; this change does not add event deletion or editing.
- The app now appends each new action as a separate Notion Event Log row after the topic snapshot revision is checked. It pages existing event IDs, retries exact queued event payloads, and preserves the full original app event in the event-row payload. Existing legacy aggregate history is not backfilled or fabricated.
- Cross-device appearance of these events is not considered verified until authenticated Notion read/write and the iPhone/laptop acceptance test pass.


## Explicit app event scope and schema v2 (2026-12-02)

The app normalizes events to schema version 2 while retaining the existing Worker request envelope and Notion database properties. This is a payload-contract change only; it requires no Notion column migration and no in-place rewrite of historical rows.

Each normalized event carries:
- `schemaVersion: 2`.
- `scope: "topic" | "lesson"`.
- `lessonId`: stable lesson/satellite ID for lesson-scoped events; null for topic-scoped events.
- `topicLevelBefore` / `topicLevelAfter`: parent topic light levels.
- `lessonLevelBefore` / `lessonLevelAfter`: lesson/satellite light levels, or null for topic-scoped events.
- Legacy `beforeLevel` / `afterLevel` remain aliases for parent topic levels for existing Worker columns and consumers.

### Scope invariants and compatibility
- Lesson scope requires a non-empty stable `lessonId`. An imported event marked lesson-scoped without one is normalized to topic scope; no ID is invented.
- Topic-scoped events have null lesson ID and null lesson-level fields.
- Legacy satellite levels are read from `details.lessonBeforeLevel` / `details.lessonAfterLevel`, their `lessonLevelBefore` / `lessonLevelAfter` variants, and historical cloud user-payload variants.
- Unknown legacy properties and original details are preserved.
- Worker stores the full app event in the existing Event Log `Payload JSON` envelope at `userPayload.appEvent`; hydration restores event ID, timestamp, topic ID, scope, lesson ID, levels, and details.
- Historical rows without `appEvent` continue to hydrate from legacy columns/payload. No historical event is fabricated, deleted, or rewritten.
- Automated tests exercise schema v2 serialization, mocked Worker Event Log payload persistence, and cloud-row hydration. These are synthetic tests, not live Notion reads/writes or physical two-device acceptance.

### Schema v2 acceptance boundary
A green test suite verifies the code contract and mocked Worker persistence path only. Production acceptance still requires authenticated live Notion read/write and real iPhone + Windows laptop sync. No Worker deployment or Notion migration is implied.
