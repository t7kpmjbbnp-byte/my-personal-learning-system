import test from "node:test";
import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";
import { runInNewContext } from "node:vm";

// Drive the actual click handlers with isolated records; never write to Notion or local app data.
const html = await readFile(new URL("../../03_KNOWLEDGE_GRAPH/universe.html", import.meta.url), "utf8");

function extractHandler(id, nextId) {
  const startMarker = `$(" ${id}").addEventListener("click",()=>{`.replace('$(" ', '$("');
  const endMarker = `$(" ${nextId}").addEventListener`.replace('$(" ', '$("');
  const start = html.indexOf(startMarker);
  const end = html.indexOf(endMarker, start + startMarker.length);
  assert.ok(start >= 0 && end > start, `handler for ${id} exists`);
  return html.slice(start, end).trim();
}

function runHandler(id, nextId, record, promptValue) {
  const callbacks = {};
  const events = [];
  const alerts = [];
  const syncAttempts = [];
  let saves = 0;
  const sandbox = {
    activeTopic: "topic.test",
    $: selector => ({
      addEventListener: (eventName, callback) => {
        assert.equal(eventName, "click");
        callbacks[selector.replaceAll('"', "")] = callback;
      }
    }),
    rec: () => record,
    prompt: () => promptValue,
    alert: message => alerts.push(message),
    autoSyncSatelliteAssessment: (topicId, currentRecord, previousRecord) => {
      syncAttempts.push({ topicId, currentRecord: JSON.parse(JSON.stringify(currentRecord)), previousRecord: JSON.parse(JSON.stringify(previousRecord)) });
    },
    scheduleReview: (r, days) => { r.nextReviewAt = "2030-01-01T00:00:00.000Z"; r.scheduledDays = days; },
    appendTopicEvent: (topicId, r, type, beforeLevel, details) => {
      events.push({ topicId, type, beforeLevel, afterLevel: r.level, details });
    },
    setRec: () => { saves++; }
  };
  runInNewContext(extractHandler(id, nextId), sandbox);
  const callback = callbacks[id];
  assert.equal(typeof callback, "function", `click callback for ${id} is registered`);
  callback();
  return { record, events, alerts, saves, syncAttempts };
}

test("first three explicit forget events lower mastery by one and never below zero", () => {
  const record = { level: 3, studied: true, forgets: 0, history: [] };
  const expectedLevels = [2, 1, 0];
  for (let count = 1; count <= 3; count++) {
    const beforeLevel = record.level;
    const result = runHandler("forgot", "export", record, "");
    assert.equal(record.forgets, count);
    assert.equal(record.level, expectedLevels[count - 1]);
    assert.equal(record.studied, true);
    assert.equal(record.scheduledDays, 1);
    assert.equal(result.events.length, 1);
    assert.equal(result.events[0].type, "forget");
    assert.equal(result.events[0].beforeLevel, beforeLevel);
    assert.equal(result.events[0].afterLevel, expectedLevels[count - 1]);
    assert.equal(result.events[0].details.forgetCount, count);
    assert.equal(result.saves, 1);
  }
});

test("the fourth explicit forget returns the topic to level zero and marks it for relearning", () => {
  const record = { level: 2, studied: true, forgets: 3, history: [] };
  const result = runHandler("forgot", "export", record, "");
  assert.equal(record.forgets, 4);
  assert.equal(record.level, 0);
  assert.equal(record.studied, false);
  assert.match(record.history.at(-1), /cần học lại/);
  assert.equal(result.events[0].type, "forget");
  assert.equal(result.events[0].beforeLevel, 2);
  assert.equal(result.events[0].afterLevel, 0);
  assert.equal(result.events[0].details.forgetCount, 4);
});

test("additional forget events after the fourth keep mastery at zero and preserve the counter", () => {
  const record = { level: 0, studied: false, forgets: 4, history: [] };
  const result = runHandler("forgot", "export", record, "");
  assert.equal(record.forgets, 5);
  assert.equal(record.level, 0);
  assert.equal(record.studied, false);
  assert.equal(result.events[0].details.forgetCount, 5);
});

test("an unsuccessful review lowers mastery and records evidence and a one-day review", () => {
  const record = { level: 3, studied: true, forgets: 0, history: [] };
  const evidence = "Tôi chưa nhớ rõ cách phân biệt hai dấu hiệu trên phim.";
  const result = runHandler("reviewWeak", "forgot", record, evidence);
  assert.equal(record.forgets, 1);
  assert.equal(record.level, 2);
  assert.equal(record.studied, true);
  assert.equal(record.reviewHistory.length, 1);
  assert.equal(record.reviewHistory[0].result, "needs_review");
  assert.equal(record.reviewHistory[0].evidence, evidence);
  assert.equal(record.reviewHistory[0].nextInDays, 1);
  assert.equal(result.events[0].type, "needs_review");
  assert.equal(result.events[0].beforeLevel, 3);
  assert.equal(result.events[0].afterLevel, 2);
  assert.equal(result.events[0].details.forgetCount, 1);
});

test("the fourth unsuccessful review also triggers relearning without deleting review history", () => {
  const record = {
    level: 1,
    studied: true,
    forgets: 3,
    history: ["achievement retained"],
    reviewHistory: [{ result: "remembered", evidence: "Earlier successful recall" }]
  };
  const result = runHandler("reviewWeak", "forgot", record, "Tôi chưa nhớ được tiêu chí phân biệt.");
  assert.equal(record.forgets, 4);
  assert.equal(record.level, 0);
  assert.equal(record.studied, false);
  assert.equal(record.history[0], "achievement retained");
  assert.equal(record.reviewHistory.length, 2);
  assert.equal(record.reviewHistory[1].result, "needs_review");
  assert.equal(result.events[0].type, "needs_review");
  assert.equal(result.events[0].afterLevel, 0);
});


test("an unsuccessful review requires specific evidence and does not mutate the record when omitted", () => {
  const record = { level: 2, studied: true, forgets: 1, history: [], reviewHistory: [] };
  const result = runHandler("reviewWeak", "forgot", record, "quên");
  assert.equal(record.forgets, 1);
  assert.equal(record.level, 2);
  assert.equal(record.studied, true);
  assert.equal(record.reviewHistory.length, 0);
  assert.equal(result.events.length, 0);
  assert.equal(result.saves, 0);
  assert.equal(result.alerts.length, 1);
  assert.match(result.alerts[0], /ghi rõ điểm chưa nhớ/i);
});


test("explicit forget attempts guarded Cloud event sync after preserving the pre-change snapshot", () => {
  const record = { level: 2, studied: true, forgets: 0, history: [] };
  const result = runHandler("forgot", "export", record, "");
  assert.equal(result.syncAttempts.length, 1);
  assert.equal(result.syncAttempts[0].topicId, "topic.test");
  assert.equal(result.syncAttempts[0].previousRecord.forgets, 0);
  assert.equal(result.syncAttempts[0].currentRecord.forgets, 1);
  assert.equal(result.syncAttempts[0].previousRecord.level, 2);
  assert.equal(result.syncAttempts[0].currentRecord.level, 1);
});

test("unsuccessful review attempts guarded Cloud event sync after local save", () => {
  const record = { level: 3, studied: true, forgets: 0, history: [], reviewHistory: [] };
  const result = runHandler("reviewWeak", "forgot", record, "Tôi chưa nhớ cách phân biệt dấu hiệu này.");
  assert.equal(result.syncAttempts.length, 1);
  assert.equal(result.syncAttempts[0].previousRecord.forgets, 0);
  assert.equal(result.syncAttempts[0].currentRecord.forgets, 1);
  assert.equal(result.syncAttempts[0].currentRecord.reviewHistory.length, 1);
});
