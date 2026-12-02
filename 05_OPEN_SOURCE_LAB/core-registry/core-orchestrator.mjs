import { createHash } from "node:crypto";
import { authorizeCapabilities } from "./permission-gate.mjs";
import { inspectRea } from "./rea-adapter.mjs";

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
  const rea = inspectRea(registry);
  const plan = {
    schemaVersion: 1,
    task: { id: task.id, goal: task.goal.trim(), requiredCapabilities: [...new Set(task.requiredCapabilities)] },
    status: eligible.length ? "READY_FOR_HUMAN_APPROVAL" : "BLOCKED_NO_VERIFIED_CORE",
    selectedCore: eligible[0]?.coreId ?? null,
    candidates,
    rea,
    execution: "DISABLED",
    learnerDataAccess: "DENIED",
    humanApprovalRequired: true,
    explanation: eligible.length
      ? "A verified core is eligible, but this planner never executes tasks."
      : "No core has a verified adapter, sandbox, approval and active status. No task can be executed.",
  };
  return { ...plan, planHash: hash(plan) };
}

export function assertPlanUnchanged(plan, expectedHash) {
  if (!plan || typeof expectedHash !== "string" || plan.planHash !== expectedHash) {
    const error = new Error("Plan hash mismatch; approval cannot be applied to a changed plan.");
    error.code = "PLAN_HASH_MISMATCH";
    throw error;
  }
  return true;
}

export async function executePlan() {
  const error = new Error("Execution is disabled in Core Registry v1. Use the plan as a review artifact only.");
  error.code = "ORCHESTRATOR_EXECUTION_DISABLED";
  throw error;
}
