import test from "node:test";
import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";
import { runInNewContext } from "node:vm";

const html = await readFile(new URL("../../03_KNOWLEDGE_GRAPH/universe.html", import.meta.url), "utf8");

test("universe app exposes an explicit read-only cloud check", () => {
  assert.match(html, /id="cloudSyncCheck"/);
  assert.match(html, /SYNC_API="https:\/\/sach-troi-sync\.h4grph4ms2\.workers\.dev"/);
  assert.match(html, /method:"GET"/);
  assert.match(html, /Authorization:"Bearer "\+syncAccessToken/);
});

test("cloud credential is memory-only and never persisted", () => {
  assert.match(html, /let syncAccessToken=""/);
  assert.doesNotMatch(html, /localStorage\.(?:setItem|getItem)\([^\n]*syncAccessToken/);
  assert.match(html, /syncAccessToken="";/);
});

test("cloud check never writes learning data", () => {
  const start = html.indexOf("async function checkCloudState()");
  const end = html.indexOf('function validState(v)', start);
  assert.ok(start >= 0, "read-only cloud check exists");
  const section = html.slice(start, end > start ? end : start + 5000);
  assert.match(section, /method:"GET"/);
  assert.doesNotMatch(section, /method:"POST"|method:\s*"POST"/);
  assert.doesNotMatch(section, /localStorage\.(?:setItem|removeItem)/);
});

test("record comparison ignores object key order but preserves array order", () => {
  const start = html.indexOf("function stableJson(value){");
  const end = html.indexOf("// Cloud check", start);
  assert.ok(start >= 0 && end > start, "stable JSON helper exists");
  const stableJson = runInNewContext("(" + html.slice(start, end).trim() + ")");
  assert.equal(stableJson({ a: 1, b: { y: 2, x: 3 } }), stableJson({ b: { x: 3, y: 2 }, a: 1 }));
  assert.notEqual(stableJson([1, 2]), stableJson([2, 1]));
  assert.match(html, /stableJson\(remoteRecord\)===stableJson\(local\)/);
});
