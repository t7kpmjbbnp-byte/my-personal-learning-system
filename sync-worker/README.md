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
- `SESSION_SIGNING_SECRET`: at least 29 cryptographically random characters (the configured GitHub input limit for this project); use a separate random value, not the owner password.

The Notion integration must be explicitly granted access to BOTH data sources.

The old `APP_ACCESS_TOKEN` shared frontend bearer secret is retired. The browser sends the owner password only to `POST /auth/login` over HTTPS. The Worker returns an HMAC-SHA256 signed session with a 365-day maximum expiry. The app keeps that session in a dedicated `localStorage` key on that browser profile, separate from learning progress, so it survives closing and reopening the browser. Each device/browser profile signs in separately. Signing out removes that device's stored session. Newly issued sessions are registered in the Worker Durable Object by browser-profile ID, with device label, creation/last-seen time, expiry, and revocation state. `GET /auth/devices` lists active sessions; `POST /auth/devices/revoke` revokes another device; `POST /auth/logout` revokes the current device session. Legacy tokens minted before registry rollout have no session ID and remain valid until their original expiry or signing-secret rotation.

## Authentication and security

- `POST /auth/login` accepts JSON `{ "password": "..." }` and returns a short-lived signed bearer session.
- Every `/v1/*` request requires a valid, unexpired signed session.
- `GET /health` is public and contains no private data.
- CORS allows only `APP_ORIGIN`; CORS is not authentication.
- The Worker does not expose raw Notion error messages.
- The Durable Object write coordinator rate-limits failed owner logins to five attempts per IP in a 15-minute window. Cloudflare WAF rate limiting can be added as defense in depth. Do not reuse this owner password elsewhere.
- This is intentionally a single-owner login, not a multi-user identity system. Future multi-user access will require a separate design.

## Durable Object write coordinator

`wrangler.jsonc` binds `SYNC_WRITE_COORDINATOR` to the exported `SyncWriteCoordinator` class and declares SQLite-backed Durable Object storage. The coordinator serializes event-write requests before they reach Notion.

The event row and topic snapshot are two separate Notion API writes, not a cross-resource transaction. If the event write succeeds but the snapshot write fails, retry the exact same event ID and payload. Never retry an event ID with changed contents.

## Notion rich-text payload storage

Long JSON payloads are split into ordered rich-text fragments (1,800 Unicode code points each) and joined again on reads. This avoids silently truncating app records that exceed a single Notion rich-text fragment. A property is rejected before writes if it would require more than 90 fragments; the Worker returns HTTP 413 instead of partially storing it.

## API

- `GET /health` — public liveness check.
- `POST /auth/login` — owner password exchange for a persistent signed session (365-day maximum); accepts optional `deviceId` and `deviceName` supplied by the browser profile.
- `POST /auth/logout` — revoke the current registered device session.
- `GET /auth/devices` — list active registered device sessions.
- `POST /auth/devices/revoke` with `{ "sid": "..." }` — revoke another device session; the current session cannot revoke itself through this route.
- `GET /v1/states` and `GET /v1/states?cursor=...` — enumerate topic snapshots with pagination.
- `GET /v1/state?topicId=...` — one topic snapshot.
- `POST /v1/state` — revision-checked, idempotent snapshot-only write; does not append an Event Log row.
- `GET /v1/events?topicId=...` — first event page.
- `GET /v1/events?topicId=...&cursor=...` — next event page; response includes `hasMore` and `nextCursor`.
- `POST /v1/events` — append event and revision-checked snapshot update.

POST requires `eventId`, `topicId`, `type`, `occurredAt`, `state`, and a non-negative integer `baseRevision`. A stale revision returns HTTP 409. Metadata text fields are limited to 1,900 characters. JSON payloads are split into 1,800-code-point rich-text fragments and capped at 90 fragments (162,000 code points); oversized payloads return HTTP 413. Reusing an event ID with different event contents returns HTTP 409.

## Current integration status

The public app now provides:
- Single-owner login with a persistent 365-day signed session stored per browser profile; new sessions are registered server-side and can be revoked on sign-out or from another active device.
- Paginated `GET /v1/states` to enumerate cloud topic snapshots.
- An explicit **Đồng bộ tiến trình** action; it does not write in the background.
- Local JSON backup before a sync operation that will push or pull records.
- First-time migration of local-only topics to Notion and import of cloud-only topics.
- A persisted retry queue that keeps the same event ID and exact payload after network/partial-write failures.
- Per-topic last-synced fingerprints. If only one side changed since the last successful sync, the app transfers that side; if both changed or no baseline exists for differing records, it reports a conflict and does not overwrite either side.
- Manual sync on both devices. After using one device, press sync on the other to receive its changes.

Known limitations before production use:
- Conflicting topics are preserved and reported but still need an explicit user resolution workflow.
- Offline edits are queued when the user next presses sync; there is no background service worker.
- The login endpoint has a Durable Object-backed per-IP rate limit; Cloudflare WAF can add defense in depth.
- The two Notion data-source schemas were checked in the workspace and match the Worker property names/types. Current row counts and live authenticated Notion access have not been independently re-queried in this review. A prior owner-side audit recorded 17 Topic State rows and 17 Event Log rows created by the initial snapshot-sync flow; those rows were explicitly identified as sync artifacts, not actual learning actions. Do not describe the data sources as currently empty.
- The owner confirmed completion of the laptop ↔ iPhone acceptance on 2026-11-29. This is an owner-confirmed acceptance result, not a fresh browser re-test in this code review.
- First migration / production learning-data writes remain a separate release decision: require fresh backups from both devices, verified restore/merge plan, authenticated Notion read, synthetic retry/conflict/partial-failure checks, and explicit owner approval. Two-device acceptance does not itself authorize seeding or writing learning data.

## Deploy and verify

The repository includes `.github/workflows/deploy-sach-troi-worker.yml`. The intended deployment policy is manual-only: pushes and pull requests must not deploy the Worker. A deployment job should run only after a maintainer manually starts `workflow_dispatch` and explicitly sets the confirmation input to `true`; it then deploys `sync-worker/` with Wrangler and runs non-writing smoke tests. GitHub only exposes `workflow_dispatch` for workflows present on the repository's default branch, so the trigger becomes available after the manual-only workflow change is merged to that branch. Keep deployment blocked until the authenticated Notion read, backup, retry/recovery, and two-device acceptance gates below have passed.

Before running it:

1. Add GitHub Actions repository secrets `CLOUDFLARE_API_TOKEN` and `CLOUDFLARE_ACCOUNT_ID`. The API token needs permission to edit Workers scripts for this account.
2. In GitHub Actions repository secrets, configure `NOTION_TOKEN`, `OWNER_LOGIN_PASSWORD`, and `SESSION_SIGNING_SECRET` (at least 29 cryptographically random characters). The deployment workflow uploads these values to Cloudflare after each deploy; never paste them into chat or commit them. Do not put these values in GitHub source or chat.
3. Grant the Notion integration access to both progress data sources.
4. Open GitHub Actions → **Deploy SÁCH TRỜI Sync Worker** → Run workflow, select the default branch, and tick the confirmation input.

The workflow verifies `GET /health`, checks that owner-login secrets are present by expecting HTTP 401 for a deliberately wrong password, and checks that the protected snapshot endpoint returns HTTP 401 before authentication. These checks do not write learning data. They confirm secret presence/configuration but do not prove that Notion database permissions are correct; perform a real authenticated read before the first migration.

Equivalent local deployment, if preferred, from `sync-worker` with Wrangler installed and authenticated:

```sh
npx wrangler deploy
```

Verify `GET https://sach-troi-sync.h4grph4ms2.workers.dev/health` returns:

```json
{"ok":true,"service":"sach-troi-sync","schemaVersion":1}
```

Do not send real learning-data writes until the authenticated Notion read, local backup, retry/recovery, and two-device acceptance checks pass.


## Per-action learning history integration (2026-11-29)

The Knowledge Universe app now sends each newly recorded local activity as its own append-only `POST /v1/events` request after the topic snapshot has been revision-checked. Activity IDs are the same stable IDs stored in the local topic record. The app maps its action types to the existing Notion select options:

- `study` → `Học`
- `assessment` and `satellite_assessment` → `Đánh giá đạt`
- `recall` → `Ôn nhớ tốt`
- `forget` → `Quên`
- `needs_review` → `Điều chỉnh cấp`

The complete original app event (including satellite lesson details) is retained in the Notion event row's `Payload JSON`; the topic snapshot continues to retain the app's full `appRecord` including its event array. The app pages all event-log results by cursor before deciding which event IDs are already present.

A separate local activity retry queue stores the exact event ID and request body before network submission. If a response is lost after Notion creates the row, retrying the same ID/body uses the Worker idempotency and partial-write reconciliation path. A revision conflict leaves the queued event intact and is surfaced to the owner; it is not silently discarded. No old aggregate history is converted into fabricated event rows.

The app still requires the owner to press **Đồng bộ tiến trình**. No background sync is introduced. As of 2026-11-29, the Worker deployment and health/auth smoke checks were reported successful, and the owner confirmed the two-device acceptance. The current live Notion row counts and authenticated data-source access were not independently re-verified in this review. No real learning-data migration or write was performed by this documentation update.


## Private exam question bank API (2026-11-30)

The Worker can serve the private Notion question bank without exposing answer keys in the question-list response.

Configuration:
- Non-secret `QUESTION_BANK_SOURCE_ID` points to the Notion question bank data source. It is configured in `wrangler.jsonc`.
- The Notion integration must be explicitly granted access to the question bank data source in addition to the two progress data sources.
- No exam text or answer keys are copied into the public GitHub Pages app or committed to this repository.

Endpoints (all require the owner session):
- `GET /v1/question-bank` — returns OCR-approved questions only (`Trang thai OCR = Tam trich xuat`), paginated, and does not return answer keys.
- `GET /v1/question-bank?includeReview=true` — diagnostic listing that includes OCR-review rows; still does not return answer keys. Do not use this flag in the learner-facing practice mode.
- `POST /v1/question-bank/answer` with JSON `{"questionId":"NOICOSO-2025-M01-Q01","selectedOption":"A"}` — evaluates one submitted answer server-side. It returns the correct option only after submission and only when the row is OCR-approved and has an A/B/C/D key.
- Review-required or key-missing rows return HTTP 409 and cannot be scored.

Safety boundaries:
- The question-bank API is read/evaluate-only. It has no route that writes to Topic State or Event Log.
- Answer evaluation returns `progressChanged: false`; it does not award mastery, alter the five light levels, or append learning events.
- A future app practice screen must submit the chosen option before displaying the answer, and must keep this practice history separate from mastery evidence.
- OCR-approved means only that the current intake status is `Tam trich xuat`; it does not mean the medical content or answer key was independently verified.
- Deployment remains manual-only. Add the Notion integration's access to the question bank source before attempting a live authenticated read.

## Private source intake API — implementation pilot

The isolated `SourceIntakeCoordinator` is a separate Durable Object from the learning-progress `SyncWriteCoordinator`. The Worker forwards `/v1/intake/*` only after verifying the existing owner bearer session and origin policy.

Implemented routes:
- `POST /v1/intake/uploads`: create an idempotent upload job with title, MIME, size, page count and expected SHA-256.
- `PUT /v1/intake/uploads/{id}/content`: bounded upload (25 MiB maximum), file-signature check for PDF/JPEG/PNG/HEIC, exact size and SHA-256 verification; original is stored under an opaque immutable R2 key.
- `GET /v1/intake/jobs`: laptop agent claims the next queued job with a five-minute renewable lease.
- `GET /v1/intake/jobs/{id}/source?leaseId=...`: download only with the active lease.
- `POST /v1/intake/jobs/{id}/heartbeat`: renew the lease.
- `POST /v1/intake/jobs/{id}/result`: submit page-ordered OCR report metadata; report JSON is stored privately in R2 and the job becomes `NEEDS_REVIEW`.
- `GET /v1/intake/jobs/{id}/report`: retrieve the private review report.
- `POST /v1/intake/jobs/{id}/review`: owner decision bound to both original-source and result hashes; `APPROVED` is not clinical validation and does not publish learning content.

### Required account setup before any deployment

- Create the private R2 bucket named `sach-troi-private-source-intake` in the Cloudflare account; the binding in `wrangler.jsonc` will not deploy successfully until this bucket exists.
- Review current R2 storage/operation pricing and set a quota/retention policy before creating the bucket. This PR does not assume the service is free and does not configure automatic deletion.
- The responsive iPhone page is `03_KNOWLEDGE_GRAPH/source-intake.html`, linked from the Knowledge Universe toolbar. It reuses the existing `sach_troi_session` login, accepts PDF/JPEG/PNG/HEIC from Files or camera, hashes and signature-checks the file before upload, stores job IDs locally, polls each job, and displays page-ordered OCR reports for hash-bound owner review. It does not expose an unauthenticated public upload link. The Windows laptop polling/OCR agent remains a separate follow-up.
- Worker deployment remains manual-only and has **not** been run. Do not paste owner tokens or secrets into chat.

All intake records and files are isolated from Topic State, Event Log, mastery, forgetting counts, question bank and learning history. Tests use an in-memory R2/storage mock and synthetic bytes only.


## Scoped laptop OCR pairing

The private intake Durable Object supports a separate seven-day laptop credential. On the authenticated iPhone intake page, choose **Tạo mã ghép laptop** and copy the one-time token to the owner's PowerShell session. The token is shown only once in the page and is never persisted by the browser UI.

The pairing token is a random 256-bit value; only its SHA-256 digest and expiry are stored in Durable Object storage. A new pairing replaces the previous active token. The owner can revoke it from the iPhone intake page.

Agent-only permissions are restricted to:
- GET /v1/intake/jobs — claim one queued job.
- GET /v1/intake/jobs/{id}/source?leaseId=... — download the leased original.
- POST /v1/intake/jobs/{id}/heartbeat — renew the lease.
- POST /v1/intake/jobs/{id}/result — submit OCR output.

The agent token cannot upload source files, list/read review reports, approve/reject a report, access the question bank, or read/write Topic State/Event Log. The Worker strips any client-supplied internal owner-verification header and sets it only after validating the normal owner session. All other intake endpoints remain owner-session-only.

The local Windows agent reads SACH_TROI_AGENT_TOKEN from the current process environment. Do not store the token in source code, a committed .env, chat, screenshots, or logs. Treat it like a password and revoke it after use.

Pairing does not make the pipeline live by itself: the R2 bucket must exist, the Worker must be manually deployed, and a synthetic end-to-end test must pass before real sources are uploaded.

### Local browser OCR handoff without R2

The browser OCR pilot can hand its edited page text directly to the private intake review queue:

- `POST /v1/intake/local-results` — owner-session-only; accepts a title, source filename/size, client-computed source SHA-256, idempotency key, and 1–50 ordered OCR pages.
- The original PDF/image remains on the device. The endpoint receives extracted text and metadata only; it does not upload the original file or call R2.
- The report is stored in the existing `SourceIntakeCoordinator` Durable Object, split into bounded text chunks, and the job starts in `NEEDS_REVIEW`. Retained local OCR reports have a 64 MiB application-level cap; they are not automatically deleted.
- The iPhone page stores the returned job ID in its local intake list and opens the existing review screen. The owner must compare the OCR text with the original file and explicitly approve or reject.
- The client-provided source hash is a reference identifier, not proof that the server received or independently verified the original file. Keep the original available during review.
- The scoped laptop agent cannot call this route, read the report, or approve/reject the job.
- Approval only records a source-review decision. It does not validate medical accuracy, publish learning content, or write Topic State/Event Log.

This route requires the existing `SOURCE_INTAKE_COORDINATOR` Durable Object binding and owner session. It does not require `SOURCE_INTAKE_BUCKET`; the separate original-file upload and laptop-queue routes still require that R2 binding.
Deployment note: the browser page must be served from the same origin as the signed-in SÁCH TRỜI app to reuse `sach_troi_session`. A third-party raw.githack preview is a different origin and cannot read the app's login token; its local OCR and TXT/JSON export still work, but direct handoff is intentionally blocked there. Do not enter or copy the SÁCH TRỜI password into the third-party preview.