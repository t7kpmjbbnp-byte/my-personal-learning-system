import test from "node:test";
import assert from "node:assert/strict";
import { joinRichText, parseStoredJson, richText, validateEventInput } from "../src/index.js";

test("parses a complete topic record without dropping nested fields", () => {
  const record = {
    level: 3,
    studied: true,
    forgets: 1,
    history: ["đã học"],
    assessments: [{ level: 3, evidence: "giải thích độc lập" }],
    reviewHistory: [{ result: "remembered" }],
    futureField: { retained: true }
  };
  const result = parseStoredJson(JSON.stringify(record));
  assert.equal(result.valid, true);
  assert.deepEqual(result.value, record);
});

test("treats an empty Notion payload as an empty object", () => {
  assert.deepEqual(parseStoredJson(""), { value: {}, valid: true });
  assert.deepEqual(parseStoredJson(null), { value: {}, valid: true });
});

test("flags malformed JSON instead of silently replacing it with empty data", () => {
  assert.deepEqual(parseStoredJson("{broken"), { value: null, valid: false });
});

test("rejects non-object JSON payloads", () => {
  for (const raw of ['null', '42', '"text"', 'true', '[]']) {
    assert.deepEqual(parseStoredJson(raw), { value: null, valid: false });
  }
});


function validEvent(overrides = {}) {
  return {
    eventId: "evt-1",
    topicId: "topic-1",
    type: "Học",
    occurredAt: "2026-11-29T06:00:00.000Z",
    baseRevision: 0,
    state: {
      title: "Chủ đề",
      map: "Bản đồ",
      status: "Đang học",
      lightLevel: 2,
      forgetCount: 0,
      learned: false,
      payload: { history: ["đã học"] }
    },
    payload: { source: "universe" },
    device: "iPhone",
    evidence: "Tự giải thích",
    appVersion: "1.0.0",
    ...overrides
  };
}

test("accepts a well-formed learning event", () => {
  assert.equal(validateEventInput(validEvent()), null);
});

test("rejects wrong types in snapshot text and boolean fields", () => {
  for (const [key, value] of [["title", 42], ["map", {}], ["status", []], ["learned", "yes"]]) {
    assert.equal(validateEventInput(validEvent({ state: { ...validEvent().state, [key]: value } })), "invalid_state");
  }
});

test("rejects array or primitive payloads instead of serializing malformed records", () => {
  assert.equal(validateEventInput(validEvent({ payload: [] })), "invalid_payload");
  assert.equal(validateEventInput(validEvent({ state: { ...validEvent().state, payload: "bad" } })), "invalid_state");
});

test("rejects invalid timestamps and out-of-range level metadata", () => {
  assert.equal(validateEventInput(validEvent({ occurredAt: "not-a-date" })), "invalid_occurred_at");
  assert.equal(validateEventInput(validEvent({ beforeLevel: 6 })), "invalid_beforeLevel");
  assert.equal(validateEventInput(validEvent({ afterLevel: -1 })), "invalid_afterLevel");
});

test("rejects oversized or wrongly typed rich-text inputs before Notion writes", () => {
  assert.equal(validateEventInput(validEvent({ device: 123 })), "invalid_device");
  assert.equal(validateEventInput(validEvent({ evidence: "x".repeat(1901) })), "invalid_evidence");
  assert.equal(validateEventInput(validEvent({ state: { ...validEvent().state, title: "x".repeat(1901) } })), "invalid_state");
});


test("chunks long Notion rich text and reconstructs the exact Unicode payload", () => {
  const original = "CLS tiêu hóa 🧠 · " + "dữ liệu học tập ".repeat(700);
  const chunks = richText(original);
  assert.ok(chunks.length > 1);
  assert.ok(chunks.length <= 90);
  assert.ok(chunks.every(item => Array.from(item.text.content).length <= 1800));
  assert.equal(joinRichText(chunks.map(item => ({ ...item, plain_text: item.text.content }))), original);
});

test("rejects serialized learning payloads beyond the Notion rich-text capacity", () => {
  const event = validEvent({
    state: { ...validEvent().state, payload: { large: "x".repeat(160000) } }
  });
  assert.equal(validateEventInput(event), "payload_too_large");
});
