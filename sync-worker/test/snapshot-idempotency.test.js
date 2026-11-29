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

function notionResponse(data, status = 200) {
  return new Response(JSON.stringify(data), {
    status,
    headers: { "content-type": "application/json" }
  });
}

test("snapshot retry rejects a reused request ID when the submitted snapshot differs", async t => {
  const env = makeEnv();
  const token = await createSessionToken(SECRET);
  let storedPage = null;
  let writes = 0;
  const originalFetch = globalThis.fetch;

  globalThis.fetch = async (request, init = {}) => {
    const url = new URL(request.url || request);
    const method = init.method || request.method || "GET";
    if (method === "POST" && url.pathname.endsWith("/query")) {
      return notionResponse({ results: storedPage ? [storedPage] : [], has_more: false });
    }
    if (method === "POST" && url.pathname === "/v1/pages") {
      writes++;
      const body = JSON.parse(init.body);
      storedPage = { id: "synthetic-snapshot", properties: body.properties };
      return notionResponse({ id: storedPage.id });
    }
    throw new Error("Unexpected synthetic Notion request: " + method + " " + url.pathname);
  };
  t.after(() => { globalThis.fetch = originalFetch; });

  const original = {
    requestId: "stable-request-id",
    topicId: "topic-idempotency",
    baseRevision: 0,
    occurredAt: "2026-11-29T11:30:00.000Z",
    device: "Laptop",
    state: {
      title: "Synthetic topic",
      map: "Synthetic map",
      lightLevel: 2,
      forgetCount: 1,
      learned: true,
      status: "Đang học",
      payload: { history: ["first write"], futureField: { preserved: true } }
    }
  };

  const send = input => worker.fetch(new Request("https://worker.test/v1/state", {
    method: "POST",
    headers: {
      origin: ORIGIN,
      authorization: "Bearer " + token,
      "content-type": "application/json"
    },
    body: JSON.stringify(input)
  }), env);

  const first = await send(original);
  assert.equal(first.status, 200);
  assert.equal(writes, 1);

  const alteredRequests = [
    { ...original, state: { ...original.state, lightLevel: 3 } },
    { ...original, occurredAt: "2026-11-29T11:31:00.000Z" },
    { ...original, device: "iPhone" },
    { ...original, state: { ...original.state, payload: { history: ["different content"] } } }
  ];

  for (const altered of alteredRequests) {
    const response = await send(altered);
    assert.equal(response.status, 409);
    const body = await response.json();
    assert.equal(body.error, "request_id_conflict");
  }
  assert.equal(writes, 1);
});
