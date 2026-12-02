import { readFile, writeFile, realpath, stat, mkdir, open, unlink } from "node:fs/promises";
import { fileURLToPath } from "node:url";
import { dirname, join, resolve, relative, isAbsolute, sep, win32 } from "node:path";
import { tmpdir } from "node:os";
import { mkdtemp } from "node:fs/promises";
import { createPlan, executePlan } from "./core-orchestrator.mjs";

const here = dirname(fileURLToPath(import.meta.url));

/** Read a fixture only when its canonical path remains inside the queue directory. */
export async function loadFixtureWithinRoot(rootDirectory, relativePath) {
  if (typeof relativePath !== "string" || !relativePath.trim() ||
      relativePath.includes("\0") || relativePath.split(/[\\/]/).includes("..") ||
      isAbsolute(relativePath) || win32.isAbsolute(relativePath) ||
      /^[A-Za-z]:/.test(relativePath) || relativePath.startsWith("\\")) {
    throw new Error("Fixture path must be a safe relative path inside the queue directory");
  }
  const root = await realpath(rootDirectory);
  const candidate = await realpath(resolve(root, relativePath));
  const fromRoot = relative(root, candidate);
  if (!fromRoot || fromRoot === ".." || fromRoot.startsWith(".." + sep) || isAbsolute(fromRoot)) {
    throw new Error("Fixture path escapes the queue directory");
  }
  const metadata = await stat(candidate);
  if (!metadata.isFile()) throw new Error("Fixture path must identify a regular file");
  return JSON.parse(await readFile(candidate, "utf8"));
}


/** Create a fail-closed, cross-process execution ledger.
 * Claims are written before fixture loading/execution: a crash may require
 * manual review, but the same task ID can never silently execute twice.
 * A held lock is never auto-stolen; an operator must inspect and resolve it.
 */
export function createFileExecutionLedger(ledgerPath) {
  if (typeof ledgerPath !== "string" || !ledgerPath.trim()) {
    throw new TypeError("A durable execution ledger path is required");
  }
  const target = resolve(ledgerPath);
  const lockPath = target + ".lock";
  return async ({ taskId, planHash }) => {
    if (typeof taskId !== "string" || !/^[A-Za-z0-9_-]{1,80}$/.test(taskId) ||
        typeof planHash !== "string" || !/^[a-f0-9]{64}$/.test(planHash)) {
      throw new TypeError("Execution ledger claim requires a valid task ID and SHA-256 plan hash");
    }
    await mkdir(dirname(target), { recursive: true });
    let lock;
    try {
      lock = await open(lockPath, "wx", 0o600);
    } catch (error) {
      if (error?.code === "EEXIST") {
        const locked = new Error("Execution ledger is locked; refusing concurrent or uncertain execution");
        locked.code = "EXECUTION_LEDGER_LOCKED";
        throw locked;
      }
      throw error;
    }
    try {
      let content = "";
      try {
        content = await readFile(target, "utf8");
      } catch (error) {
        if (error?.code !== "ENOENT") throw error;
      }
      const records = [];
      for (const line of content.split("\n")) {
        if (!line) continue;
        let record;
        try { record = JSON.parse(line); } catch {
          const error = new Error("Execution ledger is malformed; refusing execution");
          error.code = "EXECUTION_LEDGER_CORRUPT";
          throw error;
        }
        if (record?.schemaVersion !== 1 || typeof record.taskId !== "string" ||
            typeof record.planHash !== "string" || !/^[a-f0-9]{64}$/.test(record.planHash)) {
          const error = new Error("Execution ledger contains an invalid record; refusing execution");
          error.code = "EXECUTION_LEDGER_CORRUPT";
          throw error;
        }
        records.push(record);
      }
      if (records.some(record => record.taskId === taskId)) return false;
      await writeFile(target, JSON.stringify({
        schemaVersion: 1, taskId, planHash, claimedAt: new Date().toISOString(),
      }) + "\n", { flag: "a", mode: 0o600 });
      return true;
    } finally {
      await lock.close();
      await unlink(lockPath);
    }
  };
}

/** Attach approvals only from the separate approval document.
 * Any approvalHash embedded in a queue item is deliberately discarded.
 */
export function attachExternalApprovals(queue, approvals) {
  if (!Array.isArray(queue)) throw new TypeError("queue.tasks must be an array");
  if (!approvals || typeof approvals !== "object" || Array.isArray(approvals)) {
    throw new TypeError("approvals must be an object keyed by task id");
  }
  return queue.map((item) => {
    if (!item || typeof item !== "object" || Array.isArray(item)) {
      throw new TypeError("each queue item must be an object");
    }
    const { approvalHash: _untrustedQueueHash, ...unapprovedItem } = item;
    const taskId = item.task?.id;
    const externalHash = typeof taskId === "string" && Object.hasOwn(approvals, taskId)
      ? approvals[taskId]
      : null;
    return { ...unapprovedItem, approvalHash: typeof externalHash === "string" ? externalHash : null };
  });
}

/** Validate the entire batch before any fixture is loaded or task is executed.
 * A task identifier may appear only once per batch to prevent duplicate execution.
 */
export function validateQueueBatch(queue) {
  if (!Array.isArray(queue) || queue.length > 50) {
    throw new TypeError("queue must be an array of at most 50 tasks");
  }
  const seen = new Set();
  for (const item of queue) {
    if (!item || typeof item !== "object" || Array.isArray(item)) {
      throw new TypeError("each queue item must be an object");
    }
    if (!item.task || typeof item.task !== "object" || Array.isArray(item.task)) {
      throw new TypeError("each queue item must contain a task object");
    }
    const id = item.task.id;
    if (typeof id !== "string" || !/^[A-Za-z0-9_-]{1,80}$/.test(id)) {
      throw new TypeError("each queue task must have a valid stable id");
    }
    if (seen.has(id)) {
      const error = new Error(`Duplicate task id in queue batch: ${id}`);
      error.code = "DUPLICATE_TASK_ID";
      throw error;
    }
    seen.add(id);
  }
  return true;
}

/**
 * Process a finite, explicitly approved queue.
 * No polling, network, shell, plugin discovery, or implicit approval.
 * Each item must carry the exact planHash reviewed by a human.
 */
export async function runApprovedQueue({ queue, registry, policy, loadFixture, claimExecution, onEvent = async () => {} }) {
  validateQueueBatch(queue);
  const results = [];
  for (const item of queue) {
    const plan = createPlan({ task: item.task, registry, policy });
    if (typeof item.approvalHash !== "string" || item.approvalHash !== plan.planHash) {
      const result = { taskId: item.task?.id ?? null, status: "WAITING_FOR_APPROVAL", planHash: plan.planHash };
      results.push(result);
      await onEvent({ type: "task_waiting_for_approval", ...result });
      continue;
    }
    if (plan.localAction !== "AVAILABLE_WITH_EXPLICIT_APPROVAL") {
      const result = { taskId: item.task.id, status: "BLOCKED", reason: "No allowlisted action" };
      results.push(result);
      await onEvent({ type: "task_blocked", ...result });
      continue;
    }
    if (typeof claimExecution !== "function") {
      const result = { taskId: item.task.id, status: "BLOCKED", reason: "Durable execution ledger is not configured" };
      results.push(result);
      await onEvent({ type: "task_blocked", ...result });
      continue;
    }
    const claimed = await claimExecution({ taskId: item.task.id, planHash: plan.planHash });
    if (claimed !== true) {
      const result = { taskId: item.task.id, status: "ALREADY_CLAIMED" };
      results.push(result);
      await onEvent({ type: "task_already_claimed", ...result });
      continue;
    }
    const fixture = await loadFixture(item.fixture);
    const execution = await executePlan({ plan, approvalHash: item.approvalHash, fixture });
    const result = { taskId: item.task.id, status: "COMPLETED", reportPath: execution.reportPath };
    results.push(result);
    await onEvent({ type: "task_completed", ...result });
  }
  return { processed: results.length, completed: results.filter(x => x.status === "COMPLETED").length, waiting: results.filter(x => x.status === "WAITING_FOR_APPROVAL").length, blocked: results.filter(x => x.status === "BLOCKED").length, alreadyClaimed: results.filter(x => x.status === "ALREADY_CLAIMED").length, results };
}

async function main() {
  const [queuePath, approvalsPath, ledgerPath] = process.argv.slice(2);
  if (!queuePath || !approvalsPath || !ledgerPath) {
    console.error("Usage: node supervisor.mjs <queue.json> <approvals.json> <execution-ledger.jsonl>");
    process.exitCode = 2;
    return;
  }
  const resolvedLedgerPath = resolve(ledgerPath);
  const repositoryRoot = resolve(here, "../..");
  const ledgerRelative = relative(repositoryRoot, resolvedLedgerPath);
  const ledgerInsideRepository = ledgerRelative === "" ||
    (ledgerRelative !== ".." && !ledgerRelative.startsWith(".." + sep) && !isAbsolute(ledgerRelative));
  if (ledgerInsideRepository) {
    throw new Error("Execution ledger must be stored outside the repository and version control");
  }
  const claimExecution = createFileExecutionLedger(resolvedLedgerPath);
  const [queueFile, approvalsFile, registry, policy] = await Promise.all([
    readFile(resolve(queuePath), "utf8").then(JSON.parse),
    readFile(resolve(approvalsPath), "utf8").then(JSON.parse),
    readFile(join(here, "cores.json"), "utf8").then(JSON.parse),
    readFile(join(here, "permissions.json"), "utf8").then(JSON.parse),
  ]);
  const queue = attachExternalApprovals(queueFile.tasks, approvalsFile.approvals);
  const logDirectory = await mkdtemp(join(tmpdir(), "sach-troi-supervisor-"));
  const logPath = join(logDirectory, "events.jsonl");
  const result = await runApprovedQueue({
    queue, registry, policy, claimExecution,
    loadFixture: async relativePath => loadFixtureWithinRoot(dirname(resolve(queuePath)), relativePath),
    onEvent: async event => writeFile(logPath, JSON.stringify({ at: new Date().toISOString(), ...event }) + "\n", { flag: "a" }),
  });
  console.log(JSON.stringify({ ...result, eventLog: logPath }, null, 2));
}

if (process.argv[1] && resolve(process.argv[1]) === fileURLToPath(import.meta.url)) {
  main().catch(error => { console.error(error.message); process.exitCode = 1; });
}
