# Clarification: source-engine-bounded-intake

No blocking user question is required. Assumptions:
- Default caps should be conservative but configurable for trusted local documents.
- Exceeding a hard cap must stop processing with a clear Vietnamese error; it must not silently truncate a source.
- Parser execution remains local. Resource limits do not make PyMuPDF safe for hostile files.
- OCR is optional; CI integration tests use text-based synthetic PDFs and do not invoke Tesseract.
