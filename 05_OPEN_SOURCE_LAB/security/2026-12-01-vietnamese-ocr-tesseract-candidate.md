# Vietnamese OCR fallback candidate — Tesseract `vie`

**Review date:** 2026-12-01  
**Status:** CANDIDATE ONLY — not approved for production or private documents.  
**Reason:** The proposed RapidOCR v3.10.0 PP-OCRv6-small route is on HOLD because its pinned recognition dictionary omits 88 precomposed Vietnamese letters in U+1EA0–U+1EF9 (see Section 5.4 of the model inventory). Do not patch that dictionary under existing model weights.

## Candidate selected for evaluation

Use Docling's explicit Tesseract CLI engine with the official Vietnamese LSTM traineddata from `tesseract-ocr/tessdata_fast`.

- Docling source tag: `v2.154.0`
- Exact Docling option class: `TesseractCliOcrOptions` in `docling/datamodel/pipeline_options.py`
- Proposed configuration: `TesseractCliOcrOptions(lang=["vie"], tesseract_cmd="tesseract")`
- Tesseract engine: **no approved package/build yet**. The newest upstream candidate is Tesseract **5.5.5**, released 2026-11-26 at immutable commit `4292f6890aa86ef64eba32090358f40f69dd6d28`; the GitHub release marks the tag signed/verified. This is a source-build candidate only, not a production approval. Debian Bookworm `tesseract-ocr=5.3.0-2` remains security-blocked (details below).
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

A safe integration would require a separately reviewed, reproducible build of upstream Tesseract 5.5.5 (or later fixed release) against a pinned and patched toolchain, including source revision, build flags, all native dependencies, SBOM, vulnerability review, runtime limits and synthetic accuracy tests. This has not been done. The upstream 5.5.5 release notes say it fixes nine security advisories and several crashes, endless loops and timeouts with crafted images/model files; this is useful evidence for selecting the candidate, not a blanket security clearance. Debian Bookworm's package status remains unchanged by the upstream release. The language-data file hash check can still be useful independently, but does not approve or secure the OCR engine.

Upstream release evidence:
- Tesseract 5.5.5 release (2026-11-26): https://github.com/tesseract-ocr/tesseract/releases/tag/5.5.5
- Immutable release commit: https://github.com/tesseract-ocr/tesseract/commit/4292f6890aa86ef64eba32090358f40f69dd6d28
- Debian package tracker: https://security-tracker.debian.org/tracker/source-package/tesseract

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
- [ ] Verify the installed upstream Tesseract version is exactly 5.5.5 (or a later reviewed fixed release) and that `tesseract --list-langs` reports `vie`.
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
- Tesseract 5.5.5 + `vie.traineddata`: **candidate for synthetic evaluation only**; upstream release is identified and model hash/source provenance recorded, but reproducible engine build, native dependency review, runtime byte verification and OCR accuracy tests remain open.
- Heron and TableFormer weights: upstream metadata hashes only; local download/re-hash and config-file hashes remain open.
- Model-artifact SBOM, offline model-cache validation, and parser fuzzing remain open.
- No real/private document conversion or OCR has been run. Private Dropbox OCR remains hard-disabled. No merge or deployment is authorized by this document.

## Upstream security re-check — 2026-12-01

This section supersedes any assumption that 5.5.5 is already an approved runtime.

- Upstream's current release page identifies **Tesseract 5.5.5** (2026-11-26) as the latest release and marks its tag signed/verified by Stefan Weil (GPG key ID `E08C21D5677450AD`; immutable commit `4292f6890aa86ef64eba32090358f40f69dd6d28`).
- The 5.5.5 release notes explicitly state that it fixes **nine security advisories**, plus crashes, endless loops and timeouts triggered by crafted images or model files.
- The release includes additional validation of serialized model structures and bounded classifier work. These are directly relevant to treating scanned documents and model files as untrusted inputs.
- The upstream security policy at that exact commit marks **5.5.x supported** and versions below 5.5 unsupported.
- This does **not** prove that every downstream package or a locally built binary contains the fixes. The Debian Bookworm 5.3.0-2 package remains rejected; do not infer that it is fixed merely because upstream 5.5.5 exists.

### Updated disposition

**Tesseract 5.5.5 is now the preferred engine candidate for a reproducible, isolated synthetic evaluation**, replacing 5.5.4 as the version target. It is not approved for private or production documents.

Before any integration, still require:
1. Verify the signed 5.5.5 tag/commit and record the verification output.
2. Build from the immutable source commit in a disposable, pinned build environment; record compiler, build flags, native dependencies and source hashes.
3. Generate and inspect an SBOM; scan the final runtime image and all native dependencies for known vulnerabilities.
4. Verify the exact `vie.traineddata` bytes in the final image against the recorded SHA-256 and byte length.
5. Run the synthetic Vietnamese CER/WER and multi-layout suite with network egress disabled, resource/time limits, read-only model files and fail-closed missing-model tests.
6. Compare the existing `tessdata_fast` `vie` model with the official `tessdata_best` `vie` model before locking the final model choice. Keep their provenance, commit, license and SHA-256 records separate.

**No binary has been built or installed as a result of this review.** No OCR has been run on private documents. The Tesseract route remains synthetic-evaluation-only; the OCR intake and production conversion paths remain unchanged.

Primary upstream evidence:
- Release 5.5.5: https://github.com/tesseract-ocr/tesseract/releases/tag/5.5.5
- Immutable release commit: https://github.com/tesseract-ocr/tesseract/commit/4292f6890aa86ef64eba32090358f40f69dd6d28
- Security policy at the same commit: https://github.com/tesseract-ocr/tesseract/blob/4292f6890aa86ef64eba32090358f40f69dd6d28/SECURITY.md
- Upstream security advisories: https://github.com/tesseract-ocr/tesseract/security/advisories

## Official Vietnamese model comparison — provenance inventory only

Repository tree metadata was checked at immutable commits; model bytes for the best candidate have **not** yet been downloaded and independently hashed.

| Candidate | Immutable repository commit | Git blob SHA (not SHA-256) | File size | Upstream description |
|---|---|---|---:|---|
| tessdata_fast/vie.traineddata | 87416418657359cb625c412a48b6e1d6d41c29bd | e54a5912fb634c581c4a45ae9f37cbc021ec7140 | 531,275 bytes | Smaller integer LSTM model; speed/accuracy compromise |
| tessdata_best/vie.traineddata | e12c65a915945e4c28e237a9b52bc4a8f39a0cec | 28bc301dc848861eb6ba734b866152b2a04732fc | 12,435,550 bytes | Larger float LSTM model; slower, intended for best accuracy and fine-tuning base |

Both upstream model repositories declare Apache-2.0 licensing. The official documentation describes tessdata_best as slower but intended for the best recognition results, while tessdata_fast uses a smaller integer network for faster inference. These are upstream design descriptions, **not a Vietnamese-specific accuracy guarantee**.

Consequences for the next evaluation:
- Keep both variants as candidates; do not select solely by file size or upstream general claims.
- Download each exact immutable file in an isolated evaluation stage, independently compute SHA-256, record license/source and compare OCR CER/WER on the same synthetic Vietnamese corpus and identical page crops.
- Include page-layout and medical-term cases; preserve the previous ROI-guided result as a separate experiment and do not describe it as automatic page text localization.
- tessdata_best is over 23 times larger than the current tessdata_fast file, so memory/runtime budgets must be measured rather than assumed.

Source inventory:
- Fast model tree: https://api.github.com/repos/tesseract-ocr/tessdata_fast/git/trees/87416418657359cb625c412a48b6e1d6d41c29bd?recursive=1
- Best model tree: https://api.github.com/repos/tesseract-ocr/tessdata_best/git/trees/e12c65a915945e4c28e237a9b52bc4a8f39a0cec?recursive=1
- Fast model description: https://github.com/tesseract-ocr/tessdata_fast
- Best model description and license: https://github.com/tesseract-ocr/tessdata_best
