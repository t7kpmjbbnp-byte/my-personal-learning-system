# Unified Signed Trust Chain — Synthetic Prototype

## Objective
Exercise one deterministic verification path across the existing prototypes:

`pinned Trust Root → versioned Trust Snapshot → signed Registry → signed Policy Decision → signed Approval → Permission Gate`.

The adapter is verification-only. It has no Executor, scheduler, shell, network client, plugin invocation or side-effect capability.

## Trust resolution
For each compact JWS, the adapter reads `kid` and `issuedAt` only as untrusted key-selection hints. It asks `TrustSnapshotManager.key_for` to resolve the exact key ID, purpose and issuance window from the latest root-authenticated snapshot. It checks artifact revocation, then passes a narrowly scoped trust map to the existing protocol verifier. The Registry, Policy and Approval verifiers independently validate signatures and exact Task/Plan/Capability/Resource/time bindings.

The Policy verifier internally re-verifies the signed Registry token; callers cannot inject a caller-created “verified registry” object. The Permission Gate receives only the policy decision reconstructed from the verified signed Policy payload, and rechecks its task, plan, capability and resource bindings. Identity and atomic nonce reservation remain mandatory injected adapters; tests use ephemeral in-memory doubles only.

## Deliberate limitation
The current Signed Approval v1 artifact binds approver, Task, canonical Plan hash, capabilities, resources, expiry and nonce. It does not carry the signed Policy Decision ID/digest as a claim. This prototype enforces that the Approval is processed only after a valid signed Policy decision and that both artifacts authorize the same Task/Plan/Capabilities/Resources, but it does **not** claim cryptographic approval-to-policy-ID binding. A future versioned Approval v2 contract would need to add `policyDecisionId` and `policyDecisionDigest` to the signed claims and approval record before that stronger property can be claimed.

## Tests
Synthetic tests use ephemeral Ed25519 keys and temporary local SQLite. They cover complete chain success, wrong root, role substitution, revocation, registry sequence floor, invalid signatures, task/resource substitution, missing identity/nonce adapters and nonce replay. The success result explicitly states `execution: NOT_PERFORMED`.

## Security and production limits
- No real human identity provider, signed approval UI, production trust-root ceremony, key custody, KMS/HSM or authenticated distribution.
- No durable nonce adapter in the chain tests; the test double is process-local memory.
- The TrustSnapshotManager anti-rollback floor is local SQLite and not multi-host consensus or tamper-evident against the database owner.
- No Executor or OS/container sandbox, no side effects, no production authorization.
- CI results establish only synthetic contract behavior on the tested runners, not a formal security proof or penetration test.
