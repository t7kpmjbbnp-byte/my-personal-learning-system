import test from "node:test";
import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";
import { runInNewContext } from "node:vm";

const html = await readFile(new URL("../../03_KNOWLEDGE_GRAPH/universe.html", import.meta.url), "utf8");
const eventScopeSource = await readFile(new URL("../../03_KNOWLEDGE_GRAPH/event-scope.js", import.meta.url), "utf8");

test("universe app uses the owner login endpoint and signed session", () => {
  assert.match(html, /id="cloudSyncCheck"/);
  assert.ok(html.includes('const SYNC_API="https://sach-troi-sync.h4grph4ms2.workers.dev"'));
  assert.ok(html.includes('fetch(SYNC_API+"/auth/login"'));
  assert.match(html, /localStorage\.setItem\("sach_troi_session"/);
  assert.match(html, /Authorization:"Bearer "\+syncAccessToken/);
});

test("session token is persisted separately from learning progress and removed on sign-out", () => {
  assert.match(html, /localStorage\.getItem\("sach_troi_session"\)/);
  assert.match(html, /localStorage\.removeItem\("sach_troi_session"\)/);
  assert.match(html, /localStorage\.setItem\("sach_troi_session",syncAccessToken\)/);
  assert.doesNotMatch(html, /APP_ACCESS_TOKEN/);
});

test("login check remains read-only; writes happen only through the explicit sync action", () => {
  const start = html.indexOf("async function checkCloudState()");
  const end = html.indexOf("function validState(v)", start);
  assert.ok(start >= 0 && end > start, "cloud login/read check exists");
  const section = html.slice(start, end);
  assert.match(section, /method:"GET"/);
  assert.ok(!section.includes('"/v1/events"'));
  assert.doesNotMatch(section, /localStorage\.(?:setItem|removeItem)\((?!"sach_troi_session")/);
});


test("explicit sync action pages cloud snapshots, backs up locally, and preserves conflicts", () => {
  assert.match(html, /id="cloudSyncRun"/);
  assert.match(html, /async function getCloudStates\(\)/);
  assert.match(html, /\/v1\/states/);
  assert.match(html, /function backupLocalStateForSync\(\)/);
  assert.match(html, /async function syncCloudProgress\(\)/);
  const syncStart = html.indexOf("async function syncCloudProgress()");
  const firstAwait = html.indexOf("await getCloudStates()", syncStart);
  const backupCall = html.indexOf("backupLocalStateForSync()", syncStart);
  assert.ok(backupCall > syncStart && backupCall < firstAwait, "backup completes before any cloud read/write");
  assert.ok(html.includes('fetch(SYNC_API+"/v1/events",{method:"POST"'));
  assert.match(html, /SYNC_QUEUE_KEY/);
  assert.match(html, /Xung đột revision/);
  assert.match(html, /conflictLabels=conflicts\.map/);
  assert.match(html, /conflictSummary/);
  assert.match(html, /chưa bị ghi đè/);
  assert.match(html, /downloadProgressBackup\(true\)/);
});

test("record comparison ignores object key order but preserves array order", () => {
  const start = html.indexOf("function stableJson(value){");
  const end = html.indexOf("// Single-owner login", start);
  assert.ok(start >= 0 && end > start, "stable JSON helper exists");
  const stableJson = runInNewContext("(" + html.slice(start, end).trim() + ")");
  assert.equal(stableJson({ a: 1, b: { y: 2, x: 3 } }), stableJson({ b: { x: 3, y: 2 }, a: 1 }));
  assert.notEqual(stableJson([1, 2]), stableJson([2, 1]));
});


test("new learning activity events are appended individually to the Notion event log", () => {
  assert.match(html, /ACTIVITY_QUEUE_KEY="sach_troi_activity_queue_v1"/);
  assert.match(html, /async function getCloudActivityEvents\(topicId\)/);
  assert.match(html, /\/v1\/events"\+query/);
  assert.match(html, /async function syncTopicActivityEvents\(topicId,record,meta\)/);
  assert.match(html, /eventId:event\.eventId/);
  assert.match(html, /baseRevision:Number\(meta\.revisions\[topicId\]\)\|\|0/);
  assert.match(html, /payload:\{appEvent:scopedEvent\}/);
  assert.match(html, /globalThis\.SachTroiEventScope\.normalizeEvent\(event\)/);
  assert.match(html, /writeSyncJson\(ACTIVITY_QUEUE_KEY,queue\)/);
  assert.match(html, /orphanedPending&&!events\.some/);
  assert.match(html, /await syncTopicActivityEvents\(id,state\.topics\[id\],meta\)/);
});

test("activity types map only to existing Notion select options", () => {
  const start = html.indexOf("function notionActivityType(event){");
  const end = html.indexOf("async function submitActivityEvent", start);
  assert.ok(start >= 0 && end > start, "Notion activity type mapper exists");
  const mapper = runInNewContext("(" + html.slice(start, end).trim() + ")");
  assert.equal(mapper("study"), "Học");
  assert.equal(mapper("assessment"), "Đánh giá đạt");
  assert.equal(mapper("recall"), "Ôn nhớ tốt");
  assert.equal(mapper("needs_review"), "Điều chỉnh cấp");
  assert.equal(mapper("forget"), "Quên");
  assert.equal(mapper({ type: "satellite_assessment", details: { result: "passed" } }), "Đánh giá đạt");
  assert.equal(mapper({ type: "satellite_assessment", details: { result: "not_passed" } }), "Điều chỉnh cấp");
  assert.equal(mapper("unknown"), "Điều chỉnh cấp");
});

test("activity sync refuses duplicate event IDs in local history or the cloud log", () => {
  const start = html.indexOf("function assertUniqueEventIds(");
  const end = html.indexOf("async function syncTopicActivityEvents", start);
  assert.ok(start >= 0 && end > start, "event ID integrity guard exists");
  const guard = runInNewContext("(" + html.slice(start, end).trim() + ")");
  assert.deepEqual(Array.from(guard([
    { eventId: "event-a" },
    { eventId: "event-b" }
  ], "local history")), ["event-a", "event-b"]);
  assert.throws(
    () => guard([{ eventId: "same" }, { eventId: "same" }], "local history"),
    /eventId trùng/
  );
  assert.throws(
    () => guard([{ eventId: "same" }, { eventId: "same" }], "cloud log", true),
    /eventId trùng/
  );
  assert.throws(
    () => guard([{ eventId: "" }], "cloud log", true),
    /thiếu eventId/
  );
});

test("activity queue survives interruption between sequential events and resumes with the same request", async () => {
  const start = html.indexOf("function readSyncJson(key,fallback)");
  const end = html.indexOf("function topicDescriptor(id)", start);
  assert.ok(start >= 0 && end > start, "activity queue helpers exist");
  const source = html.slice(start, end);
  const storage = new Map();
  const requests = [];
  let failSecond = true;
  const sandbox = {
    localStorage: {
      getItem(key) { return storage.has(key) ? storage.get(key) : null; },
      setItem(key, value) { storage.set(key, String(value)); }
    },
    SYNC_META_KEY: "meta",
    ACTIVITY_QUEUE_KEY: "activity",
    DEVICE_KEY: "device",
    SYNC_API: "https://sync.test",
    crypto: { randomUUID: () => "test-device" },
    syncAccessToken: "test-session",
    deviceId: () => "test-device",
    topicDescriptor: () => ({ title: "Synthetic topic", map: "Test" }),
    getCloudActivityEvents: async () => requests.length >= 2 ? [{ eventId: "evt-1" }] : [],
    fetch: async (_url, options) => {
      if (!options) return { status: 200, ok: true, json: async () => ({ events: requests.length >= 2 ? [{ eventId: "evt-1" }] : [], hasMore: false }) };
      const body = JSON.parse(options.body);
      requests.push(body);
      if (body.eventId === "evt-2" && failSecond) throw new Error("synthetic offline interruption");
      return { status: 200, ok: true, json: async () => ({ revision: body.eventId === "evt-1" ? 1 : 2 }) };
    }
  };
  const helpers = source + "\nthis.runQueue = syncTopicActivityEvents;";
  runInNewContext(eventScopeSource + "\n" + helpers, sandbox);
  sandbox.getCloudActivityEvents = async () => requests.length >= 2 ? [{ eventId: "evt-1" }] : [];
  sandbox.deviceId = () => "test-device";
  const meta = { revisions: {} };
  const record = { level: 2, events: [
    { eventId: "evt-1", type: "study", occurredAt: "2026-11-29T10:00:00.000Z" },
    { eventId: "evt-2", type: "recall", occurredAt: "2026-11-29T10:01:00.000Z" }
  ] };
  await assert.rejects(sandbox.runQueue("topic-1", record, meta), /synthetic offline interruption/);
  assert.equal(meta.revisions["topic-1"], 1);
  const queuedAfterInterruption = JSON.parse(storage.get("activity"));
  assert.equal(queuedAfterInterruption["topic-1"].eventId, "evt-2");
  const exactPendingBody = structuredClone(queuedAfterInterruption["topic-1"].body);
  failSecond = false;
  await sandbox.runQueue("topic-1", record, meta);
  assert.deepEqual(requests.map(item => item.eventId), ["evt-1", "evt-2", "evt-2"]);
  assert.deepEqual(requests[2], exactPendingBody);
  assert.equal(meta.revisions["topic-1"], 2);
  assert.deepEqual(JSON.parse(storage.get("activity")), {});
});

test("activity queue is not deleted when acknowledged revision cannot be persisted", async () => {
  const start = html.indexOf("function readSyncJson(key,fallback)");
  const end = html.indexOf("function topicDescriptor(id)", start);
  assert.ok(start >= 0 && end > start, "activity queue helpers exist");
  const storage = new Map();
  let rejectMetaWrite = true;
  let calls = 0;
  const sandbox = {
    localStorage: {
      getItem(key) { return storage.has(key) ? storage.get(key) : null; },
      setItem(key, value) {
        if (key === "meta" && rejectMetaWrite) throw new Error("synthetic quota error");
        storage.set(key, String(value));
      }
    },
    SYNC_META_KEY: "meta",
    ACTIVITY_QUEUE_KEY: "activity",
    DEVICE_KEY: "device",
    SYNC_API: "https://sync.test",
    crypto: { randomUUID: () => "test-device" },
    syncAccessToken: "test-session",
    deviceId: () => "test-device",
    topicDescriptor: () => ({ title: "Synthetic topic", map: "Test" }),
    getCloudActivityEvents: async () => [],
    fetch: async (_url, options) => {
      if (!options) return { status: 200, ok: true, json: async () => ({ events: [], hasMore: false }) };
      calls++;
      const body = JSON.parse(options.body);
      return { status: 200, ok: true, json: async () => ({ revision: 7 }) };
    }
  };
  const source = html.slice(start, end);
  runInNewContext(eventScopeSource + "\n" + source + "\nthis.runQueue = syncTopicActivityEvents;", sandbox);
  sandbox.getCloudActivityEvents = async () => [];
  sandbox.deviceId = () => "test-device";
  const meta = { revisions: {} };
  const record = { level: 1, events: [{ eventId: "evt-durable", type: "study", occurredAt: "2026-11-29T10:00:00.000Z" }] };
  await assert.rejects(sandbox.runQueue("topic-2", record, meta), /synthetic quota error/);
  assert.equal(JSON.parse(storage.get("activity"))["topic-2"].eventId, "evt-durable");
  rejectMetaWrite = false;
  await sandbox.runQueue("topic-2", record, meta);
  assert.equal(calls, 2, "retry sends the same idempotent event");
  assert.equal(meta.revisions["topic-2"], 7);
  assert.deepEqual(JSON.parse(storage.get("activity")), {});
});

test("cloud Event Log is hydrated into local history and satellite progress", () => {
  assert.match(html, /async function hydrateCloudTopic\(topicId\)/);
  assert.match(html, /getCloudActivityEvents\(topicId\)/);
  assert.match(html, /SachTroiEventScope\.restoreCloudEvent\(\{\.\.\.row,payload\},topicId\)/);
  assert.match(html, /row\.payloadValid===false/);
  assert.match(html, /current\.events=\[\.\.\.byId\.values\(\)\]/);
  assert.match(html, /hydrateCloudTopic\(id\)/);
  assert.match(html, /await hydrateCloudTopic\(activeTopic\)/);
  assert.match(html, /Đánh giá .*score/);
  assert.match(html, /remoteLessons\.map/);
  assert.match(html, /localLessons\.filter\(item=>!remoteIds\.has/);
  assert.match(html, /cloudIsAuthoritative=!pendingActivity&&!pendingSnapshot/);
  assert.match(html, /localEvents\.every\(event=>event\?\.eventId&&cloudEventIds\.has\(event\.eventId\)\)/);
  assert.match(html, /renderMap\(\);if\(typeof mapScene!==\"undefined\"&&mapScene===\"galaxy\"&&activeGalaxy===topicId\.split\(\"\.\"\)\[0\]\)/);
  assert.match(eventScopeSource, /eventId: source\.eventId \|\| appEvent\.eventId/);
});


test("conflict review exposes both snapshots and a read-only export without a winner action", () => {
  assert.match(html, /id="cloudConflictReview"/);
  assert.match(html, /function renderCloudConflictReview\(\)/);
  assert.match(html, /localRecord:state\.topics\[id\]\?\?null/);
  assert.match(html, /cloudRecord:remote\?\.payload\?\.appRecord\?\?null/);
  assert.match(html, /Xuất gói đối chiếu \(cả hai bản gốc\)/);
  assert.match(html, /Chế độ chỉ đọc/);
  assert.doesNotMatch(html, /cloudConflictReview[\s\S]{0,800}winner|resolveConflictAndWrite/i);
});

test("conflict diff reports nested changed fields and preserves array values as a whole", () => {
  const start = html.indexOf("function collectConflictDiff(");
  const end = html.indexOf("function renderCloudConflictReview()", start);
  assert.ok(start >= 0 && end > start, "conflict diff helper exists");
  const stableStart = html.indexOf("function stableJson(value){");
  const stableEnd = html.indexOf("// Single-owner login", stableStart);
  const stable = html.slice(stableStart, stableEnd).trim();
  const helper = html.slice(start, end).trim();
  const collect = runInNewContext("(()=>{" + stable + "\n" + helper + "\nreturn collectConflictDiff;})()");
  const diffs = collect(
    { level: 2, assessments: [{ score: 3 }], extra: true },
    { level: 3, assessments: [{ score: 4 }], cloudOnly: "kept" }
  );
  assert.deepEqual(Array.from(diffs, item => item.path), ["assessments", "cloudOnly", "extra", "level"]);
  assert.equal(diffs.find(item => item.path === "level").local, 2);
  assert.equal(diffs.find(item => item.path === "level").cloud, 3);
});


test("Cloud hydration applies verified downward corrections but protects unsynced local progress", async () => {
  const start = html.indexOf("const hydratedTopicRevisions=new Map();");
  const end = html.indexOf("async function getCloudActivityEvents(topicId){", start);
  assert.ok(start >= 0 && end > start, "cloud hydration function exists");
  const source = html.slice(start, end) + "\nthis.runHydrate = hydrateCloudTopic;";

  async function runCase({ localEventId, cloudEvents, pending, automaticPending = false, localLevel = 5, localCompleted = true, remoteLevel = 3, remoteCompleted = false, interleave }) {
    const remoteRecord = {
      level: 0, studied: false, forgets: 0, history: ["remote correction"],
      lessons: [{ id: "sat-1", progress: { level: remoteLevel, completed: remoteCompleted, history: [{ eventId: "remote-assessment", to: remoteLevel }] } }, { id: "cloud-only", progress: { level: 1, completed: false } }]
    };
    const localRecord = {
      level: 1, studied: true, forgets: 0, history: ["local old history"],
      events: localEventId ? [{ eventId: localEventId }] : [],
      lessons: [{ id: "sat-1", progress: { level: localLevel, completed: localCompleted, history: [{ eventId: "local-assessment", to: localLevel }] } }]
    };
    let saves = 0, mapRenders = 0, motherSystemRefreshes = 0, panelRenders = 0;
    let acknowledgedRevision = 0;
    let inFlight = false;
    let releaseEvents;
    let reads = 0;
    const eventsResponse = interleave ? new Promise(resolve => { releaseEvents = resolve; }) : cloudEvents;
    const sandbox = {
      syncAccessToken: "session",
      SYNC_API: "https://sync.test",
      ACTIVITY_QUEUE_KEY: "activity",
      SYNC_QUEUE_KEY: "snapshot",
      SYNC_META_KEY: "meta",
      state: { topics: { topic: localRecord } },
      activeTopic: "topic",
      mapScene: "galaxy",
      activeGalaxy: "topic",
      readAutomaticActivity: () => automaticPending || inFlight ? [{}] : [],
      disposeMotherSystem3D: () => { motherSystemRefreshes++; },
      showMotherSystem3D: () => { motherSystemRefreshes++; },
      rec: () => localRecord,
      stableJson: function stable(value) { if (Array.isArray(value)) return "[" + value.map(stable).join(",") + "]"; if (value && typeof value === "object") return "{" + Object.keys(value).sort().map(key => JSON.stringify(key) + ":" + stable(value[key])).join(",") + "}"; return JSON.stringify(value); },
      readSyncJson: key => {
        if (key === "meta") return { revisions: { topic: acknowledgedRevision } };
        return key === "activity" && pending ? { topic: { eventId: "pending" } } : {};
      },
      getCloudActivityEvents: async () => reads === 1 ? eventsResponse : cloudEvents,
      SachTroiEventScope: { restoreCloudEvent: row => row },
      fetch: async () => {
        const newer = ++reads === 2 && interleave?.newerSnapshot;
        const appRecord = newer ? { ...remoteRecord, level: 2 } : remoteRecord;
        return { status: 200, ok: true, json: async () => ({ state: { payloadValid: true, revision: newer ? 10 : 9, payload: { appRecord } } }) };
      },
      save: () => { saves++; },
      renderMap: () => { mapRenders++; },
      renderPlanetPanel: () => { panelRenders++; },
      renderDetail: () => {},
      initPlanet3D: () => {},
      levelColor: () => "#fff",
      satelliteBrightness: () => 60,
      $: () => ({ classList: { contains: () => false } })
    };
    runInNewContext(source, sandbox);
    const hydration = sandbox.runHydrate("topic");
    if (interleave) {
      inFlight = true;
      localRecord.level = interleave.level;
      localRecord.lessons[0].progress.level = interleave.level;
      localRecord.events.push({ eventId: "late-event" });
      acknowledgedRevision = interleave.ack;
      inFlight = false;
      sandbox.activeTopic = "another-topic";
      if (interleave.newerSnapshot) await sandbox.runHydrate("topic");
      releaseEvents(cloudEvents);
    }
    await hydration;
    if (interleave) {
      const whileAway = panelRenders;
      sandbox.activeTopic = "topic";
      await sandbox.runHydrate("topic");
      assert.equal(whileAway, 0, "an old request cannot render over the newly selected topic");
    }
    return { localRecord, saves, mapRenders, motherSystemRefreshes };
  }

  for (const interleave of [{ level: 3, ack: 10, baseRevision: 8 }, { level: 2, ack: 0, baseRevision: 9 }]) {
    const stale = await runCase({
      cloudEvents: [{ eventId: "late-event", payload: { baseRevision: interleave.baseRevision } }],
      interleave,
      remoteLevel: 4
    });
    assert.equal(stale.localRecord.level, interleave.level, "stale snapshot must preserve the local level");
    assert.equal(stale.localRecord.lessons[0].progress.level, interleave.level, "stale snapshot must preserve satellite progress");
    assert.deepEqual(Array.from(stale.localRecord.events, e => e.eventId), ["late-event"]);
  }

  const overlapped = await runCase({
    cloudEvents: [{ eventId: "late-event", payload: { baseRevision: 8 } }],
    interleave: { level: 3, ack: 0, newerSnapshot: true }
  });
  assert.equal(overlapped.localRecord.level, 2, "revision 10 can lower progress and cannot be overwritten by revision 9");

  const automaticQueuedLocal = await runCase({ cloudEvents: [], automaticPending: true });
  assert.equal(automaticQueuedLocal.localRecord.lessons.length, 1, "hydration leaves the queued snapshot intact");
  assert.equal(automaticQueuedLocal.saves, 0);

  const corrected = await runCase({
    localEventId: "already-synced",
    cloudEvents: [{ eventId: "already-synced" }],
    pending: false
  });
  assert.equal(corrected.localRecord.level, 0, "Cloud correction can lower the parent level");
  assert.equal(corrected.localRecord.studied, false);
  assert.equal(corrected.localRecord.lessons[0].progress.level, 3, "Cloud correction can lower satellite mastery");
  assert.equal(corrected.localRecord.lessons[0].progress.completed, false);
  assert.equal(corrected.localRecord.history.includes("local old history"), true);
  assert.equal(corrected.localRecord.history.includes("remote correction"), true);
  assert.ok(corrected.saves > 0 && corrected.mapRenders > 0, "the map redraws after hydration");
  assert.equal(corrected.motherSystemRefreshes, 2, "the active 3D mother-planet system is rebuilt after hydration");

  const protectedLocal = await runCase({
    localEventId: "not-yet-synced",
    cloudEvents: [],
    pending: false
  });
  assert.equal(protectedLocal.localRecord.level, 1, "unsynced local parent progress is not overwritten");
  assert.equal(protectedLocal.localRecord.lessons[0].progress.level, 5);

  for (const pending of [false, true]) {
    const downgraded = await runCase({
      localEventId: pending ? "already-synced" : "local-downgrade",
      cloudEvents: pending ? [{ eventId: "already-synced" }] : [],
      pending, localLevel: 2, localCompleted: false, remoteLevel: 4, remoteCompleted: true
    });
    const progress = downgraded.localRecord.lessons[0].progress;
    assert.equal(progress.level, 2, "old Cloud state must not undo a pending 4 → 2 downgrade");
    assert.equal(progress.completed, false, "old completion must not be restored");
    assert.deepEqual(Array.from(progress.history, item => [item.eventId, item.to]),
      [["remote-assessment", 4], ["local-assessment", 2]]);
    assert.equal(downgraded.localRecord.lessons[1].id, "cloud-only", "unseen remote lessons still load");
  }

  const queuedLocal = await runCase({
    localEventId: "already-synced",
    cloudEvents: [{ eventId: "already-synced" }],
    pending: true
  });
  assert.equal(queuedLocal.localRecord.level, 1, "a queued write blocks authoritative hydration");
  assert.equal(queuedLocal.localRecord.lessons[0].progress.level, 5);
});
