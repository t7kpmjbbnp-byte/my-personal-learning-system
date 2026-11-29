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
  const coordinator = new SyncWriteCoordinator({}, env);
  const stub = { fetch: request => coordinator.fetch(request) };
  env.SYNC_WRITE_COORDINATOR = { idFromName: () => "global", get: () => stub };
  return env;
}

function notionResponse(data) {
  return new Response(JSON.stringify(data), {
    status: 200,
    headers: { "content-type": "application/json" }
  });
}

test("event write refuses to reconcile when Notion contains duplicate Event IDs", async t => {
  const env = makeEnv();
  const token = await createSessionToken(SECRET);
  let notionQueries = 0;
  let writes = 0;
  const originalFetch = globalThis.fetch;

  globalThis.fetch = async (request, init = {}) => {
    const url = new URL(request.url || request);
    const method = init.method || request.method || "GET";
    if (method === "POST" && url.pathname.endsWith("/query")) {
      notionQueries++;
      const body = JSON.parse(init.body);
      assert.equal(body.filter.property, "Event ID");
      return notionResponse({
        results: [
          { id: "duplicate-event-page-1", properties: {} },
          { id: "duplicate-event-page-2", properties: {} }
        ],
        has_more: false
      });
    }
    if (method === "POST" && url.pathname === "/v1/pages") writes++;
    throw new Error("Unexpected synthetic Notion request: " + method + " " + url.pathname);
  };
  t.after(() => { globalThis.fetch = originalFetch; });

  const input = {
    eventId: "duplicated-event-id",
    topicId: "topic-duplicate-event",
    type: "Học",
    occurredAt: "2026-11-29T11:45:00.000Z",
    baseRevision: 0,
    device: "Synthetic test",
    beforeLevel: 0,
    afterLevel: 1,
    state: {
      title: "Synthetic topic",
      map: "Synthetic map",
      lightLevel: 1,
      forgetCount: 0,
      learned: true,
      status: "Đang học",
      payload: { appRecord: { level: 1 } }
    }
  };

  const response = await worker.fetch(new Request("https://worker.test/v1/events", {
    method: "POST",
    headers: {
      origin: ORIGIN,
      authorization: "Bearer " + token,
      "content-type": "application/json"
    },
    body: JSON.stringify(input)
  }), env);

  assert.equal(response.status, 409);
  assert.deepEqual(await response.json(), { error: "event_id_not_unique" });
  assert.equal(notionQueries, 1);
  assert.equal(writes, 0);
});
