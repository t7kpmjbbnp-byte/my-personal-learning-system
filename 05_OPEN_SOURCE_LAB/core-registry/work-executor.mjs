import { readFile, readdir, writeFile } from "node:fs/promises";
import { dirname, join, resolve } from "node:path";
import { spawnSync } from "node:child_process";
import { fileURLToPath } from "node:url";
import { discoverWork } from "./work-discovery.mjs";
import { repairRegistryWorkflow } from "./work-repair.mjs";

const here = dirname(fileURLToPath(import.meta.url));
const TASKS = [
  "repair-core-registry-ci-syntax-checks",
  "run-core-registry-regression-suite"
];

/**
 * Executes up to two fixed, low-risk tasks only:
 * 1) repair three exact syntax-check lines in one allowlisted CI workflow;
 * 2) run the fixed local test suite.
 * No shell, network, arbitrary command, task-provided arguments, or production writes.
 */
export async function executeDiscoveredWork({ registry, policy, root = here, repositoryRoot = resolve(root, "../..") }) {
  const proposals = await discoverWork({ registry, policy, root });
  const repairTask = proposals.find(item => item.id === TASKS[0]);
  const testTask = proposals.find(item => item.id === TASKS[1]);
  const isSafe = task => task && task.autoExecutable === true && task.requiredHumanApproval === false && task.risk === "low";
  if (repairTask && !isSafe(repairTask)) throw new Error("Discovered repair task failed the safety gate");
  if (!isSafe(testTask)) throw new Error("Required regression task was not safely discovered");

  const repair = repairTask
    ? await repairRegistryWorkflow({ root: repositoryRoot })
    : { target: ".github/workflows/core-registry-validation.yml", status: "NOT_NEEDED", added: [] };
  const testFiles = (await readdir(root))
    .filter(name => name.endsWith(".test.mjs") && name !== "work-executor.test.mjs")
    .sort();
  if (testFiles.length === 0) throw new Error("No approved regression test files were found");

  const result = spawnSync(process.execPath, ["--test", ...testFiles], {
    cwd: root,
    encoding: "utf8",
    timeout: 120_000,
    maxBuffer: 2 * 1024 * 1024,
    shell: false,
    windowsHide: true,
    env: {
      PATH: process.env.PATH ?? "",
      ...(process.env.SystemRoot ? { SystemRoot: process.env.SystemRoot } : {}),
      ...(process.env.TEMP ? { TEMP: process.env.TEMP } : {}),
      ...(process.env.TMP ? { TMP: process.env.TMP } : {})
    }
  });

  return {
    schemaVersion: 1,
    taskIds: [...(repairTask ? [TASKS[0]] : []), TASKS[1]],
    mode: "BOUNDED_REPAIR_AND_VALIDATION",
    repair,
    command: "node --test <allowlisted Core Registry test files>",
    testFiles,
    status: result.error ? "ERROR" : result.status === 0 ? "PASS" : "FAIL",
    exitCode: result.status,
    error: result.error?.message ?? null,
    stdout: (result.stdout ?? "").slice(-100_000),
    stderr: (result.stderr ?? "").slice(-100_000)
  };
}

async function main() {
  const [registry, policy] = await Promise.all([
    readFile(join(here, "cores.json"), "utf8").then(JSON.parse),
    readFile(join(here, "permissions.json"), "utf8").then(JSON.parse)
  ]);
  const report = await executeDiscoveredWork({ registry, policy, root: here });
  const outputPath = process.argv[2];
  if (outputPath && outputPath !== "work-execution-report.json") throw new Error("Only the fixed work-execution-report.json report path is allowed");
  if (outputPath) await writeFile(resolve(outputPath), JSON.stringify(report, null, 2) + "\n", { flag: "w" });
  console.log(JSON.stringify(report, null, 2));
  if (report.status !== "PASS") process.exitCode = 1;
}

if (process.argv[1] && resolve(process.argv[1]) === fileURLToPath(import.meta.url)) {
  main().catch(error => { console.error(error.message); process.exitCode = 1; });
}
