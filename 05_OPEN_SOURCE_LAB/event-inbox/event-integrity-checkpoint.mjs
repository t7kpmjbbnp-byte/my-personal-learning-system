import { canonicalJson, verifyChain, EVENT_CHAIN_ZERO_HASH } from "./event-integrity-chain.mjs";

const encoder = new TextEncoder();

export function checkpointSigningBytes(checkpoint) {
  const { signature, ...unsigned } = checkpoint;
  return encoder.encode("SACH-TROI-EVENT-CHECKPOINT\u0000v1\n" + canonicalJson(unsigned));
}

export async function createSignedCheckpoint({ sequence, recordHash, createdAt, keyId, sign }) {
  if (!Number.isSafeInteger(sequence) || sequence < 0) throw new TypeError("sequence must be a non-negative safe integer");
  if (typeof recordHash !== "string" || !/^[a-f0-9]{64}$/.test(recordHash)) throw new TypeError("recordHash must be lowercase SHA-256 hex");
  if (typeof createdAt !== "string" || !Number.isFinite(Date.parse(createdAt))) throw new TypeError("createdAt must be a valid timestamp");
  if (typeof keyId !== "string" || !/^[A-Za-z0-9._-]{1,80}$/.test(keyId)) throw new TypeError("keyId is invalid");
  if (typeof sign !== "function") throw new TypeError("an external signing function is required");
  const checkpoint = {
    checkpointVersion: 1,
    sequence,
    recordHash,
    createdAt: new Date(createdAt).toISOString(),
    keyId
  };
  const signature = await sign(checkpointSigningBytes(checkpoint));
  if (typeof signature !== "string" || !/^[A-Za-z0-9_-]+$/.test(signature)) {
    throw new TypeError("signer must return a base64url signature");
  }
  return { ...checkpoint, signature };
}

export async function verifySignedCheckpoint(checkpoint, { verify, trustedKeyId }) {
  if (!checkpoint || checkpoint.checkpointVersion !== 1 ||
      !Number.isSafeInteger(checkpoint.sequence) || checkpoint.sequence < 0 ||
      typeof checkpoint.recordHash !== "string" || !/^[a-f0-9]{64}$/.test(checkpoint.recordHash) ||
      typeof checkpoint.createdAt !== "string" || !Number.isFinite(Date.parse(checkpoint.createdAt)) ||
      typeof checkpoint.keyId !== "string" || typeof checkpoint.signature !== "string") {
    return { valid: false, reason: "checkpoint_invalid" };
  }
  if (checkpoint.keyId !== trustedKeyId) return { valid: false, reason: "untrusted_key_id" };
  if (typeof verify !== "function") throw new TypeError("a trusted signature verifier is required");
  const valid = await verify(checkpointSigningBytes(checkpoint), checkpoint.signature);
  return valid
    ? { valid: true, sequence: checkpoint.sequence, recordHash: checkpoint.recordHash, keyId: checkpoint.keyId }
    : { valid: false, reason: "signature_invalid" };
}

/**
 * Adapter for an independently administered immutable checkpoint destination.
 * The destination must reject replacement of an existing checkpoint ID and
 * enforce retention/access controls outside the event database trust domain.
 */
export async function anchorSignedCheckpoint(checkpoint, { putImmutable }) {
  if (!checkpoint?.signature || typeof putImmutable !== "function") {
    throw new TypeError("signed checkpoint and immutable external writer are required");
  }
  const id = `event-chain/${checkpoint.sequence}-${checkpoint.recordHash}`;
  await putImmutable(id, canonicalJson(checkpoint));
  return { anchored: true, id };
}

/**
 * Verify the local chain and compare its checkpointed prefix with a checkpoint
 * fetched from the independently administered anchor destination.
 */
export async function verifyChainAgainstCheckpoint(records, checkpoint, options) {
  const signature = await verifySignedCheckpoint(checkpoint, options);
  if (!signature.valid) return signature;
  const chain = verifyChain(records);
  if (!chain.valid) return { ...chain, stage: "local_chain" };
  if (checkpoint.sequence > records.length) {
    return { valid: false, reason: "checkpoint_ahead_of_chain" };
  }
  const anchoredHash = checkpoint.sequence === 0
    ? EVENT_CHAIN_ZERO_HASH
    : records[checkpoint.sequence - 1]?.recordHash;
  if (anchoredHash !== checkpoint.recordHash) {
    return { valid: false, reason: "checkpoint_head_mismatch", sequence: checkpoint.sequence };
  }
  return { valid: true, sequence: checkpoint.sequence, recordHash: checkpoint.recordHash, localSequence: records.length };
}
