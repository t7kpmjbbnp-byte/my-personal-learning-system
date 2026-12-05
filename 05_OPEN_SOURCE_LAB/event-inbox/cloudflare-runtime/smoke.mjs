import assert from "node:assert/strict";

const baseUrl = process.env.EVENT_INBOX_TEST_URL || "http://127.0.0.1:8791";
const phase = process.argv[2];

async function get(path) {
  const response = await fetch(baseUrl + path);
  assert.equal(response.status, 200, `GET ${path} returned ${response.status}`);
  return response.json();
}

async function post(path, body) {
  const response = await fetch(baseUrl + path, {
    method: "POST",
    headers: { "content-type": "application/json" },
    body: JSON.stringify(body)
  });
  assert.equal(response.status, 200, `POST ${path} returned ${response.status}`);
  return response.json();
}

const event = {
  schemaVersion: 1,
  deliveryId: "52345678-1234-4234-8234-123456789abc",
  runKey: "t7kpmjbbnp-byte/my-personal-learning-system:987654:1",
  repository: "t7kpmjbbnp-byte/my-personal-learning-system",
  workflowName: "Synthetic workflow",
  runId: 987654,
  runAttempt: 1,
  conclusion: "success",
  headSha: "b".repeat(40),
  runUrl: "https://github.com/t7kpmjbbnp-byte/my-personal-learning-system/actions/runs/987654",
  outcome: "ci_success"
};
const digest = "c".repeat(64);

if (phase === "seed") {
  assert.deepEqual(await get("/health"), { ok: true, runtime: "wrangler-local-do" });

  assert.equal((await post("/accept", {
    event, rawBodySha256: digest, receivedAt: "2026-12-05T05:00:00.000Z"
  })).status, "accepted");

  assert.deepEqual(await post("/accept", {
    event, rawBodySha256: digest, receivedAt: "2026-12-05T05:00:01.000Z"
  }), { status: "duplicate", reason: "delivery_replayed" });

  assert.deepEqual(await post("/accept", {
    event: { ...event, deliveryId: "62345678-1234-4234-8234-123456789abc" },
    rawBodySha256: digest,
    receivedAt: "2026-12-05T05:00:02.000Z"
  }), { status: "duplicate", reason: "workflow_attempt_already_seen" });

  assert.deepEqual(await post("/enqueue", { now: "2026-12-05T05:00:03.000Z" }), { enqueued: 1 });
  assert.deepEqual(await post("/enqueue", { now: "2026-12-05T05:00:04.000Z" }), { enqueued: 0 });

  const claim = await post("/claim", {
    workerId: "runtime-test-worker",
    now: "2026-12-05T05:00:05.000Z",
    leaseMs: 60_000
  });
  assert.equal(claim.status, "claimed");
  assert.ok(claim.lease_token);

  assert.deepEqual(await post("/mark-review-required", {
    taskId: claim.task_id,
    workerId: "wrong-worker",
    leaseToken: claim.lease_token,
    now: "2026-12-05T05:00:06.000Z"
  }), { status: "blocked", reason: "claim_not_owned" });

  assert.deepEqual(await post("/mark-review-required", {
    taskId: claim.task_id,
    workerId: "runtime-test-worker",
    leaseToken: claim.lease_token,
    now: "2026-12-05T05:00:07.000Z"
  }), { status: "review_required", taskId: claim.task_id });

  const snapshot = await get("/snapshot");
  assert.equal(snapshot.events.length, 1);
  assert.equal(snapshot.eventTransitions.length, 1);
  assert.equal(snapshot.tasks.length, 1);
  assert.equal(snapshot.tasks[0].status, "review_required");
  assert.equal(snapshot.taskTransitions.length, 3);
  process.stdout.write("Local Workers runtime seed phase passed.\n");
} else if (phase === "verify") {
  assert.deepEqual(await get("/health"), { ok: true, runtime: "wrangler-local-do" });
  const snapshot = await get("/snapshot");
  assert.equal(snapshot.events.length, 1, "event evidence survived dev-server restart");
  assert.equal(snapshot.eventTransitions.length, 1);
  assert.equal(snapshot.tasks.length, 1, "coordinator task survived dev-server restart");
  assert.equal(snapshot.tasks[0].status, "review_required");
  assert.equal(snapshot.tasks[0].attempts, 1);
  assert.equal(snapshot.taskTransitions.length, 3);

  assert.deepEqual(await post("/accept", {
    event, rawBodySha256: digest, receivedAt: "2026-12-05T05:00:08.000Z"
  }), { status: "duplicate", reason: "delivery_replayed" });
  assert.deepEqual(await post("/enqueue", { now: "2026-12-05T05:00:09.000Z" }), { enqueued: 0 });
  process.stdout.write("Local Workers runtime restart/persistence phase passed.\n");
} else {
  throw new Error("Usage: node smoke.mjs <seed|verify>");
}
