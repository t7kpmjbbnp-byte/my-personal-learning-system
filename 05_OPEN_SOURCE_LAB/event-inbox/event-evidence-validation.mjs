const CONCLUSIONS = new Set(["success", "failure", "cancelled", "timed_out", "action_required", "neutral", "skipped", "stale"]);
const OUTCOMES = new Set(["ci_success", "ci_attention_required"]);

export function validateNormalizedEvidence(event, rawBodySha256, receivedAt) {
  if (!event || typeof event !== "object" || Array.isArray(event) ||
      event.schemaVersion !== 1 ||
      typeof event.deliveryId !== "string" || !/^[a-f0-9-]{16,80}$/i.test(event.deliveryId) ||
      typeof event.repository !== "string" || !/^[A-Za-z0-9_.-]{1,100}\/[A-Za-z0-9_.-]{1,100}$/.test(event.repository) ||
      !Number.isSafeInteger(event.runId) || event.runId <= 0 ||
      !Number.isSafeInteger(event.runAttempt) || event.runAttempt <= 0 ||
      event.runKey !== `${event.repository}:${event.runId}:${event.runAttempt}` ||
      typeof event.workflowName !== "string" || event.workflowName.length < 1 || event.workflowName.length > 160 ||
      typeof event.conclusion !== "string" || !CONCLUSIONS.has(event.conclusion) ||
      typeof event.headSha !== "string" || !/^[a-f0-9]{40}$/i.test(event.headSha) ||
      !OUTCOMES.has(event.outcome) ||
      event.outcome !== (event.conclusion === "success" ? "ci_success" : "ci_attention_required") ||
      !(event.runUrl === null || (typeof event.runUrl === "string" && /^https:\/\/github\.com\/[A-Za-z0-9_.-]+\/[A-Za-z0-9_.-]+\/actions\/runs\/[0-9]+(?:\?.*)?$/.test(event.runUrl))) ||
      typeof rawBodySha256 !== "string" || !/^[a-f0-9]{64}$/i.test(rawBodySha256) ||
      typeof receivedAt !== "string" || !Number.isFinite(Date.parse(receivedAt))) {
    return false;
  }
  return true;
}
