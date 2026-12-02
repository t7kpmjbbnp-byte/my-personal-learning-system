import { readFile, writeFile, realpath, lstat } from "node:fs/promises";
import { join, resolve } from "node:path";
import { dirname } from "node:path";
import { fileURLToPath } from "node:url";

const TARGET = ".github/workflows/core-registry-validation.yml";
const CHECKS = [
  "          node --check supervisor.mjs",
  "          node --check work-discovery.mjs",
  "          node --check work-executor.mjs"
];

/**
 * Apply one exact, idempotent repair to the allowlisted CI workflow.
 * The caller controls only the repository root; target path and patch are fixed.
 */
export async function repairRegistryWorkflow({ root }) {
  if (typeof root !== "string" || !root) throw new TypeError("root is required");
  const canonicalRoot = await realpath(root);
  const path = resolve(canonicalRoot, TARGET);
  const expectedParent = resolve(canonicalRoot, ".github", "workflows");
  const canonicalParent = await realpath(dirname(path));
  if (canonicalParent !== expectedParent) {
    throw new Error("Allowlisted workflow directory resolves outside the repository root");
  }
  const metadata = await lstat(path);
  if (metadata.isSymbolicLink() || !metadata.isFile()) {
    throw new Error("Allowlisted workflow target must be a regular, non-symlink file");
  }
  if (await realpath(path) !== path) {
    throw new Error("Allowlisted workflow target resolves outside its fixed path");
  }
  const original = await readFile(path, "utf8");
  const lines = original.split(/\r?\n/);
  const anchor = "          node --check lab-manager.mjs";
  const anchorCount = lines.filter(line => line === anchor).length;
  if (anchorCount !== 1) throw new Error("Expected exactly one known syntax-check anchor");

  const eol = original.includes("\r\n") ? "\r\n" : "\n";
  const added = [];
  for (const line of CHECKS) {
    const count = lines.filter(existing => existing === line).length;
    if (count > 1) throw new Error("Duplicate syntax-check entry detected: " + line.trim());
    if (count === 0) added.push(line);
  }
  let updated = original;
  if (added.length) {
    const anchorWithEol = anchor + eol;
    updated = updated.replace(anchorWithEol, anchorWithEol + added.join(eol) + eol);
    await writeFile(path, updated, "utf8");
  }
  return { target: TARGET, status: added.length ? "REPAIRED" : "ALREADY_COMPLIANT", added };
}

const here = dirname(fileURLToPath(import.meta.url));
if (process.argv[1] && resolve(process.argv[1]) === fileURLToPath(import.meta.url)) {
  const repositoryRoot = resolve(here, "../..");
  repairRegistryWorkflow({ root: repositoryRoot })
    .then((report) => console.log(JSON.stringify(report, null, 2)))
    .catch((error) => { console.error(error.message); process.exitCode = 1; });
}
