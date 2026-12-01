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

## SenOCR-Vi Vietnamese OCR candidate

A static public-metadata assessment is recorded in [benchmarks/SENOCR_VI_CANDIDATE_ASSESSMENT.md](benchmarks/SENOCR_VI_CANDIDATE_ASSESSMENT.md). SenOCR-Vi remains evaluate-only: Apache-2.0 is declared upstream, but the FP32 weights are about 3.83 GB, the INT8 variant has no separate accuracy score, inference resources are unreported, and the documented Transformers path uses `trust_remote_code=True`. No model was downloaded or run; do not install it until the Windows hardware/resource and code/dependency security gates are satisfied.

## Local Docling batch intake

The isolated branch now includes `scripts/ingest_collection.py` for authorized local folders. It writes per-source structured JSON and Markdown, a resumable checkpoint, a summary, and a separate failure list. It uses SHA-256 + Docling version + config for cache identity and atomically writes completed outputs. Re-running an unchanged collection skips cached files. All records remain pending human review; no graph indexing, learner history update, or production publication occurs.

**Execution status: HOLD for document intake/conversion.** On the latest PR #105 head, CI passed dependency resolution/audits, Python and image/OS SBOM generation/validation, the four named Docling Core advisory checks, containerized intake quota unit tests, and an import-only runtime policy probe. This does not approve document conversion. The exact `scripts/ingest_collection.py` entrypoint has not been run end-to-end, and no source document has been converted. The legacy Docling conversion workflow is hard-disabled.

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

Run [#88](https://github.com/t7kpmjbbnp-byte/my-personal-learning-system/actions/runs/46588203884) completed successfully on latest PR head `c6ee27b8efd0901c342c6747b8b6983faf8fd3bb`.

- Static registry/script/fixture validation: PASS.
- Python 3.12 hash-locked dependency resolution, OSV audit, independent PyPI hash audit, and CycloneDX Python SBOM: PASS (126 components).
- Four named Docling Core advisory range checks: PASS for locked `docling-core==2.108.0` against those four advisories only; not a blanket security clearance.
- Docker image build and CycloneDX image/OS SBOM generation/validation: PASS (3,867 components; Debian 12.15 identified; no vulnerability entries in the generated SBOM).
- Intake quota unit tests inside the constrained container and runtime policy probe: PASS. Probe recorded non-root, read-only root/input, writable output, blocked outbound network, 2 GiB memory, 128 PIDs and 2 CPU limit; Docling 2.154.0 import PASS.
- Artifact: `sach-troi-docling-security-review-46588203884` (SHA-256 `095f8a563e67f0c2d57bf01f7a4153b8ca47251efce6181f35940f6f3391c800`).
- No document conversion, OCR, private data, or production data was used.

The SBOM's zero vulnerability entries are not a substitute for an independent CVE disposition of every OS package. The probe imports Docling but does **not** convert a document or download model artifacts. OCR accuracy, model licensing/hashes, full offline model execution, and real parser behavior remain unvalidated.

### Current HOLD boundaries

- `.github/workflows/docling-synthetic-smoke.yml` remains hard-disabled with an unconditional false job guard.
- `.github/workflows/private-dropbox-exam-ocr.yml` remains hard-disabled. Do not create a Dropbox token/secret or enable this workflow.
- `scripts/ingest_collection.py` remains a prototype and is not approved for real documents. It enforces fail-closed preflight quotas, rejects unsupported files, and applies process/output limits. Latest CI passed the quota unit tests inside the constrained container. The exact intake entrypoint has not been executed end-to-end; no conversion was run. Do not install Docling or run intake from an ordinary workstation.
- The successful Run #88 sandbox probe is a security-policy/import check only, not approval to process private or production documents.
- FSRS, RAGFlow, and PageIndex remain evaluate-only; no candidate is approved for integration.

### Reconciled PR validation — 2026-12-01

The current reconciled branch's static validation passed in [Run #88](https://github.com/t7kpmjbbnp-byte/my-personal-learning-system/actions/runs/46588203884) on commit `c6ee27b8efd0901c342c6747b8b6983faf8fd3bb`.

- Registry/script/syntax, synthetic fixture structure/content, and static safety assertions: PASS.
- Manual Docling dependency/sandbox job: PASS on this latest head, including Docker build, image/OS SBOM, containerized quota unit tests, and runtime policy probe.
- This remains synthetic-only/import-only evidence; it does not authorize end-to-end intake or OCR.

PR #105 is the active reconciled Draft PR; PR #88 is closed and unmerged. No Worker, production deployment, Dropbox secret, private source data, Topic State, Event Log, or learner history was changed.

## Synthetic OCR fixture rendering — 2026-12-01

PR #105 adds a renderer for the checked-in synthetic Vietnamese fixtures. It creates per-fixture PDF files, page PNGs, a page-count check against ground truth, and a SHA-256 provenance manifest. A separate test workflow runs fixture validation and rendering only; it does not invoke OCR, read Dropbox, access Notion, or use private learner/medical documents. The new CI run and artifact must be inspected before marking this renderer gate complete.

Upstream Tesseract 5.5.5 (release commit `4292f6890aa86ef64eba32090358f40f69dd6d28`) is now the candidate for a reproducible engine build. It is not approved for production. Debian Bookworm Tesseract 5.3.0-2 remains blocked. Keep private Dropbox OCR hard-disabled until source/build provenance, native dependency SBOM/CVE review, model verification, offline sandbox behavior, and synthetic accuracy gates all pass.

## Windows operator compatibility — HOLD

The current `scripts/ingest_collection.py` is a Linux-container prototype, not a Windows-native PowerShell/Python runner: it imports the POSIX `resource` module and uses `signal.SIGALRM` and POSIX resource limits. Do not run it directly from Windows. The intended execution boundary is the reviewed Linux Docker container with pinned dependencies, non-root execution, no network, read-only root/input, and explicit resource quotas. Windows may host that container only after Docker Desktop/WSL2 and the exact command are tested on the user's laptop; that has not been verified. A native Windows implementation would require equivalent process, wall-clock, file, and output quotas and a separate review. This does not authorize any document conversion.


### Synthetic diagram detector run #46694201560 — 2026-12-01

The completed [synthetic-only workflow](https://github.com/t7kpmjbbnp-byte/my-personal-learning-system/actions/runs/46694201560) passed all 16 job steps and uploaded artifact `sach-troi-synthetic-fixtures-46694201560` (1,169,442 bytes; SHA-256 `258692a3e969e6461cb669cc71effc5409df697a4f394d9541cfb64522fa7de7`).

Inspection of the uploaded machine-readable metrics confirms:
- Circle candidates: 50 true positives, 0 false positives, 0 false negatives across 11 positive and 5 negative synthetic cases (precision/recall/F1 = 1.0).
- Undirected connector candidates: 65 true positives, 0 false positives, 0 false negatives across 11 positive and 5 negative synthetic cases (precision/recall/F1 = 1.0).
- Both metric files mark the run synthetic-only and `ocrExecuted: false`.
- Connector direction is **not** recognized (`arrowDirectionRecognized: false`). These results measure geometric candidate detection and undirected edge matching against generated fixtures only; they do not establish recognition on scanned textbook diagrams, clinical diagrams, or real photographs.

The result is a successful synthetic geometry gate, not an OCR accuracy result and not approval to integrate the detector. Next evaluation must use a separately authorized, held-out set of representative diagrams with human-verified node/edge/direction ground truth; keep all private source pages out of GitHub artifacts.
