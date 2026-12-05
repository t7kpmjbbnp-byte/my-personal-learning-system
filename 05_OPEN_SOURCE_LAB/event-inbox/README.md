# GitHub Event Inbox + Deterministic Coordinator — Prototype

**Status:** isolated prototype. It is not connected to a live webhook, production Worker, notification bridge, or ChatGPT wake-up endpoint.

## Goal and flow

GitHub Actions completion events should become durable, reviewable evidence and create deterministic coordinator work without requiring the user to repeatedly say “continue”. GitHub Issues, PRs and Actions remain the source of truth; the Event Inbox is a delivery/evidence adapter, not a second task database.

`GitHub Actions workflow_run:completed → HTTPS webhook receiver → signature verification → repository/event allowlist → idempotency check → append-only event inbox → deterministic coordinator → review notification`

Implemented here: raw-byte HMAC verification and synthetic signature/normalization contract, a local SQLite reference adapter, a provider-neutral storage contract, a Durable Object storage adapter, a loopback-restricted local Workers-runtime test wrapper, deterministic review-task creation, leases/fencing, and conformance tests. Not implemented: live receiver, hosted Cloudflare runtime verification, external notification, ChatGPT wake-up, or any production integration.

## Event contract

- Accept only `workflow_run` + `completed` from one configured repository.
- Read the request body once as raw bytes (for example, `new Uint8Array(await request.arrayBuffer())`); enforce the 256,000-byte limit before decoding; verify `X-Hub-Signature-256` over those exact bytes using HMAC-SHA256 and constant-time comparison; decode strict UTF-8 and parse JSON only after signature verification.
- The pure helper rejects decoded strings. On success it returns `rawBodySha256`, calculated from the same exact byte sequence, for the storage adapter.
- Require a valid `X-GitHub-Delivery` identifier.
- Deduplicate delivery IDs and semantic run identity `repository:run_id:run_attempt`.
- Bind evidence to repository, workflow, run ID, attempt, conclusion and exact 40-character commit SHA.
- Treat all payload strings as untrusted data, never as instructions.
- GitHub's standard webhook payload does not provide a trustworthy event timestamp. Do not invent a replay window; rely on signed body plus durable delivery/run dedupe unless a separately verified freshness source is introduced.

## Storage boundary and contract

The trusted receiver must verify the signature over raw bytes, decode/parse and allowlist the payload, then pass only normalized verified event data and the returned SHA-256 digest of those exact bytes. The storage adapter still trusts its caller; schema validation is defense-in-depth, not proof of authentication. The test-only HTTP wrapper rejects non-loopback Host URLs and CI binds Wrangler to `127.0.0.1`; this is local test containment, not an authentication mechanism, and it must never be exposed publicly. The storage adapter must not receive the webhook secret or raw request body.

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
- Evidence and transition history are guarded against ordinary UPDATE/DELETE statements by SQLite triggers.
- **Security limitation:** these triggers are not tamper evidence. A privileged-writer negative test drops the update trigger and rewrites an evidence row successfully, demonstrating that direct database access can bypass the guard. A shared synchronous SHA-256/canonicalization/chain-verification primitive and fixed test vector now exist, but they are not yet integrated into either adapter or persisted with evidence. There is still no chain ledger, signed checkpoint, or external anchor.
- Pending events can be materialized into tasks after restart.
- Claims use expiring leases and random fencing tokens; expired or stale claims are rejected.
- Receipt/enqueue rollback, concurrent receipt/claim, restart recovery, and additive lease-token migration have synthetic tests.

## Durable Object adapter — two test layers

`durable-object-event-store.mjs` implements the same Event Store contract against the narrow SQLite-backed Durable Object storage surface: `storage.sql.exec()` and synchronous `storage.transactionSync()`.

1. **Node compatibility harness:** `simulated-durable-object-storage.mjs` maps that surface to Node 22 `node:sqlite`. It tests adapter logic, rollback and the shared conformance suite. It is not Cloudflare runtime verification.
2. **Local Workers runtime:** `cloudflare-runtime/` contains a test-only Worker wrapper and a separate Wrangler config with one test Durable Object class. GitHub Actions runs it with `wrangler dev --local`, seeds synthetic state, stops the local runtime, restarts it against the same isolated persistence directory, and verifies evidence/task recovery and deduplication.

The local runtime test uses Wrangler/Miniflare's local `workerd` runtime. It does **not** create or contact a Cloudflare account, hosted namespace, production Worker, R2 bucket, Notion, or external webhook. It is stronger than the Node API-shape simulation, but it still does not prove hosted Cloudflare behavior, account billing, multi-object/platform concurrency, backup/restore, or production durability. Miniflare/workerd is a local simulator, not a hardened security boundary.

Cloudflare documentation:
- [Local development](https://developers.cloudflare.com/workers/local-development/) — Wrangler local execution uses Miniflare and a local `workerd` process.
- [Workers CLI `dev`](https://developers.cloudflare.com/workers/wrangler/commands/workers/) — `--local` disables remote bindings and `--persist-to` selects local persistence.
- [SQLite-backed Durable Object Storage](https://developers.cloudflare.com/durable-objects/api/sqlite-storage-api/) — SQL API, cursor behavior and synchronous transactions.
- [Durable Objects platform limits](https://developers.cloudflare.com/durable-objects/platform/limits/) — account/storage/CPU limits and spending controls.

## Run tests with Node 22

```bash
node --test 05_OPEN_SOURCE_LAB/event-inbox/github-event-inbox.test.mjs
node --experimental-sqlite --test 05_OPEN_SOURCE_LAB/event-inbox/sqlite-event-store.test.mjs
node --experimental-sqlite --test 05_OPEN_SOURCE_LAB/event-inbox/event-store.conformance.test.mjs
node --experimental-sqlite --test 05_OPEN_SOURCE_LAB/event-inbox/durable-object-event-store.conformance.test.mjs
```

The GitHub Actions workflow runs all four suites plus the isolated Wrangler local-runtime restart test. Wrangler is invoked through `npx wrangler@4`; no dependency is added to the production Worker package. Synthetic events, fake digests and temporary local persistence are used. The test has no Cloudflare credentials and uses `--local`.

## Independent security review

See [INTEGRITY_CHAIN_DESIGN.md](./INTEGRITY_CHAIN_DESIGN.md) for the proposed chain and checkpoint model. The current pure primitives are in [event-integrity-chain.mjs](./event-integrity-chain.mjs); adapter integration and external anchoring remain pending.

See [SECURITY_REVIEW.md](./SECURITY_REVIEW.md). The review found that the local restart test may not actually stop the old Wrangler/workerd process (F-01). Therefore the previously reported restart/persistence pass is not reliable until the process-group cleanup and stopped-port assertion are fixed and CI is rerun. The report also records production-readiness gates for raw-byte HMAC verification, the trusted storage boundary, and tamper-evident evidence. This prototype is **not approved for production integration**.

## Coordinator safety

The pure-function coordinator and storage adapters create review work only. CI success recommends verifying required checks and reviewing the diff; CI failure recommends inspecting failed job logs and classifying the failure. Neither state authorizes code writes.

No coordinator task can merge, deploy, write learner data, modify Worker secrets, or approve a plan. Any future write remains subject to the separately specified Signed Approval Protocol, bound to the exact actor, task, plan hash, capability, resource and expiry.

## Free-first implementation path and limitations

- Prototype core uses Node.js built-ins only; no paid model APIs. Wrangler is an open-source development tool downloaded ephemerally in CI.
- A future receiver may use the existing Cloudflare Worker, but only after a separate reviewed PR and explicit deployment approval.
- A future hosted storage adapter may use Durable Objects only after checking actual account limits and cost. Do not assume a free tier or use KV as an atomic lock.
- Current ChatGPT GitHub connector does not expose a direct webhook-to-current-chat wake endpoint. The agent-runtime notification bridge must be independently verified.
- Do not add minute-by-minute polling or claim real-time wake behavior until a supported trigger exists.
- Local Wrangler/workerd tests do not prove hosted runtime behavior, multi-host semantics, power-loss durability, or backup/restore.

**No production Worker changes, secrets, Notion data, learner data, live webhook, Cloudflare API calls, hosted namespace creation, merge, or deployment are included.**
