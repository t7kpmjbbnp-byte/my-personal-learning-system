# Proposal: source-engine-bounded-intake

## Problem
The local Source Engine reader accepts arbitrary file sizes, PDF page counts, image dimensions, and render DPI. A malformed or unusually large local file can consume excessive memory, disk, or CPU. The README also points to a non-existent schema filename and understates the reader already implemented.

## Desired outcome
Add conservative, configurable preflight limits to the local PDF/image reader, fail closed before expensive processing when limits are exceeded, and keep extraction status unverified until a human reviews the source.

## Acceptance criteria
- [x] Reject input files above a configurable byte limit before hashing or parsing.
- [x] Reject PDFs above a configurable page limit before rendering/extraction.
- [x] Enforce bounded DPI and raster pixel limits before image conversion or PDF rasterization.
- [x] Cap embedded image candidates per PDF page.
- [x] Keep original files unchanged and never publish to Notion or modify learner progress.
- [x] Add deterministic tests for all limit boundaries and a synthetic text-PDF integration test.
- [x] Correct Source Engine documentation to match implemented files and actual status.

## Scope
### In scope
Local reader preflight, bounded rasterization, tests, documentation, CI validation.

### Out of scope
OCR model replacement, Docling/MinerU integration, private Dropbox/Notion upload, medical-content validation, vector indexing, production deployment, changes to learner records.

## Impact
- Affected pages, modules, workflows, data contracts: 04_SOURCE_ENGINE/reader.py, helper/tests/docs, Open Source Lab CI.
- Existing user data or learning history: none; reader outputs are local derived files only.
- External services and permissions: none; CI uses synthetic fixtures only.
- Accessibility and iPhone/Windows behavior: no UI change; local CLI remains Windows-compatible.

## Risks and rollback
- Main risks: legitimate large scans may exceed defaults; PyMuPDF remains a parser and is not a security sandbox.
- Safe disable/rollback: users may explicitly raise limits for trusted files; revert this isolated PR. Do not process untrusted PDFs merely by raising limits.
