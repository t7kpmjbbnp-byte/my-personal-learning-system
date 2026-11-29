import test from "node:test";
import assert from "node:assert/strict";
import { eventSnapshotMatches, stateSnapshotMatches } from "../src/index.js";

const saved = {
  topicId: "topic-1",
  occurredAt: "2026-11-29T10:00:00.000Z",
  device: "laptop",
  state: {
    title: "Chủ đề",
    map: "Bản đồ",
    lightLevel: 3,
    forgetCount: 1,
    learned: true,
    status: "Đang học",
    payload: { appRecord: { level: 3, studied: true } }
  }
};

const current = {
  title: "Chủ đề",
  map: "Bản đồ",
  lightLevel: 3,
  forgetCount: 1,
  learned: true,
  status: "Đang học",
  device: "laptop",
  updatedAt: "2026-11-29T10:00:00.000Z",
  payload: { appRecord: { studied: true, level: 3 } }
};

test("event reconciliation accepts an exact snapshot match", () => {
  assert.equal(eventSnapshotMatches(current, saved), true);
});

test("event reconciliation rejects a later snapshot with different state", () => {
  assert.equal(eventSnapshotMatches({ ...current, lightLevel: 4 }, saved), false);
});

test("event reconciliation rejects missing or malformed snapshots", () => {
  assert.equal(eventSnapshotMatches(null, saved), false);
  assert.equal(eventSnapshotMatches(current, { ...saved, state: null }), false);
});

const stateExpected = {
  title: "Chủ đề",
  map: "Bản đồ",
  lightLevel: 3,
  forgetCount: 1,
  learned: true,
  status: "Đang học",
  payload: { appRecord: { level: 3, studied: true }, syncRequestId: "request-1" }
};
const stateCurrent = {
  ...current,
  payload: { appRecord: { level: 3, studied: true }, syncRequestId: "request-1" }
};

test("state retry accepts the same request ID and exact snapshot", () => {
  assert.equal(stateSnapshotMatches(stateCurrent, stateExpected, "topic-1", current.updatedAt, "laptop"), true);
});

test("state retry rejects a reused request ID with different snapshot data", () => {
  assert.equal(stateSnapshotMatches({ ...stateCurrent, lightLevel: 4 }, stateExpected, "topic-1", current.updatedAt, "laptop"), false);
  assert.equal(stateSnapshotMatches({ ...stateCurrent, payload: { ...stateCurrent.payload, appRecord: { level: 4 } } }, stateExpected, "topic-1", current.updatedAt, "laptop"), false);
});
