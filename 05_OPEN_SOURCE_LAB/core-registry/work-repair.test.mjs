import test from "node:test";
import assert from "node:assert/strict";
import { mkdtemp, mkdir, readFile, rm, symlink, writeFile } from "node:fs/promises";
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

test("refuses to repair when the workflow directory is a symlink outside the repository", async (t) => {
  const root = await fixture(t);
  const outside = await mkdtemp(join(tmpdir(), "sach-troi-outside-workflow-"));
  t.after(() => rm(outside, { recursive: true, force: true }));
  const outsideWorkflow = join(outside, "core-registry-validation.yml");
  await writeFile(outsideWorkflow, base, "utf8");
  const workflowDirectory = join(root, ".github", "workflows");
  await rm(workflowDirectory, { recursive: true, force: true });
  try {
    await symlink(outside, workflowDirectory, "junction");
  } catch (error) {
    if (["EPERM", "EACCES", "ENOTSUP", "UNKNOWN"].includes(error.code)) {
      t.skip("This runner does not permit creating directory symlinks");
      return;
    }
    throw error;
  }

  await assert.rejects(
    () => repairRegistryWorkflow({ root }),
    /workflow directory resolves outside/,
  );
  assert.equal(await readFile(outsideWorkflow, "utf8"), base);
});

test("refuses to repair when the allowlisted workflow file itself is a symlink", async (t) => {
  const root = await fixture(t);
  const outside = await mkdtemp(join(tmpdir(), "sach-troi-outside-file-"));
  t.after(() => rm(outside, { recursive: true, force: true }));
  const outsideWorkflow = join(outside, "core-registry-validation.yml");
  await writeFile(outsideWorkflow, base, "utf8");
  const target = join(root, ".github", "workflows", "core-registry-validation.yml");
  await rm(target);
  try {
    await symlink(outsideWorkflow, target, "file");
  } catch (error) {
    if (["EPERM", "EACCES", "ENOTSUP", "UNKNOWN"].includes(error.code)) {
      t.skip("This runner does not permit creating file symlinks");
      return;
    }
    throw error;
  }

  await assert.rejects(
    () => repairRegistryWorkflow({ root }),
    /regular, non-symlink file/,
  );
  assert.equal(await readFile(outsideWorkflow, "utf8"), base);
});
