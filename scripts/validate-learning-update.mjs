#!/usr/bin/env node
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");

function field(body, name) {
  const match = body.match(new RegExp("^" + name + ":\\s*(.*)$", "mi"));
  return match ? match[1].trim() : "";
}
function isPlaceholder(value) {
  return !value || /^\[[\s\S]*\]$/.test(value) || /^TODO$/i.test(value);
}
export function loadSourceMaps(directory = path.join(ROOT, "03_KNOWLEDGE_GRAPH")) {
  return fs.readdirSync(directory).filter(name => name.endsWith("_source_map.json"))
    .map(name => ({ file: name, data: JSON.parse(fs.readFileSync(path.join(directory, name), "utf8")) }));
}
export function validateLearningUpdate(body, sourceMaps) {
  const errors = [];
  const metadata = {
    subject: field(body, "SUBJECT"), topic: field(body, "TOPIC"),
    topicId: field(body, "TOPIC_ID"), sourceId: field(body, "SOURCE_ID"),
    sourceNoteId: field(body, "SOURCE_NOTE_ID"),
    updateType: field(body, "UPDATE_TYPE").toUpperCase(),
    competency: field(body, "COMPETENCY"),
    masteryLevel: field(body, "MASTERY_LEVEL").toUpperCase(),
    evidence: field(body, "ASSESSMENT_EVIDENCE"),
    independentAttempts: field(body, "INDEPENDENT_SUCCESSFUL_ATTEMPTS"),
    assessmentHints: field(body, "ASSESSMENT_HINTS_USED"),
    unpromptedRecall: field(body, "UNPROMPTED_RECALL").toUpperCase()
  };
  for (const key of ["subject", "topic", "topicId", "sourceId", "sourceNoteId"]) {
    if (isPlaceholder(metadata[key])) errors.push("Missing or placeholder " + key.toUpperCase());
  }
  if (!["PROGRESS", "MISTAKE", "REVIEW", "CLINICAL_CASE"].includes(metadata.updateType)) errors.push("Invalid UPDATE_TYPE");
  if (!/^(UNKNOWN|[0-5])$/.test(metadata.masteryLevel)) errors.push("MASTERY_LEVEL must be UNKNOWN or 0-5");
  const competencies = metadata.competency.split(",").map(x => x.trim().toUpperCase()).filter(Boolean);
  if (!competencies.length || competencies.some(x => !/^C[1-6]$/.test(x))) errors.push("COMPETENCY must contain only C1-C6 values");
  const attempts = Number(metadata.independentAttempts);
  const hints = Number(metadata.assessmentHints);
  if (!/^\d+$/.test(metadata.independentAttempts)) errors.push("INDEPENDENT_SUCCESSFUL_ATTEMPTS must be a non-negative integer");
  if (!/^\d+$/.test(metadata.assessmentHints)) errors.push("ASSESSMENT_HINTS_USED must be a non-negative integer");
  if (!["YES", "NO"].includes(metadata.unpromptedRecall)) errors.push("UNPROMPTED_RECALL must be YES or NO");
  if (isPlaceholder(metadata.evidence) || metadata.evidence.length < 20) errors.push("ASSESSMENT_EVIDENCE must describe observable performance (at least 20 characters)");
  const matches = [];
  for (const entry of sourceMaps) {
    const data = entry.data ?? entry;
    if (data.source_id !== metadata.sourceId) continue;
    for (const note of data.notes ?? []) {
      if (note.note_id === metadata.sourceNoteId && (note.universe_topic_id === metadata.topicId || (note.universe_satellite_ids ?? []).includes(metadata.topicId))) {
        matches.push({ source: data.source_id, note: note.note_id, topic: metadata.topicId, parentTopic: note.universe_topic_id });
      }
    }
  }
  if (matches.length !== 1) errors.push("SOURCE_ID + SOURCE_NOTE_ID + TOPIC_ID must resolve to exactly one matching source-map entry");
  const level = metadata.masteryLevel === "UNKNOWN" ? null : Number(metadata.masteryLevel);
  if (level !== null && level > 0 && attempts < 1) errors.push("Mastery above 0 requires an independent successful assessment attempt");
  if (level !== null && level >= 4) {
    if (attempts < 2) errors.push("Mastery 4-5 requires at least two successful independent attempts");
    if (metadata.unpromptedRecall !== "YES") errors.push("Mastery 4-5 requires documented unprompted recall");
    if (hints !== 0) errors.push("Mastery 4-5 requires final assessment without hints");
  }
  return { valid: errors.length === 0, errors, metadata, resolved: matches[0] ?? null };
}
function main() {
  const eventPath = process.argv[2] || process.env.GITHUB_EVENT_PATH;
  if (!eventPath) throw new Error("GITHUB_EVENT_PATH is not set");
  const event = JSON.parse(fs.readFileSync(eventPath, "utf8"));
  const result = validateLearningUpdate(event.issue?.body ?? "", loadSourceMaps());
  if (!result.valid) {
    console.error("Learning update rejected:\n" + result.errors.map(x => "- " + x).join("\n"));
    process.exitCode = 1;
    return;
  }
  console.log("Validated Topic ID " + result.resolved.topic + " against " + result.resolved.source + "/" + result.resolved.note);
}
if (process.argv[1] && path.resolve(process.argv[1]) === fileURLToPath(import.meta.url)) main();
