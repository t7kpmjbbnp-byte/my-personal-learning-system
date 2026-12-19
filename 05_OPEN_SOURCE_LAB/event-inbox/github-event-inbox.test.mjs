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
  const rawBodyBytes = new TextEncoder().encode(JSON.stringify(overrides.payload ?? payload));
  return {
    rawBodyBytes,
    signature: signPayload(rawBodyBytes, secret),
    deliveryId: "12345678-1234-4234-8234-123456789abc",
    eventName: "workflow_run",
    secret,
    allowedRepository: repository,
    ...overrides
  };
}

test("accepts an authentic, allowlisted completed run and returns exact-byte digest", () => {
  const req = request();
  const result = ingestWorkflowRun(req);
  assert.equal(result.status, "accepted");
  assert.equal(result.event.outcome, "ci_success");
  assert.equal(result.event.headSha, "a".repeat(40));
  assert.match(result.rawBodySha256, /^[a-f0-9]{64}$/);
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
  const tooLarge = new Uint8Array(256_001);
  assert.equal(ingestWorkflowRun(request({ rawBodyBytes: tooLarge })).reason, "invalid_body_size");
  assert.equal(ingestWorkflowRun(request({ rawBodyBytes: new Uint8Array([0xff, 0xfe]) })).reason, "signature_invalid");
});

test("blocks malformed coordinator events", () => {
  assert.deepEqual(proposeNextStep(null), { state: "blocked", reason: "event_schema_invalid", actions: [] });
});

test("rejects invalid delivery identifiers before processing", () => {
  assert.equal(ingestWorkflowRun(request({ deliveryId: "bad" })).reason, "invalid_delivery_id");
});

test("rejects unsupported event headers", () => {
  assert.equal(ingestWorkflowRun(request({ eventName: "issues" })).reason, "event_not_allowlisted");
});

test("rejects missing or weak webhook secrets", () => {
  assert.equal(ingestWorkflowRun(request({ secret: "short" })).reason, "secret_not_configured");
});

test("rejects incomplete workflow run identity and invalid commit SHA", () => {
  const badId = { ...payload, workflow_run: { ...payload.workflow_run, id: 0 } };
  const badSha = { ...payload, workflow_run: { ...payload.workflow_run, head_sha: "not-a-commit" } };
  assert.equal(ingestWorkflowRun(request({ payload: badId })).reason, "run_identity_invalid");
  assert.equal(ingestWorkflowRun(request({ payload: badSha })).reason, "commit_sha_invalid");
});

test("rejects a workflow run whose status or conclusion is invalid", () => {
  const notCompleted = { ...payload, workflow_run: { ...payload.workflow_run, status: "in_progress" } };
  const unknownConclusion = { ...payload, workflow_run: { ...payload.workflow_run, conclusion: "made_up" } };
  assert.equal(ingestWorkflowRun(request({ payload: notCompleted })).reason, "workflow_run_invalid");
  assert.equal(ingestWorkflowRun(request({ payload: unknownConclusion })).reason, "workflow_run_invalid");
});

test("accepts a valid retry attempt as a distinct semantic event", () => {
  const retry = { ...payload, workflow_run: { ...payload.workflow_run, run_attempt: 2 } };
  const result = ingestWorkflowRun(request({ payload: retry, seenRunKeys: new Set([`${repository}:123456:1`]) }));
  assert.equal(result.status, "accepted");
  assert.equal(result.event.runAttempt, 2);
});

test("does not trust arbitrary external run URLs", () => {
  const externalUrl = { ...payload, workflow_run: { ...payload.workflow_run, html_url: "https://evil.example/steal" } };
  const result = ingestWorkflowRun(request({ payload: externalUrl }));
  assert.equal(result.event.runUrl, null);
});

test("verifies UTF-8 multibyte payload bytes without decoding before HMAC", () => {
  const unicodePayload = { ...payload, workflow_run: { ...payload.workflow_run, name: "Kiểm thử tiêu hóa 🧪" } };
  const req = request({ payload: unicodePayload });
  const result = ingestWorkflowRun(req);
  assert.equal(result.status, "accepted");
  assert.equal(result.event.workflowName, "Kiểm thử tiêu hóa 🧪");
});

test("rejects a signature when any exact body byte changes", () => {
  const req = request();
  const changed = req.rawBodyBytes.slice();
  changed[changed.length - 2] ^= 1;
  assert.equal(ingestWorkflowRun({ ...req, rawBodyBytes: changed }).reason, "signature_invalid");
});

test("enforces maximum size in bytes, including multibyte UTF-8", () => {
  const prefix = new TextEncoder().encode('{"padding":"');
  const suffix = new TextEncoder().encode('"}');
  const payloadBytes = new Uint8Array(256_001);
  payloadBytes.set(prefix);
  payloadBytes.set(suffix, payloadBytes.length - suffix.length);
  assert.equal(ingestWorkflowRun(request({ rawBodyBytes: payloadBytes })).reason, "invalid_body_size");
});

test("rejects correctly signed invalid UTF-8 before JSON parsing", () => {
  const rawBodyBytes = new Uint8Array([0x7b, 0x22, 0x78, 0x22, 0x3a, 0x22, 0xff, 0x22, 0x7d]);
  assert.equal(ingestWorkflowRun(request({ rawBodyBytes, signature: signPayload(rawBodyBytes, secret) })).reason, "json_invalid");
});

test("requires the exact sha256 signature prefix", () => {
  const req = request();
  assert.equal(ingestWorkflowRun({ ...req, signature: req.signature.slice(7) }).reason, "signature_invalid");
});

test("rejects string bodies; callers must supply exact request bytes", () => {
  const req = request();
  assert.equal(ingestWorkflowRun({ ...req, rawBodyBytes: new TextDecoder().decode(req.rawBodyBytes) }).reason, "invalid_body_size");
});
