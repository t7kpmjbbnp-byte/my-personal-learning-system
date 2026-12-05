import { createChainRecord, verifyChain, canonicalJson } from "./event-integrity-chain.mjs";

function rowSnapshot(row) {
  return Object.fromEntries(Object.keys(row).sort().map((key) => [key, row[key]]));
}

export function appendIntegrityLedger({ getRecords, insert }, kind, occurredAt, table, row) {
  const priorRecords = getRecords();
  const priorVerification = verifyChain(priorRecords);
  if (!priorVerification.valid) {
    throw new Error(`refusing ledger append because prior chain failed verification: ${priorVerification.reason}`);
  }
  const head = priorRecords.at(-1);
  const record = createChainRecord({
    sequence: head ? head.sequence + 1 : 1,
    kind,
    occurredAt,
    payload: { table, rowId: row.id, row: rowSnapshot(row) },
    previousHash: head?.record_hash ?? "0".repeat(64)
  });
  insert(record);
  return record;
}

export function verifyIntegrityLedger(snapshot) {
  if (snapshot.integrityMeta?.baseline_state === "unanchored") {
    return { valid: false, reason: "baseline_unanchored" };
  }
  const records = (snapshot.integrityLedger || []).map((row) => ({
    sequence: row.sequence,
    kind: row.kind,
    occurredAt: row.occurred_at,
    payload: JSON.parse(row.payload_json),
    previousHash: row.previous_hash,
    recordHash: row.record_hash
  }));
  const chain = verifyChain(records);
  if (!chain.valid) return { ...chain, stage: "hash_chain" };

  const expected = new Map();
  for (const [table, rows, kind] of [
    ["inbox_events", snapshot.events, "event.received"],
    ["event_transitions", snapshot.eventTransitions, "event.transition"],
    ["task_transitions", snapshot.taskTransitions, "task.transition"]
  ]) {
    for (const row of rows || []) {
      const key = table + ":" + row.id;
      if (expected.has(key)) return { valid: false, reason: "duplicate_projection_row", table, rowId: row.id };
      expected.set(key, { table, rowId: row.id, row: rowSnapshot(row), kind });
    }
  }
  if (expected.size !== records.length) {
    return { valid: false, reason: "projection_count_mismatch", expected: expected.size, actual: records.length };
  }
  const seen = new Set();
  for (const record of records) {
    const payload = record.payload;
    const key = payload?.table + ":" + payload?.rowId;
    const projection = expected.get(key);
    if (!projection || seen.has(key) || projection.kind !== record.kind ||
        canonicalJson({ table: projection.table, rowId: projection.rowId, row: projection.row }) !== canonicalJson(payload)) {
      return { valid: false, reason: "projection_mismatch", sequence: record.sequence, table: payload?.table, rowId: payload?.rowId };
    }
    seen.add(key);
  }
  return { valid: true, sequence: records.length, headHash: chain.headHash, projections: seen.size };
}
