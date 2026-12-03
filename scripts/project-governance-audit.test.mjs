import test from "node:test";
import assert from "node:assert/strict";
import { spawnSync } from "node:child_process";
import { fileURLToPath } from "node:url";
import { classifyBranch, findDuplicateOpenPRs, inspectEngineeringIssues, parseCommitLog } from "./project-governance-audit.mjs";

test("default branch is never marked stale", () => {
  assert.equal(classifyBranch({ isDefault: true, ageDays: 900, ahead: 20 }), "default");
});

test("open PR takes precedence over age and divergence", () => {
  assert.equal(classifyBranch({ hasOpenPR: true, ageDays: 900, ahead: 50 }), "active-open-pr");
});

test("ancestor branch is reported as merged or contained, not deleted", () => {
  assert.equal(classifyBranch({ ahead: 0, behind: 80, ageDays: 500 }), "merged-or-contained-in-main");
});


test("squash-merged PR branch is not mislabeled as unlinked", () => {
  assert.equal(classifyBranch({ hasMergedPR: true, ahead: 5, behind: 12, ageDays: 2 }), "merged-pr-retained-needs-review");
});

test("merged PR branch already contained in main remains classified as contained", () => {
  assert.equal(classifyBranch({ hasMergedPR: true, ahead: 0, behind: 12, ageDays: 2 }), "merged-or-contained-in-main");
});

test("old divergent unlinked branch is only a stale candidate", () => {
  assert.equal(classifyBranch({ ahead: 3, behind: 120, ageDays: 45 }), "stale-candidate");
});

test("recent unlinked branch requires review rather than stale classification", () => {
  assert.equal(classifyBranch({ ahead: 2, behind: 4, ageDays: 4 }), "unlinked-needs-review");
});

test("commit log parser captures every commit field and parent list", () => {
  const raw = [
    "abc123\\x1fparent1 parent2\\x1f2026-12-03T00:00:00Z\\x1f2026-12-03T00:01:00Z\\x1fbranch-only change",
    "def456\\x1f\\x1f2026-12-02T00:00:00Z\\x1f2026-12-02T00:01:00Z\\x1froot commit"
  ].join("\\n");
  assert.deepEqual(parseCommitLog(raw), [
    { sha: "abc123", parents: ["parent1", "parent2"], authorDate: "2026-12-03T00:00:00Z", committerDate: "2026-12-03T00:01:00Z", subject: "branch-only change" },
    { sha: "def456", parents: [], authorDate: "2026-12-02T00:00:00Z", committerDate: "2026-12-02T00:01:00Z", subject: "root commit" }
  ]);
});

test("commit log parser returns an empty list for an empty log", () => {
  assert.deepEqual(parseCommitLog(""), []);
});

test("duplicate open PR head/base pair is detected", () => {
  const pulls = [
    { number: 10, state: "open", head: { ref: "feat/a", repo: { full_name: "o/r" } }, base: { ref: "main" } },
    { number: 11, state: "open", head: { ref: "feat/a", repo: { full_name: "o/r" } }, base: { ref: "main" } }
  ];
  assert.deepEqual(findDuplicateOpenPRs(pulls), [{ key: "o/r:feat/a→main", first: 10, duplicate: 11 }]);
});

test("learning update issues are excluded from engineering metadata checks", () => {
  const result = inspectEngineeringIssues([
    { number: 1, title: "[LEARNING UPDATE] Study record", body: "progress", assignees: [] },
    { number: 2, title: "Kiểm thử parser lần 3", body: "CURRENT_STATE\nMISTAKES\nREVIEW_HISTORY\nCLINICAL_CASES", assignees: [] },
    { number: 3, title: "Kiểm tra hệ thống", body: "Đây là bản ghi thử nghiệm.", assignees: [] }
  ]);
  assert.equal(result.engineeringIssueCount, 0);
  assert.deepEqual(result.findings, []);
});

test("engineering issue reports missing task ID, owner and acceptance criteria", () => {
  const result = inspectEngineeringIssues([
    { number: 22, title: "P0 governance", body: "A task", assignees: [] }
  ]);
  assert.deepEqual(result.findings.map(item => item.code), [
    "missing-task-id", "missing-accountable-assignee", "missing-acceptance-criteria"
  ]);
});

test("duplicate Task-ID is reported", () => {
  const result = inspectEngineeringIssues([
    { number: 1, title: "A", body: "- **Task-ID:** ST-P0-001\nAcceptance criteria: pass", assignees: [{ login: "owner" }] },
    { number: 2, title: "B", body: "- **Task-ID:** ST-P0-001\nAcceptance criteria: pass", assignees: [{ login: "owner" }] }
  ]);
  assert.equal(result.findings.filter(item => item.code === "duplicate-task-id").length, 1);
});


test("CLI entrypoint executes portably and reports missing configuration", () => {
  const script = fileURLToPath(new URL("./project-governance-audit.mjs", import.meta.url));
  const result = spawnSync(process.execPath, [script], {
    encoding: "utf8",
    env: { ...process.env, GITHUB_REPOSITORY: "", GITHUB_TOKEN: "" }
  });
  assert.equal(result.status, 1);
  assert.match(result.stderr, /GITHUB_REPOSITORY and GITHUB_TOKEN are required/);
});


test("engineering issue reports multiple assignees when ownership is ambiguous", () => {
  const result = inspectEngineeringIssues([
    {
      number: 23,
      title: "P1 learning engine",
      body: "- **Task-ID:** ST-P1-001\nAcceptance criteria: pass",
      assignees: [{ login: "owner-a" }, { login: "owner-b" }]
    }
  ]);
  assert.deepEqual(result.findings, [
    { code: "multiple-accountable-assignees", issue: 23, count: 2 }
  ]);
});
