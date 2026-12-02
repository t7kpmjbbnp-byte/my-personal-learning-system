/** REA adapter boundary. Intentionally metadata-only until upstream runtime and sandbox are verified. */
export function inspectRea(registry) {
  const core = registry?.cores?.find((item) => item.id === "rea");
  if (!core) return { available: false, executable: false, status: "NOT_REGISTERED", reasons: ["REA is not registered"] };
  const reasons = [];
  if (core.integration?.adapter !== true) reasons.push("adapter implementation is not installed");
  if (core.integration?.sandboxVerified !== true) reasons.push("OS/process sandbox is not verified");
  if (core.integration?.approved !== true) reasons.push("human approval is missing");
  if (core.integration?.active !== true) reasons.push("core is not active");
  return {
    available: true,
    executable: false,
    status: reasons.length ? "BLOCKED_NOT_READY" : "BLOCKED_NO_EXECUTION_BACKEND",
    coreId: core.id,
    version: core.version ?? null,
    reasons: reasons.length ? reasons : ["execution backend is intentionally not implemented in Registry v1"],
  };
}

export async function invokeRea() {
  const error = new Error("REA execution is disabled: adapter, sandbox and runtime approval are not verified.");
  error.code = "CORE_EXECUTION_DISABLED";
  throw error;
}
