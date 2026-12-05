import test from "node:test";
import assert from "node:assert/strict";
import { ingestWorkflowRun, proposeNextStep, signPayload } from "./github-event-inbox.mjs";

const secret = "synthetic-test-secret-at-least-32";
const repository = "t7kpmjbbnp-byte/my-personal-learning-system";
const payload = {
  action: "completed",
  repository: { full_name: repository },
  workflow_run: {
    id: 123456,
    run_attempt: 1,
    name: "Playwright smoke",
    status: "completed",
    conclusion: "success",
    head_sha: "a".repeat(40),
    html_url: "https://github.com/example/repo/actions/runs/123456"
  }
};
function request(overrides = {}) {
  const rawBody = JSON.stringify(overrides.payload ?? payload);
  return {
    rawBody,
    signature: signPayload(rawBody, secret),
    deliveryId: "12345678-1234-4234-8234-123456789abc",
    eventName: "workflow_run",
    secret,
    allowedRepository: repository,
    ...overrides
  };
}

test("accepts an authentic, allowlisted completed run", () => {
  const result = ingestWorkflowRun(request());
  assert.equal(result.status, "accepted");
  assert.equal(result.event.outcome, "ci_success");
  assert.equal(result.event.headSha, "a".repeat(40));
});

test("rejects a forged signature", () => {
  const result = ingestWorkflowRun(request({ signature: `sha256=${"0".repeat(64)}` }));
  assert.deepEqual(result, { status: "rejected", reason: "signature_invalid" });
});

test("rejects a repository outside the allowlist", () => {
  const altered = { ...payload, repository: { full_name: "attacker/other-repo" } };
  assert.equal(ingestWorkflowRun(request({ payload: altered })).reason, "repository_not_allowlisted");
});

test("deduplicates delivery retries and semantic run attempts", () => {
  const first = ingestWorkflowRun(request());
  const deliveryReplay = ingestWorkflowRun(request({ seenDeliveryIds: new Set([first.event.deliveryId]) }));
  const semanticReplay = ingestWorkflowRun(request({ deliveryId: "22345678-1234-4234-8234-123456789abc", seenRunKeys: new Set([first.event.runKey]) }));
  assert.equal(deliveryReplay.reason, "delivery_replayed");
  assert.equal(semanticReplay.reason, "workflow_attempt_already_seen");
});

test("maps failed CI to review, never an execution action", () => {
  const failedPayload = { ...payload, workflow_run: { ...payload.workflow_run, conclusion: "failure" } };
  const result = ingestWorkflowRun(request({ payload: failedPayload }));
  assert.equal(result.status, "accepted");
  const proposal = proposeNextStep(result.event);
  assert.equal(proposal.state, "review_required");
  assert.equal(proposal.recommendation, "inspect_failed_job_logs_and_classify_failure");
  assert.deepEqual(proposal.actions, []);
  assert.ok(proposal.forbiddenActions.includes("merge"));
  assert.ok(proposal.forbiddenActions.includes("deploy"));
});

test("ignores workflow events that are not completed", () => {
  const runningPayload = { ...payload, action: "requested" };
  assert.equal(ingestWorkflowRun(request({ payload: runningPayload })).status, "ignored");
});

test("rejects malformed or oversized bodies before parsing", () => {
  assert.equal(ingestWorkflowRun(request({ rawBody: " ".repeat(256001) })).reason, "invalid_body_size");
  assert.equal(ingestWorkflowRun(request({ rawBody: "not-json" })).reason, "signature_invalid");
});

test("blocks malformed coordinator events", () => {
  assert.deepEqual(proposeNextStep(null), { state: "blocked", reason: "event_schema_invalid", actions: [] });
});
