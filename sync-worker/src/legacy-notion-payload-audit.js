import { createHash } from "node:crypto";

function normalizeLegacyEscapes(raw) {
  let output = "";
  for (let index = 0; index < raw.length;) {
    if (raw[index] !== "\\") {
      output += raw[index];
      index += 1;
      continue;
    }
    let end = index;
    while (raw[end] === "\\") end += 1;
    const slashCount = end - index;
    const next = raw[end];
    if ("{}[]_".includes(next) && slashCount % 2 === 1) {
      output += "\\".repeat(slashCount - 1) + next;
      index = end + 1;
    } else {
      output += "\\".repeat(slashCount);
      index = end;
    }
  }
  return output;
}
  return output;
}

function sha256(value) {
  return createHash("sha256").update(value, "utf8").digest("hex");
}

export function normalizeLegacyNotionJson(rawValue) {
  const raw = String(rawValue ?? "");
  const normalized = normalizeLegacyEscapes(raw);
  let value;
  try {
    value = JSON.parse(normalized);
  } catch (error) {
    return { valid: false, error: error instanceof Error ? error.message : String(error), normalized };
  }
  if (!value || typeof value !== "object" || Array.isArray(value)) {
    return { valid: false, error: "payload_not_object", normalized };
  }
  return { valid: true, value, normalized, changed: normalized !== raw };
}

function collectIdentifiers(value, result = { topicIds: [], eventIds: [] }) {
  if (!value || typeof value !== "object") return result;
  if (Array.isArray(value)) {
    for (const item of value) collectIdentifiers(item, result);
    return result;
  }
  for (const [key, child] of Object.entries(value)) {
    if (typeof child === "string" && /^(topicId|parentTopicId|topic_id|parent_topic_id)$/i.test(key)) result.topicIds.push(child);
    if (typeof child === "string" && /^(eventId|event_id)$/i.test(key)) result.eventIds.push(child);
    collectIdentifiers(child, result);
  }
  return result;
}

export function auditLegacyNotionPayloadRows(rows) {
  if (!Array.isArray(rows)) throw new TypeError("rows_must_be_array");
  const seenRowIds = new Set();
  const reports = rows.map((row, index) => {
    if (!row || typeof row !== "object" || Array.isArray(row)) throw new TypeError("row_" + index + "_must_be_object");
    const kind = row.kind;
    if (kind !== "topic_state" && kind !== "event_log") throw new TypeError("row_" + index + "_invalid_kind");
    const rowId = String(row.rowId ?? "");
    const topicId = String(row.topicId ?? "");
    const eventId = row.eventId == null ? null : String(row.eventId);
    if (!rowId) throw new TypeError("row_" + index + "_missing_row_id");
    if (seenRowIds.has(rowId)) throw new TypeError("duplicate_row_id:" + rowId);
    seenRowIds.add(rowId);
    if (!topicId) throw new TypeError("row_" + index + "_missing_topic_id");

    const raw = String(row.payloadRaw ?? "");
    const decoded = normalizeLegacyNotionJson(raw);
    if (!decoded.valid) {
      return {
        kind, rowId, topicId, eventId, rawSha256: sha256(raw),
        normalizedSha256: sha256(decoded.normalized), rawLength: raw.length,
        normalizedLength: decoded.normalized.length, normalizationApplied: decoded.normalized !== raw,
        status: "invalid", error: decoded.error, embeddedTopicIds: [], embeddedEventIds: [],
        topicIdMismatch: false, eventIdMismatch: false
      };
    }

    const ids = collectIdentifiers(decoded.value);
    const topicIdMismatch = ids.topicIds.some(id => id !== topicId);
    const eventIdMismatch = eventId !== null && ids.eventIds.some(id => id !== eventId);
    return {
      kind, rowId, topicId, eventId, rawSha256: sha256(raw),
      normalizedSha256: sha256(decoded.normalized), rawLength: raw.length,
      normalizedLength: decoded.normalized.length, normalizationApplied: decoded.changed,
      status: topicIdMismatch || eventIdMismatch ? "mismatch" : "parsed",
      shape: {
        hasAppRecord: Boolean(decoded.value.appRecord && typeof decoded.value.appRecord === "object"),
        hasNestedState: Boolean(decoded.value.state && typeof decoded.value.state === "object"),
        topLevelKeys: Object.keys(decoded.value).sort()
      },
      embeddedTopicIds: [...new Set(ids.topicIds)].sort(),
      embeddedEventIds: [...new Set(ids.eventIds)].sort(),
      topicIdMismatch, eventIdMismatch
    };
  });

  return {
    schemaVersion: 1,
    mode: "read_only_dry_run",
    recommendation: "manual_review_required",
    summary: {
      total: reports.length,
      parsed: reports.filter(row => row.status === "parsed").length,
      invalid: reports.filter(row => row.status === "invalid").length,
      mismatches: reports.filter(row => row.status === "mismatch").length,
      normalized: reports.filter(row => row.normalizationApplied).length
    },
    rows: reports
  };
}
