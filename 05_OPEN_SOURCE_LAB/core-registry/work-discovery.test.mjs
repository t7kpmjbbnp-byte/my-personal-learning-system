import test from "node:test";
import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";
import { discoverWork } from "./work-discovery.mjs";

const root = dirname(fileURLToPath(import.meta.url));
const registry = JSON.parse(await readFile(join(root, "cores.json"), "utf8"));
const policy = JSON.parse(await readFile(join(root, "permissions.json"), "utf8"));

test("discovers missing integration gates as human-gated proposals", async () => {
  const proposals = await discoverWork({ registry, policy, root });
  assert.ok(proposals.some(item => item.id === "verify-rea-adapter"));
  assert.ok(proposals.some(item => item.id === "verify-gitnexus-sandbox"));
  assert.ok(proposals.some(item => item.id === "review-graphify-activation"));
  const risky = proposals.filter(item => item.risk !== "low");
  assert.ok(risky.every(item => item.autoExecutable === false && item.requiredHumanApproval === true));
  assert.equal(new Set(proposals.map(item => item.id)).size, proposals.length);
});

test("exposes only the two exact low-risk allowlisted tasks for automatic execution", async () => {
  const automatic = (await discoverWork({ registry, policy, root })).filter(item => item.autoExecutable);
  assert.deepEqual(automatic.map(item => item.id), [
    "repair-core-registry-ci-syntax-checks",
    "run-core-registry-regression-suite"
  ]);
  assert.ok(automatic.every(item => item.requiredHumanApproval === false && item.risk === "low"));
});

test("rejects malformed registry input", async () => {
  await assert.rejects(() => discoverWork({ registry: {}, policy, root }), /valid core registry/);
});
