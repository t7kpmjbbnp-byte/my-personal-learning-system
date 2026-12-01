# SÁCH TRỜI — Open Source Intelligence Lab

> Status: proposal / isolated implementation branch. Nothing in this directory is enabled in production.
> Owner approval and review are required before adopting external code or changing live learning data.

## Purpose

Create a repeatable, evidence-based process to discover, evaluate, sandbox, and selectively adopt open-source tools that improve SÁCH TRỜI. This is an engineering intake process, not an automatic code importer.

## Non-negotiable safeguards

1. Never copy or execute a third-party repository directly in production.
2. Check license compatibility, maintenance, security advisories, dependency health, data handling, and deployment cost before any adoption.
3. Use isolated forks, pinned versions/commits, least-privilege tokens, and reproducible tests.
4. Never send private learner data, credentials, source PDFs, or patient-identifiable data to an external service without explicit authorization and a documented privacy review.
5. Treat medical content as untrusted until reviewed against the cited source and appropriate current clinical authority. AI output is not clinical validation.
6. Preserve existing records and stable IDs. Do not infer learning activity, mastery, or clinical competence.
7. Keep simulated cases explicitly labeled as simulations.
8. No secrets in source files, logs, issues, or public artifacts.
9. Do not enable scheduled workflows or external network execution as part of intake without a separate security review.
10. Adoption requires a human-reviewed pull request and rollback plan.

## Intake workflow

1. **Discover** — record the repository URL, maintainer, purpose, and date found.
2. **Triage** — reject irrelevant, archived, suspicious, or incompatible projects early.
3. **Verify** — inspect license text, release history, recent maintenance, dependency tree, known vulnerabilities, and security policy.
4. **Fit assessment** — map the tool to a specific SÁCH TRỜI component and define measurable acceptance criteria.
5. **Sandbox** — test with synthetic/non-sensitive data in a separate branch or isolated environment.
6. **Review** — document test evidence, limitations, privacy impact, cost, and rollback.
7. **Adopt or reject** — merge only after human review; record rationale and pinned version.
8. **Monitor** — periodically re-check upstream releases and security advisories.

## Scoring rubric

Score each dimension 0–5; a low score is not compensated by a high score elsewhere.

- Functional fit: solves a documented SÁCH TRỜI need.
- Evidence quality: tests, documentation, reproducibility.
- Maintenance: meaningful recent releases and responsive maintainers.
- Security: vulnerability response, dependency hygiene, minimal permissions.
- License: clearly identified and compatible with intended use.
- Privacy: can run locally or with approved data boundaries.
- Operability: realistic hosting, performance, accessibility, and cost.
- Exit path: data export, portability, and rollback.

**Hard stop:** unclear/ incompatible license, unresolved critical security issue, unexplained data exfiltration, requirement to expose secrets, or inability to isolate from production.

## Initial research candidates (not approved)

See [registry.json](registry.json). Candidate status means "evaluate"; it does not mean audited, safe, or selected.

## Local Docling batch intake

The isolated branch now includes `scripts/ingest_collection.py` for authorized local folders. It writes per-source structured JSON and Markdown, a resumable checkpoint, a summary, and a separate failure list. It uses SHA-256 + Docling version + config for cache identity and atomically writes completed outputs. Re-running an unchanged collection skips cached files. All records remain pending human review; no graph indexing, learner history update, or production publication occurs.

**Execution status: HOLD.** The manual dependency/advisory/SBOM and import-only sandbox review passed on PR #105 head, but this does not approve document conversion. The intake prototype now includes fail-closed file/page/pixel/CPU/RAM/wall-clock/output quotas; dedicated quota tests and execution of this exact entrypoint inside the constrained container remain outstanding. The legacy Docling conversion workflow is hard-disabled. The example below is intentionally withheld until the security gate is approved.

After all security gates pass, an operator may run the reviewed, hash-locked command in the approved isolated environment. Do not use an ordinary workstation shell or a hosted runner with access to credentials/private files. Never commit private source files or extracted outputs.


## Private Dropbox exam-photo OCR bridge (manual, opt-in)

The branch contains a prototype `scripts/dropbox_exam_ocr_bridge.py`, but its GitHub Actions workflow `.github/workflows/private-dropbox-exam-ocr.yml` is now **hard-disabled by an unconditional false job guard**. Do not dispatch or enable it. The prototype has unresolved file-count/size/pixel limits, duplicate-name collisions and overwrite behavior, retry/idempotency/checkpoint handling, conversion resource limits, response-body log sanitization, effective Dropbox token scope, immutable action pins, and hosted-runner privacy acceptance. Its current code can overwrite same-stem destination files and can include raw Dropbox API error bodies in exceptions; it is not approved for private exam material.

No Dropbox token should be created or added to GitHub Actions for this prototype. Any future reactivation requires a new security review, explicit approval for the private-data transfer boundary, local/isolated synthetic tests, strict quotas, collision-safe outputs, sanitized errors, verified lock/SBOM and sandbox controls.

## SÁCH TRỜI integration boundaries

- GitHub is the versioned source of truth for code and review history.
- Notion remains the human-readable policy, source catalog, and handover workspace.
- The Knowledge Graph remains traceable to source evidence; this lab must not silently add nodes or claim mastery.
- The original CLS Tiêu hóa PDF remains in its authorized source location; do not copy it into this public repository without redistribution permission.
- iCloud is not connected by this implementation. Do not claim synchronization.
- This branch does not modify the current graph viewer, universe, authentication, learning logs, or deployed workflows.

## Acceptance criteria for a future integration

- A documented user problem and owner.
- License and security review recorded.
- Synthetic-data test passes.
- No production secrets or private data used.
- Measurable functional test and accessibility check.
- Human-reviewed PR, backup, and rollback plan.
- Documentation updated in Notion and repository.

## Change log

- 2026-11-30: Initial isolated Open Source Intelligence Lab proposal created.


## Manual Docling dependency + sandbox review (synthetic-only)

The manual review workflow is separate from the hard-disabled legacy conversion workflow and uses synthetic input only. It resolves the Python 3.12 dependency graph, creates a hash-complete lock and CycloneDX SBOM, audits the resolved graph, checks four named Docling Core advisories, then builds and probes an isolated container only when the security gates pass.

### Latest confirmed run — 2026-12-01

Run [#32](https://github.com/t7kpmjbbnp-byte/my-personal-learning-system/actions/runs/46561733418) completed successfully on commit `8e95276fbe0b0a26bed2d252a6ff2a1c37b8dc58`.

- Static registry/script/fixture validation: PASS.
- Python 3.12 dependency resolution with hashes, OSV audit, independent PyPI hash audit, and CycloneDX SBOM: PASS.
- Four named Docling Core advisory range checks: PASS for the locked `docling-core==2.108.0` against those four advisories only; this is not a blanket security clearance.
- Docker image build and policy probe: PASS. The probe confirmed non-root execution, read-only root/input, writable output, blocked outbound network, and bounded CPU/RAM/PIDs.
- Artifact: `sach-troi-docling-security-review-46561733418`.
- No document conversion, private data, or production data was used.

The probe imports Docling but does **not** convert a document or download model artifacts. It does not validate OCR quality, model licensing/hashes, base-image OS package vulnerabilities, or real parser behavior.

### Current HOLD boundaries

- `.github/workflows/docling-synthetic-smoke.yml` remains hard-disabled with an unconditional false job guard.
- `.github/workflows/private-dropbox-exam-ocr.yml` remains hard-disabled. Do not create a Dropbox token/secret or enable this workflow.
- `scripts/ingest_collection.py` remains a prototype and is not approved to run. It now enforces fail-closed preflight quotas, rejects unsupported files rather than silently skipping them, and applies process/output limits. Twelve unit tests passed on Run #55; further unit tests now cover unsupported files, output symlinks, atomic-write interruption and replacement accounting, but these new tests await CI. The exact intake entrypoint and full quota suite still need execution inside the reviewed container. Do not install Docling or run intake from an ordinary workstation.
- The successful Run #32 sandbox probe is a security-policy/import check only, not approval to process private or production documents.
- FSRS, RAGFlow, and PageIndex remain evaluate-only; no candidate is approved for integration.

### Reconciled PR validation — 2026-12-01

The current reconciled branch was statically validated in [Run #55](https://github.com/t7kpmjbbnp-byte/my-personal-learning-system/actions/runs/46569577260) on commit `e3769788a770e9b0fe0b641dd783498f91b507e0`.

- Registry/script/syntax and static safety assertions: PASS, including assertions that private Dropbox OCR remains hard-disabled and local intake remains on HOLD.
- Synthetic fixture structure/content validation: PASS.
- The manual Docling dependency/sandbox job was SKIPPED as intended for pull-request events. It must be manually dispatched on the latest head to verify the Docker build and containerized quota tests; Run #37 belongs to an earlier head and is not a substitute.

PR #105 is the active reconciled Draft PR; PR #88 is closed and unmerged. No Worker, production deployment, Dropbox secret, private source data, Topic State, Event Log, or learner history was changed.
