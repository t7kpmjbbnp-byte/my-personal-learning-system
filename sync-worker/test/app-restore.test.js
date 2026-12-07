import test from "node:test";
import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";
import { runInNewContext } from "node:vm";

const app = await readFile(
  new URL("../../03_KNOWLEDGE_GRAPH/universe.html", import.meta.url),
  "utf8"
);

function loadNormalizer() {
  const start = app.indexOf("function validState(v)");
  const end = app.indexOf("function topicId(", start);
  assert.ok(start >= 0 && end > start, "backup validation helpers exist");
  const source = app.slice(start, end) + "\nglobalThis.__normalizeBackup = normalizeBackup; globalThis.__readLocalBackup = readLocalBackup;";
  const sandbox = {};
  runInNewContext(source, sandbox);
  return sandbox.__normalizeBackup;
}

function loadRestoreHandler(initialState, saveResult = true) {
  const start = app.indexOf('$("file").addEventListener("change",async e=>{');
  const end = app.indexOf("\nconst universeView", start);
  assert.ok(start >= 0 && end > start, "restore file handler exists");
  const callbacks = {};
  const alerts = [];
  const renders = [];
  const sandbox = {
    state: initialState,
    normalizeBackup: loadNormalizer(),
    $: id => ({
      addEventListener: (name, callback) => { callbacks[id + ":" + name] = callback; }
    }),
    confirm: () => true,
    alert: message => alerts.push(message),
    save: () => saveResult,
    renderMap: () => renders.push("map"),
    renderBranches: () => renders.push("branches"),
    renderDetail: () => renders.push("detail"),
    renderReviewQueue: () => renders.push("review"),
    renderJourney: () => renders.push("journey")
  };
  runInNewContext(app.slice(start, end), sandbox);
  return { sandbox, callback: callbacks["file:change"], alerts, renders };
}

test("normalizes current v2 export wrappers and legacy v1 state without dropping topics", () => {
  const normalize = loadNormalizer();
  const topics = {
    "cls.topic.one": { level: 3, history: ["a"], lessons: [{ id: "sat-1" }] },
    "trieuchung.topic.two": { level: 1, forgets: 2, reviewHistory: [{ result: "remembered" }] }
  };
  assert.deepEqual(
    JSON.parse(JSON.stringify(normalize({ format: "SACH_TROI_BACKUP", backupVersion: 2, data: { version: 1, topics } }))),
    { version: 1, topics }
  );
  assert.deepEqual(
    JSON.parse(JSON.stringify(normalize({ version: 1, topics }))),
    { version: 1, topics }
  );
});

test("rejects a backup containing one malformed topic instead of silently restoring a partial map", () => {
  const normalize = loadNormalizer();
  const input = {
    version: 1,
    topics: {
      "valid.topic": { level: 2, history: ["keep"] },
      "corrupt.topic": ["not", "a", "topic-record"]
    }
  };
  assert.throws(() => normalize(input), /đã hủy khôi phục để tránh mất một phần tiến trình/);
});

test("rejects prototype-sensitive topic IDs", () => {
  const normalize = loadNormalizer();
  const input = { version: 1, topics: { "__proto__": { polluted: true } } };
  Object.defineProperty(input.topics, "__proto__", { value: { polluted: true }, enumerable: true });
  assert.throws(() => normalize(input), /Dữ liệu chủ đề không hợp lệ/);
});

test("a failed localStorage save rolls the in-memory state back to the original object", async () => {
  const original = { version: 1, topics: { "old.topic": { level: 4, history: ["keep"] } } };
  const imported = { format: "SACH_TROI_BACKUP", data: { version: 1, topics: { "new.topic": { level: 2 } } } };
  const harness = loadRestoreHandler(original, false);
  const event = {
    target: {
      files: [{ size: 100, text: async () => JSON.stringify(imported) }],
      value: "selected.json"
    }
  };
  await harness.callback(event);
  assert.equal(harness.sandbox.state, original);
  assert.deepEqual(harness.sandbox.state, original);
  assert.match(harness.alerts[0], /tiến trình đang mở đã được giữ nguyên/);
  assert.deepEqual(harness.renders, []);
  assert.equal(event.target.value, "");
});

test("a successful restore replaces state and refreshes all progress views", async () => {
  const original = { version: 1, topics: { "old.topic": { level: 4 } } };
  const imported = { format: "SACH_TROI_BACKUP", data: { version: 1, topics: { "new.topic": { level: 2, lessons: [{ id: "sat-1" }] } } } };
  const harness = loadRestoreHandler(original, true);
  const event = {
    target: {
      files: [{ size: 100, text: async () => JSON.stringify(imported) }],
      value: "selected.json"
    }
  };
  await harness.callback(event);
  assert.deepEqual(
    JSON.parse(JSON.stringify(harness.sandbox.state)),
    { version: 1, topics: { "new.topic": { level: 2, lessons: [{ id: "sat-1" }] } } }
  );
  assert.deepEqual(harness.renders, ["map", "branches", "detail", "review", "journey"]);
  assert.match(harness.alerts[0], /Đã khôi phục 1 nhánh tiến trình/);
  assert.equal(event.target.value, "");
});


test("local recovery skips a newer backup with a malformed topic and uses the next valid copy", () => {
  const start = app.indexOf("function validState(v)");
  const end = app.indexOf("function topicId(", start);
  assert.ok(start >= 0 && end > start);
  const stored = new Map([
    ["backup_1", JSON.stringify({ version: 1, topics: { "broken.topic": "corrupt" } })],
    ["backup_2", JSON.stringify({ version: 1, topics: { "valid.topic": { level: 3, history: ["preserve"] } } })]
  ]);
  const sandbox = {
    BACKUP_PREFIX: "backup_",
    localStorage: { getItem: key => stored.get(key) ?? null }
  };
  runInNewContext(
    app.slice(start, end) + "\nglobalThis.__readLocalBackup = readLocalBackup;",
    sandbox
  );
  assert.deepEqual(
    JSON.parse(JSON.stringify(sandbox.__readLocalBackup())),
    { version: 1, topics: { "valid.topic": { level: 3, history: ["preserve"] } } }
  );
});

test("local recovery returns null rather than loading partial or prototype-sensitive backups", () => {
  const start = app.indexOf("function validState(v)");
  const end = app.indexOf("function topicId(", start);
  const stored = new Map([
    ["backup_1", JSON.stringify({ version: 1, topics: { "broken.topic": null } })],
    ["backup_2", JSON.stringify({ version: 1, topics: { "constructor": { unsafe: true } } })]
  ]);
  const sandbox = {
    BACKUP_PREFIX: "backup_",
    localStorage: { getItem: key => stored.get(key) ?? null }
  };
  runInNewContext(
    app.slice(start, end) + "\nglobalThis.__readLocalBackup = readLocalBackup;",
    sandbox
  );
  assert.equal(sandbox.__readLocalBackup(), null);
});

test("refuses a supplied non-array topic history before persisting an import", async () => {
  const original = { version: 1, topics: { "valid.topic": { level: 4, history: ["preserve"] } } };
  const malformed = { version: 1, topics: { "valid.topic": { level: 4, history: { invalid: true } } } };
  const harness = loadRestoreHandler(original, true);
  await harness.callback({target:{files:[{size:100,text:async () => JSON.stringify(malformed)}],value:"chosen.json"}});
  assert.equal(harness.sandbox.state, original);
  assert.deepEqual(harness.renders, []);
  assert.match(harness.alerts[0], /Dữ liệu chủ đề không hợp lệ/);
  assert.deepEqual(JSON.parse(JSON.stringify(loadNormalizer()({version:1,topics:{"legacy.topic":{level:2}}}))), {version:1,topics:{"legacy.topic":{level:2}}});
});

test("startup ignores malformed nested history in a rotated local backup", () => {
  const start = app.indexOf("function validState(v)");
  const end = app.indexOf("function topicId(", start);
  const valid = {version:1,topics:{"valid.topic":{level:4,history:["preserve"]}}};
  const invalid = {version:1,topics:{"valid.topic":{level:4,history:{invalid:true}}}};
  const stored = new Map([["backup_1", JSON.stringify(invalid)],["backup_2", JSON.stringify(valid)]]);
  const sandbox = {BACKUP_PREFIX:"backup_",localStorage:{getItem:key=>stored.get(key)??null}};
  runInNewContext(app.slice(start,end)+"\nglobalThis.__readLocalBackup=readLocalBackup;",sandbox);
  assert.deepEqual(JSON.parse(JSON.stringify(sandbox.__readLocalBackup())),valid);
});
