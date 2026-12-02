#!/usr/bin/env node
/**
 * SÁCH TRỜI Core Registry v1
 * Node.js standard-library only. Metadata/policy checker; never executes a core.
 */
import { readFile } from "node:fs/promises";
import { authorizeCapabilities } from "./permission-gate.mjs";

const here = new URL(".", import.meta.url);
const readJson = async (name) => JSON.parse(await readFile(new URL(name, here), "utf8"));

async function load() {
  const [registry, policy] = await Promise.all([
    readJson("cores.json"),
    readJson("permissions.json"),
  ]);
  return { registry, policy };
}

function validate({ registry, policy }) {
  const errors = [];
  if (registry.schemaVersion !== 1) errors.push("Unsupported registry schemaVersion");
  if (policy.schemaVersion !== 1 || policy.defaultEffect !== "deny") {
    errors.push("Policy must use schemaVersion 1 and defaultEffect=deny");
  }
  if (!Array.isArray(registry.cores)) errors.push("cores must be an array");
  const ids = new Set();
  for (const core of registry.cores ?? []) {
    if (!core.id || ids.has(core.id)) errors.push(`Missing or duplicate core id: ${core.id ?? "(empty)"}`);
    ids.add(core.id);
    if (!core.name || !core.role || !core.status) errors.push(`Incomplete core metadata: ${core.id}`);
    if (!policy.profiles?.[core.permissionProfile]) errors.push(`Unknown permission profile for ${core.id}`);
    if (core.integration?.active && !core.integration?.approved) {
      errors.push(`Unsafe state: ${core.id} is active without approval`);
    }
  }
  const protectedKeys = ["modifyLearningRecords", "modifyTopicState", "modifyEventLog", "modifyQuestionBank", "writeNotion", "writeCloudflareWorker", "deployProduction", "readSecrets"];
  for (const [name, profile] of Object.entries(policy.profiles ?? {})) {
    for (const key of protectedKeys) {
      if (profile[key] !== false) errors.push(`Protected capability must be explicitly false: ${name}.${key}`);
    }
  }
  return errors;
}

async function main() {
  const command = process.argv[2] ?? "list";
  const { registry, policy } = await load();
  const errors = validate({ registry, policy });

  if (command === "validate") {
    if (errors.length) {
      console.error("INVALID");
      for (const error of errors) console.error("- " + error);
      process.exitCode = 1;
    } else {
      console.log(`VALID: ${registry.cores.length} cores; default-deny policy; protected learning data locked.`);
    }
    return;
  }

  if (errors.length) {
    console.error("Registry invalid; refusing operation.");
    for (const error of errors) console.error("- " + error);
    process.exitCode = 1;
    return;
  }

  if (command === "list") {
    for (const core of registry.cores) {
      console.log(`${core.id.padEnd(12)} ${(core.status ?? "").padEnd(12)} ${core.name} (${core.version ?? "version unverified"})`);
    }
    return;
  }

  if (command === "check") {
    const [, , , coreId, capability] = process.argv;
    const core = registry.cores.find((item) => item.id === coreId);
    if (!core || !capability) {
      console.error("Usage: node core-registry.mjs check <core-id> <capability>");
      process.exitCode = 2;
      return;
    }
    const decision = authorizeCapabilities({ core, policy, requested: [capability] });
    const allowed = decision.allowed;
    console.log(`${allowed ? "ALLOW" : "DENY"} ${coreId} ${capability}`);
    if (!allowed) process.exitCode = 3;
    return;
  }

  console.error("Commands: list | validate | check <core-id> <capability>");
  process.exitCode = 2;
}

main().catch((error) => {
  console.error(error.message);
  process.exitCode = 1;
});
