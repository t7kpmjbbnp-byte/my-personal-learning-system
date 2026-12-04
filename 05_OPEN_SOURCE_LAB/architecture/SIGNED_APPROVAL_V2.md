# Signed Approval v2 — Exact Policy Decision Binding

## Purpose
Version 2 preserves the v1 approval bindings and adds two mandatory signed claims:
- `policyDecisionId`: exact decision identifier from the verified Policy Decision payload.
- `policyDecisionDigest`: SHA-256 digest of the canonical signed Policy Decision payload, matching the authenticated JWS `payloadDigest`.

The approval record and compact JWS claims must carry identical values. The verifier receives the expected ID and digest only from the already signature-verified Policy artifact; caller-supplied expected values are not accepted by the unified chain.

## Verification sequence
1. Root Snapshot Manager authenticates the trust snapshot and resolves the policy and approval keys by key ID, purpose and issuance window.
2. Signed Policy verifier validates Registry and Policy signatures, payload digest, Task, canonical Plan, policy bundle and capability/resource bindings.
3. Unified adapter takes `decisionId` and `payloadDigest` from the verified Policy JWS claims.
4. Approval v2 verifier validates the Ed25519 signature, strict v2 header/schema, and exact equality of both policy bindings in signed claims and approval record.
5. Permission Gate receives a v1-compatible projection only after v2 signature verification; it repeats Task/Plan/Capability/Resource/identity/nonce checks. The v2 policy binding is not discarded until its verifier has accepted it.

## Compatibility
Approval v1 remains verifiable by the standalone protocol verifier for existing synthetic fixtures, but the unified trust-chain adapter now requires Approval v2. There is no implicit downgrade: a v1 token fails the v2 JWS profile in this chain.

## Tests and limitations
Synthetic tests cover valid v2 chain, altered decision ID, altered payload digest, replacing the signed Policy artifact while replaying the old Approval, and existing task/plan/scope/identity/nonce/revocation cases. Ephemeral Ed25519 keys and in-memory identity/nonce doubles only. No production identity, key custody, durable nonce service, Executor, OS sandbox, deployment or real-world authorization is included.
