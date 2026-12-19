import test from "node:test";
import assert from "node:assert/strict";
import { createHash } from "node:crypto";
import {
  canonicalJson, createChainRecord, sha256Hex, verifyChain, EVENT_CHAIN_ZERO_HASH
} from "./event-integrity-chain.mjs";

test("SHA-256 matches standard empty, ASCII, and multibyte UTF-8 vectors", () => {
  for (const value of ["", "abc", "SÁCH TRỜI — kiểm thử"]) {
    assert.equal(sha256Hex(value), createHash("sha256").update(value, "utf8").digest("hex"));
  }
});

test("SHA-256 accepts raw Uint8Array bytes and rejects other input types", () => {
  const bytes = new TextEncoder().encode("abc");
  assert.equal(sha256Hex(bytes), createHash("sha256").update(bytes).digest("hex"));
  assert.throws(() => sha256Hex({}), /string or Uint8Array/);
});

test("canonical JSON sorts nested keys by Unicode code point and preserves arrays", () => {
  assert.equal(canonicalJson({ z: 1, a: { "😀": 2, "é": 3 }, list: [2, 1] }),
    '{"a":{"é":3,"😀":2},"list":[2,1],"z":1}');
});

test("canonical JSON rejects unsafe values, non-plain objects, and cycles", () => {
  assert.throws(() => canonicalJson({ value: undefined }), /Unsupported/);
  assert.throws(() => canonicalJson({ value: Number.NaN }), /safe integers/);
  assert.throws(() => canonicalJson({ value: 1.25 }), /safe integers/);
  assert.throws(() => canonicalJson({ value: new Date() }), /plain objects/);
  const cycle = {}; cycle.self = cycle;
  assert.throws(() => canonicalJson(cycle), /cycles/);
  const sparse = []; sparse.length = 1;
  assert.throws(() => canonicalJson(sparse), /sparse/);
  const extra = [1]; extra.label = "unexpected";
  assert.throws(() => canonicalJson(extra), /extra properties/);
  const withGetter = {};
  Object.defineProperty(withGetter, "value", { enumerable: true, get() { return 1; } });
  assert.throws(() => canonicalJson(withGetter), /data properties/);
});

test("chain records link deterministically and verify as a complete sequence", () => {
  const first = createChainRecord({
    sequence: 1, kind: "inbox.event.accepted",
    occurredAt: "2026-12-05T09:00:00.000Z", payload: { deliveryId: "abc" }
  });
  const second = createChainRecord({
    sequence: 2, kind: "inbox.event.transition",
    occurredAt: "2026-12-05T09:00:01.000Z", payload: { state: "received" },
    previousHash: first.recordHash
  });
  assert.equal(first.previousHash, EVENT_CHAIN_ZERO_HASH);
  assert.deepEqual(verifyChain([first, second]), {
    valid: true, sequence: 2, headHash: second.recordHash
  });
});

test("chain verifier detects payload tampering, deletion, and reordering", () => {
  const first = createChainRecord({
    sequence: 1, kind: "inbox.event.accepted",
    occurredAt: "2026-12-05T09:00:00.000Z", payload: { deliveryId: "abc" }
  });
  const second = createChainRecord({
    sequence: 2, kind: "inbox.event.transition",
    occurredAt: "2026-12-05T09:00:01.000Z", payload: { state: "received" },
    previousHash: first.recordHash
  });
  assert.equal(verifyChain([{ ...first, payload: { deliveryId: "rewritten" } }, second]).reason, "record_hash_mismatch");
  assert.equal(verifyChain([second]).reason, "sequence_mismatch");
  assert.equal(verifyChain([second, first]).reason, "sequence_mismatch");
  assert.equal(verifyChain([{ ...first, uncommittedField: true }]).reason, "record_shape_invalid");
});

test("fixed canonical record vector is stable", () => {
  const record = createChainRecord({
    sequence: 1,
    kind: "test.vector",
    occurredAt: "2026-12-05T09:00:00.000Z",
    payload: { a: 1, z: "ok" }
  });
  assert.equal(record.recordHash, "9d8e0da4e91e8d88a93babab9fdee94ada621b83a5033ec666005116f4a7a5c9");
});
