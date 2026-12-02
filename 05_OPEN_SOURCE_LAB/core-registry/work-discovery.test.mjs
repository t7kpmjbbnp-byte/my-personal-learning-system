import test from "node:test";
import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";
import { discoverWork } from "./work-discovery.mjs";

const root = dirname(fileURLToPath(import.meta.url));
const registry = JSON.parse(await readFile(join(root, "cores.json"), "utf8"));
const policy = JSON.parse(await readFile(join(root, "permissions.json"), "utf8"));

test("discovers missing integration gates as proposals, never executable work", async () => {
  const proposals = await discoverWork({ registry, policy, root });
  assert.ok(proposals.some(item => item.id === "verify-rea-adapter"));
  assert.ok(proposals.some(item => item.id === "verify-gitnexus-sandbox"));
  assert.ok(proposals.some(item => item.id === "review-graphify-activation"));
  assert.ok(proposals.every(item => item.autoExecutable === false && item.requiredHumanApproval === true));
  assert.equal(new Set(proposals.map(item => item.id)).size, proposals.length);
});

test("rejects malformed registry input", async () => {
  await assert.rejects(() => discoverWork({ registry: {}, policy, root }), /valid core registry/);
});
