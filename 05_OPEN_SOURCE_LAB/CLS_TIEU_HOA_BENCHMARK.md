# CLS Tiêu hóa — Document-ingestion benchmark protocol

Status: test plan only. No textbook PDF or learner/patient data is included.

## Objective

Compare candidate document-ingestion tools on whether they preserve the structure and provenance needed by SÁCH TRỜI's Knowledge Source Engine. This protocol does not assess clinical correctness of extracted medical statements.

## Dataset

Use only synthetic fixtures created for this test until the owner confirms an authorized, privacy-safe sample:
- Vietnamese headings with diacritics and nested numbering.
- Two-column and single-column page layouts.
- Synthetic tables with merged cells and units.
- Figure placeholders with captions and cross-references.
- Header/footer, page numbers, footnotes, and references.
- Scanned-page fixtures at multiple resolutions and skew angles.

Do not upload copyrighted textbook pages to public repositories or third-party APIs. If a real CLS Tiêu hóa sample is later authorized, keep it in its approved private storage and document the permission boundary.

## Required output contract

Each extracted unit must retain:
- source document identifier (non-sensitive test ID);
- page index and printed page label when available;
- structural path (chapter / section / subsection);
- unit type (heading, paragraph, table, caption, footnote, reference);
- exact extracted text or table cells;
- extraction confidence / warning where available;
- links between figure/table mentions and their captions;
- parser name, version, configuration, and run timestamp.

Never silently repair uncertain medical terms, numbers, units, or abbreviations. Flag them for human review.

## Metrics

| Metric | Measurement |
|---|---|
| Text fidelity | Character error rate and word error rate against fixture ground truth |
| Vietnamese fidelity | Diacritic and punctuation accuracy |
| Structure | Heading hierarchy and reading-order accuracy |
| Tables | Cell-level precision/recall, row/column alignment, unit preservation |
| Provenance | Correct page and section attribution |
| Figures | Caption and cross-reference association |
| Robustness | Results across scan quality, skew, and layouts |
| Operations | Runtime, peak memory, installation complexity |
| Privacy | Local/offline execution and outbound network behavior |

## Acceptance gates

- No critical numeric/unit corruption in fixture outputs.
- Every extracted item has page-level provenance.
- Uncertain OCR is surfaced rather than silently normalized.
- Table structure and reading order meet a threshold agreed before testing.
- No outbound transmission of test data unless explicitly part of an approved test.
- Reproducible run with pinned tool version and configuration.
- Human review of all medical terminology and any ambiguous extraction.

Set numeric thresholds before comparing candidates; do not tune thresholds after seeing results.

## Test matrix

Run each candidate against the same fixture set and configuration where possible. Record failures as well as successes. Compare Docling with at least one lightweight baseline before selecting it. A tool can be rejected even if it has the highest raw text score when provenance, privacy, maintenance, or operational cost fails a hard gate.

## Results template

| Tool/version | Fixture | Text fidelity | Structure | Tables | Provenance | Runtime | Privacy notes | Decision |
|---|---|---:|---:|---:|---:|---:|---|---|
| Pending | Pending | Pending | Pending | Pending | Pending | Pending | Pending | Not tested |

## Decision

No tool is approved by this protocol alone. A separate reviewed PR is required for implementation.