import test from "node:test";
import assert from "node:assert/strict";
import { mkdtemp, mkdir, readFile, rm, writeFile } from "node:fs/promises";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { discoverWork } from "./work-discovery.mjs";

const registry = JSON.parse(await readFile(new URL("./cores.json", import.meta.url), "utf8"));
const policy = JSON.parse(await readFile(new URL("./permissions.json", import.meta.url), "utf8"));

async function fixture(t) {
  const repoRoot = await mkdtemp(join(tmpdir(), "sach-troi-discovery-"));
  t.after(() => rm(repoRoot, { recursive: true, force: true }));
  const root = join(repoRoot, "05_OPEN_SOURCE_LAB", "core-registry");
  await mkdir(root, { recursive: true });
  await writeFile(join(root, "work-discovery.test.mjs"), "");
  const workflows = join(repoRoot, ".github", "workflows");
  await mkdir(workflows, { recursive: true });
  await writeFile(join(workflows, "core-registry-validation.yml"), [
    "name: Core Registry Validation",
    "        run: |",
    "          node --check lab-manager.mjs",
    "          node --check core-orchestrator.mjs",
    ""
  ].join("\n"));
  return root;
}

test("discovers missing integration gates as human-gated proposals", async (t) => {
  const root = await fixture(t);
  const proposals = await discoverWork({ registry, policy, root });
  assert.ok(proposals.some(item => item.id === "verify-rea-adapter"));
  assert.ok(proposals.some(item => item.id === "verify-gitnexus-sandbox"));
  assert.ok(proposals.some(item => item.id === "review-graphify-activation"));
  const risky = proposals.filter(item => item.risk !== "low");
  assert.ok(risky.every(item => item.autoExecutable === false && item.requiredHumanApproval === true));
  assert.equal(new Set(proposals.map(item => item.id)).size, proposals.length);
});

test("discovers repair only while the allowlisted workflow has missing checks", async (t) => {
  const root = await fixture(t);
  const first = await discoverWork({ registry, policy, root });
  assert.ok(first.some(item => item.id === "repair-core-registry-ci-syntax-checks" && item.autoExecutable));
  const workflowPath = join(root, "..", "..", ".github", "workflows", "core-registry-validation.yml");
  const workflow = [
    "name: Core Registry Validation",
    "        run: |",
    "          node --check lab-manager.mjs",
    "          node --check supervisor.mjs",
    "          node --check work-discovery.mjs",
    "          node --check work-executor.mjs",
    ""
  ].join("\n");
  await writeFile(workflowPath, workflow);
  const second = await discoverWork({ registry, policy, root });
  assert.ok(!second.some(item => item.id === "repair-core-registry-ci-syntax-checks"));
  assert.ok(second.some(item => item.id === "run-core-registry-regression-suite"));
});

test("rejects malformed registry input", async (t) => {
  const root = await fixture(t);
  await assert.rejects(() => discoverWork({ registry: {}, policy, root }), /valid core registry/);
});

test("fails closed to human review when a repair entry is duplicated", async (t) => {
  const root = await fixture(t);
  const workflowPath = join(root, "..", "..", ".github", "workflows", "core-registry-validation.yml");
  await writeFile(workflowPath, [
    "name: Core Registry Validation",
    "        run: |",
    "          node --check lab-manager.mjs",
    "          node --check work-discovery.mjs",
    "          node --check work-discovery.mjs",
    "          node --check work-executor.mjs",
    ""
  ].join("\n"));
  const proposals = await discoverWork({ registry, policy, root });
  assert.ok(proposals.some(item => item.id === "review-core-registry-ci-syntax-workflow" && item.requiredHumanApproval));
  assert.ok(!proposals.some(item => item.id === "repair-core-registry-ci-syntax-checks"));
});
