# Independent Security Review — Event Inbox Prototype

**Review date:** 2026-12-05  
**Reviewed PR:** [#288](https://github.com/t7kpmjbbnp-byte/my-personal-learning-system/pull/288)  
**Reviewed head:** pending CI for F-03 boundary hardening  
**Verdict:** **NOT APPROVED for production integration.** The local restart harness defect has been corrected and rerun successfully. Remaining trust-boundary and tamper-evidence findings are still open.

This is a source-level review of the PR and its CI evidence. It is not a penetration test, hosted Cloudflare assessment, or proof of production security.

## Findings

### F-01 — High: local restart test can pass without stopping the old runtime

**Location:** `.github/workflows/event-inbox-prototype.yml`, especially `start_worker()`, `stop_worker()`, and the seed/restart sequence (approximately lines 44–84).

The script starts Wrangler in the background from command substitution (`worker_pid="$(start_worker)"`) and later kills only that PID. Wrangler/Miniflare starts child processes, including `workerd`. Killing the launcher PID does not reliably terminate its descendants. The workflow's cleanup log showed orphaned Node/workerd processes.

The second `wait_for_worker()` only checks whether `/health` responds. If the first runtime remains alive, the second start may fail to bind the port while the health check succeeds against the old runtime. The persistence assertion then passes without having tested a restart.

**Impact:** The previously reported “restart/persistence passed” result is not reliable evidence of restart recovery.

**Required correction before relying on this test:**
- Launch Wrangler in a dedicated process group and terminate the whole group, not only the launcher PID.
- After stopping, assert the health endpoint becomes unreachable before starting the second instance.
- After restart, assert the new Wrangler process is alive and the endpoint is served by that new process.
- Preserve separate logs for the first and second runtime starts; fail if the second instance reports address-in-use.
- Re-run CI and inspect process cleanup evidence.

### F-02 — Resolved in prototype helper; live receiver gate remains

**Location:** `github-event-inbox.mjs`, `signPayload()` and `ingestWorkflowRun()` (approximately lines 14–16 and 25–43).

The earlier implementation accepted decoded strings and measured UTF-16 code units. The prototype helper now requires a `Uint8Array`, enforces `byteLength` before decoding, verifies HMAC-SHA256 over the exact bytes, calculates the SHA-256 digest from those same bytes, then decodes strict UTF-8 and parses JSON. Tests cover multibyte UTF-8, invalid UTF-8 with a valid signature, byte mutation, byte-size boundary, and rejection of string input.

This resolves the source-level helper defect only. There is still no live HTTP webhook receiver; a future receiver must read the request body exactly once with `arrayBuffer()` and pass those bytes unchanged to this helper.

**Remaining gate before a live receiver is added:** implement a dedicated HTTP boundary that reads `request.arrayBuffer()` once, passes the resulting bytes unchanged, handles headers and secret retrieval safely, and is independently tested in the actual Worker runtime. The current implementation remains a prototype helper, not a production-ready HTTP webhook receiver.

### F-03 — Partially mitigated in prototype; production trust boundary remains open

**Location:** `sqlite-event-store.mjs` and `durable-object-event-store.mjs`, `acceptVerifiedEvent()`; `cloudflare-runtime/worker.mjs`, `POST /accept`.

The storage adapters now enforce a shared normalized-evidence schema: delivery ID format, repository format, run identity/key consistency, workflow name length, conclusion/outcome consistency, commit SHA, constrained GitHub Actions URL, digest format, and received timestamp. The test Worker rejects non-loopback Host URLs, and CI binds Wrangler to `127.0.0.1`. The `/accept` route still accepts caller-supplied normalized events and digest strings within that loopback-only test harness.

This is acceptable only for the isolated local test harness. Loopback restriction is containment, not authentication. The digest is not proof that a webhook was authenticated, and the `acceptVerifiedEvent` method name is not an enforcement boundary. The validator is defense-in-depth; it cannot establish provenance or cryptographically bind the normalized object to the raw-body digest.

**Remaining requirements before production reuse:**
- Never expose this test Worker or its `/accept` route publicly; loopback restriction is not a substitute for production authentication.
- Put raw-byte signature verification, repository allowlisting, strict normalization, and digest calculation in one trusted receiver before calling the store.
- Keep the store behind a private/internal boundary; if it must be callable across a network boundary, authenticate and authorize that boundary independently.
- If storage is moved across a trust boundary, use a verifiable capability or authenticated internal protocol; a plain object plus digest is forgeable.

### F-04 — Medium: local hash chain is not independently tamper-evident until checkpoint anchoring exists

**Location:** schema initialization in `sqlite-event-store.mjs` and `durable-object-event-store.mjs`.

The triggers block ordinary UPDATE/DELETE statements only. Both adapters now append a shared canonical SHA-256 hash chain in the same transaction as event receipts and immutable transition rows. `verifyIntegrity()` checks hash linkage and reconciles ledger payloads against those projections. Tests detect projection edits, ledger deletion, sequence reordering, and rollback. A separate negative test deliberately rewrites an event and recomputes every local hash; verification then succeeds, proving that a privileged writer can rewrite an unanchored chain. Legacy histories without a chain are marked `unanchored`, and new writes are blocked rather than silently treating them as verified.

**Current disposition and remaining requirements:**
- The internally verifiable chain and projection reconciliation are implemented in the prototype, but are not a defense against complete privileged rewrites.
- A signed checkpoint API is tested with ephemeral Ed25519 keys. Its external writer is only an injected interface and in-memory test stub, not a real independent trust domain.
- Before security-grade use, deploy an independently administered immutable checkpoint destination, protect signing keys in a separate trust domain, distribute trusted public keys, and test restore/key rotation/retention. No such service or key is configured here.
- Do not describe this prototype as tamper-proof or production security-grade.

### F-05 — Low/Medium: CI tool version is not reproducible

**Location:** `.github/workflows/event-inbox-prototype.yml`, `npx --yes wrangler@4`.

The major-version selector can download a different Wrangler release on later runs. This weakens reproducibility and expands the supply-chain surface.

**Recommended:** pin an exact Wrangler version and preferably lock its package integrity; record the version in CI output. Consider pinning third-party GitHub Actions to reviewed commit SHAs in the same hardening pass.

## Positive controls observed

- HMAC comparison uses `timingSafeEqual` after hex-format and length checks.
- Repository, event name, action, conclusion, run ID, attempt, and commit SHA are checked in the synthetic webhook verifier.
- SQL statements use bound parameters for event/task data.
- Delivery ID and semantic run identity have database uniqueness constraints.
- Event receipt plus initial transition and task creation plus initial transition are transactionally grouped.
- Lease claims use random fencing tokens and expiry checks.
- Event and transition rows have ordinary UPDATE/DELETE guards.
- The coordinator emits review recommendations only; no merge/deploy/write executor is present.
- The PR does not modify production `sync-worker/`, its bindings, secrets, or deployment configuration.

## Required disposition

1. **F-01 resolved in local test harness:** the workflow now terminates a dedicated process group, verifies the old endpoint is unreachable, and the corrected local Workers runtime restart test passed on commit `dd83422`.
2. Keep the live-receiver and authenticated-storage boundary as hard gates; F-03 is only partially mitigated in this isolated prototype.
3. F-04 is partially mitigated: local hash chain, projection verification, negative tamper tests, and signed-checkpoint contract exist. It remains open until checkpoints are actually signed by a separately controlled key and anchored in an independent immutable trust domain.
4. Pin the toolchain before depending on this CI job for security-sensitive evidence.

**Final status: prototype review only; no production security approval, merge, namespace creation, or deployment is authorized by this report.**
