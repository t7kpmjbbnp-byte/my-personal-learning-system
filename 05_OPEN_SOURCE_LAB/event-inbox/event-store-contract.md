# Provider-neutral Event Store contract — v1

This contract separates deterministic Coordinator behavior from its persistence provider. SQLite is the first reference adapter; a future Cloudflare Durable Object adapter or another transactional backend must pass the same conformance suite before it can be substituted.

## Trust boundary

The webhook receiver verifies the HMAC over the exact raw request bytes and validates the event/repository allowlists **before** calling the store. The store receives only a normalized, verified event plus a lowercase SHA-256 digest of the exact raw body. It never receives or persists the webhook secret or raw request body. A digest is evidence of the bytes received; it does not independently prove that signature verification occurred.

## Required adapter API

| Method | Required behavior |
|---|---|
| `acceptVerifiedEvent(event, rawBodySha256, receivedAt?)` | Atomically append immutable evidence and its initial `received` transition. Enforce uniqueness for both delivery ID and semantic run key. Return `accepted`, `duplicate`, or `rejected`. |
| `enqueuePending(now?)` | Atomically materialize one queued coordinator task per accepted event that has no task. Repeated calls must be idempotent. |
| `claimNext(workerId, { now?, leaseMs? })` | Atomically claim one queued task or reclaim an expired lease. Return a unique fencing token and expiry. Two workers must not own the same active claim. |
| `markReviewRequired(taskId, workerId, leaseToken, now?)` | Transition only when worker ID and fencing token match the current claim and the lease is unexpired. Reject stale, expired, or mismatched claims without changing task state. |
| `snapshot()` | Return diagnostic projections `events`, `eventTransitions`, `tasks`, and `taskTransitions`; callers must not mutate store state through this view. |
| `close()` | Release adapter resources. Reopening the same durable store must preserve accepted evidence and task state. |

### Result semantics

- `acceptVerifiedEvent`: `{status:"accepted", eventId, rawBodySha256}`, `{status:"duplicate", reason}`, or `{status:"rejected", reason}`.
- Duplicate delivery IDs return `delivery_replayed`; duplicate run keys return `workflow_attempt_already_seen`.
- Invalid event identity or digest returns `{status:"rejected", reason:"event_or_digest_invalid"}`.
- `claimNext` returns `null` when no task is claimable. A successful claim includes `task_id`, `lease_owner`, `lease_token`, `lease_until`, and incremented `attempts`.
- Invalid claim completion returns `{status:"blocked", reason:"claim_not_owned"}`; successful completion returns `{status:"review_required", taskId}`.

## Atomicity and durability requirements

1. Event evidence and its first transition commit together or neither commits.
2. Task creation and its first transition commit together or neither commits.
3. Uniqueness must be enforced by the storage provider, not only by an in-memory pre-check.
4. Claim acquisition and its transition commit together; lease fencing must be enforced at completion time.
5. Event evidence and all transition records are append-only. Mutable task state is a projection backed by append-only transitions.
6. A successful acceptance response may be returned only after the provider confirms the durable transaction commit.
7. Adapter-specific tests must additionally cover concurrent duplicate receipts, concurrent claims, crash/restart, migration, backup/restore, and provider failure modes.

## Conformance

Run `node --experimental-sqlite --test 05_OPEN_SOURCE_LAB/event-inbox/event-store.conformance.test.mjs` for the SQLite reference adapter. A future adapter should invoke the same exported `registerEventStoreContractTests` suite with its own factory and temporary durable namespace.

## Explicit non-guarantees

Passing SQLite conformance does not establish multi-host behavior, power-loss durability, backup/restore correctness, or Cloudflare Durable Object semantics. No live webhook receiver, notification bridge, ChatGPT wake-up integration, Worker modification, or deployment is part of this contract.
