import test from "node:test";
import assert from "node:assert/strict";
import { validateLearningUpdate, loadSourceMaps } from "../scripts/validate-learning-update.mjs";
const maps = [{ data: { source_id: "SRC-TEST", notes: [{ note_id: "NOTE-1", universe_topic_id: "topic.alpha" }] } }];
function issue(overrides = {}) {
  const values = {
    SUBJECT: "Nội cơ sở", TOPIC: "Chủ đề thử nghiệm", TOPIC_ID: "topic.alpha",
    SOURCE_ID: "SRC-TEST", SOURCE_NOTE_ID: "NOTE-1", UPDATE_TYPE: "PROGRESS",
    COMPETENCY: "C2, C3", MASTERY_LEVEL: "3",
    ASSESSMENT_EVIDENCE: "Tự đọc phim và xác định dấu hiệu đúng trong tình huống mới.",
    INDEPENDENT_SUCCESSFUL_ATTEMPTS: "1", ASSESSMENT_HINTS_USED: "0", UNPROMPTED_RECALL: "NO"
  };
  Object.assign(values, overrides);
  return Object.entries(values).map(([key, value]) => key + ": " + value).join("\n");
}
test("accepts source-backed topic update with evidence", () => {
  const result = validateLearningUpdate(issue(), maps);
  assert.equal(result.valid, true, result.errors.join("; "));
});
test("rejects unknown Topic ID", () => {
  const result = validateLearningUpdate(issue({ TOPIC_ID: "topic.missing" }), maps);
  assert.equal(result.valid, false);
  assert.match(result.errors.join(" "), /must resolve/);
});
test("rejects source note linked to a different topic", () => {
  assert.equal(validateLearningUpdate(issue({ TOPIC_ID: "topic.other" }), maps).valid, false);
});
test("rejects mastery 4 without repeated independent evidence and recall", () => {
  const result = validateLearningUpdate(issue({ MASTERY_LEVEL: "4" }), maps);
  assert.equal(result.valid, false);
  assert.match(result.errors.join(" "), /two successful/);
  assert.match(result.errors.join(" "), /unprompted recall/);
});
test("accepts mastery 4 only with two independent attempts, recall, and no hints", () => {
  const result = validateLearningUpdate(issue({
    MASTERY_LEVEL: "4", INDEPENDENT_SUCCESSFUL_ATTEMPTS: "2",
    UNPROMPTED_RECALL: "YES", ASSESSMENT_HINTS_USED: "0"
  }), maps);
  assert.equal(result.valid, true, result.errors.join("; "));
});
test("rejects missing evidence and malformed competency", () => {
  const result = validateLearningUpdate(issue({ ASSESSMENT_EVIDENCE: "[bằng chứng]", COMPETENCY: "C2, C9" }), maps);
  assert.equal(result.valid, false);
});

test("resolves a satellite ID from its source-map parent note", () => {
  const satelliteMaps = [{ data: { source_id: "SRC-SAT", notes: [{
    note_id: "NOTE-SAT", universe_topic_id: "topic.parent", universe_satellite_ids: ["topic.parent.satellite"]
  }] } }];
  const values = {
    SUBJECT: "Nội cơ sở", TOPIC: "Vệ tinh thử nghiệm", TOPIC_ID: "topic.parent.satellite",
    SOURCE_ID: "SRC-SAT", SOURCE_NOTE_ID: "NOTE-SAT", UPDATE_TYPE: "PROGRESS",
    COMPETENCY: "C2", MASTERY_LEVEL: "1", ASSESSMENT_EVIDENCE: "Tự thực hiện và giải thích được kết quả.",
    INDEPENDENT_SUCCESSFUL_ATTEMPTS: "1", ASSESSMENT_HINTS_USED: "0", UNPROMPTED_RECALL: "NO"
  };
  const body = Object.entries(values).map(([key, value]) => key + ": " + value).join("\n");
  const result = validateLearningUpdate(body, satelliteMaps);
  assert.equal(result.valid, true, result.errors.join("; "));
});
test("repository source maps are readable and expose topic or satellite mappings", () => {
  const sourceMaps = loadSourceMaps();
  assert.ok(sourceMaps.length >= 1);
  const mapped = sourceMaps.flatMap(entry => (entry.data.notes ?? []).flatMap(note => [
    note.universe_topic_id,
    ...(note.universe_satellite_ids ?? [])
  ])).filter(Boolean);
  assert.ok(mapped.length > 0);
});

test("resolves the live X-ray abdomen parent and its mapped Liềm hơi satellite", () => {
  const realMaps = loadSourceMaps();
  const values = {
    SUBJECT: "Cận lâm sàng tiêu hóa",
    TOPIC: "X-quang bụng không chuẩn bị",
    TOPIC_ID: "cls.morphology.x-quang-bung-khong-chuan-bi",
    SOURCE_ID: "SRC-CLS-TIEUHOA-20261128",
    SOURCE_NOTE_ID: "SRC-CLS-TIEUHOA-20261128-N02",
    UPDATE_TYPE: "PROGRESS",
    COMPETENCY: "C2, C3",
    MASTERY_LEVEL: "UNKNOWN",
    ASSESSMENT_EVIDENCE: "Đã hoàn thành một phần nội dung và có câu trả lời được ghi nhận.",
    INDEPENDENT_SUCCESSFUL_ATTEMPTS: "0",
    ASSESSMENT_HINTS_USED: "0",
    UNPROMPTED_RECALL: "NO"
  };
  const parentBody = Object.entries(values).map(([key, value]) => key + ": " + value).join("\\n");
  const parentResult = validateLearningUpdate(parentBody, realMaps);
  assert.equal(parentResult.valid, true, parentResult.errors.join("; "));

  values.TOPIC = "Liềm hơi dưới cơ hoành";
  values.TOPIC_ID = "SRC-001-cls.morphology.x-quang-bung-khong-chuan-bi-1";
  const satelliteBody = Object.entries(values).map(([key, value]) => key + ": " + value).join("\\n");
  const satelliteResult = validateLearningUpdate(satelliteBody, realMaps);
  assert.equal(satelliteResult.valid, true, satelliteResult.errors.join("; "));
});
