#!/usr/bin/env node
/**
 * Read-only SÁCH TRỜI project governance audit.
 * Uses GitHub REST read endpoints and already-fetched local git refs.
 * It never mutates GitHub, branches, issues, PRs, learner data, or deployments.
 */
import { execFileSync } from "node:child_process";
import { writeFile } from "node:fs/promises";
import { resolve } from "node:path";
import { fileURLToPath } from "node:url";

const API = "https://api.github.com";
const STALE_DAYS = 30;

function git(args) {
  try {
    return execFileSync("git", args, { encoding: "utf8", stdio: ["ignore", "pipe", "ignore"] }).trim();
  } catch {
    return null;
  }
}

async function apiJson(path, token) {
  const response = await fetch(`${API}${path}`, {
    headers: {
      Accept: "application/vnd.github+json",
      Authorization: `Bearer ${token}`,
      "X-GitHub-Api-Version": "2022-11-28",
      "User-Agent": "sach-troi-project-governance-audit"
    }
  });
  if (!response.ok) throw new Error(`GitHub API ${response.status} for ${path}`);
  return response.json();
}

async function allPages(path, token) {
  const out = [];
  for (let page = 1; page <= 30; page += 1) {
    const separator = path.includes("?") ? "&" : "?";
    const rows = await apiJson(`${path}${separator}per_page=100&page=${page}`, token);
    if (!Array.isArray(rows)) throw new Error(`Expected array from ${path}`);
    out.push(...rows);
    if (rows.length < 100) return out;
  }
  throw new Error(`Pagination safety limit reached for ${path}`);
}

export function classifyBranch({ isDefault = false, hasOpenPR = false, hasMergedPR = false, hasClosedUnmergedPR = false, ahead, ageDays }) {
  if (isDefault) return "default";
  if (hasOpenPR) return "active-open-pr";
  if (Number.isInteger(ahead) && ahead === 0) return "merged-or-contained-in-main";
  // Squash-merged PR heads are often not ancestors of main. Preserve the
  // association so those retained branches are not mislabeled as unlinked.
  if (hasMergedPR) return "merged-pr-retained-needs-review";
  if (hasClosedUnmergedPR) return "closed-pr-needs-triage";
  if (Number.isFinite(ageDays) && ageDays >= STALE_DAYS && Number.isInteger(ahead) && ahead > 0) return "stale-candidate";
  if (Number.isInteger(ahead)) return "unlinked-needs-review";
  return "local-ref-unavailable";
}

export function parseCommitLog(raw) {
  if (typeof raw !== "string" || !raw.trim()) return [];
  return raw.trim().split(/\\r?\\n/).map(line => {
    const [sha, parentsRaw, authorDate, committerDate, subject] = line.split("\\x1f");
    if (!sha) return null;
    return {
      sha,
      parents: parentsRaw ? parentsRaw.split(" ").filter(Boolean) : [],
      authorDate: authorDate ?? null,
      committerDate: committerDate ?? null,
      subject: subject ?? ""
    };
  }).filter(Boolean);
}

function localCommitInventory(defaultBranch) {
  const mainRef = `refs/remotes/origin/${defaultBranch}`;
  const mainLog = git(["log", mainRef, "--format=%H%x1f%P%x1f%aI%x1f%cI%x1f%s"]);
  const branchOnlyLog = git(["log", "--remotes", "--not", mainRef, "--format=%H%x1f%P%x1f%aI%x1f%cI%x1f%s"]);
  if (mainLog === null || branchOnlyLog === null) {
    return { localRefsAvailable: false, mainReachableCount: null, branchOnlyCommitCount: null, allRemoteReachableCount: null, commits: [] };
  }
  const mainCommits = parseCommitLog(mainLog).map(commit => ({ ...commit, reachableFromMain: true }));
  const branchOnlyCommits = parseCommitLog(branchOnlyLog).map(commit => ({ ...commit, reachableFromMain: false }));
  const commits = [...mainCommits, ...branchOnlyCommits]
    .sort((a, b) => (Date.parse(b.committerDate ?? "") || 0) - (Date.parse(a.committerDate ?? "") || 0));
  return {
    localRefsAvailable: true,
    mainReachableCount: mainCommits.length,
    branchOnlyCommitCount: branchOnlyCommits.length,
    allRemoteReachableCount: commits.length,
    commits
  };
}

export function findDuplicateOpenPRs(pulls) {
  const seen = new Map();
  const duplicates = [];
  for (const pr of pulls.filter(item => item.state === "open")) {
    const key = `${pr.head?.repo?.full_name ?? ""}:${pr.head?.ref ?? ""}→${pr.base?.ref ?? ""}`;
    if (seen.has(key)) duplicates.push({ key, first: seen.get(key), duplicate: pr.number });
    else seen.set(key, pr.number);
  }
  return duplicates;
}

function isLearningRecord(issue) {
  const title = issue.title ?? "";
  const body = issue.body ?? "";
  if (/^\[?LEARNING UPDATE\]?/i.test(title)) return true;
  if (/UPDATE_TYPE\s*:/i.test(body)) return true;
  if (/(bản ghi thử nghiệm|dữ liệu kiểm thử|kiểm thử workflow)/i.test(body)) return true;
  return /(kiểm|test|parser|dịch báng)/i.test(title)
    && /(CURRENT_STATE|MISTAKES|REVIEW_HISTORY|CLINICAL_CASES)/i.test(body);
}

export function inspectEngineeringIssues(issues) {
  const engineering = issues.filter(issue => !isLearningRecord(issue));
  const taskIds = new Map();
  const findings = [];
  for (const issue of engineering) {
    const body = issue.body ?? "";
    const id = body.match(/^\s*(?:[-*]\s*)?(?:\*\*)?Task-ID:(?:\*\*)?\s*([A-Za-z0-9._-]+)\s*$/im)?.[1];
    if (id) {
      if (taskIds.has(id)) findings.push({ code: "duplicate-task-id", taskId: id, issues: [taskIds.get(id), issue.number] });
      else taskIds.set(id, issue.number);
    } else {
      findings.push({ code: "missing-task-id", issue: issue.number });
    }
    if (!(issue.assignees?.length)) {
      findings.push({ code: "missing-accountable-assignee", issue: issue.number });
    } else if (issue.assignees.length !== 1) {
      findings.push({ code: "multiple-accountable-assignees", issue: issue.number, count: issue.assignees.length });
    }
    if (!/(acceptance criteria|tiêu chí nghiệm thu|tiêu chí chấp nhận)/i.test(body)) {
      findings.push({ code: "missing-acceptance-criteria", issue: issue.number });
    }
  }
  return { engineeringIssueCount: engineering.length, findings };
}

function localBranchFacts(branch, defaultBranch, nowMs) {
  const ref = `refs/remotes/origin/${branch.name}`;
  const mainRef = `refs/remotes/origin/${defaultBranch}`;
  const commitDate = git(["show", "-s", "--format=%cI", ref]);
  const commitSha = git(["rev-parse", ref]);
  const counts = git(["rev-list", "--left-right", "--count", `${mainRef}...${ref}`]);
  if (!commitDate || !commitSha || !counts) return { localRefAvailable: false, commitSha: branch.commit?.sha ?? null };
  const [behindRaw, aheadRaw] = counts.split(/\s+/);
  const behind = Number(behindRaw);
  const ahead = Number(aheadRaw);
  const ageDays = Math.max(0, (nowMs - Date.parse(commitDate)) / 86_400_000);
  return { localRefAvailable: true, commitSha, commitDate, behind, ahead, ageDays: Number(ageDays.toFixed(1)) };
}

export async function runAudit({ repo, token, now = new Date() }) {
  if (!repo || !token) throw new Error("GITHUB_REPOSITORY and GITHUB_TOKEN are required");
  const [meta, branches, pulls, rawIssues] = await Promise.all([
    apiJson(`/repos/${repo}`, token),
    allPages(`/repos/${repo}/branches`, token),
    allPages(`/repos/${repo}/pulls?state=all`, token),
    allPages(`/repos/${repo}/issues?state=open`, token)
  ]);
  const issues = rawIssues.filter(item => !item.pull_request);
  const openPulls = pulls.filter(item => item.state === "open");
  const nowMs = now.getTime();
  const branchRows = branches.map(branch => {
    const associated = pulls.filter(pr => pr.head?.repo?.full_name === repo && pr.head?.ref === branch.name);
    const facts = localBranchFacts(branch, meta.default_branch, nowMs);
    const status = classifyBranch({
      isDefault: branch.name === meta.default_branch,
      hasOpenPR: associated.some(pr => pr.state === "open"),
      hasMergedPR: associated.some(pr => pr.state === "closed" && Boolean(pr.merged_at)),
      hasClosedUnmergedPR: associated.some(pr => pr.state === "closed" && !pr.merged_at),
      ahead: facts.ahead,
      ageDays: facts.ageDays
    });
    return {
      name: branch.name,
      sha: facts.commitSha ?? branch.commit?.sha ?? null,
      protectedFlag: branch.protected === true,
      status,
      ...facts
    };
  });
  const issueAudit = inspectEngineeringIssues(issues);
  const duplicateOpenPRs = findDuplicateOpenPRs(openPulls);
  const commitInventory = localCommitInventory(meta.default_branch);
  const prefixCounts = {};
  for (const branch of branchRows) {
    const prefix = branch.name.includes("/") ? branch.name.split("/")[0] : "(root)";
    prefixCounts[prefix] = (prefixCounts[prefix] ?? 0) + 1;
  }
  const mainRow = branchRows.find(row => row.name === meta.default_branch);
  const report = {
    schemaVersion: 1,
    generatedAt: now.toISOString(),
    repository: repo,
    defaultBranch: meta.default_branch,
    defaultBranchSha: mainRow?.sha ?? null,
    branchCount: branches.length,
    branchPrefixCounts: prefixCounts,
    branchStatusCounts: Object.fromEntries([...new Set(branchRows.map(row => row.status))].map(status => [status, branchRows.filter(row => row.status === status).length])),
    branches: branchRows,
    commitInventory,
    pullRequests: pulls.map(pr => ({
      number: pr.number, title: pr.title, state: pr.state, merged: Boolean(pr.merged_at),
      head: pr.head?.ref, headSha: pr.head?.sha, base: pr.base?.ref,
      updatedAt: pr.updated_at, url: pr.html_url
    })),
    openPullRequestCount: openPulls.length,
    duplicateOpenPulls: duplicateOpenPRs,
    openIssueCount: issues.length,
    engineeringIssueAudit: issueAudit,
    safety: {
      mode: "read-only",
      mutatesGitHub: false,
      mutatesLearnerData: false,
      deploys: false,
      deletesBranches: false,
      staleBranchAction: "human-review-only",
      missingMetadataAction: "report-only"
    }
  };
  return report;
}

async function main() {
  const repo = process.env.GITHUB_REPOSITORY;
  const token = process.env.GITHUB_TOKEN;
  const output = process.argv[2] ?? "project-governance-report.json";
  const report = await runAudit({ repo, token });
  await writeFile(output, JSON.stringify(report, null, 2) + "\n", "utf8");
  console.log(`Governance audit: ${report.repository}`);
  console.log(`Branches: ${report.branchCount}; open PRs: ${report.openPullRequestCount}; open issues: ${report.openIssueCount}`);
  console.log("Branch states:", JSON.stringify(report.branchStatusCounts));
  console.log("Duplicate open PRs:", report.duplicateOpenPulls.length);
  console.log("Engineering metadata findings:", report.engineeringIssueAudit.findings.length);
  if (report.duplicateOpenPulls.length || report.engineeringIssueAudit.findings.some(item => item.code === "duplicate-task-id")) {
    process.exitCode = 1;
  }
}

if (process.argv[1] && resolve(process.argv[1]) === fileURLToPath(import.meta.url)) {
  main().catch(error => { console.error(error.message); process.exitCode = 1; });
}
