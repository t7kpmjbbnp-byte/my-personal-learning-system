import test from "node:test";
import assert from "node:assert/strict";
import { mkdtempSync, rmSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { Worker } from "node:worker_threads";
import { DatabaseSync } from "node:sqlite";
import { SqliteEventStore } from "./sqlite-event-store.mjs";
import { createChainRecord } from "./event-integrity-chain.mjs";

const event = {
  schemaVersion: 1,
  deliveryId: "12345678-1234-4234-8234-123456789abc",
  runKey: "owner/repo:123456:1",
  repository: "owner/repo",
  workflowName: "Synthetic workflow",
  runId: 123456,
  runAttempt: 1,
  conclusion: "success",
  headSha: "a".repeat(40),
  runUrl: "https://github.com/owner/repo/actions/runs/123456",
  outcome: "ci_success"
};
const rawBody = JSON.stringify({ synthetic: true, run: 123456 });
function tempDb(t) {
  const dir = mkdtempSync(join(tmpdir(), "event-inbox-"));
  t.after(() => rmSync(dir, { recursive: true, force: true }));
  return join(dir, "inbox.sqlite");
}

test("persists verified evidence and restores queued coordinator work after restart", (t) => {
  const filename = tempDb(t);
  const first = new SqliteEventStore(filename);
  assert.equal(first.accept(event, rawBody).status, "accepted");
  assert.deepEqual(first.enqueuePending(), { enqueued: 1 });
  first.close();

  const restarted = new SqliteEventStore(filename);
  t.after(() => restarted.close());
  const snapshot = restarted.snapshot();
  assert.equal(snapshot.events.length, 1);
  assert.equal(snapshot.events[0].raw_body_sha256.length, 64);
  assert.equal(snapshot.eventTransitions[0].state, "received");
  assert.equal(snapshot.tasks[0].status, "queued");
  assert.equal(restarted.enqueuePending().enqueued, 0);
});

test("recovers an event accepted just before a simulated coordinator crash", (t) => {
  const filename = tempDb(t);
  const beforeCrash = new SqliteEventStore(filename);
  assert.equal(beforeCrash.accept(event, rawBody).status, "accepted");
  beforeCrash.close();

  const afterRestart = new SqliteEventStore(filename);
  t.after(() => afterRestart.close());
  assert.deepEqual(afterRestart.enqueuePending(), { enqueued: 1 });
  assert.equal(afterRestart.snapshot().tasks[0].status, "queued");
});

test("reclaims an expired task lease after process restart and records attempts", (t) => {
  const filename = tempDb(t);
  const first = new SqliteEventStore(filename);
  first.accept(event, rawBody);
  first.enqueuePending("2026-12-05T04:00:00.000Z");
  const claimA = first.claimNext("worker-A", { now: "2026-12-05T04:00:01.000Z", leaseMs: 100 });
  assert.equal(claimA.attempts, 1);
  first.close();

  const restarted = new SqliteEventStore(filename);
  t.after(() => restarted.close());
  const claimB = restarted.claimNext("worker-B", { now: "2026-12-05T04:00:02.000Z", leaseMs: 100 });
  assert.equal(claimB.lease_owner, "worker-B");
  assert.equal(claimB.attempts, 2);
  assert.equal(restarted.markReviewRequired(claimB.task_id, "worker-A", claimA.lease_token).reason, "claim_not_owned");
  assert.equal(restarted.markReviewRequired(claimB.task_id, "worker-B", claimB.lease_token, "2026-12-05T04:00:02.050Z").status, "review_required");
});

test("concurrent duplicate deliveries commit only one event", async (t) => {
  const filename = tempDb(t);
  const initialized = new SqliteEventStore(filename);
  initialized.close();
  const moduleUrl = new URL("./sqlite-event-store.mjs", import.meta.url).href;
  const source = `
    const { parentPort, workerData } = require("node:worker_threads");
    import(workerData.moduleUrl).then(({ SqliteEventStore }) => {
      const store = new SqliteEventStore(workerData.filename, { initialize: false });
      const result = store.accept(workerData.event, workerData.rawBody);
      store.close();
      parentPort.postMessage(result.status);
    }).catch((error) => { throw error; });
  `;
  const runWorker = () => new Promise((resolve, reject) => {
    const worker = new Worker(source, { eval: true, workerData: { filename, moduleUrl, event, rawBody } });
    worker.once("message", resolve);
    worker.once("error", reject);
    worker.once("exit", (code) => { if (code !== 0) reject(new Error(`worker exited ${code}`)); });
  });
  const results = await Promise.all([runWorker(), runWorker()]);
  assert.deepEqual(results.sort(), ["accepted", "duplicate"]);
  const store = new SqliteEventStore(filename);
  t.after(() => store.close());
  assert.equal(store.snapshot().events.length, 1);
});

test("evidence and transition history are append-only", (t) => {
  const filename = tempDb(t);
  const store = new SqliteEventStore(filename);
  t.after(() => store.close());
  store.accept(event, rawBody);
  assert.throws(() => store.db.prepare("UPDATE inbox_events SET repository = 'tampered'").run(), /append-only/);
  assert.throws(() => store.db.prepare("DELETE FROM event_transitions").run(), /append-only/);
});

test("rejects malformed normalized evidence and missing raw body", (t) => {
  const filename = tempDb(t);
  const store = new SqliteEventStore(filename);
  t.after(() => store.close());
  assert.deepEqual(store.accept({ ...event, headSha: "bad" }, rawBody), {
    status: "rejected", reason: "event_or_digest_invalid"
  });
  assert.deepEqual(store.accept(event, ""), {
    status: "rejected", reason: "event_or_raw_body_invalid"
  });
});


test("expired lease is fenced even before another worker reclaims it", (t) => {
  const filename = tempDb(t);
  const store = new SqliteEventStore(filename);
  t.after(() => store.close());
  store.accept(event, rawBody);
  store.enqueuePending("2026-12-05T04:00:00.000Z");
  const claim = store.claimNext("worker-A", { now: "2026-12-05T04:00:01.000Z", leaseMs: 100 });
  const stale = store.markReviewRequired(claim.task_id, "worker-A", claim.lease_token, "2026-12-05T04:00:01.101Z");
  assert.deepEqual(stale, { status: "blocked", reason: "claim_not_owned" });
  assert.equal(store.snapshot().tasks[0].status, "claimed");
});

test("a reclaimed task rejects the previous fencing token even if worker ID is reused", (t) => {
  const filename = tempDb(t);
  const store = new SqliteEventStore(filename);
  t.after(() => store.close());
  store.accept(event, rawBody);
  store.enqueuePending("2026-12-05T04:00:00.000Z");
  const first = store.claimNext("same-worker", { now: "2026-12-05T04:00:01.000Z", leaseMs: 100 });
  const second = store.claimNext("same-worker", { now: "2026-12-05T04:00:02.000Z", leaseMs: 100 });
  assert.notEqual(first.lease_token, second.lease_token);
  assert.equal(store.markReviewRequired(second.task_id, "same-worker", first.lease_token, "2026-12-05T04:00:02.001Z").reason, "claim_not_owned");
  assert.equal(store.markReviewRequired(second.task_id, "same-worker", second.lease_token, "2026-12-05T04:00:02.002Z").status, "review_required");
});

test("receipt transaction rolls back event if initial transition append fails", (t) => {
  const filename = tempDb(t);
  const store = new SqliteEventStore(filename);
  t.after(() => store.close());
  store.db.exec("CREATE TRIGGER fail_received BEFORE INSERT ON event_transitions BEGIN SELECT RAISE(ABORT, 'injected crash boundary'); END;");
  assert.throws(() => store.accept(event, rawBody), /injected crash boundary/);
  assert.equal(store.snapshot().events.length, 0);
  store.db.exec("DROP TRIGGER fail_received");
  assert.equal(store.accept(event, rawBody).status, "accepted");
});

test("enqueue transaction rolls back task if transition append fails", (t) => {
  const filename = tempDb(t);
  const store = new SqliteEventStore(filename);
  t.after(() => store.close());
  store.accept(event, rawBody);
  store.db.exec("CREATE TRIGGER fail_queued BEFORE INSERT ON task_transitions BEGIN SELECT RAISE(ABORT, 'injected crash boundary'); END;");
  assert.throws(() => store.enqueuePending(), /injected crash boundary/);
  assert.equal(store.snapshot().tasks.length, 0);
  store.db.exec("DROP TRIGGER fail_queued");
  assert.deepEqual(store.enqueuePending(), { enqueued: 1 });
});

test("two coordinator workers cannot claim the same queued task", async (t) => {
  const filename = tempDb(t);
  const seed = new SqliteEventStore(filename);
  seed.accept(event, rawBody);
  seed.enqueuePending("2026-12-05T04:00:00.000Z");
  seed.close();
  const moduleUrl = new URL("./sqlite-event-store.mjs", import.meta.url).href;
  const source = `
    const { parentPort, workerData } = require("node:worker_threads");
    import(workerData.moduleUrl).then(({ SqliteEventStore }) => {
      const store = new SqliteEventStore(workerData.filename, { initialize: false });
      const result = store.claimNext(workerData.workerId, { now: "2026-12-05T04:00:01.000Z", leaseMs: 5000 });
      store.close();
      parentPort.postMessage(result ? result.task_id : null);
    }).catch((error) => { throw error; });
  `;
  const runWorker = (workerId) => new Promise((resolve, reject) => {
    const worker = new Worker(source, { eval: true, workerData: { filename, moduleUrl, workerId } });
    worker.once("message", resolve);
    worker.once("error", reject);
    worker.once("exit", (code) => { if (code !== 0) reject(new Error(`worker exited ${code}`)); });
  });
  const results = await Promise.all([runWorker("coordinator-A"), runWorker("coordinator-B")]);
  assert.equal(results.filter(Boolean).length, 1);
  assert.equal(results.filter((value) => value === null).length, 1);
  const store = new SqliteEventStore(filename);
  t.after(() => store.close());
  assert.equal(store.snapshot().taskTransitions.filter((row) => row.to_status === "claimed").length, 1);
});


test("migrates an existing coordinator task table to add lease fencing tokens", async (t) => {
  const filename = tempDb(t);
  const { DatabaseSync } = await import("node:sqlite");
  const legacy = new DatabaseSync(filename);
  legacy.exec(`
    CREATE TABLE coordinator_tasks (
      task_id TEXT PRIMARY KEY,
      event_id INTEGER NOT NULL UNIQUE,
      recommendation TEXT NOT NULL,
      status TEXT NOT NULL,
      lease_owner TEXT,
      lease_until TEXT,
      attempts INTEGER NOT NULL DEFAULT 0,
      created_at TEXT NOT NULL,
      updated_at TEXT NOT NULL
    );
  `);
  legacy.close();
  const migrated = new SqliteEventStore(filename);
  t.after(() => migrated.close());
  const columns = migrated.db.prepare("PRAGMA table_info(coordinator_tasks)").all();
  assert.ok(columns.some((column) => column.name === "lease_token"));
});


test("security boundary: privileged database writer can bypass append-only triggers", (t) => {
  const filename = tempDb(t);
  const store = new SqliteEventStore(filename);
  t.after(() => store.close());
  assert.equal(store.accept(event, rawBody).status, "accepted");

  // This is an intentional negative security demonstration, not a desired
  // application operation: a privileged writer can remove guards and rewrite
  // evidence. The current schema has no independent cryptographic anchor.
  store.db.exec("DROP TRIGGER inbox_events_no_update");
  store.db.prepare("UPDATE inbox_events SET repository = ? WHERE delivery_id = ?")
    .run("attacker/rewritten", event.deliveryId);
  assert.equal(store.snapshot().events[0].repository, "attacker/rewritten");
});


test("integrity verifier detects projection tampering and missing ledger entries", (t) => {
  const filename = tempDb(t);
  const store = new SqliteEventStore(filename);
  t.after(() => store.close());
  assert.equal(store.accept(event, rawBody).status, "accepted");
  assert.equal(store.verifyIntegrity().valid, true);

  store.db.exec("DROP TRIGGER inbox_events_no_update");
  store.db.prepare("UPDATE inbox_events SET repository = ? WHERE delivery_id = ?")
    .run("attacker/modified", event.deliveryId);
  assert.equal(store.verifyIntegrity().reason, "projection_mismatch");

  store.db.exec("DROP TRIGGER event_integrity_ledger_no_delete");
  store.db.exec("DELETE FROM event_integrity_ledger WHERE sequence = 1");
  assert.equal(store.verifyIntegrity().valid, false);
});

test("integrity verifier detects reordered ledger sequence numbers", (t) => {
  const filename = tempDb(t);
  const store = new SqliteEventStore(filename);
  t.after(() => store.close());
  assert.equal(store.accept(event, rawBody).status, "accepted");
  store.db.exec("DROP TRIGGER event_integrity_ledger_no_update");
  store.db.exec("UPDATE event_integrity_ledger SET sequence = sequence + 100");
  assert.equal(store.verifyIntegrity().valid, false);
});

test("security boundary: privileged writer can rewrite an unanchored chain and recompute hashes", (t) => {
  const filename = tempDb(t);
  const store = new SqliteEventStore(filename);
  t.after(() => store.close());
  assert.equal(store.accept(event, rawBody).status, "accepted");
  const original = store.snapshot();
  const originalHead = original.integrityLedger.at(-1).record_hash;

  // Deliberate adversarial simulation: a privileged writer can drop triggers,
  // rewrite a projection and recompute every local hash. Without an external
  // signed checkpoint this internally consistent rewrite is not detectable.
  store.db.exec("DROP TRIGGER inbox_events_no_update");
  store.db.exec("DROP TRIGGER event_integrity_ledger_no_update");
  store.db.prepare("UPDATE inbox_events SET repository = ? WHERE delivery_id = ?")
    .run("attacker/rewritten", event.deliveryId);

  const rows = store.db.prepare("SELECT * FROM event_integrity_ledger ORDER BY sequence").all();
  let previousHash = "0".repeat(64);
  for (const row of rows) {
    const payload = JSON.parse(row.payload_json);
    if (payload.table === "inbox_events") {
      payload.row.repository = "attacker/rewritten";
    }
    const record = createChainRecord({
      sequence: row.sequence, kind: row.kind, occurredAt: row.occurred_at,
      payload, previousHash
    });
    store.db.prepare("UPDATE event_integrity_ledger SET payload_json = ?, previous_hash = ?, record_hash = ? WHERE sequence = ?")
      .run(JSON.stringify(record.payload), record.previousHash, record.recordHash, record.sequence);
    previousHash = record.recordHash;
  }
  assert.notEqual(previousHash, originalHead);
  assert.equal(store.verifyIntegrity().valid, true);
  assert.equal(store.snapshot().events[0].repository, "attacker/rewritten");
});


test("legacy database history is marked unanchored and new appends fail closed", (t) => {
  const filename = tempDb(t);
  const legacy = new DatabaseSync(filename);
  legacy.exec(`
    CREATE TABLE inbox_events (
      id INTEGER PRIMARY KEY, delivery_id TEXT NOT NULL UNIQUE, run_key TEXT NOT NULL UNIQUE,
      repository TEXT NOT NULL, head_sha TEXT NOT NULL, raw_body_sha256 TEXT NOT NULL,
      event_json TEXT NOT NULL, received_at TEXT NOT NULL
    );
  `);
  legacy.prepare(`
    INSERT INTO inbox_events(delivery_id, run_key, repository, head_sha, raw_body_sha256, event_json, received_at)
    VALUES (?, ?, ?, ?, ?, ?, ?)
  `).run(event.deliveryId, event.runKey, event.repository, event.headSha, "c".repeat(64), JSON.stringify(event), "2026-12-05T00:00:00.000Z");
  legacy.close();

  const migrated = new SqliteEventStore(filename);
  t.after(() => migrated.close());
  assert.deepEqual(migrated.verifyIntegrity(), { valid: false, reason: "baseline_unanchored" });
  const second = { ...event, deliveryId: "72345678-1234-4234-8234-123456789abc", runKey: "owner/repo:123457:1", runId: 123457 };
  assert.throws(() => migrated.acceptVerifiedEvent(second, "d".repeat(64)), /baseline is unanchored/);
});


test("ledger refuses new appends after prior-chain corruption", (t) => {
  const filename = tempDb(t);
  const store = new SqliteEventStore(filename);
  t.after(() => store.close());
  assert.equal(store.accept(event, rawBody).status, "accepted");
  store.db.exec("DROP TRIGGER event_integrity_ledger_no_update");
  store.db.exec("UPDATE event_integrity_ledger SET record_hash = lower(hex(randomblob(32))) WHERE sequence = 1");
  const second = {
    ...event,
    deliveryId: "82345678-1234-4234-8234-123456789abc",
    runKey: "owner/repo:123458:1",
    runId: 123458
  };
  assert.throws(() => store.acceptVerifiedEvent(second, "e".repeat(64)), /prior chain failed verification/);
  assert.equal(store.snapshot().events.length, 1);
});
