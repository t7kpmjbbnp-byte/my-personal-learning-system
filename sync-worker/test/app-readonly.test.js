import test from "node:test";
import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";
import { runInNewContext } from "node:vm";

const html = await readFile(new URL("../../03_KNOWLEDGE_GRAPH/universe.html", import.meta.url), "utf8");

test("universe app uses the owner login endpoint and signed session", () => {
  assert.match(html, /id="cloudSyncCheck"/);
  assert.ok(html.includes('const SYNC_API="https://sach-troi-sync.h4grph4ms2.workers.dev"'));
  assert.ok(html.includes('fetch(SYNC_API+"/auth/login"'));
  assert.match(html, /sessionStorage\.setItem\("sach_troi_session"/);
  assert.match(html, /Authorization:"Bearer "\+syncAccessToken/);
});

test("session token is not persisted with learning progress", () => {
  assert.match(html, /sessionStorage\.getItem\("sach_troi_session"\)/);
  assert.match(html, /sessionStorage\.removeItem\("sach_troi_session"\)/);
  assert.doesNotMatch(html, /localStorage\.(?:setItem|getItem)\([^\n]*syncAccessToken/);
  assert.doesNotMatch(html, /APP_ACCESS_TOKEN/);
});

test("login check remains read-only; writes happen only through the explicit sync action", () => {
  const start = html.indexOf("async function checkCloudState()");
  const end = html.indexOf("function validState(v)", start);
  assert.ok(start >= 0 && end > start, "cloud login/read check exists");
  const section = html.slice(start, end);
  assert.match(section, /method:"GET"/);
  assert.ok(!section.includes('"/v1/events"'));
  assert.doesNotMatch(section, /localStorage\.(?:setItem|removeItem)/);
});


test("explicit sync action pages cloud snapshots, backs up locally, and preserves conflicts", () => {
  assert.match(html, /id="cloudSyncRun"/);
  assert.match(html, /async function getCloudStates\(\)/);
  assert.match(html, /\/v1\/states/);
  assert.match(html, /function backupLocalStateForSync\(\)/);
  assert.match(html, /async function syncCloudProgress\(\)/);
  const syncStart = html.indexOf("async function syncCloudProgress()");
  const firstAwait = html.indexOf("await getCloudStates()", syncStart);
  const backupCall = html.indexOf("backupLocalStateForSync()", syncStart);
  assert.ok(backupCall > syncStart && backupCall < firstAwait, "backup completes before any cloud read/write");
  assert.ok(html.includes('fetch(SYNC_API+"/v1/events",{method:"POST"'));
  assert.match(html, /SYNC_QUEUE_KEY/);
  assert.match(html, /Xung đột revision/);
  assert.match(html, /conflictLabels=conflicts\.map/);
  assert.match(html, /conflictSummary/);
  assert.match(html, /chưa bị ghi đè/);
  assert.match(html, /\$\("export"\)\.click\(\)/);
});

test("record comparison ignores object key order but preserves array order", () => {
  const start = html.indexOf("function stableJson(value){");
  const end = html.indexOf("// Single-owner login", start);
  assert.ok(start >= 0 && end > start, "stable JSON helper exists");
  const stableJson = runInNewContext("(" + html.slice(start, end).trim() + ")");
  assert.equal(stableJson({ a: 1, b: { y: 2, x: 3 } }), stableJson({ b: { x: 3, y: 2 }, a: 1 }));
  assert.notEqual(stableJson([1, 2]), stableJson([2, 1]));
});
