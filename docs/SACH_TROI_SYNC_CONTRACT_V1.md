# SÁCH TRỜI — Sync Contract v1

Status: design contract; not a deployment approval.

## Safety invariants

1. Browser localStorage remains the active source on each device until a verified migration is explicitly enabled.
2. Export backups before any import, merge, migration, or remote write. Never use the app's current Import action as a merge operation: it replaces the local state.
3. No automatic last-write-wins. Every remote mutation must carry a base revision and a unique event ID. A revision mismatch is a conflict, not permission to overwrite.
4. Preserve unknown app-record fields. The app's topic record is an extensible object; sync must not reconstruct it from only the summary fields.
5. Do not put NOTION_TOKEN or APP_ACCESS_TOKEN in source code, URLs, logs, or persistent browser storage.
6. Event and snapshot writes are not atomic in Notion. A retry must be idempotent and reconciliation must be explicit.
7. No real-data writes until two-device backup comparison, schema validation, and read/write acceptance tests pass.

## Existing local record

The app currently stores `{ version: 1, topics: { [topicId]: record } }` in localStorage under `sach_troi_universe_v1`. The record is extensible and includes fields such as `level`, `studied`, `forgets`, `history`, `assessments`, `reviewHistory`, `reviewStage`, and review scheduling fields. Additional fields (including lesson/source metadata) must be retained unchanged.

## Canonical API state envelope

The Worker summary columns are projections, not a replacement for the full app record:

```json
{
  "topicId": "stable-topic-id",
  "state": {
    "title": "Topic title",
    "map": "Map name",
    "lightLevel": 0,
    "forgetCount": 0,
    "learned": false,
    "status": "Chưa khai mở",
    "payload": {
      "recordVersion": 1,
      "appRecord": {}
    }
  },
  "baseRevision": 0,
  "eventId": "device-generated-unique-id",
  "occurredAt": "ISO-8601 timestamp",
  "device": "non-secret device label",
  "type": "Học",
  "beforeLevel": 0,
  "afterLevel": 0,
  "evidence": "",
  "appVersion": "1"
}
```

- `payload.appRecord` is the complete original local topic record, including unknown future fields.
- `lightLevel` maps from `record.level`; `forgetCount` maps from `record.forgets`; `learned` maps from `record.studied`.
- `title` and `map` are catalog metadata and must be supplied from the app catalog, not inferred from user progress.
- The Worker currently stores `state.payload` as JSON text in Notion's Payload JSON property and returns that property as a string. The client must parse it exactly once and validate the envelope; a future API revision should return parsed JSON consistently.
- Never infer a full app record from the summary columns if payload is absent or invalid. Treat it as incomplete and require backup/recovery.

## Event and revision rules

- Event IDs are immutable and globally unique; retries reuse the same ID and identical body.
- A successful event advances the topic revision by exactly one.
- If the remote revision differs from baseRevision, fetch remote state and present a conflict; do not silently merge levels, forget counts, or assessments.
- History arrays are append-only during a conflict-resolution merge. De-duplicate by stable event ID where available; legacy entries without IDs must be preserved, not guessed as duplicates.
- Assessments and review evidence are immutable records. A conflict must never discard either device's evidence.
- Snapshot write failure after event creation is a partial commit. Retry the same event ID to invoke server reconciliation; never generate a new ID for that retry.

## Safe two-device migration sequence

1. Export a JSON backup independently from each device.
2. Validate format, version, topic IDs, record types, and parseability without modifying either device.
3. Produce a per-topic comparison: only-on-device-A, only-on-device-B, identical, and divergent.
4. For divergent records, preserve both originals and construct a review proposal; no automatic winner.
5. Create a separately versioned merged backup and retain both original backups.
6. Test import on a disposable/test profile before restoring to either primary device.
7. Seed remote state only after explicit approval and successful read/write tests using a test topic.
8. Enable sync behind an explicit user action; retain local backup and provide disconnect/export controls.

## Required acceptance tests before production

- Read an absent test topic (null) and an existing test topic.
- Read all event pages with pagination.
- Write one synthetic test event; retry same event ID; verify exactly one event and one revision increment.
- Reuse event ID with altered content; expect conflict.
- Submit stale baseRevision; expect 409 with current revision/state.
- Simulate event-created/snapshot-failed retry and verify reconciliation.
- Round-trip a record containing assessments, reviewHistory, lessons/source references, scheduling fields, and an unknown custom field.
- Verify CORS for the published Pages origin and rejection of an unapproved origin.
- Test two devices with divergent synthetic records; verify no silent overwrite.
- Confirm all secrets remain server-side or memory-only and never appear in logs.

## Current implementation gaps to resolve

- Worker `statePayload()` currently exposes `Payload JSON` as a string; API/client contract must normalize parsing and invalid-payload behavior.
- Worker snapshot writes currently serialize `next.payload || {}`; client must send the complete record in `payload.appRecord`.
- Existing app has local-only `load/save`; the session-auth PR only checks credentials and does not implement sync.
- Notion event and snapshot writes are sequential, not transactional.
- A Durable Object coordinator serializes writes only within the configured coordinator instance; verify deployed binding and migration before relying on it.
- Existing local Import replaces the complete local state and must not be reused for merging.

## Release gate

This document does not authorize merging PRs, deploying code, migrating localStorage, or writing real learning data. Those actions require completed acceptance tests and verified backups from both devices.
