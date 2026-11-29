import test from "node:test";
import assert from "node:assert/strict";
import { parseStoredJson } from "../src/index.js";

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
