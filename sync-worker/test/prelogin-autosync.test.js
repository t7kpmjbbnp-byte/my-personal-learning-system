import assert from "node:assert/strict";
import {readFileSync} from "node:fs";
import {test} from "node:test";
import {runInNewContext} from "node:vm";

const root = new URL("../../03_KNOWLEDGE_GRAPH/", import.meta.url);
const html = readFileSync(new URL("universe.html", root), "utf8");
const scope = readFileSync(new URL("event-scope.js", root), "utf8");
function part(start, end) {
  const first = html.indexOf(start);
  const last = html.indexOf(end, first);
  assert.ok(first >= 0 && last > first, start);
  return html.slice(first, last);
}

const source = [
  scope,
  part("const SYNC_META_KEY=", "async function syncCloudProgress("),
  part("function stableJson(", "let questionPractice="),
  part("function save(){", "function normalizeBackup("),
  part("function rec(id){", "function lessonCompletedForPriority("),
  part("function appendTopicEvent(", "function renderJourney("),
  part("async function recordSatelliteAssessment(", "function openSatellite("),
  `const pendingRuns = [];
   const originalRetry = retryAllPendingActivity;
   retryAllPendingActivity = trigger => {
     const run = originalRetry(trigger);
     pendingRuns.push(run);
     return run;
   };
   globalThis.app = {
     recordSatelliteAssessment, checkCloudState, retryAllPendingActivity, pendingRuns
   };`
].join("\n");

const topic = "fixture.topic";
const key = "fixture-progress";
const eventId = "fixture-event-001";
async function exercise(activeTopic, { loseAck = false, conflict = false } = {}) {
  const start = {version: 1, topics: {[topic]: {
    level: 1, studied: true, events: [],
    lessons: [{id: "fixture-lesson", title: "Fixture", progress: {level: 1, history: []}}]
  }}};
  const storage = new Map([[key, JSON.stringify(start)]]);
  const requests = [];
  const ledger = new Map();
  const bodies = [];
  let cloud = conflict ? {revision: 1, payload: {appRecord: {...start.topics[topic], level: 5}}} : null;
  const response = value => ({ok: true, status: 200, json: async () => structuredClone(value)});
  function boot(selected) {
    const elements = new Map([
      ["satelliteTaskTitle", {textContent: "Fixture task"}],
      ["satelliteEvidence", {value: "Synthetic evidence for isolated test only."}]
    ]);
    const nothing = () => {};
    const ctx = {
      KEY: key, BACKUP_PREFIX: "fixture-backup-", observedProgressRaw: storage.get(key),
      state: JSON.parse(storage.get(key)), activeTopic: selected, syncAccessToken: storage.get("sach_troi_session") || "",
      SYNC_API: "https://fixture.invalid", authDeviceId: "fixture", authDeviceName: "fixture",
      localStorage: {getItem: k => storage.get(k) ?? null, setItem: storage.set.bind(storage), removeItem: storage.delete.bind(storage)},
      window: {prompt: () => "fixture"}, prompt: () => "2",
      crypto: {randomUUID: () => eventId}, console, setStorageStatus: nothing,
      renderMap: nothing, renderDetail: nothing, renderReviewQueue: nothing, renderJourney: nothing,
      openSatellite: nothing, allTopics: () => [],
      $: id => {
        if (!elements.has(id)) elements.set(id, {classList: {contains: () => false}});
        return elements.get(id);
      },
      fetch: async (url, init) => {
        const path = new URL(url);
        assert.equal(path.host, "fixture.invalid");
        const method = init.method || "GET";
        requests.push([method, path.pathname]);
        if (path.pathname === "/auth/login") return response({token: "fixture-token"});
        if (path.pathname === "/v1/state") return response({state: cloud});
        assert.equal(path.pathname, "/v1/events");
        if (method === "GET") return response({events: [...ledger.values()]});
        const event = JSON.parse(init.body);
        bodies.push(init.body);
        if (ledger.has(event.eventId)) {
          assert.equal(init.body, bodies[0], "retry must reuse the exact POST body");
          return response({revision: 1});
        }
        ledger.set(event.eventId, event);
        cloud = {revision: 1, payload: event.state.payload};
        if (loseAck) throw new Error("fixture acknowledgement lost");
        return response({revision: 1});
      }
    };
    runInNewContext(source, ctx);
    return ctx.app;
  }
  await boot(topic).recordSatelliteAssessment(topic, 0, true);
  const before = JSON.parse(storage.get(key)).topics[topic];
  assert.equal(before.lessons[0].progress.level, 2);
  assert.deepEqual(before.events.map(event => event.eventId), [eventId]);
  assert.deepEqual(requests, []);
  assert.deepEqual(JSON.parse(storage.get("sach_troi_auto_activity_v1"))[topic][0].eventIds, [eventId]);
  assert.equal(JSON.parse(storage.get("sach_troi_activity_queue_v1") || "{}")[topic], undefined);

  const login = boot(activeTopic);
  await login.checkCloudState();
  assert.equal(storage.get("sach_troi_session"), "fixture-token");
  assert.equal(login.pendingRuns.length, 1);
  await login.pendingRuns[0];
  assert.deepEqual(requests[0], ["POST", "/auth/login"]);
  assert.ok(requests.some(([method, path]) => method === "GET" && path === "/v1/state"));
  const afterLogin = JSON.parse(storage.get(key)).topics[topic];
  const restarted = boot(activeTopic);
  await restarted.retryAllPendingActivity("startup");
  await restarted.retryAllPendingActivity("network-online");
  return {
    before, afterLogin, afterRetry: JSON.parse(storage.get(key)).topics[topic],
    posts: requests.filter(([method, path]) => method === "POST" && path === "/v1/events").length,
    eventIds: [...ledger.keys()],
    queued: Boolean(JSON.parse(storage.get("sach_troi_auto_activity_v1") || "{}")[topic])
  };
}

for (const [label, selected] of [["topic open", topic], ["no topic open", null]]) {
  test(`pre-login event is preserved and sent once (${label})`, async () => {
    const result = await exercise(selected);
    assert.deepEqual(result.afterLogin, result.before);
    assert.deepEqual(result.afterRetry, result.before);
    assert.deepEqual(result.eventIds, [eventId]);
    assert.equal(result.posts, 1);
    assert.equal(result.queued, false);
  });
}

test("lost acknowledgement after login retries the exact event without a duplicate", async () => {
  const result = await exercise(topic, {loseAck: true});
  assert.deepEqual(result.afterRetry, result.before);
  assert.deepEqual(result.eventIds, [eventId]);
  assert.equal(result.posts, 2);
  assert.equal(result.queued, false);
});

test("a conflicting Cloud snapshot leaves the pre-login event safely queued", async () => {
  const result = await exercise(topic, {conflict: true});
  assert.deepEqual(result.afterRetry, result.before);
  assert.deepEqual(result.eventIds, []);
  assert.equal(result.posts, 0);
  assert.equal(result.queued, true);
});
