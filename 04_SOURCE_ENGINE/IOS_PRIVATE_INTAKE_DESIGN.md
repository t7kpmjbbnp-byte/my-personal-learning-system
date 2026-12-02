# iPhone → SÁCH TRỜI private source intake

Status: architecture approved for implementation; **not deployed and not yet usable for uploads**.

## User experience target

From the SÁCH TRỜI app on iPhone, the owner can:

1. Tap **Kho tài liệu → Thêm tài liệu**.
2. Choose **Chụp ảnh**, **Chọn ảnh**, or **Chọn PDF** using the native iOS picker/camera.
3. Enter or confirm a source title and optional subject/notes.
4. Upload and see a durable state: `RECEIVED`, `QUEUED_FOR_LAPTOP`, `PROCESSING`, `NEEDS_REVIEW`, `APPROVED`, or `FAILED`.
5. Open the review report on iPhone and explicitly approve or reject it.

The web file input must use `accept="image/*,.pdf"` and support iOS camera capture without preventing access to the photo library. Multiple images should be supported as an ordered page set, not silently merged or reordered.


## Dual OCR execution policy — iPhone-first, laptop/server fallback

The product must support both execution paths behind one source/job contract. **The iPhone path is the default and primary path**, not a laptop prerequisite.

### Path A — on-device iPhone OCR (preferred)
- The iPhone intake UI accepts camera capture, Photos images, and PDFs.
- Run OCR locally in the browser/PWA where supported, using a tested on-device/native iOS capability or a bundled WebAssembly engine only after measuring bundle size, memory, battery, Vietnamese accuracy, and iOS Safari compatibility.
- Do not assume Apple's Live Text API is directly callable from an ordinary web page. If a native iOS wrapper is later chosen, document its platform/API requirements separately.
- Process one page at a time with bounded memory; persist page order, source hash, OCR engine/version, text blocks, confidence (when available), and page coordinates.
- Offline OCR may create a local draft. It is not considered cloud-backed until upload confirmation is received.
- If the browser is suspended or memory is exhausted, preserve the original and resume from the last verified page; never silently mark the document complete.

### Path B — laptop / server OCR (fallback and quality escalation)
- Use the same source ID, source version, page ordering, output manifest, and review report contract.
- Escalate only when the user requests it, on-device OCR is unsupported/low-confidence, or a document exceeds tested device limits.
- Laptop processing uses the existing Source Engine and OCR review bridge.
- Server-side OCR is a separate optional worker service; it must be private, quota-bounded, region/cost-aware, and explicitly enabled. Do not imply that R2/Worker storage itself performs OCR.
- Reconcile results by page and block; preserve both engine outputs and record which output was selected during human review. Never overwrite the source or silently replace a reviewed result.

### Shared state machine
Use explicit states: `LOCAL_DRAFT`, `RECEIVED`, `QUEUED_FOR_DEVICE`, `QUEUED_FOR_LAPTOP`, `QUEUED_FOR_SERVER`, `PROCESSING`, `NEEDS_REVIEW`, `APPROVED`, `FAILED`. State transitions must be idempotent and auditable. A job may move between execution paths only through an explicit retry/escalation event.

### Comparative acceptance tests
- Vietnamese printed text: CER/WER against synthetic ground truth, including diacritics, punctuation, columns, and medical abbreviations.
- Layout: page order, headings, tables, equations, figure captions, and page/block locators.
- Device: iPhone Safari/PWA real-device memory, battery, thermal behavior, background suspension, offline/reconnect, and 20–50 page batch behavior.
- Fallback: same sample through laptop/server; compare accuracy, runtime, memory, cost, and output reconciliation.
- Safety: source SHA-256 unchanged; no OCR output enters Topic State/Event Log or question bank before human approval.

Do not select or bundle an OCR engine solely from repository popularity. Benchmark candidate engines on the same synthetic Vietnamese fixtures and the actual iPhone model before deciding the default implementation.

## Data and service boundaries

- **GitHub Pages:** UI only. Never store source bytes, credentials, OCR text, or private document URLs in the public repository.
- **Existing Cloudflare Sync Worker:** authenticated API boundary. Extend it narrowly; do not overload learning-progress routes or write source files into Notion.
- **Private Cloudflare R2 bucket:** immutable original uploads, keyed by random server-generated object IDs. No public bucket/custom-domain access.
- **Durable Object intake coordinator:** job metadata, ownership, status transitions, lease/heartbeat, retry count, and idempotency. Keep this separate from Topic State/Event Log writes.
- **Windows laptop agent:** authenticated polling client. Downloads only assigned jobs, runs the existing Source Engine/OCR adapter locally, and posts a result manifest/report.
- **Notion:** optional source/review metadata only after a deliberate design decision. It is not the binary file store.
- **Existing Source Engine → OCR review bridge:** consumes manifest + units and creates the human-review report. It must remain provenance-preserving and fail closed.

## Proposed authenticated API

All routes below require the existing owner bearer session and must enforce same-origin CORS plus server-side session revocation checks.

| Route | Purpose |
|---|---|
| `POST /v1/intake/uploads` | Create an upload job; validate title, MIME allowlist, byte limit, page count, idempotency key |
| `PUT /v1/intake/uploads/{uploadId}/content` | Stream bytes to private R2; verify declared size and SHA-256; finalize atomically |
| `GET /v1/intake/jobs` | Laptop agent polls the next queued job with a short lease |
| `POST /v1/intake/jobs/{jobId}/heartbeat` | Renew lease while local extraction is running |
| `GET /v1/intake/jobs/{jobId}/source` | Laptop downloads the private original after ownership/lease validation |
| `POST /v1/intake/jobs/{jobId}/result` | Submit Source Engine manifest/report metadata; never auto-approve |
| `GET /v1/intake/jobs/{jobId}` | iPhone reads status and review metadata |
| `POST /v1/intake/jobs/{jobId}/review` | Owner explicitly approves/rejects a report; approval is not clinical validation |

Do not implement a public or unauthenticated upload URL. Avoid long-lived presigned URLs. If the upload is interrupted, the client must be able to retry safely using the same upload ID and content hash.

## Security and integrity gates

- R2 bucket is private; bind it as a Worker binding only after it exists.
- Proposed initial per-file cap: 25 MiB; enforce server-side and return HTTP 413. Revisit only with real-device evidence.
- Allow only PDF, JPEG, PNG, and HEIC (verify HEIC processing support before OCR); reject SVG, HTML, archives, executables, and unknown MIME types.
- Do not trust filename extensions or client MIME alone; inspect signatures where supported.
- Generate opaque object keys; normalize display filenames; never use user filenames as object paths.
- Require authenticated owner session, revocation check, strict CORS, rate limits, and per-owner quotas.
- Calculate SHA-256; retain source version and upload timestamp; reject mismatched retries.
- Never overwrite an existing original. A new upload creates a new source revision.
- Use explicit job state transitions and lease expiry to recover from laptop shutdowns.
- Do not delete originals or review history automatically.
- No content is published into the learning graph or question bank merely because upload/OCR succeeded.
- Keep upload/job data isolated from Topic State, Event Log, mastery levels, and learning history.

## Laptop agent requirements

- Windows 10/11, Python standard library where practical; no paid service or always-on public laptop port.
- Agent initiates outbound HTTPS polling; no inbound firewall port or LAN exposure.
- Store owner token using Windows Credential Manager (not plaintext config); redact secrets from logs.
- Download to a dedicated work directory; verify SHA-256 before processing.
- Use the existing Source Engine and OCR review bridge; write intermediate files locally and preserve original.
- Retry transient network errors with bounded backoff; do not acknowledge a job until outputs are safely written.
- If laptop is offline, uploads remain queued in R2 and are processed when the agent next runs.

## Delivery sequence

### Phase 1 — contract and test plan
- This document defines the boundaries and acceptance criteria.
- Review current Worker auth, Durable Object, Source Engine, and OCR bridge contracts before coding.

### Phase 2 — private storage + queue API
- Add R2 binding and isolated intake Durable Object namespace/state.
- Implement authenticated upload, status, lease, download, and result routes.
- Add unit tests for auth, MIME/size limits, duplicate IDs, hash mismatch, lease expiry, retries, and state transitions.
- Keep Worker deployment manual-only.

### Phase 3 — iPhone UI
- Add an intake screen linked from the SÁCH TRỜI landing page.
- Implement camera/photo/PDF selection, progress, retry, and status.
- Verify on iPhone Safari/PWA; do not claim the file is safely uploaded until the API confirms it.

### Phase 4 — Windows agent
- Implement Windows service/CLI with secure token storage and polling.
- Test laptop offline/online recovery, duplicate delivery, and safe local output.

### Phase 5 — end-to-end acceptance
- Use synthetic non-sensitive sample images/PDFs first.
- Verify iPhone upload → private R2 → laptop download → Source Engine → human-review report → iPhone review.
- Verify original SHA-256 at each transfer.
- Verify no writes to Topic State/Event Log and no knowledge/question-bank publication.
- Deploy only after tests pass and owner explicitly authorizes the manual Worker deployment.

## Current blockers / required setup

1. A private R2 bucket must be created in the Cloudflare account; no bucket binding currently exists in `sync-worker/wrangler.jsonc`.
2. Confirm the Cloudflare account has R2 available and decide the initial storage quota/lifecycle policy. Do not enable automatic deletion.
3. The Windows laptop agent needs a one-time pairing flow or owner token provisioning through a secure local process; never paste the token into chat.
4. Worker production deployment is manual-only and is not authorized by this design document.

## Acceptance criteria

- iPhone can upload a camera photo, a library image, a multi-page image set, and a PDF.
- Interrupted uploads can retry without duplicate jobs or overwritten originals.
- The laptop can be shut down during upload; the job remains queued and later resumes.
- No public object URL exists; unauthenticated and revoked sessions cannot list, upload, or download.
- Every output links to source ID, source version hash, page/unit locator, and extraction run.
- Human approval is explicit and does not mean clinical correctness.
- No synthetic or real upload creates learner progress events or changes mastery.
- Worker deployment and any Notion writes remain separately gated.
