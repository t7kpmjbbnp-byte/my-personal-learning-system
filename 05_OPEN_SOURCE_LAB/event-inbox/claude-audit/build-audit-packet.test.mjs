import test from "node:test";
import assert from "node:assert/strict";
import { TARGET, validateSnapshot, sha256 } from "./build-audit-packet.mjs";

const pr = {
  number: TARGET.pullRequest,
  state: "open",
  draft: true,
  base: { ref: "main", repo: { full_name: TARGET.repository } },
  head: { ref: "feat/example", sha: TARGET.commit, repo: { full_name: TARGET.repository } },
  changed_files: 1
};
const file = {
  filename: "05_OPEN_SOURCE_LAB/event-inbox/example.mjs",
  status: "added",
  additions: 1,
  deletions: 0,
  changes: 1,
  patch: "+export const safe = true;"
};

test("accepts only the exact pinned PR snapshot and allowlisted diff", () => {
  const result = validateSnapshot(pr, [file], 288, TARGET.commit);
  assert.equal(result.files.length, 1);
  assert.equal(result.totalDiffBytes, Buffer.byteLength(file.patch));
  assert.equal(result.files[0].patchSha256, sha256(file.patch));
});

test("rejects a moving or unexpected commit", () => {
  assert.throws(() => validateSnapshot({ ...pr, head: { ...pr.head, sha: "a".repeat(40) } }, [file], 288, TARGET.commit), /pinned snapshot/);
  assert.throws(() => validateSnapshot(pr, [file], 288, "a".repeat(40)), /pinned audit commit/);
});

test("rejects a PR outside the hard-coded allowlist", () => {
  assert.throws(() => validateSnapshot(pr, [file], 289, TARGET.commit), /PR number is not allowlisted/);
});

test("rejects paths outside the audit scope and path traversal", () => {
  assert.throws(() => validateSnapshot(pr, [{ ...file, filename: ".github/workflows/deploy.yml" }], 288, TARGET.commit), /Out-of-scope path/);
  assert.throws(() => validateSnapshot(pr, [{ ...file, filename: "05_OPEN_SOURCE_LAB/event-inbox/../secrets.txt" }], 288, TARGET.commit), /Out-of-scope path/);
});

test("fails closed when a patch is missing or the file list is incomplete", () => {
  assert.throws(() => validateSnapshot(pr, [{ ...file, patch: undefined }], 288, TARGET.commit), /Missing diff patch/);
  assert.throws(() => validateSnapshot({ ...pr, changed_files: 2 }, [file], 288, TARGET.commit), /incomplete/);
});

test("rejects out-of-scope PR base and non-Draft state", () => {
  assert.throws(() => validateSnapshot({ ...pr, draft: false }, [file], 288, TARGET.commit), /open Draft PR/);
  assert.throws(() => validateSnapshot({ ...pr, base: { ref: "release", repo: { full_name: TARGET.repository } } }, [file], 288, TARGET.commit), /base repository or branch/);
});
