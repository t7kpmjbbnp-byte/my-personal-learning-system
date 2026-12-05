import { createHash, createHmac, timingSafeEqual } from "node:crypto";

const MAX_BODY_BYTES = 256_000;
const ALLOWED_EVENTS = new Set(["workflow_run"]);
const ALLOWED_ACTIONS = new Set(["completed"]);
const ALLOWED_CONCLUSIONS = new Set(["success", "failure", "cancelled", "timed_out", "action_required", "neutral", "skipped", "stale"]);

function isByteArray(value) {
  return value instanceof Uint8Array;
}

function safeEqualHex(left, right) {
  if (typeof left !== "string" || typeof right !== "string" ||
      !/^[a-f0-9]{64}$/i.test(left) || !/^[a-f0-9]{64}$/i.test(right)) return false;
  const a = Buffer.from(left, "hex");
  const b = Buffer.from(right, "hex");
  return a.length === b.length && timingSafeEqual(a, b);
}

export function signPayload(rawBodyBytes, secret) {
  if (!isByteArray(rawBodyBytes)) throw new TypeError("Webhook body must be raw bytes.");
  if (typeof secret !== "string" || secret.length < 16) throw new Error("Webhook secret must be at least 16 characters.");
  return `sha256=${createHmac("sha256", secret).update(rawBodyBytes).digest("hex")}`;
}

/**
 * Verify the exact HTTP body bytes before decoding or parsing JSON.
 * Pass request.arrayBuffer() as Uint8Array; never pass decoded request text.
 */
export function ingestWorkflowRun({ rawBodyBytes, signature, deliveryId, eventName, secret, allowedRepository, seenDeliveryIds = new Set(), seenRunKeys = new Set() }) {
  if (!isByteArray(rawBodyBytes) || rawBodyBytes.byteLength === 0 || rawBodyBytes.byteLength > MAX_BODY_BYTES) {
    return { status: "rejected", reason: "invalid_body_size" };
  }
  if (typeof deliveryId !== "string" || !/^[a-f0-9-]{16,80}$/i.test(deliveryId)) {
    return { status: "rejected", reason: "invalid_delivery_id" };
  }
  if (!ALLOWED_EVENTS.has(eventName)) return { status: "rejected", reason: "event_not_allowlisted" };
  if (typeof secret !== "string" || secret.length < 16) return { status: "rejected", reason: "secret_not_configured" };

  const expected = signPayload(rawBodyBytes, secret).slice("sha256=".length);
  const supplied = typeof signature === "string" && signature.startsWith("sha256=")
    ? signature.slice("sha256=".length)
    : "";
  if (!safeEqualHex(expected, supplied)) return { status: "rejected", reason: "signature_invalid" };

  const rawBodySha256 = createHash("sha256").update(rawBodyBytes).digest("hex");
  let payload;
  try {
    const decoded = new TextDecoder("utf-8", { fatal: true }).decode(rawBodyBytes);
    payload = JSON.parse(decoded);
  } catch {
    return { status: "rejected", reason: "json_invalid" };
  }
  if (seenDeliveryIds.has(deliveryId)) return { status: "duplicate", reason: "delivery_replayed" };
  if (payload.action !== "completed" || !ALLOWED_ACTIONS.has(payload.action)) {
    return { status: "ignored", reason: "action_not_supported" };
  }
  const run = payload.workflow_run;
  if (!run || run.status !== "completed" || !ALLOWED_CONCLUSIONS.has(run.conclusion)) {
    return { status: "rejected", reason: "workflow_run_invalid" };
  }
  if (payload.repository?.full_name !== allowedRepository) {
    return { status: "rejected", reason: "repository_not_allowlisted" };
  }
  if (!Number.isSafeInteger(run.id) || run.id <= 0 || !Number.isSafeInteger(run.run_attempt) || run.run_attempt <= 0) {
    return { status: "rejected", reason: "run_identity_invalid" };
  }
  if (typeof run.head_sha !== "string" || !/^[a-f0-9]{40}$/i.test(run.head_sha)) {
    return { status: "rejected", reason: "commit_sha_invalid" };
  }
  const runKey = `${payload.repository.full_name}:${run.id}:${run.run_attempt}`;
  if (seenRunKeys.has(runKey)) return { status: "duplicate", reason: "workflow_attempt_already_seen" };

  const outcome = run.conclusion === "success" ? "ci_success" : "ci_attention_required";
  const event = Object.freeze({
    schemaVersion: 1,
    deliveryId,
    runKey,
    repository: payload.repository.full_name,
    workflowName: String(run.name || "unnamed-workflow").slice(0, 160),
    runId: run.id,
    runAttempt: run.run_attempt,
    conclusion: run.conclusion,
    headSha: run.head_sha,
    runUrl: typeof run.html_url === "string" && run.html_url.startsWith("https://github.com/") ? run.html_url : null,
    outcome
  });
  return { status: "accepted", event, rawBodySha256 };
}

/** Deterministic coordinator: emits a review task, never an execution command. */
export function proposeNextStep(event) {
  if (!event || event.schemaVersion !== 1 || !event.runKey || !event.headSha) {
    return { state: "blocked", reason: "event_schema_invalid", actions: [] };
  }
  return {
    state: "review_required",
    taskId: `ci-review:${event.runKey}`,
    outcome: event.outcome,
    recommendation: event.outcome === "ci_success"
      ? "verify_required_checks_and_review_diff"
      : "inspect_failed_job_logs_and_classify_failure",
    evidence: { repository: event.repository, runId: event.runId, runAttempt: event.runAttempt, headSha: event.headSha, runUrl: event.runUrl },
    actions: [],
    forbiddenActions: ["merge", "deploy", "write_learner_data", "modify_worker_secrets"]
  };
}
