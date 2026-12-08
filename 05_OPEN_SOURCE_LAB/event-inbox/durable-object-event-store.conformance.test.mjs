import test from "node:test";
import assert from "node:assert/strict";
import { mkdtempSync, rmSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { randomUUID } from "node:crypto";
import { DurableObjectEventStore } from "./durable-object-event-store.mjs";
import { SimulatedDurableObjectStorage } from "./simulated-durable-object-storage.mjs";
import { registerEventStoreContractTests } from "./event-store-contract.mjs";

function createStoragePath(t) {
  const directory = mkdtempSync(join(tmpdir(), "do-event-store-sim-"));
  t.after(() => rmSync(directory, { recursive: true, force: true }));
  return join(directory, "durable-object.sqlite");
}

function createStore(filename) {
  const storage = new SimulatedDurableObjectStorage(filename);
  const store = new DurableObjectEventStore(storage, { tokenFactory: randomUUID });
  return { ...store, storage };
}

// Bind prototype methods to their store instance while keeping storage lifecycle explicit.
function createBoundStore(filename) {
  const storage = new SimulatedDurableObjectStorage(filename);
  const store = new DurableObjectEventStore(storage, { tokenFactory: randomUUID });
  return {
    acceptVerifiedEvent: store.acceptVerifiedEvent.bind(store),
    enqueuePending: store.enqueuePending.bind(store),
    claimNext: store.claimNext.bind(store),
    markReviewRequired: store.markReviewRequired.bind(store),
    snapshot: store.snapshot.bind(store),
    verifyIntegrity: store.verifyIntegrity.bind(store),
    close: () => storage.close()
  };
}

registerEventStoreContractTests({
  test,
  assert,
  createStore: createBoundStore,
  createDatabasePath: createStoragePath
});

test("DO adapter: storage transactions roll back all writes when a transition append fails", (t) => {
  const filename = createStoragePath(t);
  const storage = new SimulatedDurableObjectStorage(filename);
  const store = new DurableObjectEventStore(storage, { tokenFactory: randomUUID });
  storage.sql.exec("CREATE TRIGGER fail_received BEFORE INSERT ON event_transitions BEGIN SELECT RAISE(ABORT, 'injected transition failure'); END");
  const event = {
    schemaVersion: 1,
    deliveryId: "32345678-1234-4234-8234-123456789abc",
    runKey: "owner/repo:987655:1",
    repository: "owner/repo",
    workflowName: "Synthetic workflow",
    runId: 987655,
    runAttempt: 1,
    conclusion: "success",
    headSha: "d".repeat(40),
    runUrl: "https://github.com/owner/repo/actions/runs/987655",
    outcome: "ci_success"
  };
  assert.throws(() => store.acceptVerifiedEvent(event, "e".repeat(64)), /injected transition failure/);
  assert.equal(store.snapshot().events.length, 0);
  assert.equal(store.snapshot().eventTransitions.length, 0);
  storage.close();
});

test("DO adapter: evidence and transition rows reject mutation", (t) => {
  const filename = createStoragePath(t);
  const storage = new SimulatedDurableObjectStorage(filename);
  const store = new DurableObjectEventStore(storage, { tokenFactory: randomUUID });
  const event = {
    schemaVersion: 1,
    deliveryId: "42345678-1234-4234-8234-123456789abc",
    runKey: "owner/repo:987656:1",
    repository: "owner/repo",
    workflowName: "Synthetic workflow",
    runId: 987656,
    runAttempt: 1,
    conclusion: "success",
    headSha: "e".repeat(40),
    runUrl: "https://github.com/owner/repo/actions/runs/987656",
    outcome: "ci_success"
  };
  store.acceptVerifiedEvent(event, "f".repeat(64));
  assert.throws(() => storage.sql.exec("UPDATE inbox_events SET repository = 'tampered' WHERE delivery_id = ?", event.deliveryId), /append-only/);
  assert.throws(() => storage.sql.exec("DELETE FROM event_transitions"), /append-only/);
  storage.close();
});


test("DO adapter: verifies ledger projections and detects privileged tampering", (t) => {
  const filename = createStoragePath(t);
  const storage = new SimulatedDurableObjectStorage(filename);
  const store = new DurableObjectEventStore(storage, { tokenFactory: randomUUID });
  const event = {
    schemaVersion: 1,
    deliveryId: "52345678-1234-4234-8234-123456789abc",
    runKey: "owner/repo:987657:1",
    repository: "owner/repo",
    workflowName: "Synthetic workflow",
    runId: 987657,
    runAttempt: 1,
    conclusion: "success",
    headSha: "f".repeat(40),
    runUrl: "https://github.com/owner/repo/actions/runs/987657",
    outcome: "ci_success"
  };
  assert.equal(store.acceptVerifiedEvent(event, "a".repeat(64)).status, "accepted");
  assert.equal(store.verifyIntegrity().valid, true);
  storage.sql.exec("DROP TRIGGER inbox_events_no_update");
  storage.sql.exec("UPDATE inbox_events SET repository = ? WHERE delivery_id = ?", "attacker/changed", event.deliveryId);
  assert.equal(store.verifyIntegrity().reason, "projection_mismatch");
  storage.close();
});

test("DO adapter: ledger append rolls back with receipt transition in one transaction", (t) => {
  const filename = createStoragePath(t);
  const storage = new SimulatedDurableObjectStorage(filename);
  const store = new DurableObjectEventStore(storage, { tokenFactory: randomUUID });
  const event = {
    schemaVersion: 1,
    deliveryId: "62345678-1234-4234-8234-123456789abc",
    runKey: "owner/repo:987658:1",
    repository: "owner/repo",
    workflowName: "Synthetic workflow",
    runId: 987658,
    runAttempt: 1,
    conclusion: "success",
    headSha: "1".repeat(40),
    runUrl: "https://github.com/owner/repo/actions/runs/987658",
    outcome: "ci_success"
  };
  storage.sql.exec("CREATE TRIGGER fail_ledger BEFORE INSERT ON event_integrity_ledger BEGIN SELECT RAISE(ABORT, 'injected ledger failure'); END");
  assert.throws(() => store.acceptVerifiedEvent(event, "b".repeat(64)), /injected ledger failure/);
  assert.equal(store.snapshot().events.length, 0);
  assert.equal(store.snapshot().eventTransitions.length, 0);
  assert.equal(store.snapshot().integrityLedger.length, 0);
  storage.close();
});
