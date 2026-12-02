import test from "node:test";
import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";
import { runInNewContext } from "node:vm";

const html = await readFile(
  new URL("../../03_KNOWLEDGE_GRAPH/universe.html", import.meta.url),
  "utf8"
);
const start = html.indexOf("let pendingActivityRetryPromise=null;");
const end = html.indexOf("async function autoSyncSatelliteAssessment", start);
assert.ok(start >= 0 && end > start, "startup retry function exists in the app");
const source = html.slice(start, end) +
  "\nglobalThis.__retryPendingActivityQueue = retryPendingActivityQueue;";

function pending(eventId, topicId) {
  return {
    eventId,
    body: { eventId, topicId, baseRevision: 0, type: "Học", payload: { appEvent: { eventId } } }
  };
}

function harness({ token = "synthetic-session", queue = {}, sync } = {}) {
  const storage = new Map([
    ["activity", JSON.stringify(queue)],
    ["meta", JSON.stringify({ version: 1, revisions: {}, lastSynced: {}, initialized: false })]
  ]);
  const status = { textContent: "" };
  const calls = [];
  const warnings = [];
  const syncFunction = sync || (async (topicId, record, meta) => {
    const current = JSON.parse(storage.get("activity") || "{}");
    delete current[topicId];
    storage.set("activity", JSON.stringify(current));
    meta.revisions[topicId] = 1;
    storage.set("meta", JSON.stringify(meta));
    return 1;
  });
  const sandbox = {
    syncAccessToken: token,
    ACTIVITY_QUEUE_KEY: "activity",
    SYNC_META_KEY: "meta",
    readSyncJson: (key, fallback) => {
      try { return JSON.parse(storage.get(key) || "null") ?? fallback; }
      catch { return fallback; }
    },
    writeSyncJson: (key, value) => storage.set(key, JSON.stringify(value)),
    $: id => id === "cloudSyncStatus" ? status : null,
    rec: id => ({ id, events: [] }),
    syncTopicActivityEvents: async (...args) => {
      calls.push({ topicId: args[0], record: args[1], meta: args[2] });
      return syncFunction(...args);
    },
    console: { warn: (...args) => warnings.push(args) }
  };
  runInNewContext(source, sandbox);
  return {
    retry: sandbox.__retryPendingActivityQueue,
    sandbox, storage, status, calls, warnings
  };
}

test("does not send queued activity when the device has no Cloud session", async () => {
  const item = pending("event-offline", "cls.topic.offline");
  const h = harness({ token: "", queue: { "cls.topic.offline": item } });
  const result = await h.retry("startup");
  assert.deepEqual(JSON.parse(JSON.stringify(result)), {
    attempted: 0, sent: 0, remaining: 0, skipped: true
  });
  assert.equal(h.calls.length, 0);
  assert.equal(JSON.parse(h.storage.get("activity"))["cls.topic.offline"].eventId, "event-offline");
});

test("retries the exact persisted event and clears it only after acknowledgement", async () => {
  const item = pending("event-retry-1", "cls.topic.one");
  const h = harness({ queue: { "cls.topic.one": item } });
  const result = await h.retry("app-startup");
  assert.deepEqual(JSON.parse(JSON.stringify(result)), { attempted: 1, sent: 1, remaining: 0 });
  assert.equal(h.calls.length, 1);
  assert.equal(h.calls[0].topicId, "cls.topic.one");
  assert.equal(JSON.parse(h.storage.get("activity"))["cls.topic.one"], undefined);
  assert.equal(JSON.parse(h.storage.get("meta")).revisions["cls.topic.one"], 1);
  assert.match(h.status.textContent, /đã tự phục hồi 1 sự kiện/);
});

test("keeps malformed queue entries untouched instead of sending an ambiguous event", async () => {
  const h = harness({
    queue: {
      "cls.topic.bad": {
        eventId: "event-a",
        body: { eventId: "different-event", topicId: "cls.topic.bad" }
      }
    }
  });
  const result = await h.retry("startup");
  assert.deepEqual(JSON.parse(JSON.stringify(result)), { attempted: 0, sent: 0, remaining: 1 });
  assert.equal(h.calls.length, 0);
  assert.equal(JSON.parse(h.storage.get("activity"))["cls.topic.bad"].eventId, "event-a");
});

test("a failed retry preserves the exact queued request for a later online/pageshow attempt", async () => {
  const item = pending("event-timeout", "cls.topic.timeout");
  const h = harness({
    queue: { "cls.topic.timeout": item },
    sync: async () => { throw new Error("synthetic network timeout"); }
  });
  const result = await h.retry("network-online");
  assert.equal(result.attempted, 1);
  assert.equal(result.sent, 0);
  assert.equal(result.remaining, 1);
  assert.match(result.error, /synthetic network timeout/);
  assert.deepEqual(
    JSON.parse(h.storage.get("activity"))["cls.topic.timeout"],
    item
  );
  assert.match(h.status.textContent, /dữ liệu vẫn được giữ an toàn|chưa hoàn tất/);
  assert.equal(h.warnings.length, 1);
});

test("concurrent startup and pageshow triggers share one in-flight retry", async () => {
  const item = pending("event-concurrent", "cls.topic.concurrent");
  let release;
  const gate = new Promise(resolve => { release = resolve; });
  const h = harness({
    queue: { "cls.topic.concurrent": item },
    sync: async (topicId, record, meta) => {
      await gate;
      const current = JSON.parse(h.storage.get("activity") || "{}");
      delete current[topicId];
      h.storage.set("activity", JSON.stringify(current));
      meta.revisions[topicId] = 1;
      h.storage.set("meta", JSON.stringify(meta));
      return 1;
    }
  });
  const first = h.retry("app-startup");
  const second = h.retry("pageshow");
  await Promise.resolve();
  assert.equal(h.calls.length, 1, "overlapping triggers must start only one underlying sync");
  release();
  const [firstResult, secondResult] = await Promise.all([first, second]);
  assert.equal(firstResult.sent, 1);
  assert.equal(secondResult.sent, 1);
  assert.equal(h.calls.length, 1);
});
