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
  env.SYNC_WRITE_COORDINATOR = { idFromName: () => "global", get: () => ({ fetch: request => coordinator.fetch(request) }) };
  return env;
}

function notionResponse(data) {
  return new Response(JSON.stringify(data), { status: 200, headers: { "content-type": "application/json" } });
}

function duplicateTopicRows() {
  return ["state-page-1", "state-page-2"].map((id, index) => ({
    id,
    properties: {
      "Topic ID": { title: [{ plain_text: "duplicate-topic" }] },
      "Tên chủ đề": { rich_text: [{ plain_text: "Synthetic duplicate " + index }] },
      "Bản đồ": { rich_text: [{ plain_text: "Test only" }] },
      "Cấp ánh sáng": { number: index },
      "Số lần quên": { number: 0 },
      "Đã học": { checkbox: false },
      "Trạng thái": { select: { name: "Đang học" } },
      "Cập nhật lúc": { date: { start: "2026-11-29T10:00:00.000Z" } },
      "Thiết bị cập nhật": { rich_text: [{ plain_text: "Synthetic test" }] },
      "Revision": { number: index + 1 },
      "Schema version": { number: 1 },
      "Payload JSON": { rich_text: [{ plain_text: "{}" }] }
    }
  }));
}

test("ambiguous Topic State IDs block reads and both write paths without mutating data", async t => {
  const env = makeEnv();
  const token = await createSessionToken(SECRET);
  let writes = 0;
  const originalFetch = globalThis.fetch;
  globalThis.fetch = async request => {
    const url = new URL(request.url || request);
    if (url.pathname.endsWith("/event-source/query")) return notionResponse({ results: [], has_more: false });
    if (url.pathname.endsWith("/state-source/query")) {
      return notionResponse({ results: duplicateTopicRows(), has_more: false });
    }
    if (url.pathname === "/v1/pages" || url.pathname.startsWith("/v1/pages/")) {
      writes++;
      return notionResponse({ id: "unexpected-write" });
    }
    throw new Error("Unexpected synthetic Notion request: " + url.pathname);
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

  const read = await send("/v1/state?topicId=duplicate-topic");
  assert.equal(read.status, 409);
  assert.deepEqual(await read.json(), { error: "topic_id_not_unique" });

  const snapshotWrite = await send("/v1/state", {
    requestId: "synthetic-snapshot-op",
    topicId: "duplicate-topic",
    baseRevision: 2,
    occurredAt: "2026-11-29T10:05:00.000Z",
    device: "Synthetic test",
    state: {
      title: "Synthetic topic",
      map: "Test only",
      lightLevel: 3,
      forgetCount: 0,
      learned: true,
      status: "Đang học",
      payload: {}
    }
  });
  assert.equal(snapshotWrite.status, 409);
  assert.deepEqual(await snapshotWrite.json(), { error: "topic_id_not_unique" });

  const eventWrite = await send("/v1/events", {
    eventId: "synthetic-event",
    topicId: "duplicate-topic",
    type: "Học",
    occurredAt: "2026-11-29T10:06:00.000Z",
    baseRevision: 2,
    device: "Synthetic test",
    beforeLevel: 2,
    afterLevel: 3,
    evidence: "Synthetic fixture",
    state: {
      title: "Synthetic topic",
      map: "Test only",
      lightLevel: 3,
      forgetCount: 0,
      learned: true,
      status: "Đang học",
      payload: {}
    }
  });
  assert.equal(eventWrite.status, 409);
  assert.deepEqual(await eventWrite.json(), { error: "topic_id_not_unique" });
  assert.equal(writes, 0);
});
