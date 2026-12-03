import test from "node:test";
import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";
import vm from "node:vm";

const source = await readFile(new URL("../../03_KNOWLEDGE_GRAPH/event-scope.js", import.meta.url), "utf8");
const context = { module: { exports: {} } };
vm.runInNewContext(source, context, { filename: "event-scope.js" });
const scope = context.module.exports;

test("normalizes legacy satellite event without changing its parent level", () => {
  const legacy = {
    eventId: "legacy-satellite",
    topicId: "cls.morphology.x-quang-bung-khong-chuan-bi",
    beforeLevel: 0,
    afterLevel: 0,
    details: {
      lessonId: "cls-xray-free-air-1",
      lessonBeforeLevel: 1,
      lessonAfterLevel: 3
    }
  };
  const normalized = scope.normalizeEvent(legacy);
  assert.equal(normalized.schemaVersion, 2);
  assert.equal(normalized.scope, "lesson");
  assert.equal(normalized.lessonId, "cls-xray-free-air-1");
  assert.equal(normalized.topicLevelBefore, 0);
  assert.equal(normalized.topicLevelAfter, 0);
  assert.equal(normalized.lessonLevelBefore, 1);
  assert.equal(normalized.lessonLevelAfter, 3);
  assert.equal(normalized.details.lessonId, legacy.details.lessonId);
});

test("reads the alternate legacy Schilling lesson level field names", () => {
  const normalized = scope.normalizeEvent({
    topicId: "cls.function.ruot-non",
    beforeLevel: 0,
    afterLevel: 0,
    cloudUserPayload: {
      lessonId: "schilling-test",
      lessonBeforeLevel: 1,
      lessonAfterLevel: 2
    }
  });
  assert.equal(normalized.scope, "lesson");
  assert.equal(normalized.lessonLevelBefore, 1);
  assert.equal(normalized.lessonLevelAfter, 2);
  assert.equal(normalized.topicLevelAfter, 0);
});

test("normalizes parent-only events without inventing a lesson", () => {
  const normalized = scope.createEvent({
    eventId: "parent-event",
    topicId: "cls.function.ruot-non",
    type: "topic_review",
    beforeLevel: 2,
    afterLevel: 3,
    details: { evidence: "Parent-level review" }
  });
  assert.equal(normalized.scope, "topic");
  assert.equal(normalized.lessonId, null);
  assert.equal(normalized.lessonLevelBefore, null);
  assert.equal(normalized.lessonLevelAfter, null);
  assert.equal(normalized.topicLevelBefore, 2);
  assert.equal(normalized.topicLevelAfter, 3);
});

test("preserves unknown legacy fields and clamps levels to the five-light scale", () => {
  const normalized = scope.normalizeEvent({
    beforeLevel: -2,
    afterLevel: 9,
    legacyMarker: "keep-me",
    details: { lessonId: "lesson-1", lessonLevelBefore: 8, lessonLevelAfter: -1 }
  });
  assert.equal(normalized.legacyMarker, "keep-me");
  assert.equal(normalized.topicLevelBefore, 0);
  assert.equal(normalized.topicLevelAfter, 5);
  assert.equal(normalized.lessonLevelBefore, 5);
  assert.equal(normalized.lessonLevelAfter, 0);
});


test("lesson scope without a stable lessonId is downgraded to topic scope", () => {
  const normalized = scope.normalizeEvent({ eventId: "malformed", scope: "lesson", beforeLevel: 2, afterLevel: 2, lessonLevelBefore: 1, lessonLevelAfter: 2 });
  assert.equal(normalized.scope, "topic");
  assert.equal(normalized.lessonId, null);
  assert.equal(normalized.lessonLevelBefore, null);
  assert.equal(normalized.lessonLevelAfter, null);
});

test("round-trips schema v2 through Worker payload envelope and cloud hydration", () => {
  const original = scope.createEvent({
    eventId: "roundtrip-v2-lesson", occurredAt: "2026-12-02T15:00:00.000Z",
    topicId: "cls.morphology.x-quang-bung-khong-chuan-bi", type: "satellite_assessment",
    beforeLevel: 0, afterLevel: 0,
    details: { lessonId: "cls-xray-free-air-1", lessonBeforeLevel: 1, lessonAfterLevel: 3,
      result: "progress", evidence: "Synthetic round-trip evidence" }
  });
  const notionPayload = JSON.parse(JSON.stringify({ userPayload: { appEvent: original }, state: { lightLevel: 0 }, topicId: original.topicId }));
  const restored = scope.restoreCloudEvent({ eventId: original.eventId, occurredAt: original.occurredAt,
    topicId: original.topicId, payload: notionPayload }, original.topicId);
  assert.equal(restored.eventId, original.eventId);
  assert.equal(restored.scope, "lesson");
  assert.equal(restored.lessonId, "cls-xray-free-air-1");
  assert.equal(restored.topicLevelBefore, 0);
  assert.equal(restored.topicLevelAfter, 0);
  assert.equal(restored.lessonLevelBefore, 1);
  assert.equal(restored.lessonLevelAfter, 3);
  assert.equal(restored.details.result, "progress");
  assert.equal(restored.details.evidence, "Synthetic round-trip evidence");
});

test("hydrates legacy rows without appEvent while preserving event identity and satellite levels", () => {
  const restored = scope.restoreCloudEvent({ eventId: "legacy-row-42",
    occurredAt: "2026-11-29T06:00:00.000Z", type: "Đánh giá đạt",
    beforeLevel: 0, afterLevel: 0, evidence: "Legacy satellite evidence",
    payload: { userPayload: {
      lessonId: "schilling-test", lessonBeforeLevel: 1, lessonAfterLevel: 2,
      details: { result: "review", evidence: "payload evidence", customLegacyField: "preserve-me" }
    } }
  }, "cls.function.ruot-non");
  assert.equal(restored.eventId, "legacy-row-42");
  assert.equal(restored.topicId, "cls.function.ruot-non");
  assert.equal(restored.scope, "lesson");
  assert.equal(restored.lessonId, "schilling-test");
  assert.equal(restored.lessonLevelBefore, 1);
  assert.equal(restored.lessonLevelAfter, 2);
  assert.equal(restored.details.result, "review");
  assert.equal(restored.details.evidence, "Legacy satellite evidence");
  assert.equal(restored.details.customLegacyField, "preserve-me");
  assert.equal(Object.hasOwn(restored, "cloudPayload"), false);
  assert.equal(Object.hasOwn(restored, "cloudUserPayload"), false);
});


test("preserves nested legacy details when an empty outer details object exists", () => {
  const normalized = scope.normalizeEvent({
    eventId: "legacy-empty-outer-details",
    beforeLevel: 0,
    afterLevel: 0,
    details: {},
    userPayload: {
      details: {
        lessonId: "legacy-lesson",
        lessonBeforeLevel: 1,
        lessonAfterLevel: 2,
        evidence: "legacy evidence",
        custom: "keep"
      }
    }
  });
  assert.equal(normalized.scope, "lesson");
  assert.equal(normalized.lessonId, "legacy-lesson");
  assert.equal(normalized.lessonLevelBefore, 1);
  assert.equal(normalized.lessonLevelAfter, 2);
  assert.equal(normalized.details.evidence, "legacy evidence");
  assert.equal(normalized.details.custom, "keep");
});


test("recovers nested legacy lesson fields when the reconstructed outer details object is empty", () => {
  const normalized = scope.normalizeEvent({
    topicId: "cls.function.ruot-non",
    beforeLevel: 0,
    afterLevel: 0,
    details: {},
    cloudUserPayload: {
      details: {
        lessonId: "legacy-nested-lesson",
        lessonBeforeLevel: 2,
        lessonAfterLevel: 4,
        evidence: "Recovered from nested payload"
      }
    }
  });
  assert.equal(normalized.scope, "lesson");
  assert.equal(normalized.lessonId, "legacy-nested-lesson");
  assert.equal(normalized.lessonLevelBefore, 2);
  assert.equal(normalized.lessonLevelAfter, 4);
  assert.equal(normalized.details.evidence, "Recovered from nested payload");
});


test("rejects explicit lesson scope when no stable lesson ID exists", () => {
  const normalized = scope.normalizeEvent({
    eventId: "malformed-lesson-scope",
    scope: "lesson",
    beforeLevel: 1,
    afterLevel: 2,
    details: { lessonLevelBefore: 1, lessonLevelAfter: 2 }
  });
  assert.equal(normalized.scope, "topic");
  assert.equal(normalized.lessonId, null);
  assert.equal(normalized.lessonLevelBefore, null);
  assert.equal(normalized.lessonLevelAfter, null);
  assert.equal(normalized.topicLevelBefore, 1);
  assert.equal(normalized.topicLevelAfter, 2);
});
