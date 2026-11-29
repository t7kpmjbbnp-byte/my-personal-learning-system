# SÁCH TRỜI Sync Worker

This Worker is a private API adapter between the SÁCH TRỜI app and two Notion progress data sources. Notion remains the progress store. Secrets are never committed.

## Configuration

`wrangler.jsonc` defines these non-secret values:
- `APP_ORIGIN`: exact GitHub Pages origin, currently `https://t7kpmjbbnp-byte.github.io`
- `TOPIC_STATE_SOURCE_ID`: `4265a63d-7bde-81e5-b46c-000bd7c29125`
- `EVENT_LOG_SOURCE_ID`: `4265a63d-7bde-81aa-932a-000bc27e497e`

The Worker requires these encrypted secrets:
- `NOTION_TOKEN`: Notion integration secret
- `APP_ACCESS_TOKEN`: long random bearer token

Both must be configured under **Workers & Pages → sach-troi-sync → Settings → Variables and Secrets** as **Secret**, not Text. The variable name must be exactly `NOTION_TOKEN` (with the underscore) and `APP_ACCESS_TOKEN`. Never paste either value into GitHub, frontend code, or chat.

The Notion integration must be explicitly granted access to BOTH data sources.

## Durable Object write coordinator

`wrangler.jsonc` binds `SYNC_WRITE_COORDINATOR` to the exported `SyncWriteCoordinator` class and declares SQLite-backed Durable Object storage in `exports`. The coordinator serializes event-write requests through a promise queue before they reach Notion. This prevents overlapping POST handlers from both passing the same revision check within the coordinator.

The event row and topic snapshot are still two separate Notion API writes, not a cross-resource transaction. If the event write succeeds but the snapshot write fails, retry the exact same event ID and payload; the handler contains reconciliation logic for that case. Do not retry an event ID with changed contents.

## Deploy and verify

From the `sync-worker` directory, with Wrangler installed and authenticated:

```sh
npx wrangler deploy
```

The first deployment provisions the SQLite Durable Object namespace from the `exports` declaration. If deploying from the Cloudflare dashboard editor, make sure the deployed source and the Durable Object binding/export configuration match this repository; editing only the JavaScript source is not enough.

Verify `GET https://YOUR-WORKER.workers.dev/health` returns:

```json
{"ok":true,"service":"sach-troi-sync","schemaVersion":1}
```

Do not send real learning-data writes until the Notion permissions, authenticated client boundary, pagination, recovery behavior, and acceptance checks are verified.

## API

All `/v1/*` endpoints require `Authorization: Bearer <APP_ACCESS_TOKEN>`.

- `GET /health` — public liveness check.
- `GET /v1/state?topicId=...` — topic snapshot.
- `GET /v1/events?topicId=...` — first event page.
- `GET /v1/events?topicId=...&cursor=...` — next event page; response includes `hasMore` and `nextCursor`.
- `POST /v1/events` — append event and revision-checked snapshot update.

POST requires `eventId`, `topicId`, `type`, `occurredAt`, `state`, and a non-negative integer `baseRevision`. A stale revision returns HTTP 409 with the current state. Text fields over 1,900 characters are rejected with HTTP 413; they are not silently truncated. Reusing an event ID with different event contents returns HTTP 409.

## Security and acceptance gates

- CORS allows only the configured GitHub Pages origin. CORS is not authentication; the bearer token is still required.
- Error responses do not expose raw Notion error messages.
- A shared bearer token must never be embedded in a public GitHub Pages app. Anyone who can inspect the frontend could extract it; CORS does not prevent that. **Do not connect the public frontend or send real learning data until a user authentication/session boundary is designed.**
- Event reads return one page at a time. The client must follow `nextCursor` until `hasMore` is false.
- Production readiness still requires a secure client authentication/session design, verification of Notion data-source access and schema, pagination, retry/recovery tests, migration planning, offline behavior, and two-device acceptance tests.

## Build trigger check

A harmless documentation-only update is used to verify that the connected Cloudflare Git integration starts a build for the configured production branch. No Worker code, runtime configuration, or secrets are changed by this check.
