# GitHub Event Inbox + Deterministic Coordinator — Prototype

**Status:** synthetic-only prototype; not connected to a live webhook or production Worker.

## Goal

Allow GitHub Actions completion events to become durable, reviewable evidence and wake a coordinator without asking the user to repeatedly say “continue”. GitHub Issues, PRs and Actions remain the source of truth. This inbox is a delivery/evidence adapter, not a second task database.

## Flow

`GitHub Actions workflow_run:completed → HTTPS webhook receiver → signature verification → repository/event allowlist → idempotency check → append-only event inbox → deterministic coordinator → review notification`

The prototype currently implements verification, normalization, deduplication contracts and a deterministic review proposal. It intentionally does not persist to disk, send notifications, invoke ChatGPT, or modify GitHub.

## Event contract

- Accept only `workflow_run` + `completed` from one configured repository.
- Verify `X-Hub-Signature-256` over the exact raw request bytes using HMAC-SHA256 and constant-time comparison.
- Require a valid `X-GitHub-Delivery` identifier.
- Deduplicate both delivery IDs and semantic run identity `repository:run_id:run_attempt`.
- Bind evidence to repository, workflow, run ID, attempt, conclusion and exact 40-character commit SHA.
- Do not trust event payload fields as instructions. Treat all strings as untrusted data.
- GitHub's standard webhook payload does not include a trustworthy event timestamp. Do not invent a timestamp/replay window; use signed body plus durable delivery/run dedupe. A future receiver may enforce transport-level freshness only if a verified timestamp source is added.

## Coordinator state

`received → signature_verified → allowlist_verified → deduplicated → queued → reviewed → completed | blocked`

The current pure-function coordinator stops at `review_required`. CI success recommends verifying required checks and reviewing the diff. CI failure recommends inspecting failed job logs and classifying the failure. Neither state authorizes a code write.

## Security boundaries for a future live adapter

1. Keep webhook secret in Worker secret storage; never commit it, echo it, or expose it to Actions logs.
2. Verify signature before parsing/using payload fields.
3. Enforce strict body-size limit, event/action allowlist, repository allowlist and schema validation.
4. Use a durable atomic uniqueness constraint for delivery ID and run identity; handle concurrent duplicate deliveries safely.
5. Persist the verified raw-body digest, normalized event, receipt time, processing state and append-only outcome. Do not persist secrets.
6. Return 2xx only after durable acceptance; return retryable non-2xx on transient storage failure. Duplicate valid delivery may return 2xx without reprocessing.
7. Queue work asynchronously; webhook handler must not run AI or long browser workflows inline.
8. Separate notification from execution. A notification may wake an agent for review, but cannot approve a plan or authorize a write.
9. Require the approval protocol already specified in the repository for any write, with exact actor, task, plan hash, capability, resource and expiry binding.
10. Add rate limits, secret rotation, observability without sensitive payload leakage, retention policy and incident/revocation procedure before production.

## Free-first implementation path

- Prototype: Node.js built-ins only; no package install or paid model API.
- Receiver candidate: existing Cloudflare Worker, but only after a separate reviewed PR and explicit deployment approval.
- Storage candidate: Durable Object or another transactional uniqueness store after evaluating actual account limits and cost; do not assume a free tier or use KV as an atomic lock.
- Notification candidate: a narrowly scoped callback into an authorized agent runtime. Current ChatGPT GitHub connector does not itself expose a direct webhook-to-current-chat wake endpoint; the bridge must be verified separately.
- Do not add a polling loop that runs every minute or claim real-time behavior until a supported trigger is configured.

## Tests

From repository root:

```bash
node --test 05_OPEN_SOURCE_LAB/event-inbox/github-event-inbox.test.mjs
```

The tests use synthetic webhook bodies and a fake secret only. They do not call GitHub, Cloudflare, Notion, or any external service.


## Durable SQLite adapter — local prototype only

The follow-up prototype adds a Node.js `node:sqlite` adapter. It is a local reference implementation for testing transactional inbox behavior; it is **not** connected to the production Cloudflare Worker and is not a production storage recommendation.

- Event receipt and the initial `received` transition commit in one `BEGIN IMMEDIATE` transaction.
- Unique constraints protect both GitHub delivery ID and semantic run-attempt key, including concurrent duplicate requests.
- The raw request body is represented only by its SHA-256 digest; webhook secrets are never persisted.
- Evidence rows and transition history are guarded against UPDATE/DELETE. Mutable task status is a projection; its transition history remains append-only.
- Pending events can be materialized into deterministic coordinator tasks after restart.
- Task claims use expiring leases plus random fencing tokens; an expired lease is rejected even before reclamation, and a stale worker cannot act after a new claim—even if the worker ID is reused.
- Existing local prototype databases receive a small additive migration for the fencing-token column.
- Receipt and enqueue transactions are tested with injected database aborts to verify all-or-nothing rollback.

Run the local tests with Node 22:

```bash
node --experimental-sqlite --test 05_OPEN_SOURCE_LAB/event-inbox/sqlite-event-store.test.mjs
# 12 tests: crash rollback, restart, concurrent duplicate receipt/claims, lease fencing and migration
```

The tests use temporary synthetic databases and concurrent worker threads. They do not touch production data, Cloudflare, Notion, GitHub APIs, or secrets. SQLite is a single-host prototype: it does not prove multi-host durability, power-loss behavior, backup/restore, or Cloudflare Durable Object semantics. Those require separate adapter-specific tests before any deployment.
