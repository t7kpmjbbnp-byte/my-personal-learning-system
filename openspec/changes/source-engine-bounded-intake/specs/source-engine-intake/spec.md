# Capability: bounded local source intake

## Purpose
Protect local source extraction from accidental resource exhaustion while preserving complete source provenance.

## ADDED Requirements

### Requirement: input byte limit
The reader SHALL reject an input file larger than the configured maximum before hashing or parsing it.

#### Scenario: oversized input
- GIVEN a source file larger than the configured byte limit
- WHEN the reader starts
- THEN it exits with a clear error before extraction and creates no output assets.

### Requirement: bounded PDF processing
The reader SHALL reject PDFs above the configured page limit and SHALL validate render DPI and page pixel count before rasterizing a scan page.

#### Scenario: excessive page count
- GIVEN a PDF with more pages than the configured maximum
- WHEN the reader opens it
- THEN it stops before page iteration and does not rasterize any page.

#### Scenario: excessive raster dimensions
- GIVEN a scanned page whose calculated pixel dimensions exceed the configured limit
- WHEN OCR fallback is considered
- THEN the page is marked unreadable with an explicit warning and no rasterization occurs.

### Requirement: bounded image processing
The reader SHALL validate raster dimensions before EXIF transpose, RGB conversion, or OCR.

#### Scenario: oversized raster
- GIVEN an image whose pixel count exceeds the configured maximum
- WHEN the reader opens it
- THEN it rejects the image before conversion or OCR.

### Requirement: review and data preservation
Extraction SHALL remain unverified and SHALL NOT write to Notion, Topic State, Event Log, or learner progress.

#### Scenario: successful extraction
- GIVEN a valid synthetic or local source within limits
- WHEN extraction completes
- THEN the manifest records needs_review and preserves source hash and page locators.
