import test from "node:test";
import assert from "node:assert/strict";
import { mkdtempSync, rmSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { SqliteEventStore } from "./sqlite-event-store.mjs";
import { registerEventStoreContractTests } from "./event-store-contract.mjs";

function createDatabasePath(t) {
  const directory = mkdtempSync(join(tmpdir(), "event-store-contract-"));
  t.after(() => rmSync(directory, { recursive: true, force: true }));
  return join(directory, "contract.sqlite");
}

registerEventStoreContractTests({
  test,
  assert,
  createStore: (filename) => new SqliteEventStore(filename),
  createDatabasePath
});
