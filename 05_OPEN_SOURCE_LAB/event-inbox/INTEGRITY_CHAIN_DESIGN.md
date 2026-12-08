# Evidence Integrity Chain — Design Note

**Status:** prototype implementation added; CI verification pending  
**Scope:** isolated Event Inbox prototype in PR #288  
**Security disposition:** this design does not authorize production integration

## 1. Threat model

The current SQLite append-only triggers prevent ordinary application-level UPDATE/DELETE statements. They do not protect against a privileged database writer, compromised process with schema access, database replacement, or coordinated rewrite of all rows.

A hash chain can make edits, omissions, reordering, and substitutions detectable when checked against a previously trusted chain head. A hash chain stored only beside the records is **not** tamper-proof: a privileged writer can rewrite the records and recompute the entire chain.

To detect a full rewrite, the system needs a signed checkpoint whose signing key is outside the database and whose published checkpoint is anchored in an independent trust domain. Until that exists, describe the chain as internally verifiable and tamper-evident only relative to a trusted checkpoint—not immutable or unforgeable.

## 2. Canonical record format

Implemented in both adapters as the provider-neutral append-only `event_integrity_ledger` table:

- `sequence`: monotonically increasing positive integer, unique
- `kind`: allowlisted event type (for example `inbox.event.accepted`, `inbox.event.transition`, `coordinator.task.transition`)
- `occurredAt`: normalized UTC ISO-8601 timestamp
- `payload`: schema-versioned JSON object containing the immutable facts needed to audit the operation
- `previousHash`: 64-character lowercase SHA-256 hex; all zeroes for sequence 1
- `recordHash`: 64-character lowercase SHA-256 hex

**Runtime constraint resolved for this prototype:** Durable Object uses synchronous `transactionSync()`, so the adapters use the shared synchronous pure-JavaScript SHA-256 implementation in `event-integrity-chain.mjs`, with fixed test vectors. Do not replace it with asynchronous Web Crypto inside the synchronous transaction.

Canonicalization rules must be identical in Node and Workers runtimes:
1. Recursively sort object keys by Unicode code-point order.
2. Preserve array order and exact string contents; do not apply locale-sensitive sorting or implicit Unicode normalization.
3. Permit only null, booleans, strings, arrays, plain objects, and finite safe integers. Reject undefined, functions, non-finite numbers, unsafe integers, and non-plain objects.
4. Serialize with UTF-8 JSON and no insignificant whitespace.
5. Hash a domain-separated byte sequence containing a fixed version label, sequence, kind, timestamp, canonical payload, and previous hash. The version label prevents cross-protocol hash reuse.

The record hash is computed over every field except `recordHash` itself. The canonicalization and domain-separation format must be frozen by test vectors before adapters adopt it.

## 3. Atomic append and verification

- Append the ledger row in the same transaction as the corresponding domain row and transition row.
- Read the current chain head and allocate the next sequence inside that transaction; rely on the database transaction/serialization contract, not a process-local counter.
- Reject an append if the prior head is malformed.
- Verify from sequence 1: no gaps or duplicates; sequence continuity; previous-hash linkage; canonical payload validity; recomputed record hash equality.
- Verify the chain against domain projections as well: every accepted event and every append-only transition must have exactly one corresponding ledger record, and the immutable fields must match. Otherwise an attacker could leave a valid chain while silently altering an unchained projection.
- Expose verification as a read-only operation with structured failure reasons and the first failing sequence. Never repair or rewrite evidence automatically.

## 4. External checkpoint boundary

A checkpoint should contain at least `checkpointVersion`, `sequence`, `recordHash`, `createdAt`, and `keyId`; sign its canonical bytes using a key held outside the database and outside the Worker code/repository. Publish the signed checkpoint to an independent trust domain with retention/immutability controls.

A verifier must validate both the chain and the signature/anchor. `verifyChainAgainstCheckpoint()` verifies the local chain, the checkpoint signature under an explicitly trusted key ID, and the checkpointed sequence/head hash. A database administrator who can rewrite the local chain but cannot rewrite the external checkpoint is then detected. The caller must retrieve the checkpoint from the independent destination; this repository currently provides only the immutable-writer interface, not a hosted destination.

Do not place a signing private key in SQLite, the same Durable Object storage, source control, or a public CI artifact. Do not create or configure secrets as part of this prototype without separate approval.

## 5. Adapter parity and migration

- Implement one shared pure canonicalization/hash/verification module.
- SQLite and Durable Object adapters must call the same append and verify semantics.
- Extend the provider-neutral conformance suite to cover valid chains, tampering, deletion, reordering, broken links, invalid payloads, duplicate sequence numbers, and projection/ledger mismatch.
- Include at least one fixed cross-runtime test vector so Node and Workers produce byte-for-byte identical hashes.
- Existing databases without a chain must not be silently declared verified. Migration must explicitly mark the pre-chain history as unanchored; any baseline checkpoint requires an independently approved process.

## 6. Acceptance criteria

1. Normal event receipt and every append-only event/task transition append corresponding chain records atomically.
2. All adapters pass the same conformance suite.
3. Mutating or deleting a row, changing payload fields, changing order, breaking a link, or changing a projection causes verification failure.
4. Restart recovery preserves the chain head and verification result.
5. A privileged writer can still rewrite an entire unanchored chain; documentation and tests must state this limitation and demonstrate detection when compared with the prior signed checkpoint.
6. No external signing key, live receiver, production Worker binding, production deployment, merge, or learner-data write is introduced by this work.

**Current implementation status:** shared SHA-256/canonicalization, ledger persistence in SQLite and Durable Object adapters, atomic appends for event receipts and all task transitions, projection reconciliation, legacy-baseline fail-closed handling, and signed-checkpoint creation/verification contracts are implemented in the prototype. Tests use ephemeral Ed25519 keys and an in-memory immutable-writer stub. No real independent checkpoint service, production signing key, key-management system, external trust-root distribution, or production anchor has been configured. A privileged writer can rewrite the local ledger and recompute its hashes; only a previously trusted checkpoint stored outside that trust domain can detect this.
