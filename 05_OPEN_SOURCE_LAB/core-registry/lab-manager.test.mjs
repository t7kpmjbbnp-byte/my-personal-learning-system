import test from "node:test";
import assert from "node:assert/strict";
import { mkdtemp, readFile, rm, symlink, writeFile } from "node:fs/promises";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { createSyntheticLab, readLabFixture } from "./lab-manager.mjs";

test("reads the synthetic fixture created inside the LAB", async (t) => {
  const lab = await createSyntheticLab({
    taskId: "fixture-read-test",
    fixture: { synthetic: true, value: "inside" },
  });
  t.after(() => rm(lab.directory, { recursive: true, force: true }));
  assert.deepEqual(await readLabFixture(lab), { synthetic: true, value: "inside" });
});

test("rejects a symlink inside LAB that resolves outside the LAB directory", async (t) => {
  const lab = await createSyntheticLab({
    taskId: "fixture-symlink-test",
    fixture: { synthetic: true, value: "inside" },
  });
  const outsideDirectory = await mkdtemp(join(tmpdir(), "sach-troi-outside-"));
  t.after(async () => {
    await rm(lab.directory, { recursive: true, force: true });
    await rm(outsideDirectory, { recursive: true, force: true });
  });

  const outsideFile = join(outsideDirectory, "outside.json");
  const linkPath = join(lab.directory, "linked-fixture.json");
  await writeFile(outsideFile, JSON.stringify({ synthetic: true, secret: "outside" }), "utf8");
  try {
    await symlink(outsideFile, linkPath, "file");
  } catch (error) {
    if (["EPERM", "EACCES", "ENOTSUP", "UNKNOWN"].includes(error.code)) {
      t.skip("This runner does not permit creating file symlinks");
      return;
    }
    throw error;
  }

  await assert.rejects(
    () => readLabFixture(lab, linkPath),
    error => error?.code === "LAB_PATH_ESCAPE",
  );
});

test("rejects a lexically escaping fixture path", async (t) => {
  const lab = await createSyntheticLab({
    taskId: "fixture-traversal-test",
    fixture: { synthetic: true },
  });
  t.after(() => rm(lab.directory, { recursive: true, force: true }));
  await assert.rejects(
    () => readLabFixture(lab, join(lab.directory, "..", "outside.json")),
    error => error?.code === "LAB_PATH_ESCAPE",
  );
});
