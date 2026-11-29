# SÁCH TRỜI — Source Archive

## Purpose

This directory documents how source materials are identified, preserved, checked, and linked to the learning system. Notion is the central source catalog and knowledge workspace. GitHub stores versioned source metadata, integrity ledgers, and permitted derived artifacts. ChatGPT assists with analysis, tutoring, and quality checks.

No third-party notebook service or external notebook integration is required for this workflow.

## Archive layers

1. **Original source** — keep the PDF, slide deck, book, web page, or other original in Notion and/or its permitted original storage. Do not upload copyrighted or confidential files to a public repository without permission.
2. **Source register** — `SOURCE_REGISTER.md` records source identity, provenance, page count, review state, and known limitations.
3. **Captured material** — dated Markdown records in `records/` preserve learner-supplied excerpts, prompts, answers, citations, annotations, and gaps when relevant.
4. **Integrity ledger** — one page-level ledger per document tracks text, figures, tables, page comparison, and unresolved issues.
5. **Learning records** — source capture is separate from actual learning activity, assessment, and mastery. Never infer learning progress from opening or archiving a document.
6. **Knowledge Graph** — connect source-derived concepts only after their provenance and relationships are clear.

## Capture procedure

1. Identify the exact source title, author/publisher, edition or date, file type, page count, and original storage location.
2. Register the source in Notion and in `SOURCE_REGISTER.md`.
3. Preserve the original file unchanged.
4. Inspect every page or section in order. Check text, reading order, tables, figures, captions, labels, and page numbering.
5. Record source excerpts with exact page/section locators. Keep source text separate from ChatGPT analysis or corrections.
6. Mark a page verified only after comparing its text and relevant visual content with the original. List unreadable or ambiguous regions rather than guessing.
7. Keep redistribution permissions explicit. A source may be verified without being approved for public redistribution.

## Record structure

Use `RECORD_TEMPLATE.md` for a learner-supplied capture. Preserve:
- exact source identity and locator;
- exact supplied text and prompts where relevant;
- citations and source links as provided;
- learner annotations and unresolved questions;
- a separate section for ChatGPT review;
- capture status and known gaps.

A record is complete only for the declared capture scope. It does not imply that every related document or external account has been archived.

## Integrity status vocabulary

- `not_started`: identified but not inspected.
- `in_progress`: inspection or capture is underway.
- `captured_unverified`: content transferred but not compared with the original.
- `checked`: compared with the original; gaps documented.
- `partial_unavailable`: some material could not be retrieved; exact gaps listed.

For page-level work, use `DOCUMENT_INTEGRITY_TEMPLATE.md`. The SRC-001 ledger records the completed 35-page visual review and its remaining clinical-validation flags.

## Known source: SRC-001 — CLS Tiêu hóa

- Original: 35-page PDF retained in the Notion source record and the learner's Library.
- Page review: **35/35 pages visually checked** against the original on 2026-11-29.
- The original PDF is not stored in this public GitHub repository.
- Permission to redistribute the PDF is not confirmed.
- Page review is not a medical validation. The prothrombin statement on page 27, laboratory reference values on pages 25–34, and the currency of the Schilling test content remain flagged for instructor or authoritative-source review.
- Do not alter the original PDF or turn source review into a fabricated learning record.

## Safety rules

- Never invent source titles, authors, page numbers, citations, or missing content.
- Never silently combine contradictory recommendations.
- Keep original wording separate from analysis and corrections.
- Do not include identifiable patient information.
- Do not use source-capture records as a substitute for the learner's actual progress log.
