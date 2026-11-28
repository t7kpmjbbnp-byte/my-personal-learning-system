# SÁCH TRỜI Sync Worker

This Worker is a private API adapter between the static SÁCH TRỜI app and the two Notion progress data sources. Notion remains the progress store. No secrets are committed.

## Configuration

The Wrangler config contains these non-secret values:
- `APP_ORIGIN`: exact GitHub Pages origin, currently `https://t7kpmjbbnp-byte.github.io`
- `TOPIC_STATE_SOURCE_ID`: `4265a63d-7bde-81e5-b46c-000bd7c29125`
- `EVENT_LOG_SOURCE_ID`: `4265a63d-7bde-81aa-932a-000bc27e497e`

Set these as encrypted Worker secrets (never as vars, in GitHub, or in frontend code):
- `NOTION_TOKEN`: Notion integration secret
- `APP_ACCESS_TOKEN`: long random bearer token

The Notion integration must be explicitly granted access to BOTH data sources.

## Deploy a test Worker

The Wrangler config requires both secrets at deploy time. Create the Worker named `sach-troi-sync` in Cloudflare first, then add the two secrets in **Workers & Pages → your Worker → Settings → Variables and Secrets**. The values are hidden after saving. Alternatively, after the Worker exists, `npx wrangler secret put SECRET_NAME` prompts for a value and deploys a version immediately.

Then, from this folder with Wrangler installed and authenticated, deploy the code:

```sh
npx wrangler deploy
```

Do not put secret values in `vars`, GitHub, this README, the browser app, or chat. This Worker must not receive real learning data until the security and concurrency gates below are resolved.

Verify `GET https://YOUR-WORKER.workers.dev/health` returns `{"ok":true,"service":"sach-troi-sync","schemaVersion":1}`.

## API

All `/v1/*` endpoints require `Authorization: Bearer <APP_ACCESS_TOKEN>`.

- `GET /health` — public liveness check.
- `GET /v1/state?topicId=...` — topic snapshot.
- `GET /v1/events?topicId=...` — first event page.
- `GET /v1/events?topicId=...&cursor=...` — next event page; response includes `hasMore` and `nextCursor`.
- `POST /v1/events` — append event and revision-checked snapshot update.

POST requires `eventId`, `topicId`, `type`, `occurredAt`, `state`, and a non-negative integer `baseRevision`. A stale revision returns HTTP 409 with the current state. Text fields over 1,900 characters are rejected with HTTP 413; they are not silently truncated. Reusing an event ID with different event contents returns HTTP 409. A matching retry can reconcile the snapshot after a partial write.

## Security and acceptance gates

- Secrets are encrypted Worker secrets; never commit or expose them.
- CORS allows only the configured GitHub Pages origin. CORS is not authentication; the bearer token is still required.
- Error responses do not expose raw Notion error messages.
- The property names, types, source IDs, and select choices were checked against the connected Notion workspace. The Cloudflare Notion integration still must be granted access to both data sources.
- Notion does not provide a transaction spanning event and snapshot writes. Revision checks here are not atomic: simultaneous requests can both pass the same revision check. **Do not send real user writes until a serialized write mechanism is implemented and verified.**
- The shared bearer token is not suitable for embedding in a public GitHub Pages app. CORS is not authentication. **Do not connect a public frontend until a user authentication/session boundary is designed.**
- Event reads return one page at a time. The client must follow `nextCursor` until `hasMore` is false.
- The frontend is not connected. Do not treat sync as production-ready until authentication, serialized writes, migration, offline behavior, pagination, and two-device acceptance checks are complete.
