import test from "node:test";
import assert from "node:assert/strict";
import { validateLearningUpdate } from "../scripts/validate-learning-update.mjs";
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
