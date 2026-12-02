import { createHash } from "node:crypto";
import { readFile, writeFile } from "node:fs/promises";
import { fileURLToPath } from "node:url";
import { dirname, join, resolve } from "node:path";
import { authorizeCapabilities } from "./permission-gate.mjs";
import { inspectRea } from "./rea-adapter.mjs";
import { createSyntheticLab } from "./lab-manager.mjs";

const here = dirname(fileURLToPath(import.meta.url));
const hash = (value) => createHash("sha256").update(JSON.stringify(value)).digest("hex");

export function createPlan({ task, registry, policy }) {
  if (!task || typeof task !== "object" || Array.isArray(task)) throw new TypeError("task object is required");
  if (typeof task.id !== "string" || !/^[A-Za-z0-9_-]{1,80}$/.test(task.id)) throw new TypeError("task.id must be a short stable identifier");
  if (typeof task.goal !== "string" || !task.goal.trim() || task.goal.length > 2000) throw new TypeError("task.goal is required (max 2000 chars)");
  if (!Array.isArray(task.requiredCapabilities) || task.requiredCapabilities.length === 0) throw new TypeError("task.requiredCapabilities must be a non-empty array");

  const candidates = (registry.cores ?? []).map((core) => {
    const permission = authorizeCapabilities({ core, policy, requested: task.requiredCapabilities });
    const ready = core.integration?.adapter === true &&
      core.integration?.sandboxVerified === true &&
      core.integration?.approved === true &&
      core.integration?.active === true;
    return { coreId: core.id, permission, ready, status: ready && permission.allowed ? "ELIGIBLE" : "BLOCKED" };
  });
  const eligible = candidates.filter((item) => item.status === "ELIGIBLE");
  const plan = {
    schemaVersion: 1,
    task: { id: task.id, goal: task.goal.trim(), requiredCapabilities: [...new Set(task.requiredCapabilities)], ...(task.operation ? { operation: task.operation } : {}) },
    status: eligible.length ? "READY_FOR_HUMAN_APPROVAL" : "BLOCKED_NO_VERIFIED_CORE",
    selectedCore: eligible[0]?.coreId ?? null,
    candidates,
    rea: inspectRea(registry),
    execution: "DISABLED",
    localAction: task.operation === "summarizeSyntheticFixture" &&
      task.requiredCapabilities.every((capability) => capability === "readLab") &&
      policy.profiles?.["lab-read-report-only"]?.readLab === true
      ? "AVAILABLE_WITH_EXPLICIT_APPROVAL"
      : "UNAVAILABLE",
    learnerDataAccess: "DENIED",
    humanApprovalRequired: true,
    explanation: eligible.length
      ? "A verified core is eligible, but this planner never executes tasks."
      : "No specialist core has a verified adapter, sandbox, approval and active status. Only the separately allowlisted synthetic-fixture action may run after explicit plan-hash approval.",
  };
  return { ...plan, planHash: hash(plan) };
}

export function assertPlanUnchanged(plan, expectedHash) {
  if (!plan || typeof expectedHash !== "string" || plan.planHash !== expectedHash) {
    const error = new Error("Plan hash mismatch; approval cannot be applied to a changed plan.");
    error.code = "PLAN_HASH_MISMATCH";
    throw error;
  }
  const { planHash, ...unsignedPlan } = plan;
  if (hash(unsignedPlan) !== expectedHash) {
    const error = new Error("Plan content changed after the approval fingerprint was created.");
    error.code = "PLAN_CONTENT_TAMPERED";
    throw error;
  }
  return true;
}

export async function executePlan({ plan, approvalHash, fixture }) {
  assertPlanUnchanged(plan, approvalHash);
  if (plan.localAction !== "AVAILABLE_WITH_EXPLICIT_APPROVAL" ||
      plan.task.operation !== "summarizeSyntheticFixture" ||
      plan.task.requiredCapabilities.some((capability) => capability !== "readLab")) {
    const error = new Error("No allowlisted local action is available for this plan.");
    error.code = "LOCAL_ACTION_NOT_ALLOWED";
    throw error;
  }
  if (!fixture || typeof fixture !== "object" || Array.isArray(fixture) || fixture.synthetic !== true) {
    const error = new TypeError("Fixture must be a JSON object explicitly marked synthetic: true.");
    error.code = "NON_SYNTHETIC_FIXTURE";
    throw error;
  }
  const serialized = JSON.stringify(fixture);
  if (Buffer.byteLength(serialized, "utf8") > 65536) {
    const error = new Error("Synthetic fixture exceeds the 64 KiB safety limit.");
    error.code = "FIXTURE_TOO_LARGE";
    throw error;
  }
  const lab = await createSyntheticLab({ taskId: plan.task.id, fixture });
  const report = {
    schemaVersion: 1,
    taskId: plan.task.id,
    result: "COMPLETED",
    executionMode: "ALLOWLISTED_IN_PROCESS_SYNTHETIC_ONLY",
    specialistCoreExecuted: false,
    networkUsed: false,
    subprocessesStarted: false,
    learnerDataAccess: "DENIED",
    fixtureKeys: Object.keys(fixture),
    fixtureKeyCount: Object.keys(fixture).length,
    labDirectory: lab.directory,
    completedAt: new Date().toISOString(),
  };
  const reportPath = join(lab.directory, "execution-report.json");
  await writeFile(reportPath, JSON.stringify(report, null, 2), { flag: "wx" });
  return { ...report, reportPath };
}

async function cli() {
  const [command, taskPath, fixturePath, approvalHash] = process.argv.slice(2);
  if (!["plan", "run"].includes(command) || !taskPath || (command === "run" && (!fixturePath || !approvalHash))) {
    console.error("Usage: node core-orchestrator.mjs plan <task.json> | run <task.json> <synthetic-fixture.json> <approved-plan-hash>");
    process.exitCode = 2;
    return;
  }
  const task = JSON.parse(await readFile(resolve(taskPath), "utf8"));
  const [registry, policy] = await Promise.all([
    readFile(join(here, "cores.json"), "utf8").then(JSON.parse),
    readFile(join(here, "permissions.json"), "utf8").then(JSON.parse),
  ]);
  const plan = createPlan({ task, registry, policy });
  if (command === "plan") {
    console.log(JSON.stringify(plan, null, 2));
    return;
  }
  const fixture = JSON.parse(await readFile(resolve(fixturePath), "utf8"));
  console.log(JSON.stringify(await executePlan({ plan, approvalHash, fixture }), null, 2));
}

if (process.argv[1] && resolve(process.argv[1]) === fileURLToPath(import.meta.url)) {
  cli().catch((error) => {
    console.error(error.message);
    process.exitCode = 1;
  });
}
