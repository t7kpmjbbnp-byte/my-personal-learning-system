import test from "node:test";
import assert from "node:assert/strict";
import { generateKeyPairSync, sign as nodeSign, verify as nodeVerify } from "node:crypto";
import {
  anchorSignedCheckpoint, createSignedCheckpoint, verifySignedCheckpoint,
  verifyChainAgainstCheckpoint
} from "./event-integrity-checkpoint.mjs";
import { createChainRecord } from "./event-integrity-chain.mjs";

test("signed checkpoint verifies only under the trusted external key ID", async () => {
  const { privateKey, publicKey } = generateKeyPairSync("ed25519");
  const sign = async (bytes) => nodeSign(null, bytes, privateKey).toString("base64url");
  const verify = async (bytes, signature) => nodeVerify(null, bytes, publicKey, Buffer.from(signature, "base64url"));
  const checkpoint = await createSignedCheckpoint({
    sequence: 12,
    recordHash: "a".repeat(64),
    createdAt: "2026-12-05T09:00:00.000Z",
    keyId: "test-anchor-key-v1",
    sign
  });
  assert.deepEqual(await verifySignedCheckpoint(checkpoint, {
    verify, trustedKeyId: "test-anchor-key-v1"
  }), {
    valid: true, sequence: 12, recordHash: "a".repeat(64), keyId: "test-anchor-key-v1"
  });
  assert.deepEqual(await verifySignedCheckpoint(checkpoint, {
    verify, trustedKeyId: "attacker-key"
  }), { valid: false, reason: "untrusted_key_id" });
  assert.deepEqual(await verifySignedCheckpoint({ ...checkpoint, recordHash: "b".repeat(64) }, {
    verify, trustedKeyId: "test-anchor-key-v1"
  }), { valid: false, reason: "signature_invalid" });
});

test("checkpoint anchoring uses an immutable external writer contract", async () => {
  const { privateKey } = generateKeyPairSync("ed25519");
  const checkpoint = await createSignedCheckpoint({
    sequence: 0,
    recordHash: "0".repeat(64),
    createdAt: "2026-12-05T09:00:00.000Z",
    keyId: "test-anchor-key-v1",
    sign: async (bytes) => nodeSign(null, bytes, privateKey).toString("base64url")
  });
  const external = new Map();
  const putImmutable = async (id, value) => {
    if (external.has(id)) throw new Error("immutable checkpoint already exists");
    external.set(id, value);
  };
  const result = await anchorSignedCheckpoint(checkpoint, { putImmutable });
  assert.equal(result.anchored, true);
  assert.equal(external.size, 1);
  await assert.rejects(() => anchorSignedCheckpoint(checkpoint, { putImmutable }), /already exists/);
});

test("checkpoint creation rejects malformed metadata and missing signer", async () => {
  await assert.rejects(() => createSignedCheckpoint({
    sequence: -1, recordHash: "a".repeat(64),
    createdAt: "2026-12-05T09:00:00.000Z", keyId: "key", sign: async () => "sig"
  }), /sequence/);
  await assert.rejects(() => createSignedCheckpoint({
    sequence: 1, recordHash: "bad",
    createdAt: "2026-12-05T09:00:00.000Z", keyId: "key", sign: async () => "sig"
  }), /recordHash/);
});


test("independent signed checkpoint detects a complete local chain rewrite", async () => {
  const { privateKey, publicKey } = generateKeyPairSync("ed25519");
  const sign = async (bytes) => nodeSign(null, bytes, privateKey).toString("base64url");
  const verify = async (bytes, signature) => nodeVerify(null, bytes, publicKey, Buffer.from(signature, "base64url"));
  const first = createChainRecord({
    sequence: 1, kind: "inbox.event.accepted",
    occurredAt: "2026-12-05T09:00:00.000Z", payload: { repository: "owner/repo" }
  });
  const second = createChainRecord({
    sequence: 2, kind: "event.transition",
    occurredAt: "2026-12-05T09:00:01.000Z", payload: { state: "received" },
    previousHash: first.recordHash
  });
  const original = [first, second];
  const checkpoint = await createSignedCheckpoint({
    sequence: 2, recordHash: second.recordHash,
    createdAt: "2026-12-05T09:00:02.000Z", keyId: "test-anchor-key-v1", sign
  });
  const options = { verify, trustedKeyId: "test-anchor-key-v1" };
  assert.equal((await verifyChainAgainstCheckpoint(original, checkpoint, options)).valid, true);

  const rewrittenFirst = createChainRecord({
    sequence: 1, kind: "inbox.event.accepted",
    occurredAt: "2026-12-05T09:00:00.000Z", payload: { repository: "attacker/repo" }
  });
  const rewrittenSecond = createChainRecord({
    sequence: 2, kind: "event.transition",
    occurredAt: "2026-12-05T09:00:01.000Z", payload: { state: "received" },
    previousHash: rewrittenFirst.recordHash
  });
  const rewritten = [rewrittenFirst, rewrittenSecond];
  assert.deepEqual(await verifyChainAgainstCheckpoint(rewritten, checkpoint, options), {
    valid: false, reason: "checkpoint_head_mismatch", sequence: 2
  });
});
