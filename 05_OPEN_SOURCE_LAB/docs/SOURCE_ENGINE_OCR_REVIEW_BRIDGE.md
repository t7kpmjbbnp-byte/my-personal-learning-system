# Source Engine → OCR human-review intake bridge

This adapter connects the existing local 04_SOURCE_ENGINE/reader.py output to the
existing single-report Notion OCR review uploader.

## Local flow

1. Run the Source Engine reader against a file the operator is authorized to process.
2. The reader writes source-manifest.json and source-units.jsonl.
3. Run source_engine_review_bridge.py to create one page-ordered .txt report and
   a .review.json audit sidecar.
4. Inspect the report and the original PDF/image side-by-side.
5. Only after explicit operator review, use the existing single-file uploader in
   05_OPEN_SOURCE_LAB/scripts/dropbox_ocr_intake.py with the final report.

Example PowerShell commands:

    python 04_SOURCE_ENGINE/reader.py "C:\path\to\authorized-source.pdf" --out "C:\SACH_TROI_OCR_AUTO\work\source-run"
    python 05_OPEN_SOURCE_LAB/scripts/source_engine_review_bridge.py --manifest "C:\SACH_TROI_OCR_AUTO\work\source-run\source-manifest.json" --units "C:\SACH_TROI_OCR_AUTO\work\source-run\source-units.jsonl" --out "C:\SACH_TROI_OCR_AUTO\results\final-report.txt"

The generated report is compatible with the existing one-file OCR intake uploader.
The uploader still performs its own quality gate and requires a single explicit
filename; bulk intake remains disabled.

## Safety and limits

- The bridge is deterministic and local-only. It makes no network calls.
- It verifies source IDs, source-version SHA-256, unique unit IDs, and evidence locators.
- Text units are emitted in page order with their unit IDs. Tables and figures are
  listed separately rather than silently flattened or represented as understood.
- Empty text, failed extraction manifests, mixed source versions, and missing provenance
  fail closed.
- Both outputs are marked pending human review. This does not verify OCR accuracy,
  clinical correctness, source authenticity, or copyright/usage rights.
- No Notion write, knowledge-map update, question-bank write, Topic State/Event Log
  mutation, mastery change, or Worker deployment occurs.
- Existing output files are never overwritten.
- This bridge does not add PaddleOCR, Docling, LangGraph, or Pydantic AI dependencies.
  OCR/parser selection remains governed by the existing Open Source Lab gates.
