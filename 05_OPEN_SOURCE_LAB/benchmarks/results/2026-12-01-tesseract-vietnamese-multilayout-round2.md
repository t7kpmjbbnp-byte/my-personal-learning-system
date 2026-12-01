# Tesseract Vietnamese multi-layout baseline — 2026-12-01

Status: exploratory second baseline on locally generated synthetic data only. Not a Docling benchmark, security audit, or acceptance decision.

## Environment and input

- Tesseract 5.5.0; Vietnamese language data `vie`.
- Poppler `pdftoppm`; PDF rendered at 300 DPI.
- ReportLab-generated three-page PDF with Unicode DejaVu Sans.
- Page 1: Vietnamese prose, identifiers, decimal comma, units.
- Page 2: synthetic 4-column table with 4 data rows.
- Page 3: synthetic three-node diagram with labels, arrows, and caption.
- A low-resolution / low-contrast / skewed derivative of page 1 was also generated locally.
- All content is synthetic. No private exam, textbook, learner, or patient data was used.

## Results

| Test | Configuration | Result | Interpretation |
|---|---|---:|---|
| Page 1 clean prose | `--psm 6` | CER 0.330%; WER 1.613% | Near-exact text; one title-word substitution was observed. |
| Page 1 degraded derivative | `--psm 6` | CER 0.330%; WER 1.613% | Same score as clean input; degradation was not sufficiently discriminative and does not establish noisy-scan robustness. |
| Page 2 table | `--psm 11` | 14/15 selected data-cell strings exact (93.3%) | The unit `mmHg` was misread as `mmẳHg`; reading order was column-oriented. This is a limited string check, not full cell-structure accuracy. |
| Page 3 diagram | `--psm 11` | Diagram labels not reliably extracted as separate labels | Caption text was read, but arrow glyphs were converted to greater-than signs. No bounding-box or label-to-shape association was measured. |

CER/WER use NFC, casefold, whitespace collapse, and Levenshtein distance. Page 1 reference includes the printed title and body. The table check uses 15 selected data strings, not header/title strings.

## Limitations

- This is a small, hand-authored three-page synthetic sample, not the full benchmark matrix.
- The degraded image did not meaningfully worsen scores; a more discriminative scan-noise fixture is still required.
- Table row/column reconstruction, merged-cell behavior, diagram bounding boxes, page-level provenance for extracted elements, runtime, peak RAM, CPU, repeatability, and network egress were not measured.
- No Docling, PageIndex, or other third-party candidate code was installed or executed.
- The generated PDF/PNG files were temporary local test artifacts and are not committed; only this report is retained.


## Controlled synthetic degradation sensitivity (same page-1 source)

Three deterministic image variants were generated from the same clean page-1 render using fixed NumPy random seed `20261201`. Transformations applied in order: resize, contrast adjustment, rotation, Gaussian blur, then additive Gaussian pixel noise. These are synthetic stress levels, not calibrated representations of real scanner devices.

| Variant | Scale | Contrast factor | Rotation | Gaussian blur | Noise sigma | CER | WER |
|---|---:|---:|---:|---:|---:|---:|---:|
| Mild | 0.50 | 0.75 | 0.8° | 0.25 px | 4 | 0.000% | 0.000% |
| Moderate | 0.35 | 0.55 | 1.5° | 0.55 px | 9 | 0.330% | 1.613% |
| Hard | 0.25 | 0.40 | 2.5° | 0.85 px | 16 | 97.690% | 179.030% |

The hard variant caused severe recognition collapse; this is a useful failure signal, not evidence that the chosen synthetic degradation matches real-world scan quality. The mild and moderate variants remained highly readable. Future work should calibrate transformations against representative, authorized scanner samples kept private, and should not tune acceptance thresholds from this one page.


## Decision

Continue Tesseract fixture development. Do not infer production readiness or approve a change to the existing OCR pipeline from these results. Next benchmark iteration should improve the noisy-scan fixture, add explicit page/element ground truth and structured table checks, and measure runtime/RAM/repeatability before any Docling test. Docling remains blocked on dependency lock/hash, SBOM, advisory mapping, and sandbox review.
