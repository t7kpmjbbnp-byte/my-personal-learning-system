/** Default-deny capability gate for Core Registry. This is an application policy check, not an OS sandbox. */
export const PROTECTED_CAPABILITIES = new Set([
  "modifyLearningRecords", "modifyTopicState", "modifyEventLog",
  "modifyQuestionBank", "writeNotion", "writeCloudflareWorker",
  "deployProduction", "readSecrets", "readMainRepo", "writeMainRepo",
  "network", "executeTargetCode", "installDependencies",
]);

export function authorizeCapabilities({ core, policy, requested = [] }) {
  if (!core || !policy || !Array.isArray(requested)) {
    throw new TypeError("core, policy and requested[] are required");
  }
  const profile = policy.profiles?.[core.permissionProfile];
  const denied = [];
  const allowed = [];
  for (const capability of new Set(requested)) {
    if (typeof capability !== "string" || !/^[A-Za-z][A-Za-z0-9]*$/.test(capability)) {
      denied.push(String(capability));
      continue;
    }
    if (PROTECTED_CAPABILITIES.has(capability) || profile?.[capability] !== true) {
      denied.push(capability);
    } else {
      allowed.push(capability);
    }
  }
  return {
    allowed: denied.length === 0,
    allowedCapabilities: allowed,
    deniedCapabilities: denied,
    defaultEffect: policy.defaultEffect ?? "deny",
  };
}
