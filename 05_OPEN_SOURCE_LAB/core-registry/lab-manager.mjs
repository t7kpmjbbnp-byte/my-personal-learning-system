import { mkdtemp, writeFile, readFile } from "node:fs/promises";
import { tmpdir } from "node:os";
import { join, resolve, relative, isAbsolute, sep } from "node:path";
import { realpath } from "node:fs/promises";
import { randomUUID } from "node:crypto";

/** Creates a disposable synthetic-only workspace; never copies the repository or learner files. */
export async function createSyntheticLab({ taskId, fixture }) {
  if (typeof taskId !== "string" || !/^[A-Za-z0-9_-]{1,80}$/.test(taskId)) throw new TypeError("Invalid taskId");
  if (!fixture || typeof fixture !== "object" || Array.isArray(fixture)) throw new TypeError("fixture object is required");
  const directory = await mkdtemp(join(tmpdir(), "sach-troi-core-lab-"));
  const manifest = {
    schemaVersion: 1,
    labId: randomUUID(),
    taskId,
    createdAt: new Date().toISOString(),
    dataClass: "SYNTHETIC_ONLY",
    sourceRepositoryCopied: false,
    learnerDataIncluded: false,
    executionEnabled: false,
  };
  const manifestPath = join(directory, "lab-manifest.json");
  const fixturePath = join(directory, "synthetic-fixture.json");
  await writeFile(manifestPath, JSON.stringify(manifest, null, 2), { flag: "wx" });
  await writeFile(fixturePath, JSON.stringify(fixture, null, 2), { flag: "wx" });
  return { directory, manifestPath, fixturePath, manifest };
}

export function assertPathInsideLab(labDirectory, candidatePath) {
  const root = resolve(labDirectory);
  const candidate = resolve(candidatePath);
  if (candidate !== root && !candidate.startsWith(root + sep)) {
    const error = new Error("Path escapes the isolated LAB directory");
    error.code = "LAB_PATH_ESCAPE";
    throw error;
  }
  return candidate;
}

export async function readLabFixture(lab, candidatePath = lab.fixturePath) {
  // Keep the fast lexical guard, then verify the canonical filesystem path.
  // A symlink inside the LAB directory must not be able to expose outside files.
  assertPathInsideLab(lab.directory, candidatePath);
  const [canonicalRoot, canonicalCandidate] = await Promise.all([
    realpath(lab.directory),
    realpath(candidatePath),
  ]);
  const fromRoot = relative(canonicalRoot, canonicalCandidate);
  if (!fromRoot || fromRoot === ".." || fromRoot.startsWith(".." + sep) || isAbsolute(fromRoot)) {
    const error = new Error("Resolved fixture path escapes the isolated LAB directory");
    error.code = "LAB_PATH_ESCAPE";
    throw error;
  }
  return JSON.parse(await readFile(canonicalCandidate, "utf8"));
}
