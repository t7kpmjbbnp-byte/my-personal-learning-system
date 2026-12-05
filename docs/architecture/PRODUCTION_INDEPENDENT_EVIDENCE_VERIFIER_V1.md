# Production Independent Evidence Verifier — Design v1

Status: design proposal only. This document does not claim a production verifier exists.

## 1. Security objective

A Task may transition to `COMPLETED` only after an independently deployed verifier issues an authenticated ACCEPT decision bound to the exact project, task, attempt, plan, policy snapshot, evidence set, resource versions, and verifier identity. The Orchestrator must not accept a caller-supplied boolean, a worker's self-reported success, or an unsigned result.

The verifier is a separate trust boundary. It does not share the Orchestrator's database write credentials and cannot directly mutate Task state.

## 2. Trust boundaries and responsibilities

| Component | Authority | Must not do |
|---|---|---|
| Deterministic Orchestrator | Own Task/Attempt lifecycle, dependency graph, dispatch, retries, Event Log | Declare evidence valid or invent verifier decisions |
| JCode runtime | Execute assigned work; return worker/session reports | Mark Tasks complete or self-approve evidence |
| Evidence store | Store immutable, content-addressed artifacts and signed envelopes | Rewrite artifacts after submission |
| Independent Verifier | Validate provenance, signatures, policy, resources, criteria, replay and evidence integrity; sign decision | Execute worker code, mutate Orchestrator state, trust worker assertions as identity |
| Trust Registry | Publish root-authenticated keys, runtime identities, policy bundles, revocations | Accept unauthenticated updates |
| Resource adapters | Read authoritative resource versions/state | Substitute cached or worker-reported versions for authoritative state |

The Orchestrator is authoritative for lifecycle state. The verifier is authoritative for evidence acceptance. JCode is authoritative only for runtime execution/session facts that are independently retrieved or cryptographically authenticated.

## 3. Verification pipeline

1. **Freeze input.** Orchestrator creates a canonical verification request containing project_id, task_id, attempt_id, plan_hash, acceptance-criteria digest, policy snapshot ID/digest, worker IDs, evidence IDs/digests, and required resource IDs/versions. Canonical JSON is UTF-8, sorted keys, compact separators; reject duplicate keys, unknown critical fields, non-finite numbers, and ambiguous encodings.
2. **Resolve evidence.** Verifier fetches artifacts by immutable digest from the evidence store. Recompute every artifact digest from bytes; reject missing objects, digest mismatch, mutable references, oversized payloads, unsupported media types, or malformed envelopes.
3. **Bind provenance.** Resolve worker ID, session ID, attempt, project, task, runtime identity and dispatch request against the authoritative JCode control-plane record and Orchestrator-signed dispatch receipt. Do not trust fields merely because they appear in the worker envelope.
4. **Verify signatures.** Verify the worker/runtime report signature against a key in the current root-authenticated trust snapshot. Bind algorithm, key ID, issuer, audience, artifact digest, envelope digest, task/attempt/session, issue time, expiry and nonce. Reject unknown, revoked, expired, not-yet-valid, wrong-audience or wrong-scope keys.
5. **Verify authorization.** Verify the signed policy decision and approval chain. Require exact plan hash, task/attempt, capabilities, operation, resource scope, resource versions and policy bundle digest. No wildcard widening or capability supersets.
6. **Verify resources.** Query authoritative resource adapters and compare observed versions with the approved versions. If the resource changed, the adapter is unavailable, or a resource cannot be resolved, fail closed or return INCOMPLETE; never silently accept a stale snapshot.
7. **Verify freshness and replay.** Check bounded clock skew, max artifact age, policy/trust snapshot max age, expiry, nonce uniqueness and revocation freshness. Reserve nonce atomically in a durable replay ledger before signing a decision. Repeated requests return the identical prior decision only when the canonical request digest matches exactly.
8. **Evaluate criteria.** Evaluate each criterion against evidence from the same worker/attempt as required by the policy. Never combine partial criterion results from different workers to manufacture a pass. For QUORUM, count distinct authenticated workers, not evidence rows. Record criterion-level outcome and exact evidence IDs.
9. **Sign decision.** Produce a signed, immutable decision record. ACCEPT is possible only if all mandatory checks and criteria pass. REJECTED means sufficient evidence demonstrates failure. INCOMPLETE means evidence or a dependency needed for a decision is absent/unavailable. Any internal error, malformed input, unknown key, stale trust state, or verifier outage must not produce ACCEPT.
10. **Commit lifecycle transition.** Orchestrator independently verifies the verifier's decision signature and all bindings, checks that the active attempt and evidence-set digest have not changed since request freeze, then atomically appends the decision and changes Task state. A mismatch or concurrent change rejects the commit.

## 4. Signed decision contract

Minimum signed payload:

- schema_version, decision_id, verifier_id, verifier_build_digest
- issuer, audience, issued_at, not_before, expires_at
- project_id, task_id, attempt_id
- canonical_plan_hash, acceptance_criteria_digest
- policy_snapshot_id, policy_snapshot_digest, approval_id
- evidence_set_digest and ordered evidence IDs + artifact digests
- resource_snapshot_digest and exact resource ID/version pairs
- decision: ACCEPTED | REJECTED | INCOMPLETE
- criterion_results: criterion_id, outcome, evidence IDs, reason codes
- reason_codes, nonce, request_digest

The signature covers the canonical payload, not a subset of display fields. The Orchestrator accepts only a decision whose issuer/audience, signature, expiry, nonce, task/attempt, plan, policy, evidence and resource digests match its frozen request.

## 5. Key management and identity

- Use asymmetric signatures (Ed25519 is a suitable initial algorithm where supported); algorithm agility must be explicit and allow-listed. Never accept an algorithm chosen solely by the envelope.
- Keep the root trust key offline. Sign versioned trust snapshots containing issuer, audience, key IDs, public keys, validity windows, revocations and monotonically increasing sequence numbers.
- Store online signing keys in an OS-backed keystore, TPM2/PKCS#11 device or dedicated secrets service. A plain file or environment variable is development-only and is not a production custody claim.
- Separate runtime signing keys from verifier decision-signing keys. A compromised worker must not be able to mint verifier decisions.
- Key rotation requires overlapping validity, explicit key status, signed registry updates and tested emergency revocation. Unknown/revoked keys fail closed.
- Bind verifier identity to a deployed workload identity (mTLS certificate or equivalent), pinned service identity, and measured build/image digest. A string field named verifier_id is not identity proof.
- Human approvals must come from an authenticated approval service/UI and be signed over exact plan hash, capability and resource scope. A local callback or boolean is not an approval service.

## 6. Availability, replay and concurrency

- Use a durable transactional nonce ledger with a unique constraint on issuer + key_id + nonce; bind the reservation to the canonical request digest.
- Use a transactional outbox or equivalent to publish signed decisions only after the nonce reservation and decision record commit.
- Require a freshness ceiling for trust snapshots and revocation data. If refresh fails beyond the ceiling, stop accepting new work.
- Use bounded retries only for idempotent reads. Never retry a signing/commit operation with a new nonce unless the original outcome is known.
- The Orchestrator performs a compare-and-swap on active_attempt_id, task status and frozen evidence-set digest inside its final transaction.
- Verifier crashes leave the Task VERIFYING/INCOMPLETE, not COMPLETED.

## 7. Threat model and residual risk

Controls address forged worker reports, cross-project/task/session binding, stale approvals, replay, artifact substitution, resource drift, partial-evidence aggregation, verifier impersonation, concurrent evidence changes and stale revocation state.

Residual risks requiring explicit treatment: compromised host/root administrator, compromised runtime image, compromised trust root, malicious but validly signed worker code, dishonest human approver, faulty criterion evaluator, resource-adapter compromise, clock compromise, denial of service and data-store rollback. A local SQLite file and its triggers are not tamper-proof against an administrator who can replace the database file.

## 8. Deployment topology

Recommended minimum production topology:

- Orchestrator service + database, with no worker signing keys and no direct evidence acceptance logic.
- JCode worker pool, scoped per project/task/attempt, with short-lived runtime credentials.
- Immutable evidence object store with digest addressing and retention/backup controls.
- Verifier service in a separate process/container and service identity; read-only access to evidence and policy/resource APIs; write access only to its own decision/replay ledger.
- Trust registry distribution service backed by offline root signing.
- Resource adapters with least-privilege read-only credentials.
- Central append-only audit sink for verifier decisions and lifecycle transitions.

For a free/local-first pilot, these can run on the user's own machine using separate OS processes and local services, but this is not equivalent to hardened production. Do not claim protection against host administrator compromise. Production key custody, identity, backup, monitoring and high availability must be evaluated before enabling consequential operations.

## 9. Required acceptance tests before production

- Invalid signature, wrong key, revoked key, unknown issuer/audience, expiry and not-before.
- Wrong project/task/attempt/session/runtime, plan hash, capability, resource scope or resource version.
- Artifact bytes altered after upload; digest and envelope mismatch.
- Replay with same nonce and same request; replay with same nonce and different request.
- Trust snapshot rollback, stale snapshot, same-sequence/different-digest, expired snapshot and unavailable refresh.
- Worker report signed by a valid but unauthorized key.
- Two workers with disjoint partial criteria; ensure no cross-worker criterion aggregation.
- QUORUM counts distinct workers and rejects duplicate worker identities.
- Evidence-set mutation between verification and Task commit; compare-and-swap must fail.
- Verifier outage, timeout, malformed output, signature-service outage and database rollback.
- Key rotation and emergency revocation during an active attempt.
- Full audit reconstruction from signed request, artifacts, trust snapshot, policy decision and signed verifier decision.

## 10. Rollout gates

1. Keep the current v2 implementation a prototype.
2. Implement a verifier contract and deterministic conformance suite using test keys only.
3. Build an isolated verifier service and signed decision format.
4. Integrate a real JCode identity/report adapter and authoritative resource adapters.
5. Add production key custody, authenticated trust distribution, revocation freshness and human approval UX.
6. Run adversarial, concurrency, crash-recovery and rollback tests.
7. Shadow-verify real tasks without allowing verifier decisions to unlock dependencies.
8. Enable completion transitions only after independent security review and explicit operator approval.

No production verifier, production key custody, real JCode attestation or production deployment is asserted by this design.
