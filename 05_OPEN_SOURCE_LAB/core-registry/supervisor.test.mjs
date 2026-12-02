import test from "node:test";
import assert from "node:assert/strict";
import { readFile, mkdtemp, writeFile } from "node:fs/promises";
import { fileURLToPath } from "node:url";
import { dirname, join } from "node:path";
import { spawnSync } from "node:child_process";
import { tmpdir } from "node:os";
import { createPlan } from "./core-orchestrator.mjs";
import { runApprovedQueue, loadFixtureWithinRoot, attachExternalApprovals, createFileExecutionLedger } from "./supervisor.mjs";

const root = dirname(fileURLToPath(import.meta.url));
const registry = JSON.parse(await readFile(join(root, "cores.json"), "utf8"));
const policy = JSON.parse(await readFile(join(root, "permissions.json"), "utf8"));
const task = {
  id: "supervisor-smoke",
  goal: "Summarize a synthetic fixture",
  requiredCapabilities: ["readLab"],
  operation: "summarizeSyntheticFixture",
};

test("supervisor processes an approved finite queue and pauses unapproved tasks", async () => {
  const plan = createPlan({ task, registry, policy });
  const events = [];
  const result = await runApprovedQueue({
    queue: [
      { task, approvalHash: plan.planHash, fixture: "fixture.json" },
      { task: { ...task, id: "needs-approval" }, fixture: "fixture.json" },
    ],
    registry,
    policy,
    claimExecution: async () => true,
    loadFixture: async () => ({ synthetic: true, sample: "test" }),
    onEvent: async event => events.push(event),
  });
  assert.equal(result.processed, 2);
  assert.equal(result.completed, 1);
  assert.equal(result.waiting, 1);
  assert.equal(result.blocked, 0);
  assert.deepEqual(events.map(event => event.type), ["task_completed", "task_waiting_for_approval"]);
});

test("supervisor never executes a task with a mismatched approval hash", async () => {
  let fixtureLoaded = false;
  const result = await runApprovedQueue({
    queue: [{ task, approvalHash: "wrong-hash", fixture: "fixture.json" }],
    registry,
    policy,
    loadFixture: async () => { fixtureLoaded = true; return { synthetic: true }; },
  });
  assert.equal(result.waiting, 1);
  assert.equal(fixtureLoaded, false);
});


test("supervisor fixture loader confines reads to the queue directory", async () => {
  const root = await mkdtemp(join(tmpdir(), "sach-troi-fixture-boundary-"));
  await writeFile(join(root, "fixture.json"), JSON.stringify({ synthetic: true }), "utf8");
  assert.deepEqual(await loadFixtureWithinRoot(root, "fixture.json"), { synthetic: true });
  await assert.rejects(loadFixtureWithinRoot(root, "../outside.json"), /safe relative path/);
  await assert.rejects(loadFixtureWithinRoot(root, join(root, "fixture.json")), /safe relative path/);
  await assert.rejects(loadFixtureWithinRoot(root, "C:\\private\\secret.json"), /safe relative path/);
  await assert.rejects(loadFixtureWithinRoot(root, "\\\\server\\share\\secret.json"), /safe relative path/);
});


test("CLI approvals come only from the separate approval document", () => {
  const planHash = "externally-reviewed-plan-hash";
  const queue = [
    { task, approvalHash: planHash, fixture: "fixture.json" },
    { task: { ...task, id: "unapproved" }, approvalHash: "self-supplied", fixture: "fixture.json" },
  ];
  const approved = attachExternalApprovals(queue, { [task.id]: planHash });
  assert.equal(approved[0].approvalHash, planHash);
  assert.equal(approved[1].approvalHash, null);
  assert.equal(Object.hasOwn(approved[0], "fixture"), true);
  assert.throws(() => attachExternalApprovals(queue, []), /approvals must be an object/);
  assert.throws(() => attachExternalApprovals([null], {}), /each queue item must be an object/);
});


test("supervisor rejects duplicate task ids before any fixture is loaded", async () => {
  let fixtureLoads = 0;
  const plan = createPlan({ task, registry, policy });
  await assert.rejects(
    runApprovedQueue({
      queue: [
        { task, approvalHash: plan.planHash, fixture: "one.json" },
        { task: { ...task }, approvalHash: plan.planHash, fixture: "two.json" },
      ],
      registry,
      policy,
      loadFixture: async () => { fixtureLoads += 1; return { synthetic: true }; },
    }),
    error => error.code === "DUPLICATE_TASK_ID",
  );
  assert.equal(fixtureLoads, 0);
});

test("supervisor validates every queue entry before starting the batch", async () => {
  let fixtureLoads = 0;
  await assert.rejects(
    runApprovedQueue({
      queue: [
        { task, approvalHash: "not-approved", fixture: "one.json" },
        { task: null, fixture: "two.json" },
      ],
      registry,
      policy,
      loadFixture: async () => { fixtureLoads += 1; return { synthetic: true }; },
    }),
    /each queue item must contain a task object/,
  );
  assert.equal(fixtureLoads, 0);
});


test("supervisor blocks approved work when durable replay protection is absent", async () => {
  let fixtureLoaded = false;
  const plan = createPlan({ task, registry, policy });
  const result = await runApprovedQueue({
    queue: [{ task, approvalHash: plan.planHash, fixture: "fixture.json" }],
    registry, policy,
    loadFixture: async () => { fixtureLoaded = true; return { synthetic: true }; },
  });
  assert.equal(result.blocked, 1);
  assert.equal(fixtureLoaded, false);
});

test("file execution ledger prevents replay across separate runs", async () => {
  const directory = await mkdtemp(join(tmpdir(), "sach-troi-ledger-"));
  const ledgerPath = join(directory, "claims.jsonl");
  const claim = createFileExecutionLedger(ledgerPath);
  const plan = createPlan({ task, registry, policy });
  assert.equal(await claim({ taskId: task.id, planHash: plan.planHash }), true);
  assert.equal(await claim({ taskId: task.id, planHash: plan.planHash }), false);
  assert.equal(await claim({ taskId: task.id, planHash: "a".repeat(64) }), false);
  const records = (await readFile(ledgerPath, "utf8")).trim().split("\n");
  assert.equal(records.length, 1);
  assert.equal(JSON.parse(records[0]).taskId, task.id);
});

test("supervisor CLI requires and uses the durable ledger across process runs", async () => {
  const directory = await mkdtemp(join(tmpdir(), "sach-troi-supervisor-cli-"));
  const queuePath = join(directory, "queue.json");
  const approvalsPath = join(directory, "approvals.json");
  const fixturePath = join(directory, "fixture.json");
  const ledgerPath = join(directory, "execution-ledger.jsonl");
  const plan = createPlan({ task, registry, policy });
  await writeFile(queuePath, JSON.stringify({ tasks: [{ task, fixture: "fixture.json" }] }), "utf8");
  await writeFile(approvalsPath, JSON.stringify({ approvals: { [task.id]: plan.planHash } }), "utf8");
  await writeFile(fixturePath, JSON.stringify({ synthetic: true, sample: "CLI integration" }), "utf8");

  const script = join(root, "supervisor.mjs");
  const missingLedger = spawnSync(process.execPath, [script, queuePath, approvalsPath], {
    cwd: directory, encoding: "utf8", timeout: 10_000
  });
  assert.equal(missingLedger.status, 2);
  assert.match(missingLedger.stderr, /execution-ledger\.jsonl/);

  const inRepositoryLedger = join(root, ".supervisor-test-ledger.jsonl");
  const rejectedLedger = spawnSync(process.execPath, [script, queuePath, approvalsPath, inRepositoryLedger], {
    cwd: directory, encoding: "utf8", timeout: 10_000
  });
  assert.equal(rejectedLedger.status, 1);
  assert.match(rejectedLedger.stderr, /outside the repository/);

  const first = spawnSync(process.execPath, [script, queuePath, approvalsPath, ledgerPath], {
    cwd: directory, encoding: "utf8", timeout: 10_000
  });
  assert.equal(first.status, 0, first.stderr);
  const firstResult = JSON.parse(first.stdout);
  assert.equal(firstResult.completed, 1);
  assert.equal(firstResult.results[0].status, "COMPLETED");
  const claim = JSON.parse((await readFile(ledgerPath, "utf8")).trim());
  assert.equal(claim.taskId, task.id);
  assert.equal(claim.planHash, plan.planHash);

  const second = spawnSync(process.execPath, [script, queuePath, approvalsPath, ledgerPath], {
    cwd: directory, encoding: "utf8", timeout: 10_000
  });
  assert.equal(second.status, 0, second.stderr);
  const secondResult = JSON.parse(second.stdout);
  assert.equal(secondResult.alreadyClaimed, 1);
  assert.equal(secondResult.results[0].status, "ALREADY_CLAIMED");
});

test("file execution ledger fails closed on corrupt data and held locks", async () => {
  const directory = await mkdtemp(join(tmpdir(), "sach-troi-ledger-fail-"));
  const ledgerPath = join(directory, "claims.jsonl");
  const claim = createFileExecutionLedger(ledgerPath);
  await writeFile(ledgerPath, "{broken-json\n", "utf8");
  await assert.rejects(claim({ taskId: task.id, planHash: "a".repeat(64) }), error => error.code === "EXECUTION_LEDGER_CORRUPT");
  await writeFile(ledgerPath, "", "utf8");
  await writeFile(ledgerPath + ".lock", "held", "utf8");
  await assert.rejects(claim({ taskId: task.id, planHash: "a".repeat(64) }), error => error.code === "EXECUTION_LEDGER_LOCKED");
});
