# SÁCH TRỜI Sync Worker

Private API adapter between the SÁCH TRỜI app and the two Notion progress data sources. Notion remains the progress store. This phase is single-owner only: the same owner signs in separately on iPhone and laptop. There is no public registration or multi-user account system.

## Configuration

Non-secret values in `wrangler.jsonc`:
- `APP_ORIGIN`: exact GitHub Pages origin, currently `https://t7kpmjbbnp-byte.github.io`
- `TOPIC_STATE_SOURCE_ID`: `4265a63d-7bde-81e5-b46c-000bd7c29125`
- `EVENT_LOG_SOURCE_ID`: `4265a63d-7bde-81aa-932a-000bc27e497e`

Configure these encrypted Worker secrets (never commit or paste them into the public app):
- `NOTION_TOKEN`: Notion integration secret.
- `OWNER_LOGIN_PASSWORD`: a unique, high-entropy owner password (recommend 24+ random characters).
- `SESSION_SIGNING_SECRET`: at least 32 random characters; use a separate random value, not the owner password.

The Notion integration must be explicitly granted access to BOTH data sources.

The old `APP_ACCESS_TOKEN` shared frontend bearer secret is retired. The browser sends the owner password only to `POST /auth/login` over HTTPS. The Worker returns an HMAC-SHA256 signed session with an 8-hour expiry. The app keeps that session in per-tab `sessionStorage`; it is not embedded in public HTML or stored in the learning-data localStorage. Each device signs in separately. Signing out removes that browser session. Rotating `SESSION_SIGNING_SECRET` invalidates all active sessions.

## Authentication and security

- `POST /auth/login` accepts JSON `{ "password": "..." }` and returns a short-lived signed bearer session.
- Every `/v1/*` request requires a valid, unexpired signed session.
- `GET /health` is public and contains no private data.
- CORS allows only `APP_ORIGIN`; CORS is not authentication.
- The Worker does not expose raw Notion error messages.
- The login endpoint currently has no application-level persistent rate limiter. Before exposing it publicly, configure a Cloudflare rate-limiting/WAF rule for `POST /auth/login` and monitor failed attempts. Do not reuse this owner password elsewhere.
- This is intentionally a single-owner login, not a multi-user identity system. Future multi-user access will require a separate design.

## Durable Object write coordinator

`wrangler.jsonc` binds `SYNC_WRITE_COORDINATOR` to the exported `SyncWriteCoordinator` class and declares SQLite-backed Durable Object storage. The coordinator serializes event-write requests before they reach Notion.

The event row and topic snapshot are two separate Notion API writes, not a cross-resource transaction. If the event write succeeds but the snapshot write fails, retry the exact same event ID and payload. Never retry an event ID with changed contents.

## API

- `GET /health` — public liveness check.
- `POST /auth/login` — owner password exchange for an 8-hour session.
- `GET /v1/state?topicId=...` — topic snapshot.
- `GET /v1/events?topicId=...` — first event page.
- `GET /v1/events?topicId=...&cursor=...` — next event page; response includes `hasMore` and `nextCursor`.
- `POST /v1/events` — append event and revision-checked snapshot update.

POST requires `eventId`, `topicId`, `type`, `occurredAt`, `state`, and a non-negative integer `baseRevision`. A stale revision returns HTTP 409. Text fields over 1,900 characters are rejected with HTTP 413. Reusing an event ID with different event contents returns HTTP 409.

## Current integration status

The public app has an owner login control and can read/compare one selected topic. It does NOT yet automatically migrate localStorage progress, upload queued events, pull all cloud topics, resolve two-device conflicts, or provide offline retry. Do not treat a successful login/read check as completed cross-device synchronization. Keep local backups before any future migration.

## Deploy and verify

Do not deploy until the owner has configured the three secrets and the Notion integration permissions have been checked. From `sync-worker`, with Wrangler installed and authenticated:

```sh
npx wrangler deploy
```

Verify `GET https://YOUR-WORKER.workers.dev/health` returns:

```json
{"ok":true,"service":"sach-troi-sync","schemaVersion":1}
```

Then test owner login from both devices and verify that unauthenticated `/v1/*` requests return HTTP 401. Do not send real learning-data writes until migration preview, pagination, retry/recovery, offline behavior, and two-device acceptance checks pass.
