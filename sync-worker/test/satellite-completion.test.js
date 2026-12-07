import test from "node:test";
import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";
import { runInNewContext } from "node:vm";

const html = await readFile(new URL("../../03_KNOWLEDGE_GRAPH/universe.html", import.meta.url), "utf8");
function section(start, end) {
  const a = html.indexOf(start), b = html.indexOf(end, a);
  assert.ok(a >= 0 && b > a);
  return html.slice(a, b);
}
const source = section("function lessonCompletedForPriority(", "function priorityTopicForGalaxy(")
  + section("async function recordSatelliteAssessment(", "function openSatellite(")
  + "\nglobalThis.inspect = { lessonCompletedForPriority, prioritySatelliteIndex, recordSatelliteAssessment };";

function fixture(progress, { level, evidence = "Tình huống giả có nhận xét cụ thể và đủ bằng chứng" } = {}) {
  const record = { level: 0, lessons: [{ id: "one", progress: structuredClone(progress) }, { id: "two", progress: { level: 0 } }] };
  const alerts = [], events = [], snapshots = [];
  const signals = {
    satelliteTaskTitle: { textContent: "Vận dụng tình huống giả" },
    satelliteEvidence: { value: evidence, focus() {} },
    satellitePromptStatus: { textContent: "" }
  };
  const context = {
    $: id => signals[id],
    rec: () => record,
    alert: msg => alerts.push(msg),
    prompt: () => String(level),
    setRec() {},
    appendTopicEvent: (id, rec, type, before, details) => events.push({ id, type, details }),
    openSatellite() {},
    syncAccessToken: "",
    autoSyncSatelliteAssessment: async (id, after, before) => snapshots.push(structuredClone({ id, after, before }))
  };
  runInNewContext(source, context);
  return { ...context.inspect, record, events, alerts, snapshots, lesson: record.lessons[0] };
}

test("a failed 0/5 attempt stays incomplete, remains first and keeps its history", async () => {
  const previousEntry = { evidence: "Bản ghi trước của dữ liệu giả cần được giữ nguyên", to: 0 };
  const f = fixture({ level: 0, completed: false, history: [previousEntry], priority: true }, { level: 0 });
  await f.recordSatelliteAssessment("fixture", 0, false);
  assert.equal(f.lesson.progress.completed, false);
  assert.equal(f.lesson.progress.lastAssessmentPassed, false);
  assert.equal(f.lesson.progress.priority, true);
  assert.equal(f.prioritySatelliteIndex("fixture"), 0);
  assert.equal(f.lesson.progress.history.length, 2);
  assert.deepEqual(f.lesson.progress.history[0], previousEntry);
  assert.equal(f.events[0].details.result, "review");
  assert.equal(f.snapshots.length, 1);
});

test("successful partial 3/5 does not mark complete or advance the chosen lesson", async () => {
  const f = fixture({ level: 2, completed: false, priority: true }, { level: 3 });
  await f.recordSatelliteAssessment("fixture", 0, true);
  assert.equal(f.lesson.progress.level, 3);
  assert.equal(f.lesson.progress.completed, false);
  assert.equal(f.lesson.progress.lastAssessmentPassed, true);
  assert.equal(f.events[0].details.result, "progress");
  assert.equal(f.prioritySatelliteIndex("fixture"), 0);
});

test("a passed assessment at mastery 5/5 marks complete and advances to the next one", async () => {
  const f = fixture({ level: 4, completed: false, priority: true }, { level: 5 });
  await f.recordSatelliteAssessment("fixture", 0, true);
  assert.equal(f.lesson.progress.completed, true);
  assert.equal(f.lesson.progress.priority, false);
  assert.equal(f.prioritySatelliteIndex("fixture"), 1);
  assert.equal(f.events[0].details.partial, false);
});

test("a failed review at a retained level 5 preserves the level and history but not completion", async () => {
  const f = fixture({ level: 5, completed: true, lastAssessmentPassed: true,
    history: [{ assessmentPassed: true, result: "passed", to: 5 }] }, { level: 5 });
  await f.recordSatelliteAssessment("fixture", 0, false);
  assert.equal(f.lesson.progress.level, 5);
  assert.equal(f.lesson.progress.completed, false);
  assert.equal(f.lesson.progress.history.length, 2);
  assert.equal(f.prioritySatelliteIndex("fixture"), 0);
  assert.equal(f.events[0].details.partial, true);
});

test("legacy false completion at 0–4 or failure at level 5 is ignored without rewriting the backup", () => {
  const cases = [
    { level: 0, completed: true, lastAssessmentPassed: false },
    { level: 3, completed: true, history: [{ result: "review", to: 3 }] },
    { level: 5, completed: true, history: [{ result: "review", to: 5 }] },
    { level: 5, completed: true, lastAssessmentPassed: false },
    { level: 3, history: [{ result: "passed", to: 3, evidence: "Đủ ba mươi ký tự bằng chứng cho thử nghiệm giả" }] }
  ];
  for (const p of cases) {
    const f = fixture(p);
    const before = structuredClone(f.record);
    assert.equal(f.lessonCompletedForPriority(f.lesson), false);
    assert.equal(f.prioritySatelliteIndex("fixture"), 0);
    assert.deepEqual(f.record, before);
  }
});

test("legacy mastery 5/5 without a failed result remains recognised", () => {
  const f = fixture({ level: 5, completed: true, history: [] });
  assert.equal(f.lessonCompletedForPriority(f.lesson), true);
  assert.equal(f.prioritySatelliteIndex("fixture"), 1);
});

test("a failed assessment cannot raise mastery or generate an event", async () => {
  const f = fixture({ level: 1, completed: false, history: [] }, { level: 2 });
  await f.recordSatelliteAssessment("fixture", 0, false);
  assert.match(f.alerts[0], /không thể tăng mức/);
  assert.equal(f.lesson.progress.level, 1);
  assert.equal(f.events.length, 0);
  assert.equal(f.snapshots.length, 0);
});
