import test from "node:test";
import assert from "node:assert/strict";
import { validateNormalizedEvidence } from "./event-evidence-validation.mjs";
import { isLoopbackRequest } from "./local-only-boundary.mjs";

const validEvent = {
  schemaVersion: 1,
  deliveryId: "12345678-1234-4234-8234-123456789abc",
  runKey: "owner/repo:123:2",
  repository: "owner/repo",
  workflowName: "CI validation",
  runId: 123,
  runAttempt: 2,
  conclusion: "failure",
  headSha: "a".repeat(40),
  runUrl: "https://github.com/owner/repo/actions/runs/123",
  outcome: "ci_attention_required"
};
const digest = "b".repeat(64);
const receivedAt = "2026-12-05T07:00:00.000Z";

test("accepts a complete normalized evidence record", () => {
  assert.equal(validateNormalizedEvidence(validEvent, digest, receivedAt), true);
});

test("rejects incomplete fields and inconsistent run identity", () => {
  for (const event of [
    { ...validEvent, workflowName: "" },
    { ...validEvent, workflowName: "x".repeat(161) },
    { ...validEvent, runKey: "owner/repo:123:1" },
    { ...validEvent, runAttempt: 0 },
    { ...validEvent, repository: "not-a-repository" },
    { ...validEvent, runUrl: "https://evil.example/actions/123" },
    { ...validEvent, outcome: "ci_success" },
    { ...validEvent, conclusion: "unknown" }
  ]) {
    assert.equal(validateNormalizedEvidence(event, digest, receivedAt), false);
  }
});

test("rejects malformed digest and timestamp", () => {
  assert.equal(validateNormalizedEvidence(validEvent, "not-a-digest", receivedAt), false);
  assert.equal(validateNormalizedEvidence(validEvent, digest, "not-a-date"), false);
});

test("loopback test boundary allows only local hostnames", () => {
  assert.equal(isLoopbackRequest(new Request("http://127.0.0.1:8791/health")), true);
  assert.equal(isLoopbackRequest(new Request("http://localhost:8791/health")), true);
  assert.equal(isLoopbackRequest(new Request("http://[::1]:8791/health")), true);
  assert.equal(isLoopbackRequest(new Request("https://example.com/health")), false);
  assert.equal(isLoopbackRequest({ url: "not a URL" }), false);
});
