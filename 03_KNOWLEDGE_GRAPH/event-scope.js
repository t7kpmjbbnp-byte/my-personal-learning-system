(function (root) {
  "use strict";

  function finiteLevel(value) {
    if (value === null || value === undefined || value === "") return null;
    const number = Number(value);
    return Number.isFinite(number) ? Math.max(0, Math.min(5, Math.round(number))) : null;
  }

  function firstLevel(values) {
    for (const value of values) {
      const level = finiteLevel(value);
      if (level !== null) return level;
    }
    return null;
  }

  function normalizeEvent(event) {
    const source = event && typeof event === "object" ? event : {};
    const userPayload = source.userPayload && typeof source.userPayload === "object"
      ? source.userPayload
      : (source.cloudUserPayload && typeof source.cloudUserPayload === "object" ? source.cloudUserPayload : {});
    const payloadDetails = userPayload.details && typeof userPayload.details === "object"
      ? userPayload.details
      : {};
    const sourceDetails = source.details && typeof source.details === "object"
      ? source.details
      : {};
    // Preserve nested legacy details while allowing explicit outer fields to win.
    const details = { ...payloadDetails, ...sourceDetails };
    const lessonId = details.lessonId || userPayload.lessonId || source.lessonId || null;
    const lessonBefore = firstLevel([
      source.lessonLevelBefore,
      details.lessonLevelBefore,
      details.lessonBeforeLevel,
      userPayload.lessonLevelBefore,
      userPayload.lessonBeforeLevel
    ]);
    const lessonAfter = firstLevel([
      source.lessonLevelAfter,
      details.lessonLevelAfter,
      details.lessonAfterLevel,
      userPayload.lessonLevelAfter,
      userPayload.lessonAfterLevel
    ]);
    const topicBefore = firstLevel([
      source.topicLevelBefore,
      source.beforeLevel
    ]);
    const topicAfter = firstLevel([
      source.topicLevelAfter,
      source.afterLevel
    ]);
    // Lesson scope requires a stable lesson ID; malformed events fall back to topic scope.
    const scope = source.scope === "topic" ? "topic" : (lessonId ? "lesson" : "topic");

    return {
      ...source,
      schemaVersion: 2,
      scope,
      lessonId: scope === "lesson" ? lessonId : null,
      topicLevelBefore: topicBefore,
      topicLevelAfter: topicAfter,
      lessonLevelBefore: scope === "lesson" ? lessonBefore : null,
      lessonLevelAfter: scope === "lesson" ? lessonAfter : null,
      beforeLevel: topicBefore === null ? 0 : topicBefore,
      afterLevel: topicAfter === null ? 0 : topicAfter,
      details: { ...details }
    };
  }

  function createEvent(input) {
    const data = input && typeof input === "object" ? input : {};
    const details = data.details && typeof data.details === "object" ? data.details : {};
    const lessonId = details.lessonId || null;
    return normalizeEvent({
      eventId: data.eventId,
      occurredAt: data.occurredAt,
      topicId: data.topicId,
      type: data.type,
      beforeLevel: data.beforeLevel,
      afterLevel: data.afterLevel,
      scope: lessonId ? "lesson" : "topic",
      lessonId,
      topicLevelBefore: data.beforeLevel,
      topicLevelAfter: data.afterLevel,
      lessonLevelBefore: firstLevel([details.lessonLevelBefore, details.lessonBeforeLevel]),
      lessonLevelAfter: firstLevel([details.lessonLevelAfter, details.lessonAfterLevel]),
      details
    });
  }

  function restoreCloudEvent(row, topicId) {
    const source = row && typeof row === "object" ? row : {};
    const payload = source.payload && typeof source.payload === "object" ? source.payload : {};
    const userPayload = payload.userPayload && typeof payload.userPayload === "object" ? payload.userPayload : payload;
    const appEvent = userPayload.appEvent || payload.appEvent;
    if (appEvent && typeof appEvent === "object") {
      return normalizeEvent({ ...appEvent, eventId: source.eventId || appEvent.eventId,
        occurredAt: appEvent.occurredAt || source.occurredAt,
        topicId: appEvent.topicId || topicId || source.topicId });
    }
    const legacyDetails = userPayload.details && typeof userPayload.details === "object" ? userPayload.details : {};
    const details = { ...legacyDetails };
    if (source.evidence) details.evidence = source.evidence;
    // Keep only event-relevant legacy fields. The envelope also contains the
    // full Topic State snapshot; copying it into every local event bloats history.
    const legacyUserPayload = {
      lessonId: userPayload.lessonId,
      lessonLevelBefore: userPayload.lessonLevelBefore,
      lessonLevelAfter: userPayload.lessonLevelAfter,
      lessonBeforeLevel: userPayload.lessonBeforeLevel,
      lessonAfterLevel: userPayload.lessonAfterLevel
    };
    return normalizeEvent({ eventId: source.eventId, occurredAt: source.occurredAt,
      topicId: topicId || source.topicId, type: source.type,
      beforeLevel: source.beforeLevel, afterLevel: source.afterLevel,
      userPayload: legacyUserPayload, details });
  }

  const api = Object.freeze({ normalizeEvent, createEvent, restoreCloudEvent });
  root.SachTroiEventScope = api;
  if (typeof module !== "undefined" && module.exports) module.exports = api;
})(typeof globalThis !== "undefined" ? globalThis : this);
