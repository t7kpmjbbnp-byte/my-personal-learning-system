# Static review: GitHub Actions and private Dropbox OCR bridge

Date: 2026-11-30  
Scope: read-only review of the proposed files in PR #88. No workflow was run, no Dropbox API was called, no secret was read, and no private image/document was downloaded.

## Files reviewed

- `.github/workflows/open-source-lab-validation.yml`
- `.github/workflows/docling-synthetic-smoke.yml`
- `.github/workflows/private-dropbox-exam-ocr.yml`
- `05_OPEN_SOURCE_LAB/scripts/docling_pdf_smoke_test.py`
- `05_OPEN_SOURCE_LAB/scripts/dropbox_exam_ocr_bridge.py`
- `05_OPEN_SOURCE_LAB/scripts/ingest_collection.py`

## Findings

### 1. Private Dropbox bridge: do not enable yet

The workflow is `workflow_dispatch` only and declares `contents: read`, which is a useful boundary. It passes `DROPBOX_ACCESS_TOKEN` only to the OCR step. However, the current bridge still needs these controls before a real run:

- **No item-count or byte-size limits.** It processes every supported raster image returned from the source folder, downloads each complete response into memory, and has no per-file or total-byte ceiling. It is not constrained to exactly five images.
- **No folder-level authorization proof.** OAuth scopes such as metadata/content read/write do not by themselves prove that the app is restricted to the intended folder. Use Dropbox App Folder access (or equivalent narrow folder restriction) and verify the token's effective access before enabling.
- **Overwrite/collision risk.** Output names are derived from the source stem and uploaded with `mode=overwrite`; two different source files with the same stem can collide, and reruns replace existing Markdown/JSON without a content-version guard.
- **No durable idempotency/checkpoint.** The bridge reprocesses the whole folder and overwrites outputs on each manual run.
- **Unbounded conversion resources.** The workflow timeout is 30 minutes for the whole job, but the converter has no per-file CPU, memory, page, or decoded-pixel budget.
- **Raw API error details.** Up to 1,000 characters of Dropbox error response are included in exception text and may reach Actions logs. Prefer a sanitized error code/request ID only.
- **Data boundary.** Source images are downloaded to a GitHub-hosted runner for processing. Even if outputs are uploaded to a private Dropbox folder and logs withhold OCR text, this is still a transfer of private exam images into GitHub's runner environment and needs explicit owner/privacy approval.
- **Dependency reproducibility.** Docling is pinned by top-level version only; transitive packages are not locked with hashes and no SBOM is produced. Actions use mutable major tags (`@v4`, `@v5`).

**Required before any real run:** app-folder restriction, exact input allowlist/count, file and aggregate byte limits, safe image decoding limits, deterministic output identity with collision detection, no blind overwrite, bounded retries/timeouts, sanitized logs, dependency lock+hashes+SBOM, pinned action SHAs, and an explicit approval of the GitHub-runner data transfer.

### 2. Docling synthetic smoke workflow

- Runs on `pull_request` and `workflow_dispatch`; the test job has `contents: read` and does not receive the Dropbox token.
- Installs `docling==2.154.0` and ReportLab at runtime without a full hash-locked dependency set.
- Uses `ubuntu-latest`, `actions/checkout@v4`, and `actions/setup-python@v5`; these are not immutable pins.
- The separate notification job requests `issues: write` and uses `actions/github-script@v7`. Keep write-capable notification logic out of workflows that execute pull-request-controlled code, or move it to a separately reviewed trusted workflow.
- The synthetic PNG text is ASCII-only, so it does not validate Vietnamese diacritic OCR. The PDF uses DejaVuSans only if present and otherwise falls back to Helvetica, which is not a reliable Vietnamese font.
- The smoke assertions check extracted strings/table presence and non-empty pages, but do not calculate CER/WER, verify page coordinates, or prove page-level citation accuracy.

### 3. Open Source Lab validation workflow

- Runs only on pull requests touching `05_OPEN_SOURCE_LAB/**` and has `contents: read`.
- It runs `scripts/validate_lab.py`; the newly added `fixtures/validate_synthetic_fixtures.py` is not wired into this workflow yet.
- The workflow uses mutable major action tags and has no explicit job timeout.

## Status and decision

- This is **static review only**; no workflow execution or security audit is claimed.
- No workflow or script was modified in this review.
- Do not add the Dropbox secret or enable the manual workflow until the required controls and privacy approval are complete.
- Keep the current workflow files in the draft PR for review only; no production activation, no private data transfer, and no automatic mastery/indexing.
