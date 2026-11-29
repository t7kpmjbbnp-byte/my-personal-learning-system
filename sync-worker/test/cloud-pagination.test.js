import test from "node:test";
import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";

const app = await readFile(
  new URL("../../03_KNOWLEDGE_GRAPH/universe.html", import.meta.url),
  "utf8"
);

function functionBody(name, nextName) {
  const start = app.indexOf(`async function ${name}(`);
  assert.notEqual(start, -1, `${name} must exist`);
  const end = app.indexOf(`async function ${nextName}(`, start + 1);
  assert.notEqual(end, -1, `${nextName} must follow ${name}`);
  return app.slice(start, end);
}

for (const [name, nextName, cursorLabel] of [
  ["getCloudStates", "getCloudActivityEvents", "tiến trình"],
  ["getCloudActivityEvents", "submitActivityEvent", "lịch sử học"]
]) {
  test(`${name} stops on repeated or invalid pagination cursors`, () => {
    const body = functionBody(name, nextName);
    assert.match(body, /pageCount>1000/);
    assert.match(body, /new Set\(\)/);
    assert.match(body, /typeof data\.nextCursor!==\"string\"\|\|!data\.nextCursor/);
    assert.match(body, /seenCursors\.has\(data\.nextCursor\)/);
    assert.match(body, /seenCursors\.add\(data\.nextCursor\)/);
    assert.match(body, new RegExp(`cursor ${cursorLabel} bị lặp`));
  });
}
