# Orchestrator v2 prototype

This directory contains an isolated, standard-library-only SQLite prototype for
the SÁCH TRỜI Task → Attempt → Worker → Evidence → Verification model.

## Run tests

```bash
python -m unittest -v
```

No network access, paid API, hosted database, cloud GPU, or real JCode runtime is
used. The test signature verifier is a test double only; it is not production
cryptography and must never be used to authorize real actions.

## Core invariants

- One Task may have multiple Workers within one Attempt.
- A Worker submission does not complete its Task.
- A Wait barrier uses WAIT_COMPLETED / WAIT_TIMED_OUT, never Task success states.
- Evidence binds Project, Task, Attempt, Worker, and exact JCode session.
- Artifact digests are recalculated from the supplied artifact payload.
- Signature verification and acceptance evaluation are injected, mandatory
  trust boundaries. Missing verifiers fail closed.
- Only an ACCEPTED independent verification may complete a Task.
- Retries create a new Attempt and preserve earlier evidence and verification.
- Idempotency binds the complete canonical request digest.
- SQLite Event Log blocks ordinary UPDATE and DELETE statements. This does not
  protect against an actor who can directly modify or replace the database file.

## Execution policies

- `ALL_REQUIRED`: every dispatched Worker must submit evidence; any failed,
  stopped, timed-out, or missing worker prevents acceptance.
- `ANY_ACCEPTED`: all dispatched workers must reach a terminal state before
  verification; the evaluator decides whether at least one valid result is enough.
- `QUORUM`: all dispatched workers must reach a terminal state and the number
  of workers with signature-valid evidence must meet `quorum_required`.

The prototype intentionally waits for all dispatched workers to become terminal
before verification, including ANY_ACCEPTED and QUORUM. This avoids marking a
Task complete while other workers remain active. A later adapter may implement
early cancellation only with explicit, tested semantics.

## Migration

`migrate_v1.py` reads a v1 SQLite database read-only and writes a new v2 file.
It refuses to overwrite an existing target, checks SQLite integrity, preserves
the original Event Log IDs and stores legacy task payloads, waits, and
idempotency records as opaque `legacy_records`. Legacy evidence is marked
`LEGACY_UNVERIFIED`; it is never promoted to trusted evidence.

Example:

```bash
python migrate_v1.py old.sqlite new-v2.sqlite
```

The source database is not modified. This migration is a prototype and must pass
the migration and rollback acceptance suite before any real user database is
considered.

## Security hardening in this draft

- Historical task success imports as `INCOMPLETE` when execution history exists;
  it cannot unlock dependent tasks without new v2 verification.
- Historical workers import as stopped, never revived as live runtime sessions.
- Attempt numbering uses the historical high-water mark and preserves retry limits.
- Legacy idempotency records use a composite project/key identity.
- Resource-version entries require unique resource IDs and explicit versions;
  capability-context digests must be SHA-256 formatted.
- Verification callbacks run outside write transactions; the exact snapshot is
  rechecked before committing a decision.
- `ANY_ACCEPTED` and `QUORUM` require per-worker criterion results, preventing
  partial results from different workers being combined into one passing result.

- Signed verifier requests are persisted per Attempt before dispatch to the
  independent verifier; the request record is append-only under ordinary SQL.
- The Orchestrator consumer verifies the signed decision, compares issuer,
  audience, project, task, attempt, plan, criteria, policy, nonce, evidence and
  resource digests, and checks worker/criterion acceptance semantics.
- Signature verification runs outside the write transaction. A fresh
  Task/Attempt/Worker/Evidence snapshot is compared under `BEGIN IMMEDIATE`;
  Task and Attempt transitions use conditional compare-and-swap updates.
- The signed decision envelope and request digest are retained in the append-only
  Event Log for audit. Replays cannot complete a Task that is no longer awaiting
  verification.
- A durable nonce ledger has a unique issuer/audience/nonce key and is written
  in the same SQLite transaction as the Verification Decision, evidence status,
  Task/Attempt transition and Event Log entry. A rollback releases the nonce;
  a committed decision permanently consumes it.
- Recovery tests simulate process termination after signature verification and
  an abort during the commit transaction, reopen the database, and confirm that
  no partial verification/nonce/event state survives and that safe retry works.
- A two-connection race test synchronizes independent SQLite connections at
  signature verification and confirms exactly one commit, one verification run,
  one consumed nonce and one terminal Event Log event.
- These controls are a local prototype. The registered request still must be
  created by a trusted Orchestrator path, and the injected signature verifier
  must be replaced by an authenticated production verifier before use.

## JCode adapter readiness

The post-recovery assessment is recorded in
`docs/architecture/JCODE_ADAPTER_READINESS_REVIEW.md`. The current decision is
NO-GO for a real Swarm adapter until the canonical upstream source/commit is
reconciled and typed, version-negotiated Swarm operations are publicly available.
The read-only Plan-mode pilot is not evidence of real Swarm integration.

## Cloud task intake — native JCode Swarm read-only pilot

Workflow: `.github/workflows/jcode-cloud-task-intake.yml`

After this workflow is merged into the repository's default branch:

**Chat-first intake (preferred):**
1. Submit the task to ChatGPT.
2. ChatGPT creates one GitHub Issue titled `[AI TASK][repository-audit] <short title>`, `[AI TASK][documentation] <short title>`, or `[AI TASK][synthetic-swarm-test] <short title>`. The issue body contains the task description.
3. Opening that issue automatically triggers this workflow only when the issue author is the repository owner. The GitHub Issue number is the stable task ID; unrelated public issues do not start a runner.
4. Inspect the linked Actions run and download the `jcode-cloud-task-<run-id>` artifact.

**Manual fallback:** open **Actions → JCode cloud task intake (read-only Swarm plan) → Run workflow**, enter one task (maximum 2,000 characters), and select an allowed scope.

Do not enter secrets, patient information, private learner records, or unpublished confidential material.

The workflow uses a temporary GitHub-hosted Ubuntu runner, Rust JCode release v1.4.0, and runner-local Ollama/Qwen3 4B. It does not require an installation on the owner's laptop or a paid model API. The runner must prove two distinct native worker sessions, an await/wake barrier, resumed reports, a final result, and an unchanged checkout before the task is marked `PLAN_ONLY`.

**Important boundaries:**

- This is a real JCode native Swarm execution on a temporary cloud runner, not a connection to the JCode daemon on the owner's Windows laptop.
- It is read-only planning and repository inspection. It cannot edit files, create commits, push, merge, deploy, access Notion/Cloudflare, or modify learner records.
- The workflow is not yet wired to the SQLite Orchestrator v2 database or PR #290's outbox adapter. GitHub Actions run metadata is the task record for this pilot; the manifest and detailed evidence artifact are retained for 7 days. This is not yet the durable cross-device task ledger.
- A successful workflow-file CI check is not runtime acceptance. Runtime acceptance requires a completed manual intake run with verified worker/session/wait evidence and a clean checkout.
- The workflow is on this Draft PR branch. It becomes manually runnable from the Actions tab only after the change is merged to the default branch. No merge or deployment is implied.

The separate native Swarm smoke workflow is also run on this Orchestrator branch to validate the pinned JCode/Ollama runtime before the intake path is treated as usable.
