# Design: source-engine-bounded-intake

## Current-state evidence
- 04_SOURCE_ENGINE/reader.py performs local image OCR and PDF native-text extraction with OCR fallback.
- 04_SOURCE_ENGINE/test_reader.py currently tests only pure helper functions.
- 04_SOURCE_ENGINE/source-manifest.schema.json and source-unit.schema.json are the actual schemas.
- 04_SOURCE_ENGINE/LOCAL_READER.md documents current Windows CLI usage.
- Reader currently lacks explicit file/page/pixel/DPI caps.

## Proposed design
Add a dependency-free reader_limits.py module. Validate file size and CLI numeric limits before computing SHA-256. Validate PDF page count immediately after opening and before creating assets. Calculate raster pixel dimensions from page point dimensions and DPI before calling get_pixmap. Validate image dimensions before conversion. Keep all limits configurable with conservative defaults.

## Data flow and contracts
Input stays local and read-only. Outputs remain source-manifest.json, source-units.jsonl, coverage-report.json and assets/. Source hashes and locators remain stable. Any extracted unit remains needs_review or unreviewed; no auto-verification.

## Security, privacy, and accessibility
No network calls, credentials, external services, or app runtime changes. File/page/pixel caps reduce accidental resource exhaustion but do not sandbox PyMuPDF or Tesseract. Only trusted local documents should be processed; private sources must remain outside public CI and repository artifacts.

## Migration and backward compatibility
No data/schema migration. Existing CLI remains compatible; new options are optional and defaults apply.

## Test strategy
Unit tests cover valid/invalid limits, byte caps, page caps, raster pixel caps, DPI bounds and image-count caps. A generated one-page text PDF verifies end-to-end page locator/manifest output without OCR.

## Rollback
Revert the feature branch/PR. Existing source files and learning history are never modified.
