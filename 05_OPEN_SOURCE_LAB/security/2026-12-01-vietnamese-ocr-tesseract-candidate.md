# Vietnamese OCR fallback candidate — Tesseract `vie`

**Review date:** 2026-12-01  
**Status:** CANDIDATE ONLY — not approved for production or private documents.  
**Reason:** The proposed RapidOCR v3.10.0 PP-OCRv6-small route is on HOLD because its pinned recognition dictionary omits 88 precomposed Vietnamese letters in U+1EA0–U+1EF9 (see Section 5.4 of the model inventory). Do not patch that dictionary under existing model weights.

## Candidate selected for evaluation

Use Docling's explicit Tesseract CLI engine with the official Vietnamese LSTM traineddata from `tesseract-ocr/tessdata_fast`.

- Docling source tag: `v2.154.0`
- Exact Docling option class: `TesseractCliOcrOptions` in `docling/datamodel/pipeline_options.py`
- Proposed configuration: `TesseractCliOcrOptions(lang=["vie"], tesseract_cmd="tesseract")`
- Tesseract engine: **no approved package/build yet**. Debian Bookworm `tesseract-ocr=5.3.0-2` is security-blocked (details below).
- Model repository: https://github.com/tesseract-ocr/tessdata_fast
- Immutable repository commit: `87416418657359cb625c412a48b6e1d6d41c29bd` (2024-08-01; GitHub commit signature status reported unverified)
- Exact model path: `vie.traineddata`
- Immutable source URL: https://github.com/tesseract-ocr/tessdata_fast/blob/87416418657359cb625c412a48b6e1d6d41c29bd/vie.traineddata
- File size: **531,275 bytes**
- SHA-256: **`79df64caf7bcfb2a27df5042ecb6121e196eada34da774956995747636d5bfa1`**
- License: Apache-2.0, from the `LICENSE` file at the same repository commit.
- The repository README identifies the traineddata files as LSTM models for Tesseract 4 and 5 and lists `vie` as Vietnamese.

### Hash provenance and limitation

The traineddata file was fetched from the GitHub Contents API at the immutable commit using base64 encoding. The base64 payload was decoded to 531,275 bytes and SHA-256 was computed over those bytes. This is an independent digest calculation over the API-returned file content, not an upstream-published checksum. It has **not** yet been re-computed from a separately downloaded file inside the Docker build or runtime image.

## Engine security blocker and proposed remediation

**Do not integrate Tesseract 5.3.0-2 from Debian Bookworm.** The Debian Security Tracker reports Bookworm's Tesseract 5.3.0-2 as vulnerable to multiple 2026 issues, including CVE-2026-119338 through CVE-2026-119341 and CVE-2026-88047 through CVE-2026-88054. The latter groups include malformed traineddata parsing and memory-safety issues. Debian currently lists Tesseract 5.5.4-1 as fixed in forky/sid, while Bookworm remains on 5.3.0-2. Do not mix packages from Debian forky/sid into the Bookworm base image.

Evidence: https://security-tracker.debian.org/tracker/source-package/tesseract and https://osv.dev/vulnerability/DEBIAN-CVE-2026-119341.

A safe integration would require a separately reviewed, reproducible build of upstream Tesseract 5.5.4 (or later fixed release) against the pinned Bookworm toolchain, including source revision, build flags, dependencies, SBOM, vulnerability review and runtime tests. This has not been done. The language-data file hash check can still be useful independently, but does not approve or secure the OCR engine.

If/when a fixed engine is available:
1. Fetch only `vie.traineddata` from the immutable URL above during a disposable build stage and fail closed unless its byte length and SHA-256 match this record.
2. Place it in the Tesseract tessdata directory discovered from the installed binary; do not rely on an implicit user-home cache.
3. Set Docling's OCR engine explicitly to `TesseractCliOcrOptions(lang=["vie"])`; do not use `OcrAutoOptions` and do not permit silent engine fallback.
4. Mount the model directory read-only, disable runtime network egress, and verify a missing/corrupt model causes a hard failure without downloading a replacement.
5. Keep the model outside Git and public CI artifacts. The image SBOM should inventory the Tesseract package and traineddata file.
6. Run only synthetic fixtures until all gates pass.

Debian Bookworm package evidence (not approved for runtime integration):
- `tesseract-ocr` version `5.3.0-2`: https://packages.debian.org/bookworm/tesseract-ocr
- `tesseract-ocr-vie` package version `1:4.1.0-2`: https://packages.debian.org/bookworm/tesseract-ocr-vie

The Debian `tesseract-ocr-vie` package is an alternative source of language data, but its payload must not be assumed byte-identical to the pinned `tessdata_fast` file above. Do not install both or mix model sources without recording exact file provenance and hashes.

## Required acceptance tests

- [ ] Verify downloaded bytes inside the disposable build stage against the SHA-256 and byte length above.
- [ ] Verify the installed Tesseract version and that `tesseract --list-langs` reports `vie`.
- [ ] Construct Docling `TesseractCliOcrOptions(lang=["vie"])` successfully using the pinned Docling 2.154.0 dependency.
- [ ] Build a synthetic glyph-coverage fixture covering all 196 Vietnamese uppercase/lowercase letter forms, including tone marks and `đ/Đ`; inspect the traineddata vocabulary and OCR output.
- [ ] Test representative Vietnamese medical terminology, abbreviations, numerals, units, punctuation, multi-column pages, low-resolution scans and skewed pages.
- [ ] Measure character error rate and word error rate against ground truth; do not infer accuracy from the presence of a language pack.
- [ ] Confirm no network access during conversion and fail-closed behavior for missing/corrupt model files.
- [ ] Preserve raw OCR output and uncertainty; do not automatically autocorrect clinical terms.
- [ ] Run parser/conversion tests only on synthetic documents after the sandbox security gates pass.

## Licensing note for TableFormer

The pinned Docling TableFormer model repository tag `v2.3.0` declares CDLA-Permissive-2.0. Under Section 2.1, if the licensed Data is shared, the text of the agreement must be made available with it. Section 3.1 places no restrictions on Results. CDLA's own FAQ says version 2.0 does not make attribution a condition of sharing; retaining source attribution is still recommended practice. This is a technical compliance summary, not legal advice. If the model is ever redistributed, include the exact CDLA-Permissive-2.0 text with the shared model data.

Official license text and explanation:
- https://cdla.dev/wp-content/uploads/sites/52/2021/06/CDLA-Permissive-2.0.pdf
- https://cdla.dev/faq-resources/faq/

## Current disposition

- RapidOCR PP-OCRv6 small with the pinned `ppocrv6_dict.txt`: **NOT APPROVED for Vietnamese**; do not patch its dictionary.
- Tesseract `vie.traineddata`: **candidate for synthetic evaluation only**; hash and source provenance recorded, but runtime byte verification and OCR accuracy tests remain open.
- Heron and TableFormer weights: upstream metadata hashes only; local download/re-hash and config-file hashes remain open.
- Model-artifact SBOM, offline model-cache validation, and parser fuzzing remain open.
- No real/private document conversion or OCR has been run. Private Dropbox OCR remains hard-disabled. No merge or deployment is authorized by this document.
