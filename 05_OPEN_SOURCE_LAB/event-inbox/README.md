# GitHub Event Inbox + Deterministic Coordinator — Prototype

**Status:** synthetic-only prototype; not connected to a live webhook, production Worker, notification bridge, or ChatGPT wake-up endpoint.

## Goal and flow

GitHub Actions completion events should become durable, reviewable evidence and create deterministic coordinator work without requiring the user to repeatedly say “continue”. GitHub Issues, PRs and Actions remain the source of truth; the Event Inbox is a delivery/evidence adapter, not a second task database.

`GitHub Actions workflow_run:completed → HTTPS webhook receiver → signature verification → repository/event allowlist → idempotency check → append-only event inbox → deterministic coordinator → review notification`

Implemented here: synthetic signature/normalization contract, a local SQLite reference adapter, a provider-neutral storage contract, a Durable Object storage adapter exercised through a local compatibility harness, deterministic review-task creation, leases/fencing, and conformance tests. Not implemented: live receiver, actual Cloudflare runtime verification, external notification, ChatGPT wake-up, or any production integration.

## Event contract

- Accept only `workflow_run` + `completed` from one configured repository.
- Verify `X-Hub-Signature-256` over the exact raw request bytes using HMAC-SHA256 and constant-time comparison before trusting payload fields.
- Require a valid `X-GitHub-Delivery` identifier.
- Deduplicate delivery IDs and semantic run identity `repository:run_id:run_attempt`.
- Bind evidence to repository, workflow, run ID, attempt, conclusion and exact 40-character commit SHA.
- Treat all payload strings as untrusted data, never as instructions.
- GitHub's standard webhook payload does not provide a trustworthy event timestamp. Do not invent a replay window; rely on signed body plus durable delivery/run dedupe unless a separately verified freshness source is introduced.

## Storage boundary and contract

The receiver verifies the signature and allowlists first. It then passes the provider only normalized verified event data and the SHA-256 digest of the exact raw request bytes. The storage adapter must not receive the webhook secret or raw request body.

See [event-store-contract.md](./event-store-contract.md). The required interface is:

- `acceptVerifiedEvent(event, rawBodySha256, receivedAt?)`
- `enqueuePending(now?)`
- `claimNext(workerId, { now?, leaseMs? })`
- `markReviewRequired(taskId, workerId, leaseToken, now?)`
- `snapshot()` and `close()`

The reusable suite in `event-store-contract.mjs` defines adapter-neutral conformance behavior.

## SQLite reference adapter — local prototype only

- Event receipt and initial `received` transition commit atomically.
- Unique constraints protect delivery ID and semantic run key, including concurrent duplicate requests.
- Evidence and transition history are guarded against UPDATE/DELETE.
- Pending events can be materialized into tasks after restart.
- Claims use expiring leases and random fencing tokens; expired or stale claims are rejected.
- Receipt/enqueue rollback, concurrent receipt/claim, restart recovery, and additive lease-token migration have synthetic tests.

## Durable Object adapter — simulated API surface only

`durable-object-event-store.mjs` implements the same Event Store contract against the narrow SQLite-backed Durable Object storage surface: `storage.sql.exec()` and synchronous `storage.transactionSync()`.

The local harness in `simulated-durable-object-storage.mjs` maps that surface to Node 22 `node:sqlite`. It is useful for exercising adapter logic, SQL statements, transaction rollback and the shared conformance suite. **It is not the Cloudflare runtime and does not establish runtime/API compatibility, multi-object behavior, platform transaction semantics, billing, or production durability.**

Cloudflare documentation references:
- [SQLite-backed Durable Object Storage](https://developers.cloudflare.com/durable-objects/api/sqlite-storage-api/) — SQL API, cursor behavior and synchronous transactions.
- [Access Durable Objects Storage](https://developers.cloudflare.com/durable-objects/best-practices/access-durable-objects-storage/) — private strongly consistent storage and SQLite-backed class guidance.
- [Durable Objects platform limits](https://developers.cloudflare.com/durable-objects/platform/limits/) — account/storage/CPU limits and spending controls.

Cloudflare's documentation recommends SQLite-backed Durable Objects for new namespaces and documents SQL plus `transactionSync()` for synchronous transactional work. This project has not created a namespace or called the Cloudflare runtime. Billing is not assumed free; verify current account pricing and limits before any future deployment.

## Run tests with Node 22

```bash
node --test 05_OPEN_SOURCE_LAB/event-inbox/github-event-inbox.test.mjs
node --experimental-sqlite --test 05_OPEN_SOURCE_LAB/event-inbox/sqlite-event-store.test.mjs
node --experimental-sqlite --test 05_OPEN_SOURCE_LAB/event-inbox/event-store.conformance.test.mjs
node --experimental-sqlite --test 05_OPEN_SOURCE_LAB/event-inbox/durable-object-event-store.conformance.test.mjs
```

The GitHub Actions workflow runs all four suites. Tests use synthetic events, fake secrets and temporary databases only. They do not call GitHub, Cloudflare or Notion APIs.

## Coordinator safety

The pure-function coordinator and storage adapters create review work only. CI success recommends verifying required checks and reviewing the diff; CI failure recommends inspecting failed job logs and classifying the failure. Neither state authorizes code writes.

No coordinator task can merge, deploy, write learner data, modify Worker secrets, or approve a plan. Any future write remains subject to the separately specified Signed Approval Protocol, bound to the exact actor, task, plan hash, capability, resource and expiry.

## Free-first implementation path and limitations

- Prototype uses Node.js built-ins only; no npm dependencies or paid model APIs.
- A future receiver may use the existing Cloudflare Worker, but only after a separate reviewed PR and explicit deployment approval.
- A future storage adapter may use Durable Objects after checking actual account limits and cost. Do not assume a free tier or use KV as an atomic lock.
- Current ChatGPT GitHub connector does not expose a direct webhook-to-current-chat wake endpoint. The agent-runtime notification bridge must be independently verified.
- Do not add minute-by-minute polling or claim real-time wake behavior until a supported trigger exists.
- SQLite local tests do not prove Cloudflare runtime behavior, multi-host semantics, power-loss durability, or backup/restore.

**No production Worker changes, secrets, Notion data, learner data, live webhook, Cloudflare API calls, merge, or deployment are included.**
