import { readFile, readdir, writeFile } from "node:fs/promises";
import { dirname, join, resolve } from "node:path";
import { fileURLToPath } from "node:url";

const here = dirname(fileURLToPath(import.meta.url));
const SAFE_ID = /^[a-z0-9][a-z0-9-]{0,70}$/;

/**
 * Discover bounded engineering work from repository metadata.
 * Only a fixed CI syntax-check repair and the deterministic regression suite
 * are auto-executable; integration, sandbox and activation work stays human-gated.
 */
export async function discoverWork({ registry, policy, root = here }) {
  if (!registry || !Array.isArray(registry.cores) || !policy?.profiles) {
    throw new TypeError("A valid core registry and permission policy are required");
  }
  const proposals = [];
  for (const core of registry.cores) {
    if (!core || typeof core.id !== "string" || !SAFE_ID.test(core.id)) continue;
    const gates = core.integration ?? {};
    if (gates.adapter !== true) proposals.push({
      id: `verify-${core.id}-adapter`,
      source: `registry:${core.id}`,
      title: `Implement and test a constrained ${core.name ?? core.id} adapter`,
      reason: "Registry says no adapter is implemented.",
      acceptance: ["Document exact upstream version and license", "Add a read-only adapter contract test", "Keep invocation disabled until isolation is independently verified"],
      risk: "high", autoExecutable: false, requiredHumanApproval: true
    });
    if (gates.sandboxVerified !== true) proposals.push({
      id: `verify-${core.id}-sandbox`,
      source: `registry:${core.id}`,
      title: `Verify OS-level isolation for ${core.name ?? core.id}`,
      reason: "Registry does not record a verified OS-level sandbox.",
      acceptance: ["Demonstrate filesystem and network denial", "Test process and timeout limits", "Record reproducible evidence"],
      risk: "critical", autoExecutable: false, requiredHumanApproval: true
    });
    if (gates.approved !== true || gates.active !== true) proposals.push({
      id: `review-${core.id}-activation`,
      source: `registry:${core.id}`,
      title: `Review activation evidence for ${core.name ?? core.id}`,
      reason: "Core is not both explicitly approved and active.",
      acceptance: ["Review license and platform evidence", "Review adapter and sandbox test reports", "Require an explicit human decision"],
      risk: "critical", autoExecutable: false, requiredHumanApproval: true
    });
  }

  const tests = (await readdir(root)).filter(name => name.endsWith(".test.mjs"));
  if (!tests.includes("work-discovery.test.mjs")) proposals.push({
    id: "add-work-discovery-tests", source: "filesystem:core-registry",
    title: "Add regression tests for work discovery",
    reason: "The discovery engine has no dedicated test file.",
    acceptance: ["Test missing adapter and sandbox findings", "Test malformed registry rejection"],
    risk: "low", autoExecutable: false, requiredHumanApproval: true
  });

  const workflowPath = resolve(root, "../..", ".github/workflows/core-registry-validation.yml");
  let workflow;
  try {
    workflow = await readFile(workflowPath, "utf8");
  } catch (error) {
    if (error.code !== "ENOENT") throw error;
  }
  if (workflow) {
    const workflowLines = workflow.split(/\r?\n/);
    const anchor = "          node --check lab-manager.mjs";
    const anchorCount = workflowLines.filter(line => line === anchor).length;
    const expectedChecks = [
      "          node --check supervisor.mjs",
      "          node --check work-discovery.mjs",
      "          node --check work-executor.mjs"
    ];
    const missingChecks = expectedChecks.filter(line => !workflowLines.includes(line));
    const duplicateChecks = expectedChecks.filter(line => workflowLines.filter(existing => existing === line).length > 1);
    if (anchorCount === 1 && missingChecks.length && duplicateChecks.length === 0) proposals.push({
      id: "repair-core-registry-ci-syntax-checks",
      source: "workflow:.github/workflows/core-registry-validation.yml",
      title: "Repair missing syntax checks for discovery and executor modules",
      reason: "The Core Registry CI syntax step omits one or more active modules.",
      acceptance: ["Modify only the allowlisted Core Registry workflow", "Insert only the three fixed node --check entries", "Fail closed if the expected anchor is absent or duplicated", "Be idempotent on subsequent runs"],
      risk: "low", autoExecutable: true, requiredHumanApproval: false
    });
    else if (anchorCount !== 1 || duplicateChecks.length) proposals.push({
      id: "review-core-registry-ci-syntax-workflow",
      source: "workflow:.github/workflows/core-registry-validation.yml",
      title: "Review unexpected Core Registry CI syntax workflow structure",
      reason: "The exact self-repair anchor is missing or duplicated; automatic repair is disabled.",
      acceptance: ["Inspect the workflow manually", "Restore one unambiguous syntax-check anchor", "Do not widen the repair allowlist"],
      risk: "high", autoExecutable: false, requiredHumanApproval: true
    });
  }

  proposals.push({
    id: "run-core-registry-regression-suite",
    source: "filesystem:core-registry",
    title: "Run the bounded Core Registry regression suite",
    reason: "Deterministic Node.js tests can validate registry contracts without external access or production writes.",
    acceptance: ["Run only *.test.mjs files in this directory", "Use a fixed Node.js test invocation and timeout", "Record exit status and test output"],
    risk: "low", autoExecutable: true, requiredHumanApproval: false
  });

  const seen = new Set();
  return proposals.filter(item => {
    if (seen.has(item.id)) return false;
    seen.add(item.id);
    return true;
  }).sort((a, b) => a.id.localeCompare(b.id));
}

async function main() {
  const [registry, policy] = await Promise.all([
    readFile(join(here, "cores.json"), "utf8").then(JSON.parse),
    readFile(join(here, "permissions.json"), "utf8").then(JSON.parse)
  ]);
  const proposals = await discoverWork({ registry, policy, root: here });
  const report = {
    schemaVersion: 1,
    mode: "PROPOSAL_PLUS_BOUNDED_CHECK",
    discovered: proposals.length,
    autoExecutable: proposals.filter(item => item.autoExecutable).length,
    proposals
  };
  const outputPath = process.argv[2];
  if (outputPath && outputPath !== "work-discovery.json") throw new Error("Only the fixed work-discovery.json report path is allowed");
  if (outputPath) await writeFile(resolve(outputPath), JSON.stringify(report, null, 2) + "\n", { flag: "w" });
  console.log(JSON.stringify(report, null, 2));
}

if (process.argv[1] && resolve(process.argv[1]) === fileURLToPath(import.meta.url)) {
  main().catch(error => { console.error(error.message); process.exitCode = 1; });
}
