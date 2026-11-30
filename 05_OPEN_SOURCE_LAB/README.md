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

Example:

```bash
python -m pip install "docling==2.154.0"
python 05_OPEN_SOURCE_LAB/scripts/ingest_collection.py /path/to/authorized-sources --out /path/to/private-output
```

Run only in a private local environment. Do not commit private source files or extracted outputs.


## Private Dropbox exam-photo OCR bridge (manual, opt-in)

The branch also includes `scripts/dropbox_exam_ocr_bridge.py` and `.github/workflows/private-dropbox-exam-ocr.yml`. This bridge calls the Dropbox API directly to download raster images into the ephemeral GitHub runner, runs pinned Docling OCR, and writes Markdown/JSON extraction outputs back to a private Dropbox folder. It does not print extracted exam text into Actions logs or commit source images/extractions to Git. Outputs remain pending human review and are not indexed, published, or counted as learner activity.

The workflow is manual-only and intentionally cannot run until the repository owner creates a Dropbox API app/token with only `files.metadata.read`, `files.content.read`, and `files.content.write` scopes and stores it as the GitHub Actions secret `DROPBOX_ACCESS_TOKEN`. Never paste the token into chat or commit it. Default source and output folders are `/File Ảnh Đề Nội` and `/SACH_TROI_OCR`. The workflow creates the output folder if absent and writes OCR-derived private files there. Review the requested Dropbox API scopes and destination before enabling it.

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
