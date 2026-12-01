import test from "node:test";
import assert from "node:assert/strict";
import worker, { createSessionToken, SyncWriteCoordinator } from "../src/index.js";

const SECRET = "test-session-signing-secret-with-at-least-32-characters";
const ORIGIN = "https://t7kpmjbbnp-byte.github.io";

function makeEnv() {
  const env = {
    APP_ORIGIN: ORIGIN,
    NOTION_TOKEN: "synthetic-test-token",
    SESSION_SIGNING_SECRET: SECRET,
    TOPIC_STATE_SOURCE_ID: "state-source",
    EVENT_LOG_SOURCE_ID: "event-source"
  };
  // Model Durable Object persistent storage separately from the coordinator
  // instance so a fresh instance can be created after a simulated restart.
  const durableData = new Map();
  let failNextPendingDelete = false;
  const durableStorage = {
    get: async key => durableData.get(key),
    put: async (key, value) => durableData.set(key, value),
    delete: async key => {
      if (failNextPendingDelete && key.startsWith("pending-event:")) {
        failNextPendingDelete = false;
        throw new Error("synthetic Durable Object storage delete failure");
      }
      return durableData.delete(key);
    },
    list: async ({ prefix = "" } = {}) => new Map([...durableData.entries()].filter(([key]) => key.startsWith(prefix)))
  };
  env.failNextPendingDelete = () => { failNextPendingDelete = true; };
  let coordinator = new SyncWriteCoordinator({ storage: durableStorage }, env);
  env.restartCoordinator = () => {
    coordinator = new SyncWriteCoordinator({ storage: durableStorage }, env);
  };
  env.SYNC_WRITE_COORDINATOR = { idFromName: () => "global", get: () => ({ fetch: request => coordinator.fetch(request) }) };
  return env;
}

function notionResponse(data, status = 200) {
  return new Response(JSON.stringify(data), { status, headers: { "content-type": "application/json" } });
}

function eventInput(eventId, baseRevision, lightLevel, occurredAt) {
  return {
    eventId,
    topicId: "topic-partial-recovery",
    type: "Học",
    occurredAt,
    baseRevision,
    device: "Synthetic test",
    beforeLevel: baseRevision,
    afterLevel: lightLevel,
    evidence: "Synthetic partial-write fixture",
    appVersion: "test",
    state: {
      title: "Synthetic recovery topic",
      map: "Test only",
      lightLevel,
      forgetCount: 0,
      learned: true,
      status: "Đang học",
      payload: { appRecord: { level: lightLevel } }
    }
  };
}

test("failed event snapshot reconciliation blocks later writes until the same event is retried", async t => {
  const env = makeEnv();
  const token = await createSessionToken(SECRET);
  const events = [];
  let statePage = null;
  let failFirstSnapshotWrite = true;
  const notionWrites = [];
  const originalFetch = globalThis.fetch;

  globalThis.fetch = async (request, init = {}) => {
    const url = new URL(request.url || request);
    const method = init.method || request.method || "GET";
    if (method === "POST" && url.pathname.endsWith("/query")) {
      const body = JSON.parse(init.body || "{}");
      const sourceId = url.pathname.includes("/event-source/") ? "event" : "state";
      if (sourceId === "event") {
        const eventId = body.filter?.property === "Event ID" ? body.filter.title?.equals : null;
        return notionResponse({ results: events.filter(page =>
          !eventId || page.properties["Event ID"].title[0].text.content === eventId
        ), has_more: false });
      }
      const topicId = body.filter?.property === "Topic ID" ? body.filter.title?.equals : null;
      return notionResponse({ results: statePage && (!topicId ||
        statePage.properties["Topic ID"].title[0].text.content === topicId) ? [statePage] : [], has_more: false });
    }
    if (method === "POST" && url.pathname === "/v1/pages") {
      const body = JSON.parse(init.body);
      notionWrites.push(body.parent.data_source_id);
      if (body.parent.data_source_id === "event-source") {
        const page = { id: "event-page-" + (events.length + 1), properties: body.properties };
        events.push(page);
        return notionResponse({ id: page.id });
      }
      if (body.parent.data_source_id === "state-source") {
        if (failFirstSnapshotWrite) {
          failFirstSnapshotWrite = false;
          return notionResponse({ message: "synthetic snapshot conflict" }, 409);
        }
        statePage = { id: "state-page-1", properties: body.properties };
        return notionResponse({ id: statePage.id });
      }
    }
    if (method === "PATCH" && url.pathname === "/v1/pages/state-page-1") {
      statePage = { ...statePage, properties: JSON.parse(init.body).properties };
      return notionResponse({ id: statePage.id });
    }
    throw new Error("Unexpected synthetic Notion request: " + method + " " + url.pathname);
  };
  t.after(() => { globalThis.fetch = originalFetch; });

  const send = (path, body) => worker.fetch(new Request("https://worker.test" + path, {
    method: body ? "POST" : "GET",
    headers: {
      origin: ORIGIN,
      authorization: "Bearer " + token,
      ...(body ? { "content-type": "application/json" } : {})
    },
    ...(body ? { body: JSON.stringify(body) } : {})
  }), env);

  const first = eventInput("event-first", 0, 1, "2026-12-01T09:50:00.000Z");
  const failed = await send("/v1/events", first);
  assert.equal(failed.status, 409);
  assert.equal((await failed.clone().json()).error, "internal_error");
  assert.equal(events.length, 1);
  assert.equal(statePage, null);

  // Simulate a Durable Object instance restart. Its persistent storage survives,
  // so the pending marker must continue blocking writes.
  env.restartCoordinator();

  const blockedEvent = await send("/v1/events",
    eventInput("event-second", 0, 1, "2026-12-01T09:51:00.000Z"));
  assert.equal(blockedEvent.status, 409);
  assert.deepEqual(await blockedEvent.json(), {
    error: "pending_event_recovery_required",
    topicId: "topic-partial-recovery",
    pendingEventId: "event-first"
  });

  const blockedSnapshot = await send("/v1/state", {
    requestId: "snapshot-overtake",
    topicId: "topic-partial-recovery",
    baseRevision: 0,
    occurredAt: "2026-12-01T09:51:30.000Z",
    device: "Synthetic test",
    state: first.state
  });
  assert.equal(blockedSnapshot.status, 409);
  assert.equal((await blockedSnapshot.json()).error, "pending_event_recovery_required");
  assert.equal(events.length, 1);

  const recovered = await send("/v1/events", first);
  assert.equal(recovered.status, 200);
  assert.deepEqual(await recovered.json(), {
    ok: true, duplicate: true, reconciled: true, eventId: "event-first", revision: 1
  });
  assert.equal(events.length, 1);
  assert.equal(statePage.properties.Revision.number, 1);

  const second = await send("/v1/events",
    eventInput("event-second", 1, 2, "2026-12-01T09:52:00.000Z"));
  assert.equal(second.status, 200);
  assert.equal(events.length, 2);
  assert.equal(statePage.properties.Revision.number, 2);

  // A repeated request after the successful response is idempotent.
  const duplicateSecond = await send("/v1/events", eventInput("event-second", 1, 2, "2026-12-01T09:52:00.000Z"));
  assert.equal(duplicateSecond.status, 200);
  assert.deepEqual(await duplicateSecond.json(), {
    ok: true, duplicate: true, reconciled: false, eventId: "event-second", revision: 2
  });
  assert.equal(events.length, 2);

  // Reusing the same Event ID with a changed payload must not be accepted.
  const alteredSecond = eventInput("event-second", 1, 4, "2026-12-01T09:52:00.000Z");
  const conflictingDuplicate = await send("/v1/events", alteredSecond);
  assert.equal(conflictingDuplicate.status, 409);
  assert.equal((await conflictingDuplicate.json()).error, "event_id_conflict");
  assert.equal(events.length, 2);

  // Two concurrent writes based on the same revision are serialized: only
  // one may append, while the stale contender receives a revision conflict.
  const concurrentA = eventInput("event-concurrent-a", 2, 3, "2026-12-01T09:53:00.000Z");
  const concurrentB = eventInput("event-concurrent-b", 2, 4, "2026-12-01T09:53:01.000Z");
  const concurrentResults = await Promise.all([
    send("/v1/events", concurrentA),
    send("/v1/events", concurrentB)
  ]);
  assert.deepEqual(concurrentResults.map(response => response.status).sort(), [200, 409]);
  const concurrentBodies = await Promise.all(concurrentResults.map(response => response.json()));
  assert.equal(concurrentBodies.filter(body => body.error === "revision_conflict").length, 1);
  assert.equal(events.length, 3);
  assert.equal(statePage.properties.Revision.number, 3);
  assert.deepEqual(notionWrites, [
    "event-source", "state-source", "state-source", "event-source",
    "event-source"
  ]);
});


test("same-event retry clears a marker when cleanup failed after both Notion writes succeeded", async t => {
  const env = makeEnv();
  const token = await createSessionToken(SECRET);
  const events = [];
  let statePage = null;
  const notionWrites = [];
  const originalFetch = globalThis.fetch;

  globalThis.fetch = async (request, init = {}) => {
    const url = new URL(request.url || request);
    const method = init.method || request.method || "GET";
    if (method === "POST" && url.pathname.endsWith("/query")) {
      const body = JSON.parse(init.body || "{}");
      if (url.pathname.includes("/event-source/")) {
        const eventId = body.filter?.property === "Event ID" ? body.filter.title?.equals : null;
        return notionResponse({ results: events.filter(page =>
          !eventId || page.properties["Event ID"].title[0].text.content === eventId
        ), has_more: false });
      }
      const topicId = body.filter?.property === "Topic ID" ? body.filter.title?.equals : null;
      return notionResponse({ results: statePage && (!topicId ||
        statePage.properties["Topic ID"].title[0].text.content === topicId) ? [statePage] : [], has_more: false });
    }
    if (method === "POST" && url.pathname === "/v1/pages") {
      const body = JSON.parse(init.body);
      notionWrites.push(body.parent.data_source_id);
      if (body.parent.data_source_id === "event-source") {
        const page = { id: "event-page-" + (events.length + 1), properties: body.properties };
        events.push(page);
        return notionResponse({ id: page.id });
      }
      if (body.parent.data_source_id === "state-source") {
        statePage = { id: "state-page-1", properties: body.properties };
        return notionResponse({ id: statePage.id });
      }
    }
    if (method === "PATCH" && url.pathname === "/v1/pages/state-page-1") {
      statePage = { ...statePage, properties: JSON.parse(init.body).properties };
      return notionResponse({ id: statePage.id });
    }
    throw new Error("Unexpected synthetic Notion request: " + method + " " + url.pathname);
  };
  t.after(() => { globalThis.fetch = originalFetch; });

  const send = body => worker.fetch(new Request("https://worker.test/v1/events", {
    method: "POST",
    headers: {
      origin: ORIGIN,
      authorization: "Bearer " + token,
      "content-type": "application/json"
    },
    body: JSON.stringify(body)
  }), env);

  const input = eventInput("event-cleanup-retry", 0, 1, "2026-12-01T10:10:00.000Z");
  env.failNextPendingDelete();
  const first = await send(input);
  assert.equal(first.status, 500);
  assert.equal((await first.json()).error, "internal_error");
  assert.equal(events.length, 1);
  assert.equal(statePage.properties.Revision.number, 1);

  const recovered = await send(input);
  assert.equal(recovered.status, 200);
  assert.deepEqual(await recovered.json(), {
    ok: true, duplicate: true, reconciled: false,
    eventId: "event-cleanup-retry", revision: 1
  });
  assert.equal(events.length, 1);
  assert.equal(statePage.properties.Revision.number, 1);

  const next = await send(eventInput("event-after-cleanup", 1, 2, "2026-12-01T10:11:00.000Z"));
  assert.equal(next.status, 200);
  assert.equal(events.length, 2);
  assert.equal(statePage.properties.Revision.number, 2);
  assert.deepEqual(notionWrites, ["event-source", "state-source", "event-source"]);
});

test("network timeout after Event Log append retains marker and recovers with the same Event ID", async t => {
  const env = makeEnv();
  const token = await createSessionToken(SECRET);
  const events = [];
  let statePage = null;
  let timeoutFirstSnapshot = true;
  const notionWrites = [];
  const originalFetch = globalThis.fetch;

  globalThis.fetch = async (request, init = {}) => {
    const url = new URL(request.url || request);
    const method = init.method || request.method || "GET";
    if (method === "POST" && url.pathname.endsWith("/query")) {
      const body = JSON.parse(init.body || "{}");
      if (url.pathname.includes("/event-source/")) {
        const eventId = body.filter?.property === "Event ID" ? body.filter.title?.equals : null;
        return notionResponse({ results: events.filter(page =>
          !eventId || page.properties["Event ID"].title[0].text.content === eventId
        ), has_more: false });
      }
      const topicId = body.filter?.property === "Topic ID" ? body.filter.title?.equals : null;
      return notionResponse({ results: statePage && (!topicId ||
        statePage.properties["Topic ID"].title[0].text.content === topicId) ? [statePage] : [], has_more: false });
    }
    if (method === "POST" && url.pathname === "/v1/pages") {
      const body = JSON.parse(init.body);
      notionWrites.push(body.parent.data_source_id);
      if (body.parent.data_source_id === "event-source") {
        const page = { id: "event-page-" + (events.length + 1), properties: body.properties };
        events.push(page);
        return notionResponse({ id: page.id });
      }
      if (body.parent.data_source_id === "state-source") {
        if (timeoutFirstSnapshot) {
          timeoutFirstSnapshot = false;
          throw new TypeError("synthetic network timeout after Event Log append");
        }
        statePage = { id: "state-page-1", properties: body.properties };
        return notionResponse({ id: statePage.id });
      }
    }
    if (method === "PATCH" && url.pathname === "/v1/pages/state-page-1") {
      statePage = { ...statePage, properties: JSON.parse(init.body).properties };
      return notionResponse({ id: statePage.id });
    }
    throw new Error("Unexpected synthetic Notion request: " + method + " " + url.pathname);
  };
  t.after(() => { globalThis.fetch = originalFetch; });

  const send = body => worker.fetch(new Request("https://worker.test/v1/events", {
    method: "POST",
    headers: {
      origin: ORIGIN,
      authorization: "Bearer " + token,
      "content-type": "application/json"
    },
    body: JSON.stringify(body)
  }), env);

  const input = eventInput("event-network-timeout", 0, 1, "2026-12-01T10:20:00.000Z");
  const timedOut = await send(input);
  assert.equal(timedOut.status, 500);
  assert.equal((await timedOut.json()).error, "internal_error");
  assert.equal(events.length, 1);
  assert.equal(statePage, null);

  const blocked = await send(eventInput("event-must-wait", 0, 2, "2026-12-01T10:21:00.000Z"));
  assert.equal(blocked.status, 409);
  assert.equal((await blocked.json()).error, "pending_event_recovery_required");
  assert.equal(events.length, 1);

  const recovered = await send(input);
  assert.equal(recovered.status, 200);
  assert.deepEqual(await recovered.json(), {
    ok: true, duplicate: true, reconciled: true,
    eventId: "event-network-timeout", revision: 1
  });
  assert.equal(events.length, 1);
  assert.equal(statePage.properties.Revision.number, 1);

  const next = await send(eventInput("event-after-timeout", 1, 2, "2026-12-01T10:22:00.000Z"));
  assert.equal(next.status, 200);
  assert.equal(events.length, 2);
  assert.equal(statePage.properties.Revision.number, 2);
  assert.deepEqual(notionWrites, ["event-source", "state-source", "state-source", "event-source"]);
});