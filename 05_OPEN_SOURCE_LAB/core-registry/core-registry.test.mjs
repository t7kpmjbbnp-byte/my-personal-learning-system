import test from "node:test";
import assert from "node:assert/strict";
import { spawnSync } from "node:child_process";
import { fileURLToPath } from "node:url";
import { dirname, join } from "node:path";

const root = dirname(fileURLToPath(import.meta.url));
const cli = join(root, "core-registry.mjs");
function run(...args) {
  return spawnSync(process.execPath, [cli, ...args], { cwd: root, encoding: "utf8" });
}

test("registry validates with default-deny policy", () => {
  const result = run("validate");
  assert.equal(result.status, 0, result.stderr);
  assert.match(result.stdout, /VALID: 3 cores/);
});

test("all three specialist cores are listed without activating them", () => {
  const result = run("list");
  assert.equal(result.status, 0, result.stderr);
  for (const id of ["rea", "gitnexus", "graphify"]) assert.match(result.stdout, new RegExp(id));
});

test("LAB read capability is allowed", () => {
  const result = run("check", "rea", "readLab");
  assert.equal(result.status, 0);
  assert.match(result.stdout, /^ALLOW rea readLab/m);
});

test("network capability is denied", () => {
  const result = run("check", "rea", "network");
  assert.equal(result.status, 3);
  assert.match(result.stdout, /^DENY rea network/m);
});

test("learner-record mutation is denied", () => {
  const result = run("check", "rea", "modifyLearningRecords");
  assert.equal(result.status, 3);
  assert.match(result.stdout, /^DENY rea modifyLearningRecords/m);
});
