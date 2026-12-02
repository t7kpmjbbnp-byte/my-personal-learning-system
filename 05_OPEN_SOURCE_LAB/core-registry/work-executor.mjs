import { readFile, readdir, writeFile } from "node:fs/promises";
import { dirname, join, resolve } from "node:path";
import { spawnSync } from "node:child_process";
import { fileURLToPath } from "node:url";
import { discoverWork } from "./work-discovery.mjs";

const here = dirname(fileURLToPath(import.meta.url));
const ALLOWED_TASK = "run-core-registry-regression-suite";

/**
 * Executes exactly one hard-coded, read-only validation task.
 * No shell, network, arbitrary command, task-provided arguments, or repository writes.
 */
export async function executeDiscoveredWork({ registry, policy, root = here }) {
  const proposals = await discoverWork({ registry, policy, root });
  const task = proposals.find(item => item.id === ALLOWED_TASK);
  if (!task || task.autoExecutable !== true || task.requiredHumanApproval !== false || task.risk !== "low") {
    throw new Error("No eligible bounded task was discovered");
  }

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

  const report = {
    schemaVersion: 1,
    taskId: task.id,
    mode: "BOUNDED_LOCAL_VALIDATION",
    command: "node --test <allowlisted Core Registry test files>",
    testFiles,
    status: result.error ? "ERROR" : result.status === 0 ? "PASS" : "FAIL",
    exitCode: result.status,
    error: result.error?.message ?? null,
    stdout: (result.stdout ?? "").slice(-100_000),
    stderr: (result.stderr ?? "").slice(-100_000)
  };
  return report;
}

async function main() {
  const [registry, policy] = await Promise.all([
    readFile(join(here, "cores.json"), "utf8").then(JSON.parse),
    readFile(join(here, "permissions.json"), "utf8").then(JSON.parse)
  ]);
  const report = await executeDiscoveredWork({ registry, policy, root: here });
  const outputPath = process.argv[2];
  if (outputPath) await writeFile(resolve(outputPath), JSON.stringify(report, null, 2) + "\n", { flag: "w" });
  console.log(JSON.stringify(report, null, 2));
  if (report.status !== "PASS") process.exitCode = 1;
}

if (process.argv[1] && resolve(process.argv[1]) === fileURLToPath(import.meta.url)) {
  main().catch(error => { console.error(error.message); process.exitCode = 1; });
}
