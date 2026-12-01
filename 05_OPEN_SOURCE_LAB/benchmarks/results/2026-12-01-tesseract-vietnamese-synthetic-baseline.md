# Synthetic Vietnamese OCR baseline — 2026-12-01

Status: first controlled synthetic baseline only. This is not a Docling benchmark, security audit, or acceptance decision.

## Environment

- Tesseract 5.5.0; installed Vietnamese (`vie`) language data.
- Poppler `pdftoppm` 25.06.0.
- PDF generated in-session with ReportLab and a Unicode DejaVu Sans font; rendered to PNG at 200 DPI.
- Input contains synthetic text only. No private source, learner data, or patient data was used.

## Fixture

One generated single-page PDF with Vietnamese diacritics, synthetic ID `SYN-CT-001`, decimal comma, units, and symbols (`≥`, `≤`, `±`, `CO₂`, `x²`, arrows). It is a baseline sample, not the complete multi-layout fixture set.

## Results

| Metric | Result |
|---|---:|
| Reference characters after NFC/casefold/whitespace normalization | 254 |
| OCR characters after same normalization | 253 |
| Character error rate (Levenshtein / reference characters) | 2.756% |
| Word error rate (whitespace-token Levenshtein / reference words) | 13.462% |

Exact-match checks passed for these key strings: `SYN-CT-001`, `37,8 °C`, `118/76 mmHg`, `138 mmol/L`, `4,1 mmol/L`, `132 g/L`.

Observed OCR symbol substitutions included `≥` → `>`, `≤` → `<`, `±` → `+`, `₂` → `z`, superscript `²` → `?`, and arrow formatting changes. The high WER relative to CER reflects token-level sensitivity to those symbol changes and spacing.

## Interpretation and limits

- This establishes that the local Vietnamese Tesseract path can preserve the selected key numeric strings on this clean synthetic sample, while some mathematical/superscript/arrow symbols are not preserved.
- It does not establish accuracy on noisy scans, tables, multi-page documents, skew, or clinical terminology.
- No Docling execution, dependency resolution, SBOM, outbound-network test, memory measurement, or repeatability study was performed.
- Do not use this small sample to approve a tool or change the existing OCR pipeline.

## Reproduction outline

1. Generate a one-page PDF with ReportLab and a Unicode font.
2. Render using `pdftoppm -png -r 200 -singlefile`.
3. Run `tesseract <rendered.png> stdout -l vie`.
4. Normalize both reference and OCR output with Unicode NFC, casefold, and whitespace collapse; compute Levenshtein CER and whitespace-token WER.

The generated PDF/PNG were temporary test artifacts and are not committed. Only this report is retained.
