import test from "node:test";
import assert from "node:assert/strict";
import worker, { createSessionToken, SyncWriteCoordinator } from "../src/index.js";

const SECRET = "test-session-signing-secret-with-at-least-32-characters";
const PASSWORD = "test-owner-password";
const STATE_SOURCE = "state-source";
const EVENT_SOURCE = "event-source";
const ORIGIN = "https://t7kpmjbbnp-byte.github.io";

function makeEnv() {
  const env = {
    APP_ORIGIN: ORIGIN,
    NOTION_TOKEN: "not-a-real-token",
    OWNER_LOGIN_PASSWORD: PASSWORD,
    SESSION_SIGNING_SECRET: SECRET,
    TOPIC_STATE_SOURCE_ID: STATE_SOURCE,
    EVENT_LOG_SOURCE_ID: EVENT_SOURCE
  };
  const coordinator = new SyncWriteCoordinator({}, env);
  const stub = { fetch: request => coordinator.fetch(request) };
  env.SYNC_WRITE_COORDINATOR = { idFromName: () => "global", get: () => stub };
  return env;
}

function mockFetch(t, handler) {
  const original = globalThis.fetch;
  globalThis.fetch = handler;
  t.after(() => { globalThis.fetch = original; });
}

function notionResponse(data, status = 200) {
  return new Response(JSON.stringify(data), {
    status,
    headers: { "content-type": "application/json" }
  });
}

test("owner login issues a session that can read the Notion snapshot API", async t => {
  const env = makeEnv();
  let notionCalls = 0;
  mockFetch(t, async urlOrRequest => {
    notionCalls++;
    const url = new URL(urlOrRequest.url || urlOrRequest);
    assert.equal(url.hostname, "api.notion.com");
    return notionResponse({ results: [{
      id: "page-1",
      properties: {
        "Topic ID": { title: [{ plain_text: "topic-a" }] },
        "Tên chủ đề": { rich_text: [{ plain_text: "Chủ đề A" }] },
        "Bản đồ": { rich_text: [{ plain_text: "Nhóm A" }] },
        "Cấp ánh sáng": { number: 2 },
        "Số lần quên": { number: 1 },
        "Đã học": { checkbox: true },
        "Trạng thái": { select: { name: "Đang học" } },
        "Cập nhật lúc": { date: { start: "2026-11-29T06:00:00.000Z" } },
        "Thiết bị cập nhật": { rich_text: [{ plain_text: "iPhone" }] },
        "Revision": { number: 3 },
        "Schema version": { number: 1 },
        "Payload JSON": { rich_text: [{ plain_text: '{"appRecord":{"level":2}}' }] }
      }
    }] });
  });

  const login = await worker.fetch(new Request("https://worker.test/auth/login", {
    method: "POST",
    headers: { origin: ORIGIN, "content-type": "application/json" },
    body: JSON.stringify({ password: PASSWORD })
  }), env);
  assert.equal(login.status, 200);
  assert.equal(login.headers.get("cache-control"), "no-store");
  const loginBody = await login.json();
  assert.equal(loginBody.tokenType, "Bearer");
  assert.equal(loginBody.expiresIn, 365 * 24 * 60 * 60);
  assert.ok(loginBody.token);

  const response = await worker.fetch(new Request(
    "https://worker.test/v1/state?topicId=topic-a",
    { headers: { origin: ORIGIN, authorization: "Bearer " + loginBody.token } }
  ), env);
  assert.equal(response.status, 200);
  assert.equal(response.headers.get("cache-control"), "no-store");
  const body = await response.json();
  assert.equal(body.state.topicId, "topic-a");
  assert.equal(body.state.revision, 3);
  assert.deepEqual(body.state.payload, { appRecord: { level: 2 } });
  assert.equal(notionCalls, 1);
});

test("login rejects a wrong password and protected reads reject missing sessions", async t => {
  const env = makeEnv();
  let notionCalls = 0;
  mockFetch(t, async () => { notionCalls++; return notionResponse({ results: [] }); });

  const login = await worker.fetch(new Request("https://worker.test/auth/login", {
    method: "POST",
    headers: { origin: ORIGIN, "content-type": "application/json" },
    body: JSON.stringify({ password: "wrong-password" })
  }), env);
  assert.equal(login.status, 401);
  assert.equal(login.headers.get("cache-control"), "no-store");

  const protectedResponse = await worker.fetch(new Request(
    "https://worker.test/v1/states",
    { headers: { origin: ORIGIN } }
  ), env);
  assert.equal(protectedResponse.status, 401);
  assert.equal(protectedResponse.headers.get("cache-control"), "no-store");
  assert.equal(notionCalls, 0);
});

test("event write appends the event and advances the Notion snapshot revision", async t => {
  const env = makeEnv();
  const writes = [];
  const originalFetch = globalThis.fetch;
  globalThis.fetch = async (request, init = {}) => {
    const url = new URL(request.url || request);
    const method = init.method || request.method || "GET";
    if (method === "POST" && url.pathname.endsWith("/query")) {
      return notionResponse({ results: [], has_more: false });
    }
    if (method === "POST" && url.pathname === "/v1/pages") {
      writes.push(JSON.parse(init.body));
      return notionResponse({ id: "created-page" });
    }
    return notionResponse({ id: "created-page" });
  };
  t.after(() => { globalThis.fetch = originalFetch; });

  const token = await createSessionToken(SECRET);
  const input = {
    eventId: "event-1",
    topicId: "topic-a",
    type: "Học",
    occurredAt: "2026-11-29T06:00:00.000Z",
    baseRevision: 0,
    device: "Laptop",
    beforeLevel: 0,
    afterLevel: 1,
    evidence: "Kiểm thử tích hợp giả lập",
    appVersion: "1",
    payload: { appEvent: {
      schemaVersion: 2, scope: "lesson", lessonId: "lesson-1",
      topicLevelBefore: 0, topicLevelAfter: 0, lessonLevelBefore: 1, lessonLevelAfter: 2
    } },
    state: {
      title: "Chủ đề A",
      map: "Nhóm A",
      lightLevel: 1,
      forgetCount: 0,
      learned: true,
      status: "Đang học",
      payload: { appRecord: { level: 1, studied: true } }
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

  assert.equal(response.status, 200);
  assert.deepEqual(await response.json(), { ok: true, eventId: "event-1", revision: 1 });
  assert.equal(writes.length, 2);
  const eventRow = writes.find(write => write.parent.data_source_id === EVENT_SOURCE);
  assert.ok(eventRow, "Worker must append an Event Log row");
  const persisted = JSON.parse(eventRow.properties["Payload JSON"].rich_text.map(item => item.text.content).join(""));
  assert.deepEqual(persisted.userPayload.appEvent, input.payload.appEvent);
});


test("snapshot-only sync writes Topic State without appending an Event Log row", async t => {
  const env = makeEnv();
  const writes = [];
  const originalFetch = globalThis.fetch;
  globalThis.fetch = async (request, init = {}) => {
    const url = new URL(request.url || request);
    const method = init.method || request.method || "GET";
    if (method === "POST" && url.pathname.endsWith("/query")) {
      return notionResponse({ results: [], has_more: false });
    }
    if (method === "POST" && url.pathname === "/v1/pages") {
      writes.push(JSON.parse(init.body));
      return notionResponse({ id: "created-snapshot" });
    }
    return notionResponse({ id: "created-snapshot" });
  };
  t.after(() => { globalThis.fetch = originalFetch; });

  const token = await createSessionToken(SECRET);
  const input = {
    requestId: "snapshot-op-1",
    topicId: "topic-snapshot-only",
    baseRevision: 0,
    occurredAt: "2026-11-29T11:05:00.000Z",
    device: "Laptop",
    state: {
      title: "Chủ đề chỉ lưu snapshot",
      map: "Nhóm thử nghiệm",
      lightLevel: 0,
      forgetCount: 0,
      learned: false,
      status: "Đang học",
      payload: { appRecord: { level: 0, studied: false } }
    }
  };

  const response = await worker.fetch(new Request("https://worker.test/v1/state", {
    method: "POST",
    headers: {
      origin: ORIGIN,
      authorization: "Bearer " + token,
      "content-type": "application/json"
    },
    body: JSON.stringify(input)
  }), env);

  assert.equal(response.status, 200);
  assert.deepEqual(await response.json(), {
    ok: true,
    requestId: "snapshot-op-1",
    revision: 1
  });
  assert.equal(writes.length, 1);
  assert.equal(writes[0].parent.data_source_id, STATE_SOURCE);
  assert.equal(writes[0].properties["Topic ID"].title[0].text.content, "topic-snapshot-only");
  assert.equal(writes[0].properties["Payload JSON"].rich_text[0].text.content.includes("snapshot-op-1"), true);
});

test("owner login is rate-limited after five failed attempts per IP", async t => {
  const env = makeEnv();
  mockFetch(t, async () => notionResponse({ results: [] }));
  const statuses = [];
  for (let i = 0; i < 6; i++) {
    const response = await worker.fetch(new Request("https://worker.test/auth/login", {
      method: "POST",
      headers: {
        origin: ORIGIN,
        "content-type": "application/json",
        "cf-connecting-ip": "203.0.113.10"
      },
      body: JSON.stringify({ password: "wrong-password" })
    }), env);
    statuses.push(response.status);
    if (i === 5) assert.ok(Number(response.headers.get("retry-after")) > 0);
  }
  assert.deepEqual(statuses, [401, 401, 401, 401, 401, 429]);
});

test("login rate limits are isolated by client IP", async t => {
  const env = makeEnv();
  mockFetch(t, async () => notionResponse({ results: [] }));
  for (let i = 0; i < 5; i++) {
    await worker.fetch(new Request("https://worker.test/auth/login", {
      method: "POST",
      headers: {
        origin: ORIGIN,
        "content-type": "application/json",
        "cf-connecting-ip": "203.0.113.11"
      },
      body: JSON.stringify({ password: "wrong-password" })
    }), env);
  }
  const otherIp = await worker.fetch(new Request("https://worker.test/auth/login", {
    method: "POST",
    headers: {
      origin: ORIGIN,
      "content-type": "application/json",
      "cf-connecting-ip": "203.0.113.12"
    },
    body: JSON.stringify({ password: "wrong-password" })
  }), env);
  assert.equal(otherIp.status, 401);
});


test("event history pagination forwards the Notion cursor and returns continuation metadata", async t => {
  const env = makeEnv();
  const token = await createSessionToken(SECRET);
  const requests = [];
  mockFetch(t, async (request, init = {}) => {
    const url = new URL(request.url || request);
    const method = init.method || request.method || "GET";
    const body = method === "POST" ? JSON.parse(init.body) : null;
    requests.push({ url: url.pathname, body });
    if (requests.length === 1) {
      return notionResponse({
        results: [{
          id: "event-page-1",
          properties: {
            "Event ID": { title: [{ plain_text: "event-1" }] },
            "Topic ID": { rich_text: [{ plain_text: "topic-a" }] },
            "Loại sự kiện": { select: { name: "Học" } },
            "Thời điểm": { date: { start: "2026-11-29T06:00:00.000Z" } },
            "Payload JSON": { rich_text: [{ plain_text: '{"level":1}' }] }
          }
        }],
        has_more: true,
        next_cursor: "cursor-page-2"
      });
    }
    return notionResponse({ results: [], has_more: false, next_cursor: null });
  });

  const first = await worker.fetch(new Request(
    "https://worker.test/v1/events?topicId=topic-a",
    { headers: { origin: ORIGIN, authorization: "Bearer " + token } }
  ), env);
  assert.equal(first.status, 200);
  assert.equal(first.headers.get("cache-control"), "no-store");
  const firstBody = await first.json();
  assert.equal(firstBody.events[0].eventId, "event-1");
  assert.deepEqual(firstBody.events[0].payload, { level: 1 });
  assert.equal(firstBody.hasMore, true);
  assert.equal(firstBody.nextCursor, "cursor-page-2");

  const second = await worker.fetch(new Request(
    "https://worker.test/v1/events?topicId=topic-a&cursor=cursor-page-2",
    { headers: { origin: ORIGIN, authorization: "Bearer " + token } }
  ), env);
  assert.equal(second.status, 200);
  const secondBody = await second.json();
  assert.equal(secondBody.hasMore, false);
  assert.equal(secondBody.nextCursor, null);
  assert.equal(requests.length, 2);
  assert.deepEqual(requests[1].body, {
    filter: { property: "Topic ID", rich_text: { equals: "topic-a" } },
    page_size: 100,
    start_cursor: "cursor-page-2"
  });
});

test("snapshot retries recover after a partial Notion failure, deduplicate, and reject stale revisions", async t => {
  const env = makeEnv();
  let storedPage = null;
  let pageWrites = 0;
  let failFirstWrite = true;
  mockFetch(t, async (request, init = {}) => {
    const url = new URL(request.url || request);
    const method = init.method || request.method || "GET";
    if (method === "POST" && url.pathname.endsWith("/query")) {
      return notionResponse({ results: storedPage ? [storedPage] : [], has_more: false });
    }
    if (method === "POST" && url.pathname === "/v1/pages") {
      pageWrites++;
      if (failFirstWrite) {
        failFirstWrite = false;
        return notionResponse({ message: "synthetic temporary Notion failure" }, 503);
      }
      const body = JSON.parse(init.body);
      storedPage = { id: "synthetic-snapshot-page", properties: body.properties };
      return notionResponse({ id: storedPage.id });
    }
    throw new Error("Unexpected synthetic Notion request: " + method + " " + url.pathname);
  });

  const token = await createSessionToken(SECRET);
  const input = {
    requestId: "snapshot-retry-recovery-1",
    topicId: "topic-retry-recovery",
    baseRevision: 0,
    occurredAt: "2026-11-29T11:30:00.000Z",
    device: "Synthetic test",
    state: {
      title: "Synthetic recovery topic",
      map: "Test only",
      lightLevel: 1,
      forgetCount: 0,
      learned: true,
      status: "Đang học",
      payload: { appRecord: { level: 1 } }
    }
  };
  const send = body => worker.fetch(new Request("https://worker.test/v1/state", {
    method: "POST",
    headers: {
      origin: ORIGIN,
      authorization: "Bearer " + token,
      "content-type": "application/json"
    },
    body: JSON.stringify(body)
  }), env);

  const failed = await send(input);
  assert.equal(failed.status, 503);
  assert.equal(storedPage, null);

  const recovered = await send(input);
  assert.equal(recovered.status, 200);
  assert.deepEqual(await recovered.json(), {
    ok: true,
    requestId: input.requestId,
    revision: 1
  });
  assert.equal(pageWrites, 2);

  const duplicate = await send(input);
  assert.equal(duplicate.status, 200);
  assert.deepEqual(await duplicate.json(), {
    ok: true,
    duplicate: true,
    requestId: input.requestId,
    revision: 1
  });
  assert.equal(pageWrites, 2);

  const stale = await send({ ...input, requestId: "stale-snapshot-request" });
  assert.equal(stale.status, 409);
  assert.equal((await stale.json()).error, "revision_conflict");
  assert.equal(pageWrites, 2);
});


test("registered device sessions can be listed and revoked by signing out", async t => {
  const env = makeEnv();
  mockFetch(t, async () => notionResponse({ results: [] }));
  const login = await worker.fetch(new Request("https://worker.test/auth/login", {
    method: "POST",
    headers: { origin: ORIGIN, "content-type": "application/json" },
    body: JSON.stringify({ password: PASSWORD, deviceId: "browser-profile-123456", deviceName: "Laptop Windows" })
  }), env);
  assert.equal(login.status, 200);
  const { token } = await login.json();
  const authHeaders = { origin: ORIGIN, authorization: "Bearer " + token };

  const listed = await worker.fetch(new Request("https://worker.test/auth/devices", { headers: authHeaders }), env);
  assert.equal(listed.status, 200);
  const inventory = await listed.json();
  assert.equal(inventory.devices.length, 1);
  assert.equal(inventory.devices[0].deviceId, "browser-profile-123456");
  assert.equal(inventory.devices[0].deviceName, "Laptop Windows");

  const logout = await worker.fetch(new Request("https://worker.test/auth/logout", {
    method: "POST", headers: authHeaders
  }), env);
  assert.equal(logout.status, 200);

  const protectedRead = await worker.fetch(new Request("https://worker.test/v1/states", {
    headers: authHeaders
  }), env);
  assert.equal(protectedRead.status, 401);
  assert.equal((await protectedRead.json()).error, "session_revoked");
});

test("one active device can remotely revoke another registered device session", async t => {
  const env = makeEnv();
  mockFetch(t, async () => notionResponse({ results: [] }));
  const signIn = async (deviceId, deviceName) => {
    const response = await worker.fetch(new Request("https://worker.test/auth/login", {
      method: "POST",
      headers: { origin: ORIGIN, "content-type": "application/json" },
      body: JSON.stringify({ password: PASSWORD, deviceId, deviceName })
    }), env);
    assert.equal(response.status, 200);
    return (await response.json()).token;
  };
  const laptopToken = await signIn("laptop-profile-123456", "Laptop");
  const phoneToken = await signIn("iphone-profile-123456", "iPhone");
  const list = await worker.fetch(new Request("https://worker.test/auth/devices", {
    headers: { origin: ORIGIN, authorization: "Bearer " + laptopToken }
  }), env);
  const devices = (await list.json()).devices;
  const phone = devices.find(item => item.deviceId === "iphone-profile-123456");
  assert.ok(phone);

  const revoked = await worker.fetch(new Request("https://worker.test/auth/devices/revoke", {
    method: "POST",
    headers: { origin: ORIGIN, authorization: "Bearer " + laptopToken, "content-type": "application/json" },
    body: JSON.stringify({ sid: phone.sid })
  }), env);
  assert.equal(revoked.status, 200);

  const phoneRead = await worker.fetch(new Request("https://worker.test/v1/states", {
    headers: { origin: ORIGIN, authorization: "Bearer " + phoneToken }
  }), env);
  assert.equal(phoneRead.status, 401);
  assert.equal((await phoneRead.json()).error, "session_revoked");
});
