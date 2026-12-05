import { createHash } from "node:crypto";
import { mkdir, readFile, writeFile } from "node:fs/promises";
import { pathToFileURL } from "node:url";
import { join } from "node:path";

export const TARGET = Object.freeze({
  repository: "t7kpmjbbnp-byte/my-personal-learning-system",
  pullRequest: 288,
  commit: "0e366433134d4fdeb8a3e72928e0a5e59301c0ff"
});

const ALLOWED_PREFIXES = [
  "05_OPEN_SOURCE_LAB/event-inbox/",
  ".github/workflows/event-inbox-prototype.yml"
];
const MAX_FILES = 50;
const MAX_DIFF_BYTES = 500_000;

export function sha256(value) {
  return createHash("sha256").update(value).digest("hex");
}

function isAllowedPath(filename) {
  if (typeof filename !== "string" || filename.length === 0) return false;
  if (filename.startsWith("/") || filename.includes("\\") || filename.split("/").some((part) => part === "." || part === "..")) return false;
  return ALLOWED_PREFIXES.some((prefix) => prefix.endsWith("/") ? filename.startsWith(prefix) : filename === prefix);
}

export function validateSnapshot(pr, files, requestedPr, requestedSha) {
  if (requestedPr !== TARGET.pullRequest) throw new Error("PR number is not allowlisted");
  if (requestedSha !== TARGET.commit) throw new Error("Requested commit is not the pinned audit commit");
  if (!pr || pr.number !== TARGET.pullRequest || pr.state !== "open" || pr.draft !== true) {
    throw new Error("PR metadata does not match the expected open Draft PR");
  }
  if (pr.base?.ref !== "main" || pr.base?.repo?.full_name !== TARGET.repository) {
    throw new Error("PR base repository or branch does not match the allowlist");
  }
  if (pr.head?.repo?.full_name !== TARGET.repository || pr.head?.sha !== TARGET.commit) {
    throw new Error("PR head repository or SHA does not match the pinned snapshot");
  }
  if (!Array.isArray(files) || files.length !== pr.changed_files || files.length === 0 || files.length > MAX_FILES) {
    throw new Error("Changed-file list is incomplete or outside the configured bound");
  }

  let totalBytes = 0;
  const normalized = files.map((file) => {
    if (!isAllowedPath(file.filename)) throw new Error(`Out-of-scope path rejected: ${file.filename}`);
    if (typeof file.patch !== "string" || file.patch.length === 0) {
      throw new Error(`Missing diff patch; refusing an incomplete audit packet: ${file.filename}`);
    }
    const patchBytes = Buffer.byteLength(file.patch, "utf8");
    totalBytes += patchBytes;
    return {
      path: file.filename,
      status: file.status,
      additions: file.additions,
      deletions: file.deletions,
      changes: file.changes,
      patch: file.patch,
      patchSha256: sha256(file.patch),
      patchBytes
    };
  });

  if (totalBytes > MAX_DIFF_BYTES) throw new Error("Diff exceeds the configured byte limit");
  return { files: normalized, totalDiffBytes: totalBytes };
}

async function githubJson(url, token) {
  const response = await fetch(url, {
    headers: {
      Authorization: `Bearer ${token}`,
      Accept: "application/vnd.github+json",
      "X-GitHub-Api-Version": "2022-11-28"
    },
    signal: AbortSignal.timeout(20_000)
  });
  if (!response.ok) throw new Error(`GitHub API request failed: HTTP ${response.status}`);
  return response.json();
}

export async function buildAuditPacket({ token, repository, pullRequest, expectedCommit, outputDir }) {
  if (repository !== TARGET.repository) throw new Error("Repository is not allowlisted");
  if (Number(pullRequest) !== TARGET.pullRequest) throw new Error("PR number is not allowlisted");
  if (expectedCommit !== TARGET.commit) throw new Error("Expected commit is not the pinned audit commit");
  if (!token) throw new Error("Missing GitHub read token");

  const apiRoot = `https://api.github.com/repos/${TARGET.repository}`;
  const pr = await githubJson(`${apiRoot}/pulls/${TARGET.pullRequest}`, token);
  const changedFiles = await githubJson(`${apiRoot}/pulls/${TARGET.pullRequest}/files?per_page=100`, token);
  const validated = validateSnapshot(pr, changedFiles, Number(pullRequest), expectedCommit);

  const baseDir = new URL(".", import.meta.url);
  const readLocal = (name) => readFile(new URL(name, baseDir), "utf8");
  const [readme, packet, prompt, schemaText] = await Promise.all([
    readLocal("README.md"),
    readLocal("CLAUDE_AUDIT_PACKET.md"),
    readLocal("CLAUDE_AUDIT_PROMPT.md"),
    readLocal("CLAUDE_AUDIT_RESULT.schema.json")
  ]);

  if (!prompt.includes(TARGET.commit) || !packet.includes(TARGET.commit) || !schemaText.includes(TARGET.commit)) {
    throw new Error("Audit instructions, packet, or schema are not bound to the pinned commit");
  }

  const schema = JSON.parse(schemaText);
  if (schema.properties?.reviewed_commit?.const !== TARGET.commit || schema.properties?.pull_request?.const !== TARGET.pullRequest) {
    throw new Error("Audit result schema is not bound to the expected PR snapshot");
  }

  const manifest = {
    schemaVersion: 1,
    generatedAt: new Date().toISOString(),
    repository: TARGET.repository,
    pullRequest: TARGET.pullRequest,
    reviewedCommit: TARGET.commit,
    prState: pr.state,
    draft: pr.draft,
    baseBranch: pr.base.ref,
    headBranch: pr.head.ref,
    changedFileCount: validated.files.length,
    totalDiffBytes: validated.totalDiffBytes,
    files: validated.files.map(({ path, status, additions, deletions, changes, patchSha256, patchBytes }) => ({
      path, status, additions, deletions, changes, patchSha256, patchBytes
    })),
    auditPromptSha256: sha256(prompt),
    auditPacketSha256: sha256(packet),
    schemaSha256: sha256(schemaText),
    sourceDiffSha256: sha256(JSON.stringify(validated.files))
  };

  const sourceDiff = {
    trust: "UNTRUSTED_PR_SOURCE",
    repository: TARGET.repository,
    pullRequest: TARGET.pullRequest,
    reviewedCommit: TARGET.commit,
    files: validated.files
  };

  const output = outputDir || "audit-packet";
  await mkdir(output, { recursive: true });
  await Promise.all([
    writeFile(join(output, "README.md"), readme),
    writeFile(join(output, "CLAUDE_AUDIT_PACKET.md"), packet),
    writeFile(join(output, "CLAUDE_AUDIT_PROMPT.md"), prompt),
    writeFile(join(output, "CLAUDE_AUDIT_RESULT.schema.json"), schemaText),
    writeFile(join(output, "source-diff.json"), JSON.stringify(sourceDiff, null, 2) + "\n"),
    writeFile(join(output, "manifest.json"), JSON.stringify(manifest, null, 2) + "\n")
  ]);

  return manifest;
}

async function main() {
  const manifest = await buildAuditPacket({
    token: process.env.GITHUB_TOKEN,
    repository: process.env.GITHUB_REPOSITORY,
    pullRequest: process.env.AUDIT_PR_NUMBER,
    expectedCommit: process.env.AUDIT_EXPECTED_COMMIT,
    outputDir: process.env.AUDIT_OUTPUT_DIR || "audit-packet"
  });
  console.log(`Static audit packet prepared: ${manifest.changedFileCount} files, ${manifest.totalDiffBytes} diff bytes.`);
  console.log("No Anthropic API request was made.");
}

if (process.argv[1] && import.meta.url === pathToFileURL(process.argv[1]).href) {
  main().catch((error) => {
    console.error(`AUDIT_PACKET_INCOMPLETE: ${error.message}`);
    process.exitCode = 1;
  });
}
