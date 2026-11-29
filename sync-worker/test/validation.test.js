import test from "node:test";
import assert from "node:assert/strict";
import { validateEventInput } from "../src/index.js";

const valid = {
  eventId: "evt-1",
  topicId: "map.group.topic",
  type: "Điều chỉnh cấp",
  occurredAt: "2026-11-29T06:00:00.000Z",
  baseRevision: 0,
  beforeLevel: 0,
  afterLevel: 2,
  device: "device-test",
  evidence: "Initial sync",
  appVersion: "1",
  state: {
    title: "Chủ đề thử nghiệm",
    map: "Nhóm thử nghiệm",
    lightLevel: 2,
    forgetCount: 0,
    learned: true,
    status: "Đang học",
    payload: { appRecord: { level: 2, studied: true } }
  }
};

test("accepts a well-formed learning event", () => {
  assert.equal(validateEventInput(valid), null);
});

test("rejects invalid timestamps and out-of-range level metadata", () => {
  assert.equal(validateEventInput({ ...valid, occurredAt: "yesterday" }), "invalid_occurred_at");
  assert.equal(validateEventInput({ ...valid, beforeLevel: 6 }), "invalid_beforeLevel");
  assert.equal(validateEventInput({ ...valid, afterLevel: -1 }), "invalid_afterLevel");
});

test("rejects wrong types in snapshot text and boolean fields", () => {
  assert.equal(validateEventInput({ ...valid, state: { ...valid.state, title: 7 } }), "invalid_state");
  assert.equal(validateEventInput({ ...valid, state: { ...valid.state, learned: "yes" } }), "invalid_state");
});

test("rejects array or primitive payloads instead of serializing malformed records", () => {
  assert.equal(validateEventInput({ ...valid, state: { ...valid.state, payload: [] } }), "invalid_state");
  assert.equal(validateEventInput({ ...valid, payload: [] }), "invalid_payload");
  assert.equal(validateEventInput({ ...valid, state: null }), "invalid_state");
});
