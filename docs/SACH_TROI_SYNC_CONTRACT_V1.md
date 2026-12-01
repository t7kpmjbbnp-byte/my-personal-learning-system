# SÁCH TRỜI — Cross-device Sync Contract

Version: 1.1
Updated: 2026-11-29
Status: normative safety contract; not a production-data approval.

## 1. System boundaries

- Notion contains the cloud topic snapshots and append-only learning Event Log.
- The Cloudflare Worker is the authenticated API boundary. Notion credentials remain server-side.
- The GitHub Pages app keeps a local copy in browser localStorage on each device. Each device signs in independently and the owner starts sync explicitly with **Đồng bộ tiến trình**.
- Sync is manual, not a background service. After using one device, sync the other device to receive the changes.
- GitHub is authoritative for application source, workflows, and versioned technical documentation. It is not a substitute for the Notion learning record.
- Source capture and study workflows are maintained independently of third-party notebook integrations.

## 2. Non-negotiable safety invariants

1. Never import a backup over live local data without first exporting and verifying a fresh backup. The app's Import action replaces local state; it is not a merge tool.
2. Never use automatic last-write-wins. A revision mismatch or divergent device fingerprint is a conflict that must preserve both versions.
3. Preserve the complete topic record, including unknown/future fields, lesson/source metadata, assessments, review history, scheduling data, and activity events.
4. Never reconstruct a missing/invalid full record from summary columns. Mark the cloud record incomplete and stop that topic's transfer pending recovery.
5. Event IDs and request bodies are immutable. A retry reuses the exact same ID and body.
6. Do not fabricate Event Log rows from legacy aggregate fields such as studiedAt, history, assessments, or reviewHistory.
7. Do not put NOTION_TOKEN, OWNER_LOGIN_PASSWORD, SESSION_SIGNING_SECRET, or bearer sessions in source code, URLs, logs, or learning-data localStorage.
8. No first migration or real learning-data write until both device backups, authenticated Notion access, schema validation, and synthetic acceptance tests are verified.
9. Never delete source documents or learning history as part of synchronization.

## 3. Authentication and API boundary

- `POST /auth/login` exchanges the owner password for an HMAC-SHA256 signed bearer session.
- Sessions have a 365-day maximum lifetime. The app keeps the session in a dedicated `localStorage` key per browser profile so it survives browser restarts; each device/browser profile signs in separately. Explicit sign-out removes the local token. Central device inventory and remote per-device revocation are not yet implemented.
- Every `/v1/*` request requires a valid session. `GET /health` is public and reveals no private data.
- The retired shared `APP_ACCESS_TOKEN` browser secret is not part of the current design.
- CORS allows the configured GitHub Pages origin; CORS is not authentication.
- Worker secrets are configured server-side: `NOTION_TOKEN`, `OWNER_LOGIN_PASSWORD`, and `SESSION_SIGNING_SECRET`.
- The Notion integration must be granted access to both Topic State and Event Log data sources.

## 4. Canonical topic record and API envelope

The app's local record is stored under `sach_troi_universe_v1` as an extensible structure:

```json
{
  "version": 1,
  "topics": {
    "<stable-topic-id>": {
      "level": 0,
      "studied": false,
      "forgets": 0,
      "history": [],
      "assessments": [],
      "reviewHistory": [],
      "events": [],
      "additionalFutureFields": "preserve unchanged"
    }
  }
}
```

The fields above are illustrative, not a closed schema. A sync implementation must carry the entire record rather than rebuilding it from a fixed list.

The app's activity request to `POST /v1/events` has this shape:

```json
{
  "eventId": "immutable-device-generated-id",
  "topicId": "stable-topic-id",
  "type": "Học",
  "occurredAt": "2026-11-29T12:00:00.000Z",
  "baseRevision": 0,
  "device": "non-secret-device-label",
  "beforeLevel": 0,
  "afterLevel": 1,
  "evidence": "optional concise evidence",
  "appVersion": "1",
  "state": {
    "title": "Topic title",
    "map": "Map name",
    "lightLevel": 1,
    "forgetCount": 0,
    "learned": true,
    "status": "Đang học",
    "payload": {
      "appRecord": {
        "level": 1,
        "studied": true,
        "forgets": 0,
        "history": [],
        "assessments": [],
        "reviewHistory": [],
        "events": [],
        "additionalFutureFields": "preserve unchanged"
      }
    }
  },
  "payload": {
    "appEvent": {
      "eventId": "same-immutable-device-generated-id",
      "type": "study"
    }
  }
}
```

- `topicId` is the stable curriculum ID; display names are metadata, never keys.
- `state.lightLevel` maps from `record.level`; `forgetCount` maps from `record.forgets`; `learned` maps from `record.studied`.
- `state.payload.appRecord` is the complete original local topic record, including unknown fields and its event history.
- `payload.appEvent` preserves the original app activity event, including satellite lesson details and evidence.
- `title` and `map` come from the app curriculum catalog, not from inferred learner progress.
- Worker stores JSON in Notion rich-text fragments and parses it on read. A read state exposes `payload` as an object and `payloadValid` as a validity flag. If `payloadValid` is false, do not import or reconstruct the record.
- Payloads are split into ordered 1,800-code-point rich-text fragments and capped at 90 fragments. Oversized writes must fail explicitly (HTTP 413), never truncate silently.

## 5. Event types, revision, and retry

Current app-to-Notion event mapping:

| App event | Notion Event Log type |
|---|---|
| `study` | `Học` |
| `assessment` | `Đánh giá đạt` |
| `satellite_assessment` | `Đánh giá đạt` |
| `recall` | `Ôn nhớ tốt` |
| `needs_review` | `Điều chỉnh cấp` |
| `forget` | `Quên` |

- Event IDs are unique and immutable. Reusing an ID with different content returns HTTP 409.
- A successful event advances the topic revision by exactly one.
- The client sends the last acknowledged `baseRevision`. A stale revision returns HTTP 409 with the current revision/state; never retry by changing the base revision without conflict review.
- The Worker creates the Event Log row and updates the Topic State snapshot as two sequential Notion writes, not one transaction.
- If the event row was created but the snapshot update failed, retry the exact same event ID and body. The Worker must verify the saved event payload and either reconcile the missing snapshot or return a conflict. It must not create a duplicate event.
- A revision that has advanced beyond the expected target does not, by itself, prove that the event was applied. Refuse unsafe reconciliation.
- The app persists the pending activity event and exact request body before network submission. A conflict keeps the pending event for review; it must not be silently discarded.
- The Worker event query is cursor-paginated. The client must read all pages and validate event IDs before deciding an event is already present.

## 6. Two-device sync and conflict policy

For each stable topic ID:

1. Read all cloud snapshot pages and validate every payload before applying it.
2. Compare the local and cloud topic records using the last-successful-sync fingerprint.
3. If only local changed, back up first and push local.
4. If only cloud changed, back up first and pull cloud.
5. If both changed, or differing records have no trusted baseline, report a conflict and preserve both versions. Do not pick a winner automatically.
6. If neither changed, do nothing.
7. Sync activity events separately using their immutable event IDs and retry queue. Do not infer missing events from aggregate history.
8. Persist the acknowledged revision/fingerprint before deleting the corresponding pending queue item.

A conflict-resolution workflow must show the two original records and the fields/events that differ. Until the owner explicitly resolves it, neither side may be overwritten. Append-only learning evidence from both devices must be retained; legacy entries without IDs must not be guessed as duplicates.

## 7. Safe backup and first migration

1. Export a JSON backup independently from laptop and iPhone.
2. Verify both files parse and include the expected format/version/topic records.
3. Compare topic IDs and classify each as only-on-device-A, only-on-device-B, identical, or divergent.
4. Preserve both originals. Prepare any merged candidate as a separately versioned file; never overwrite either original backup.
5. Test restore/import on a disposable profile. Remember that the current Import action replaces local state.
6. Verify authenticated read access to Notion and test writes using synthetic records only.
7. Enable the first production migration only after explicit owner approval and all release gates below pass.
8. Keep export and sign-out/disconnect controls available. Sync remains an explicit user action.

## 8. Required acceptance tests before production

- [ ] Owner login succeeds on laptop and iPhone; expired/invalid sessions are rejected.
- [ ] Authenticated read returns an absent topic as null and an existing synthetic topic correctly.
- [ ] Read every page of Topic State and Event Log; reject repeated/missing cursors.
- [ ] Round-trip a synthetic record containing assessments, reviewHistory, events, lesson/source references, scheduling fields, and an unknown custom field; compare the full JSON.
- [ ] Write one synthetic event, retry the exact same ID/body, and verify one Event Log row and one revision increment.
- [ ] Reuse an event ID with altered content; expect HTTP 409.
- [ ] Submit a stale baseRevision; expect HTTP 409 and verify neither version was overwritten.
- [ ] Simulate event-row success followed by snapshot failure; retry the same request and verify safe reconciliation.
- [ ] Simulate a later revision overtaking reconciliation; verify the Worker returns conflict rather than claiming success.
- [ ] Verify invalid/malformed stored payload is surfaced as invalid and never reconstructed from summary columns.
- [ ] Verify CORS allows the published Pages origin and rejects an unapproved origin.
- [ ] Test divergent synthetic records on two independent devices; verify conflict reporting and preservation of both originals.
- [ ] Verify local backup exists before any sync operation that can push or pull.
- [ ] Confirm secrets and bearer sessions do not appear in source, URLs, logs, or learning-data localStorage.

## 9. Verified implementation state and remaining gaps (2026-11-29)

Implemented in the current repository:
- Owner-password login and persistent 365-day signed sessions stored per browser profile.
- Explicit manual sync; no background sync.
- Paginated cloud-state and event reads.
- Local backup before push/pull operations.
- First-migration handling for local-only and cloud-only topics.
- Per-topic last-synced fingerprints; one-sided changes can transfer, divergent changes are reported as conflicts.
- Persistent snapshot/activity retry queues that retain request IDs and exact bodies.
- Full topic record in `state.payload.appRecord`; full activity event in the Event Log payload.
- Worker revision checks, duplicate event checks, and partial-write reconciliation.
- Durable Object binding configured for serialized write coordination.
- Worker deployment workflow is manual-only and requires explicit confirmation.

Not yet verified as production acceptance:
- Authenticated access to the live Notion data sources using the deployed Worker integration.
- Synthetic end-to-end write/read/retry and full-record round-trip against the live Notion workspace.
- Real laptop ↔ iPhone acceptance with fresh backups and divergent synthetic records.
- A guided owner-facing conflict-resolution workflow; current behavior preserves and reports conflicts rather than silently merging them.

A successful Worker health check or a deliberate unauthenticated 401 smoke check is not proof of Notion permissions or successful learning-data synchronization.

## 10. Release gate

This document defines safety requirements; it does not authorize production migration, real learning-data writes, or automatic/background sync. Those actions require verified backups from both devices, authenticated Notion read access, successful synthetic acceptance tests, and explicit owner approval. Until then, preserve local data and keep unresolved conflicts visible.
