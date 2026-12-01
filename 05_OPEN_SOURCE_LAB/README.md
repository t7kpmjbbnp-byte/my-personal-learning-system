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

**Execution status: HOLD.** Do not install Docling or run this intake path yet. The candidate direct pin is not a complete hash-locked dependency graph; the SBOM/advisory scan and tested isolation boundary are not complete. The Docling GitHub Actions job is hard-disabled. The example below is intentionally withheld until the security gate is approved.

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

A new manual workflow, `.github/workflows/docling-dependency-sandbox-review.yml`, is prepared for the next review run. It is separate from the hard-disabled legacy smoke workflow and has no Dropbox credentials or private-data access.

It will:
1. Resolve the exact Python 3.12 dependency graph for the existing candidate pins (`docling==2.154.0`, `reportlab==4.4.9`) and emit a SHA-256-hashed requirements lock as a temporary artifact.
2. Run `pip-audit` against OSV and emit a CycloneDX JSON SBOM for the resolved Python package graph.
3. Query the GitHub Advisory Database for the four previously unmapped Docling Core GHSAs and compare the published version ranges with the exact locked `docling-core` version. Unknown ranges fail closed.
4. Only if both dependency and named-advisory gates pass, build a Docker image from the hash-locked requirements and run a non-root, no-egress, read-only-rootfs policy probe with bounded CPU/RAM/PID and synthetic input only.
5. Upload the lock, SBOM, advisory map, toolchain versions, and sandbox probe evidence as a 14-day artifact. The workflow fails closed if any gate or probe does not pass.

The sandbox probe imports Docling but deliberately does **not** convert a document or download model artifacts. This is not yet OCR acceptance and does not clear model licensing/hashes, base-image OS package SBOM, or real parser behavior. The private Dropbox workflow remains hard-disabled.

## First manual security-review run — 2026-12-01

The first manual run [46553109535](https://github.com/t7kpmjbbnp-byte/my-personal-learning-system/actions/runs/46553109535) completed static validation, Python 3.12 dependency resolution, OSV scan, and CycloneDX SBOM generation. It resolved 126 packages including `docling-core==2.108.0`; OSV reported no known vulnerabilities. The four named October Docling Core advisory lookups returned HTTP 404 from the initial GitHub API route, so the security gate correctly held and skipped Docker build/sandbox execution. The upstream [Docling Core Security page](https://github.com/docling-project/docling-core/security) does list those advisory IDs; the 404 is treated as a source lookup failure, not as a clean advisory result.

A follow-up patch is now on the PR branch: OSV-first advisory lookup with GitHub API fallbacks, an independent PyPI-service hash-validation pass, and corrected capture of sandbox evidence from bounded tmpfs while the container remains alive. These changes await a second manual run. The candidate remains on HOLD and is not approved for private or production documents.

Follow-up hardening after the first run: the sandbox probe step now cleans up its temporary container on missing evidence or exit-marker files. Current PR head: `ea940d1b4177d176267f3bcba78cfbd6fa95023b`. This amended workflow is still awaiting a second manual dispatch.