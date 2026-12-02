import test from "node:test";
import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";
import { spawnSync } from "node:child_process";
import { fileURLToPath } from "node:url";
import { dirname, join } from "node:path";
import { authorizeCapabilities } from "./permission-gate.mjs";
import { inspectRea, invokeRea } from "./rea-adapter.mjs";
import { createPlan, assertPlanUnchanged, executePlan } from "./core-orchestrator.mjs";
import { createSyntheticLab, assertPathInsideLab, readLabFixture } from "./lab-manager.mjs";

const root = dirname(fileURLToPath(import.meta.url));
const registry = JSON.parse(await readFile(join(root, "cores.json"), "utf8"));
const policy = JSON.parse(await readFile(join(root, "permissions.json"), "utf8"));

test("permission gate defaults to deny unknown and protected capabilities", () => {
  const core = registry.cores.find((item) => item.id === "rea");
  const result = authorizeCapabilities({ core, policy, requested: ["readLab", "network", "modifyTopicState", "unknownCapability"] });
  assert.equal(result.allowed, false);
  assert.deepEqual(result.allowedCapabilities, ["readLab"]);
  assert.deepEqual(result.deniedCapabilities, ["network", "modifyTopicState", "unknownCapability"]);
});

test("REA adapter reports blocked and never invokes upstream package", async () => {
  assert.equal(inspectRea(registry).status, "BLOCKED_NOT_READY");
  await assert.rejects(invokeRea(), { code: "CORE_EXECUTION_DISABLED" });
});

test("orchestrator creates a blocked review plan without executing a core", () => {
  const plan = createPlan({
    task: { id: "synthetic-1", goal: "Analyze a synthetic fixture", requiredCapabilities: ["readLab"] },
    registry, policy,
  });
  assert.equal(plan.status, "BLOCKED_NO_VERIFIED_CORE");
  assert.equal(plan.selectedCore, null);
  assert.equal(plan.execution, "DISABLED");
  assert.equal(plan.learnerDataAccess, "DENIED");
  assert.equal(assertPlanUnchanged(plan, plan.planHash), true);
  assert.throws(() => assertPlanUnchanged(plan, "wrong-hash"), { code: "PLAN_HASH_MISMATCH" });
  const tampered = { ...plan, task: { ...plan.task, goal: "changed after review" } };
  assert.throws(() => assertPlanUnchanged(tampered, plan.planHash), { code: "PLAN_CONTENT_TAMPERED" });
});

test("planning CLI emits a fail-closed plan from the synthetic example", () => {
  const result = spawnSync(process.execPath, ["core-orchestrator.mjs", "plan", "examples/synthetic-task.json"], { cwd: root, encoding: "utf8" });
  assert.equal(result.status, 0, result.stderr);
  const plan = JSON.parse(result.stdout);
  assert.equal(plan.task.id, "synthetic-repository-review");
  assert.equal(plan.status, "BLOCKED_NO_VERIFIED_CORE");
  assert.equal(plan.execution, "DISABLED");
});


test("CLI completes plan-review-approval-run lifecycle with the bundled synthetic fixture", () => {
  const taskPath = "examples/synthetic-task.json";
  const fixturePath = "examples/synthetic-fixture.json";
  const planned = spawnSync(process.execPath, ["core-orchestrator.mjs", "plan", taskPath], {
    cwd: root, encoding: "utf8",
  });
  assert.equal(planned.status, 0, planned.stderr);
  const plan = JSON.parse(planned.stdout);
  assert.equal(plan.localAction, "AVAILABLE_WITH_EXPLICIT_APPROVAL");
  const executed = spawnSync(process.execPath, [
    "core-orchestrator.mjs", "run", taskPath, fixturePath, plan.planHash,
  ], { cwd: root, encoding: "utf8" });
  assert.equal(executed.status, 0, executed.stderr);
  const report = JSON.parse(executed.stdout);
  assert.equal(report.result, "COMPLETED");
  assert.equal(report.executionMode, "ALLOWLISTED_IN_PROCESS_SYNTHETIC_ONLY");
  assert.equal(report.specialistCoreExecuted, false);
});

test("approved allowlisted local action executes only against a synthetic fixture", async () => {
  const plan = createPlan({
    task: {
      id: "synthetic-run-1",
      goal: "Inspect a synthetic fixture",
      requiredCapabilities: ["readLab"],
      operation: "summarizeSyntheticFixture",
    },
    registry, policy,
  });
  assert.equal(plan.status, "BLOCKED_NO_VERIFIED_CORE");
  assert.equal(plan.localAction, "AVAILABLE_WITH_EXPLICIT_APPROVAL");
  await assert.rejects(
    executePlan({ plan, approvalHash: "not-approved", fixture: { sample: true } }),
    { code: "PLAN_HASH_MISMATCH" },
  );
  const result = await executePlan({
    plan,
    approvalHash: plan.planHash,
    fixture: { synthetic: true, sampleName: "fixture-a" },
  });
  assert.equal(result.result, "COMPLETED");
  assert.equal(result.executionMode, "ALLOWLISTED_IN_PROCESS_SYNTHETIC_ONLY");
  assert.equal(result.specialistCoreExecuted, false);
  assert.equal(result.networkUsed, false);
  assert.equal(result.learnerDataAccess, "DENIED");
  assert.equal(result.fixtureKeyCount, 2);
  const { readFile } = await import("node:fs/promises");
  const report = JSON.parse(await readFile(result.reportPath, "utf8"));
  assert.equal(report.result, "COMPLETED");
});

test("local action rejects non-allowlisted operations and oversized fixtures", async () => {
  const plan = createPlan({
    task: {
      id: "synthetic-run-2",
      goal: "Attempt an unsafe operation",
      requiredCapabilities: ["readLab", "network"],
      operation: "executeShell",
    },
    registry, policy,
  });
  await assert.rejects(
    executePlan({ plan, approvalHash: plan.planHash, fixture: { synthetic: true } }),
    { code: "LOCAL_ACTION_NOT_ALLOWED" },
  );
  const safePlan = createPlan({
    task: {
      id: "synthetic-run-3",
      goal: "Inspect a synthetic fixture",
      requiredCapabilities: ["readLab"],
      operation: "summarizeSyntheticFixture",
    },
    registry, policy,
  });
  await assert.rejects(
    executePlan({ plan: safePlan, approvalHash: safePlan.planHash, fixture: { synthetic: true, payload: "x".repeat(70000) } }),
    { code: "FIXTURE_TOO_LARGE" },
  );
});


test("local action rejects fixtures not explicitly marked synthetic", async () => {
  const plan = createPlan({
    task: {
      id: "synthetic-run-4",
      goal: "Inspect a synthetic fixture",
      requiredCapabilities: ["readLab"],
      operation: "summarizeSyntheticFixture",
    },
    registry, policy,
  });
  await assert.rejects(
    executePlan({ plan, approvalHash: plan.planHash, fixture: { ordinaryData: true } }),
    { code: "NON_SYNTHETIC_FIXTURE" },
  );
});

test("LAB manager creates synthetic-only fixture and rejects path traversal", async () => {
  const lab = await createSyntheticLab({ taskId: "synthetic-2", fixture: { message: "hello", synthetic: true } });
  assert.equal(lab.manifest.dataClass, "SYNTHETIC_ONLY");
  assert.equal(lab.manifest.sourceRepositoryCopied, false);
  assert.deepEqual(await readLabFixture(lab), { message: "hello", synthetic: true });
  assert.throws(() => assertPathInsideLab(lab.directory, join(lab.directory, "..", "outside.json")), { code: "LAB_PATH_ESCAPE" });
});

test("every readiness gate is independently required and still never enables execution", () => {
  const base = registry.cores[0];
  const verifiedCore = {
    ...base,
    permissionProfile: "test",
    integration: { adapter: true, sandboxVerified: true, approved: true, active: true },
  };
  const testPolicy = { defaultEffect: "deny", profiles: { test: { readLab: true } } };
  const task = { id: "gate-check", goal: "Check readiness gates", requiredCapabilities: ["readLab"] };

  const ready = createPlan({ task, registry: { cores: [verifiedCore] }, policy: testPolicy });
  assert.equal(ready.status, "READY_FOR_HUMAN_APPROVAL");
  assert.equal(ready.selectedCore, verifiedCore.id);
  assert.equal(ready.execution, "DISABLED");
  assert.equal(ready.humanApprovalRequired, true);

  for (const gate of ["adapter", "sandboxVerified", "approved", "active"]) {
    const blockedCore = {
      ...verifiedCore,
      integration: { ...verifiedCore.integration, [gate]: false },
    };
    const blocked = createPlan({ task, registry: { cores: [blockedCore] }, policy: testPolicy });
    assert.equal(blocked.status, "BLOCKED_NO_VERIFIED_CORE", `gate ${gate} must block readiness`);
    assert.equal(blocked.selectedCore, null);
    assert.equal(blocked.execution, "DISABLED");
  }
});

test("protected capabilities remain denied even if a profile explicitly grants them", () => {
  const core = { ...registry.cores[0], permissionProfile: "overbroad" };
  const overbroadPolicy = {
    defaultEffect: "deny",
    profiles: { overbroad: { readLab: true, modifyTopicState: true, network: true } },
  };
  const result = authorizeCapabilities({
    core, policy: overbroadPolicy, requested: ["readLab", "modifyTopicState", "network"],
  });
  assert.equal(result.allowed, false);
  assert.deepEqual(result.allowedCapabilities, ["readLab"]);
  assert.deepEqual(result.deniedCapabilities, ["modifyTopicState", "network"]);
});
