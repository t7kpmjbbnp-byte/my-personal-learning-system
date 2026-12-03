#!/usr/bin/env node
import { readFile } from "node:fs/promises";
import { resolve } from "node:path";
import { auditLegacyNotionPayloadRows } from "../src/legacy-notion-payload-audit.js";

const inputPath = process.argv[2];
if (!inputPath) {
  process.stderr.write("Usage: node sync-worker/scripts/audit-legacy-notion-payloads.mjs <read-only-export.json>\n");
  process.exit(2);
}

try {
  const input = JSON.parse(await readFile(resolve(inputPath), "utf8"));
  const report = auditLegacyNotionPayloadRows(input.rows);
  process.stdout.write(JSON.stringify(report, null, 2) + "\n");
  if (report.summary.invalid || report.summary.mismatches) process.exitCode = 2;
} catch (error) {
  process.stderr.write((error instanceof Error ? error.message : String(error)) + "\n");
  process.exitCode = 2;
}
