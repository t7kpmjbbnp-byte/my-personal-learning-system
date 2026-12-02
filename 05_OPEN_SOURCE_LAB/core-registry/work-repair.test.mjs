import test from "node:test";
import assert from "node:assert/strict";
import { mkdtemp, mkdir, readFile, rm, writeFile } from "node:fs/promises";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { repairRegistryWorkflow } from "./work-repair.mjs";

const base = [
  "name: Core Registry Validation",
  "jobs:",
  "  validate:",
  "    steps:",
  "      - name: Check JavaScript syntax",
  "        run: |",
  "          node --check lab-manager.mjs",
  "          node --check core-orchestrator.mjs",
  ""
].join("\n");

async function fixture(t, content = base) {
  const root = await mkdtemp(join(tmpdir(), "sach-troi-repair-"));
  t.after(() => rm(root, { recursive: true, force: true }));
  const target = join(root, ".github", "workflows");
  await mkdir(target, { recursive: true });
  await writeFile(join(target, "core-registry-validation.yml"), content);
  return root;
}

test("repairs only the three missing allowlisted syntax checks", async (t) => {
  const root = await fixture(t);
  const result = await repairRegistryWorkflow({ root });
  assert.equal(result.status, "REPAIRED");
  assert.equal(result.added.length, 3);
  const updated = await readFile(join(root, ".github/workflows/core-registry-validation.yml"), "utf8");
  assert.match(updated, /node --check supervisor\.mjs/);
  assert.match(updated, /node --check work-discovery\.mjs/);
  assert.match(updated, /node --check work-executor\.mjs/);
});

test("is idempotent after the first repair", async (t) => {
  const root = await fixture(t);
  await repairRegistryWorkflow({ root });
  const second = await repairRegistryWorkflow({ root });
  assert.equal(second.status, "ALREADY_COMPLIANT");
  assert.equal(second.added.length, 0);
});

test("fails closed when the known anchor is missing", async (t) => {
  const root = await fixture(t, "name: unrelated workflow\n");
  await assert.rejects(() => repairRegistryWorkflow({ root }), /known syntax-check anchor/);
});

test("fails closed on duplicate target entries", async (t) => {
  const duplicate = base.replace("          node --check core-orchestrator.mjs\n", "          node --check work-executor.mjs\n          node --check work-executor.mjs\n          node --check core-orchestrator.mjs\n");
  const root = await fixture(t, duplicate);
  await assert.rejects(() => repairRegistryWorkflow({ root }), /Duplicate syntax-check entry/);
});

test("preserves Windows CRLF line endings", async (t) => {
  const root = await fixture(t, base.replace(/\n/g, "\r\n"));
  const result = await repairRegistryWorkflow({ root });
  assert.equal(result.status, "REPAIRED");
  const updated = await readFile(join(root, ".github/workflows/core-registry-validation.yml"), "utf8");
  assert.ok(updated.includes("\r\n"));
  assert.ok(!updated.replace(/\r\n/g, "").includes("\n"));
  assert.match(updated, /node --check supervisor\.mjs\r\n/);
  assert.match(updated, /node --check work-discovery\.mjs\r\n/);
  assert.match(updated, /node --check work-executor\.mjs\r\n/);
});
