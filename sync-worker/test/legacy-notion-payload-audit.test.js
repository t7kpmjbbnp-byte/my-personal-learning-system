import test from "node:test";
import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";
import { auditLegacyNotionPayloadRows } from "../src/legacy-notion-payload-audit.js";

const fixture = JSON.parse(await readFile(
  new URL("./fixtures/legacy-notion-payloads.synthetic.json", import.meta.url),
  "utf8"
));

test("dry-run parses synthetic state and representative event payload shapes", () => {
  const report = auditLegacyNotionPayloadRows(fixture.rows);
  assert.deepEqual(report.summary, {
    total: 5, parsed: 5, invalid: 0, mismatches: 0, normalized: 5
  });
  assert.equal(report.mode, "read_only_dry_run");
  assert.equal(report.recommendation, "manual_review_required");
  assert.equal(report.rows[0].shape.hasAppRecord, true);
  assert.equal(report.rows[1].shape.hasNestedState, true);
  assert.deepEqual(report.rows[2].embeddedTopicIds, ["cls.demo.topic"]);
  assert.equal(report.rows[4].status, "parsed");
});

test("dry-run preserves row identity and reports before/after hashes without raw payload", () => {
  const report = auditLegacyNotionPayloadRows(fixture.rows);
  const row = report.rows[0];
  assert.equal(row.rowId, fixture.rows[0].rowId);
  assert.equal(row.topicId, fixture.rows[0].topicId);
  assert.match(row.rawSha256, /^[a-f0-9]{64}$/);
  assert.match(row.normalizedSha256, /^[a-f0-9]{64}$/);
  assert.notEqual(row.rawSha256, row.normalizedSha256);
  assert.equal("payloadRaw" in row, false);
  assert.equal("normalizedPayload" in row, false);
});

test("dry-run flags invalid JSON instead of coercing it into an empty object", () => {
  const report = auditLegacyNotionPayloadRows([{
    kind: "event_log", rowId: "bad-1", topicId: "cls.demo.topic",
    eventId: "evt-bad", payloadRaw: '\\{"reason":"broken\\q"}'
  }]);
  assert.equal(report.summary.invalid, 1);
  assert.equal(report.rows[0].status, "invalid");
});

test("dry-run flags embedded topic and event identity mismatches", () => {
  const report = auditLegacyNotionPayloadRows([{
    kind: "event_log", rowId: "mismatch-1", topicId: "cls.demo.topic",
    eventId: "evt-expected",
    payloadRaw: JSON.stringify({ topicId: "cls.other.topic", eventId: "evt-other" })
  }]);
  assert.equal(report.summary.mismatches, 1);
  assert.equal(report.rows[0].topicIdMismatch, true);
  assert.equal(report.rows[0].eventIdMismatch, true);
});

test("dry-run rejects duplicate row IDs rather than hiding ambiguous input", () => {
  const row = fixture.rows[0];
  assert.throws(() => auditLegacyNotionPayloadRows([row, row]), /duplicate_row_id/);
});

test("normalization keeps valid JSON string escapes and Unicode intact", () => {
  const object = { topicId: "cls.demo.topic", note: 'A "quoted" câu trả lời', legacy_marker: "value" };
  const escaped = JSON.stringify(object).replace(/([{}\[\]_])/g, "\\$1");
  const report = auditLegacyNotionPayloadRows([{
    kind: "event_log", rowId: "unicode-1", topicId: "cls.demo.topic", payloadRaw: escaped
  }]);
  assert.equal(report.summary.parsed, 1);
  assert.equal(report.rows[0].status, "parsed");
});
