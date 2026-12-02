import { readFile, writeFile } from "node:fs/promises";
import { join, resolve } from "node:path";
import { dirname } from "node:path";
import { fileURLToPath } from "node:url";

const TARGET = ".github/workflows/core-registry-validation.yml";
const ANCHOR = "          node --check lab-manager.mjs\n";
const CHECKS = [
  "          node --check work-discovery.mjs",
  "          node --check work-executor.mjs"
];

/**
 * Apply one exact, idempotent repair to the allowlisted CI workflow.
 * The caller controls only the repository root; target path and patch are fixed.
 */
export async function repairRegistryWorkflow({ root }) {
  if (typeof root !== "string" || !root) throw new TypeError("root is required");
  const path = join(root, TARGET);
  const original = await readFile(path, "utf8");
  const anchorCount = original.split(ANCHOR).length - 1;
  if (anchorCount !== 1) throw new Error("Expected exactly one known syntax-check anchor");

  let updated = original;
  const added = [];
  for (const line of CHECKS) {
    const count = updated.split(line).length - 1;
    if (count > 1) throw new Error("Duplicate syntax-check entry detected: " + line.trim());
    if (count === 0) added.push(line);
  }
  if (added.length) {
    updated = updated.replace(ANCHOR, ANCHOR + added.join("\n") + "\n");
    await writeFile(path, updated, "utf8");
  }
  return { target: TARGET, status: added.length ? "REPAIRED" : "ALREADY_COMPLIANT", added };
}

const here = dirname(fileURLToPath(import.meta.url));
if (process.argv[1] && resolve(process.argv[1]) === fileURLToPath(import.meta.url)) {
  const repositoryRoot = resolve(here, "../../..");
  repairRegistryWorkflow({ root: repositoryRoot })
    .then((report) => console.log(JSON.stringify(report, null, 2)))
    .catch((error) => { console.error(error.message); process.exitCode = 1; });
}
