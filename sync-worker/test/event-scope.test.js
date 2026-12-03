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
