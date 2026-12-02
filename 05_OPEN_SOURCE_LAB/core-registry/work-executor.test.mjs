import test from "node:test";
import assert from "node:assert/strict";
import { dirname } from "node:path";
import { fileURLToPath } from "node:url";
import { readFile } from "node:fs/promises";
import { executeDiscoveredWork } from "./work-executor.mjs";

const root = dirname(fileURLToPath(import.meta.url));
const repositoryRoot = dirname(dirname(root));
const registry = JSON.parse(await readFile(new URL("./cores.json", import.meta.url), "utf8"));
const policy = JSON.parse(await readFile(new URL("./permissions.json", import.meta.url), "utf8"));

test("executes only discovered safe work and runs the fixed local regression suite", async () => {
  const report = await executeDiscoveredWork({ registry, policy, root, repositoryRoot });
  assert.ok(report.taskIds.includes("run-core-registry-regression-suite"));
  assert.ok(report.taskIds.every(id => ["repair-core-registry-ci-syntax-checks", "run-core-registry-regression-suite"].includes(id)));
  assert.equal(report.mode, "BOUNDED_REPAIR_AND_VALIDATION");
  assert.ok(["REPAIRED", "NOT_NEEDED"].includes(report.repair.status));
  assert.equal(report.status, "PASS", report.stderr + report.stdout);
  assert.ok(report.testFiles.length > 0);
  assert.ok(report.testFiles.every(name => name.endsWith(".test.mjs") && name !== "work-executor.test.mjs"));
});

test("does not execute when the registry is malformed", async () => {
  await assert.rejects(
    () => executeDiscoveredWork({ registry: {}, policy, root, repositoryRoot }),
    /valid core registry/
  );
});
