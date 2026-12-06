import test from "node:test";
import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";
import { runInNewContext } from "node:vm";

const html = await readFile(new URL("../../03_KNOWLEDGE_GRAPH/universe.html", import.meta.url), "utf8");
const scope = await readFile(new URL("../../03_KNOWLEDGE_GRAPH/event-scope.js", import.meta.url), "utf8");
const part = (a, b) => {
  const first = html.indexOf(a);
  const last = html.indexOf(b, first);
  assert.ok(first >= 0 && last > first);
  return html.slice(first, last);
};
const source = scope + "\n" + part("function notionActivityType(", "function topicDescriptor(") +
  part("function stableJson(", "// Single-owner login.") +
  "\nglobalThis.run = { autoSyncSatelliteAssessment, retryAllPendingActivity };";
const id = "synthetic.topic.one";
const copy = v => structuredClone(v);
const activityKey = "activity";
const intentKey = "sach_troi_auto_activity_v1";
function initial() { return { level: 0, studied: true, forgets: 0, events: [], lessons: [] }; }
function add(record, eventId) {
  const done = { eventId, type: "needs_review", scope: "topic", occurredAt: "2026-12-06T01:00:00.000Z",
    levelBefore: record.level, levelAfter: record.level, details: { evidence: "Synthetic regression" } };
  return { ...copy(record), forgets: record.forgets + 1, events: [...record.events, done] };
}
function fixtures() {
  const storage = new Map(), ledger = new Map(), calls = [];
  let record = initial(), cloud = initial(), rev = 4, net = false, loseAck = false, postFailure = false, quota = false;
  const status = { textContent: "" };
  const response = (body, status = 200) => ({ status, ok: status < 400, json: async () => copy(body) });
  function open() {
    const ctx = {
      syncAccessToken: "synthetic", ACTIVITY_QUEUE_KEY: activityKey, SYNC_META_KEY: "meta",
      SYNC_API: "https://sync.test", rec: () => record, deviceId: () => "fixture-device",
      topicDescriptor: () => ({ title: "Fixture", map: "Fixture" }),
      allTopics: () => [], $: () => status,
      readSyncJson: (key, fallback) => JSON.parse(storage.get(key) ?? "null") ?? fallback,
      writeSyncJson: (key, value) => {
        if (quota && key === intentKey) throw new Error("synthetic storage quota");
        storage.set(key, JSON.stringify(value));
      },
      getCloudActivityEvents: async () => {
        assert.equal(net, true, "fixture ledger GET only when online");
        return [...ledger.values()].map(copy);
      },
      fetch: async (url, init) => {
        assert.ok(url.startsWith("https://sync.test/"));
        calls.push({ url, body: init?.method === "POST" ? JSON.parse(init.body) : null });
        if (!net) throw new Error("offline before state GET");
        if (!init?.method) return response({ state: { revision: rev, payload: { appRecord: cloud } } });
        const body = JSON.parse(init.body);
        if (postFailure) { postFailure = false; throw new Error("POST not delivered"); }
        const received = ledger.get(body.eventId);
        if (received) {
          assert.deepEqual(body, received.original, "replay must reuse the exact request");
          return response({ revision: received.revision });
        }
        if (body.baseRevision !== rev) return response({}, 409);
        rev++; cloud = copy(body.state.payload.appRecord);
        ledger.set(body.eventId, { eventId: body.eventId, payload: body.payload, original: body, revision: rev });
        if (loseAck) { loseAck = false; throw new Error("lost acknowledgement"); }
        return response({ revision: rev });
      },
      console: { warn() {} }
    };
    runInNewContext(source, ctx);
    return ctx.run;
  }
  function edit(engine, eventId) {
    const prev = copy(record); record = add(record, eventId);
    return engine.autoSyncSatelliteAssessment(id, record, prev);
  }
  return { storage, calls, ledger, open, edit,
    setNet(v) { net = v; }, cloudConflict() { cloud = { ...initial(), forgets: 7 }; rev++; },
    loseAck() { loseAck = true; }, failPost() { postFailure = true; },
    blockStorage() { quota = true; }, changeLocal() { record = { ...record, forgets: 99 }; },
    posts() { return calls.filter(x => x.body).map(x => x.body); },
    waiting() { return (JSON.parse(storage.get(intentKey) || "{}")[id] || []).length; } };
}

test("first state GET fails, separate app instance reconnects, and the event is sent exactly once", async () => {
  const f = fixtures();
  const result = await f.edit(f.open(), "A");
  assert.equal(result.synced, false);
  assert.equal(f.waiting(), 1);
  assert.equal(f.posts().length, 0);
  assert.equal(f.storage.has(activityKey), false, "no revision-dependent POST was staged offline");
  f.setNet(true);
  const restarted = f.open();
  await Promise.all([restarted.retryAllPendingActivity("network-online"), restarted.retryAllPendingActivity("pageshow")]);
  assert.equal(f.waiting(), 0);
  assert.deepEqual(f.posts().map(x => [x.eventId, x.baseRevision]), [["A", 4]]);
});

test("two offline edits replay oldest first with stable IDs and updated revision", async () => {
  const f = fixtures();
  const first = f.open();
  await f.edit(first, "A");
  await f.edit(first, "B");
  assert.equal(f.waiting(), 2);
  f.setNet(true);
  await f.open().retryAllPendingActivity("app-startup");
  assert.deepEqual(f.posts().map(x => [x.eventId, x.baseRevision, x.state.payload.appRecord.forgets]), [
    ["A", 4, 1], ["B", 5, 2]
  ]);
  assert.equal(f.waiting(), 0);
});

test("newer Cloud state blocks the replay before POST and keeps the original intent", async () => {
  const f = fixtures();
  await f.edit(f.open(), "A");
  const before = f.storage.get(intentKey);
  f.cloudConflict(); f.setNet(true);
  await f.open().retryAllPendingActivity("network-online");
  assert.equal(f.posts().length, 0);
  assert.equal(f.storage.get(intentKey), before);
});

test("unrelated local change does not transmit the older queued snapshot", async () => {
  const f = fixtures();
  await f.edit(f.open(), "A");
  f.changeLocal(); f.setNet(true);
  await f.open().retryAllPendingActivity("pageshow");
  assert.equal(f.posts().length, 0);
  assert.equal(f.waiting(), 1);
});

test("POST acknowledgement lost: the original body is retried idempotently after reload", async () => {
  const f = fixtures();
  f.setNet(true); f.loseAck();
  assert.equal((await f.edit(f.open(), "A")).synced, false);
  assert.equal(f.waiting(), 1);
  assert.equal(JSON.parse(f.storage.get(activityKey))[id].eventId, "A");
  await f.open().retryAllPendingActivity("app-startup");
  assert.equal(f.ledger.size, 1);
  assert.equal(f.posts().length, 2);
  assert.deepEqual(f.posts()[0], f.posts()[1]);
  assert.equal(f.waiting(), 0);
});

test("confirmed ledger and snapshot clear intent without emitting a duplicate POST", async () => {
  const f = fixtures();
  f.setNet(true); f.loseAck();
  await f.edit(f.open(), "A");
  // A crash after the durable POST was reconciled, before intent removal.
  f.storage.delete(activityKey);
  await f.open().retryAllPendingActivity("network-online");
  assert.equal(f.posts().length, 1);
  assert.equal(f.waiting(), 0);
});

test("storage quota fails closed before any network call", async () => {
  const f = fixtures();
  f.setNet(true); f.blockStorage();
  const result = await f.edit(f.open(), "A");
  assert.match(result.reason, /quota/);
  assert.equal(f.calls.length, 0);
});
