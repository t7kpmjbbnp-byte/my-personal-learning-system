# Docling 2.154.0 — model artifact inventory (source review)

**Review date:** 2026-12-01  
**Target dependency graph:** Python 3.12; `docling==2.154.0`; CI-resolved `rapidocr==3.10.0`  
**Status:** PARTIAL INVENTORY — **HOLD**. No model files were downloaded or executed. This document is not a model-license approval or conversion authorization.

## 1. Scope: actual default PDF pipeline, not every optional model

The source of truth is the immutable Docling source tag [v2.154.0](https://github.com/docling-project/docling/tree/v2.154.0). Its default PDF options establish:

- `do_ocr=True` and `do_table_structure=True`.
- Default layout preset is `layout_heron_default`, using `docling-project/docling-layout-heron` with the Transformers engine.
- Default table structure is TableFormer, mode `accurate`; the model loader pins `docling-project/docling-models` revision `v2.3.0`.
- Default OCR option is `OcrAutoOptions`, whose engine selection is environment-dependent. In the target Linux CPU sandbox it may select RapidOCR ONNXRuntime when available. Its default empty language list leaves RapidOCR's own default language (Chinese) in effect; this is not an acceptable implicit setting for Vietnamese sources.
- `do_code_enrichment=False`, `do_formula_enrichment=False`, `do_picture_classification=False`, and `do_picture_description=False`; therefore CodeFormulaV2, DocumentFigureClassifier, and SmolVLM are **not required** for this minimal default PDF profile.

Source files:
- [pipeline_options.py](https://github.com/docling-project/docling/blob/v2.154.0/docling/datamodel/pipeline_options.py)
- [stage_model_specs.py](https://github.com/docling-project/docling/blob/v2.154.0/docling/datamodel/stage_model_specs.py)
- [table_structure_model.py](https://github.com/docling-project/docling/blob/v2.154.0/docling/models/stages/table_structure/table_structure_model.py)
- [model_downloader.py](https://github.com/docling-project/docling/blob/v2.154.0/docling/utils/model_downloader.py)
- [standard_pdf_pipeline.py](https://github.com/docling-project/docling/blob/v2.154.0/docling/pipeline/standard_pdf_pipeline.py)

**Important:** do not run the broad `docling-tools models download` defaults unchanged. The Docling 2.154.0 downloader defaults to multiple optional groups (layout variants, TableFormer, CodeFormula, picture classifier, and RapidOCR Torch + ONNXRuntime using its default `ch` language). That fetches more than this profile needs and does not select Vietnamese OCR explicitly.

## 2. Minimal Vietnamese PDF profile — proposed, not executed

Use an explicit, deterministic pipeline configuration rather than `OcrAutoOptions`:

- Layout: Heron, Transformers backend.
- Tables: TableFormer, `accurate`.
- OCR: `RapidOcrOptions(backend="onnxruntime", lang=["vi"], model_size="small", use_det=true, use_rec=true, use_cls=false, detect_orientation=false)`; explicitly set local `det_model_path`, `rec_model_path`, and `rec_keys_path`/dictionary path. Do not use the implicit defaults.
- Disable code/formula enrichment, picture classification/description, and chart extraction unless a separately reviewed requirement enables them.
- Set an explicit local `artifacts_path`; mount it read-only; set offline/no-egress controls. Missing files must fail closed.

RapidOCR 3.10.0's pinned `default_models.yaml` routes Vietnamese (`vi`) to the same PP-OCRv6 multilingual small detection and recognition files. Docling's `RapidOcrOptions` exposes `use_cls`; set it explicitly to `false` for the minimal profile so the default PP-OCRv4 orientation classifier is not silently pulled in. If orientation classification is later enabled, the legacy classifier is a separate third model and must be added to the manifest. The PP-OCRv6 recognition route also references `ppocrv6_dict.txt` through `dict_url`; this is a non-model resource and is expressly outside RapidOCR's model-license notice. Its exact bytes, hash, and license/redistribution terms remain unresolved and are a HOLD item.

References:
- [RapidOCR 3.10.0 source tag](https://github.com/RapidAI/RapidOCR/tree/v3.10.0)
- [RapidOCR 3.10.0 model registry](https://github.com/RapidAI/RapidOCR/blob/v3.10.0/python/rapidocr/default_models.yaml)
- [RapidOCR model license/attribution notice](https://github.com/RapidAI/RapidOCR/blob/v3.10.0/python/MODEL_LICENSES.md)
- [RapidOCR supported languages and model routing](https://rapidai.github.io/RapidOCRDocs/main/en/model_list/)

## 3. Artifact inventory

| Pipeline stage | Repository / artifact | Revision evidence | License evidence | SHA-256 / status |
| --- | --- | --- | --- | --- |
| Layout | `docling-project/docling-layout-heron` — `model.safetensors`, `config.json`, `preprocessor_config.json` | Docling source says `main`. Hugging Face snapshot observed and resolved to immutable commit `8f39ad3c0b4c58e9c2d2c84a38465abf757272d8`. Docling source itself still uses mutable `main`; the proposed build must explicitly pin this reviewed commit. | Model card declares Apache-2.0. | Model weight SHA-256 from Hugging Face Xet file metadata: `00333a43451945aaf89db8ca9c0a17e75d1537c17db60fdb91aa95f4c7929e0c` (172 MB). This is upstream metadata, not an independent local re-hash; config/preprocessor file hashes still need recording. |
| Table structure | `docling-project/docling-models/model_artifacts/tableformer/accurate` — accurate weights + `tm_config.json` | Docling source pins revision `v2.3.0`; Hugging Face tag resolves to repository commit `fc0f2d45e2218ea24bce5045f58a389aed16dc23`. The accurate weight file was added in commit `4659a7d29247f9f7a94102e1f313dad8e8c8f2f6`. | The README at the exact `v2.3.0` tag declares `CDLA-Permissive-2.0`. The current `main` branch added Apache-2.0 as a second license in a later 2025-12-03 commit; do not transfer that later dual-license metadata backwards to the pinned tag. Review the CDLA-Permissive-2.0 terms and attribution before use. | Accurate weight SHA-256 from Hugging Face Xet file metadata: `2a7d6c924b3cd12fb99a09280ca9c33a89c5d60b93253617d2e088c1a40374d9` (213 MB). `tm_config.json` SHA-256 still needs recording. Hash is upstream metadata, not an independent local re-hash. |
| OCR detection | `PP-OCRv6_det_small.onnx` | RapidOCR tag `v3.10.0`; registry URL is versioned under ModelScope `.../resolve/v3.10.0/onnx/PP-OCRv6/det/...`. | RapidOCR v3.10.0 model notice covers this bundled PP-OCRv6 artifact as Apache-2.0. | Upstream registry-declared SHA-256: `090f04abcd9d9a7498bc4ebf677e4cb9bdce1fe4197ddb7e529f1ef44e1ff94f`. Must verify against downloaded bytes. |
| OCR recognition | `PP-OCRv6_rec_small.onnx` | RapidOCR tag `v3.10.0`; versioned ModelScope registry URL. | RapidOCR v3.10.0 model notice covers this bundled PP-OCRv6 artifact as Apache-2.0. | Upstream registry-declared SHA-256: `6f327246b50388f3c176ae304bd95767ea6dc0c9ae92153ef8cbe210b3c14884`. Must verify against downloaded bytes. |
| OCR orientation classifier (optional; excluded when `use_cls=false`) | `ch_ppocr_mobile_v2.0_cls_mobile.onnx` | RapidOCR tag `v3.10.0`; versioned ModelScope registry URL. | RapidOCR v3.10.0 `MODEL_LICENSES.md` Section 6 expressly lists this artifact under Apache-2.0. | Upstream registry-declared SHA-256: `e47acedf663230f8863ff1ab0e64dd2d82b838fceb5957146dab185a89d6215c`. Must verify against downloaded bytes. |

RapidOCR package source tag object commit: `bd941dae09da793e76c6ba15c7aaf40f8424232a`. The CI dependency audit on Run #46576401452 resolved `rapidocr==3.10.0`; this package version is therefore tied to the model-registry tag above.

### Explicitly excluded from the minimal profile

- `docling-project/CodeFormulaV2`: default code/formula enrichment flags are false.
- `docling-project/DocumentFigureClassifier-v2.5`: default picture classification flag is false.
- SmolVLM / Granite VLM / chart extraction models: associated enrichment options are disabled by default.
- Layout ONNX export `docling-project/docling-layout-heron-onnx`: not the default Transformers engine; do not download unless the runtime is deliberately changed to ONNX.
- RapidOCR Torch backend: not required if the selected backend is ONNXRuntime.
- EasyOCR and Nemotron OCR: not required for the proposed explicit RapidOCR profile.

## 4. Required closure before any model download or conversion

- [ ] Explicitly pin the Heron repo to reviewed commit `8f39ad3c0b4c58e9c2d2c84a38465abf757272d8` in the eventual build manifest; do not inherit Docling's mutable `main` default.
- [ ] Review and retain the CDLA-Permissive-2.0 license text/attribution for the pinned TableFormer tag; record the exact `tm_config.json` hash.
- [ ] Review the TableFormer per-file license mapping and any upstream NOTICE material; retain the exact CDLA-Permissive-2.0 text for any redistribution.
- [x] Identify the PP-OCRv6 dictionary's corresponding PaddleOCR source file and inspect the Apache-2.0 LICENSE at the same immutable upstream commit; the dictionary is a separate non-model resource and is not covered by RapidOCR's model-only notice.
- [ ] Independently verify the ModelScope dictionary bytes match the pinned PaddleOCR source; record exact byte size and SHA-256 before bundling.
- [x] Verify the Heron `preprocessor_config.json` exists at the pinned immutable snapshot `8f39ad3c0b4c58e9c2d2c84a38465abf757272d8`; file is listed in that snapshot. Per-file byte hash remains pending.
- [ ] Produce a file-level manifest for every required file: repository, immutable revision, path, byte size, SHA-256, SPDX/license expression, attribution and source URL.
- [ ] Download only the minimal artifacts in a disposable network-enabled build stage; independently hash every downloaded byte and compare to the manifest.
- [ ] Keep the model files outside Git and public CI artifacts unless redistribution permission, size and security review explicitly allow it.
- [ ] Generate a model-artifact SBOM/inventory distinct from the Python package SBOM.
- [ ] Mount the verified artifact directory read-only; test explicit Vietnamese OCR config in no-network mode and prove missing files do not trigger downloads.
- [ ] Confirm the new workflow's OS/base-image SBOM step on the latest PR head; the existing completed run only contains the Python dependency CycloneDX SBOM.
- [ ] Review the image SBOM for the digest-pinned `python:3.12-slim-bookworm` base and all installed OS/application packages; record its artifact SHA-256 and verify it is distinct from the Python lock SBOM.

No model weights have been downloaded or hashed locally. No Docling conversion/OCR has been run. Private Dropbox OCR remains hard-disabled. This inventory does not authorize private/production documents, merge, or deployment.


## OS/base-image SBOM gate added to CI — pending verification

The PR workflow now includes `anchore/sbom-action` pinned to immutable commit `dfcb83b97731532d72be422cbc51ee64adb6fd56` (release `v0.24.4`) and pins Syft `v1.57.2`. It scans the locally built Docling sandbox image and writes CycloneDX JSON to `out/docling-image-sbom.cdx.json`; the workflow validates the JSON and fails closed if the file is missing. Upload is handled by the existing review artifact, not by a separate action upload. This is a proposed CI gate until a run on the latest head succeeds; it does not itself establish model artifact licensing, offline conversion, or real parser safety.


## 5.1 Refined file-level candidate manifest — source-only, not independently hashed

The following records are pinned to immutable source revisions and include upstream-reported hashes where available. None of these hashes has yet been verified against locally downloaded bytes.

| Component | Exact file / source | Revision | Size (upstream display) | Upstream SHA-256 | License evidence / state |
| --- | --- | --- | --- | --- | --- |
| Heron layout | `model.safetensors` — https://huggingface.co/docling-project/docling-layout-heron/resolve/8f39ad3c0b4c58e9c2d2c84a38465abf757272d8/model.safetensors | `8f39ad3c0b4c58e9c2d2c84a38465abf757272d8` | 172 MB | `00333a43451945aaf89db8ca9c0a17e75d1537c17db60fdb91aa95f4c7929e0c` | Apache-2.0 model card; hash is HF Xet metadata, not local verification. |
| Heron layout | `config.json` — same pinned repo/revision | `8f39ad3c0b4c58e9c2d2c84a38465abf757272d8` | 3.27 kB | Not published in reviewed page | Apache-2.0 repo metadata; hash pending. |
| Heron layout | `preprocessor_config.json` — same pinned repo/revision | `8f39ad3c0b4c58e9c2d2c84a38465abf757272d8` | 444 Bytes | Not published | Apache-2.0 repo metadata; exact pinned snapshot file presence confirmed on Hugging Face; bytes/hash pending. |
| TableFormer accurate | `model_artifacts/tableformer/accurate/tableformer_accurate.safetensors` — https://huggingface.co/docling-project/docling-models/resolve/4659a7d29247f9f7a94102e1f313dad8e8c8f2f6/model_artifacts/tableformer/accurate/tableformer_accurate.safetensors | repo tag `v2.3.0` resolves to `fc0f2d45e2218ea24bce5045f58a389aed16dc23`; weights added in `4659a7d29247f9f7a94102e1f313dad8e8c8f2f6` | 213 MB | `2a7d6c924b3cd12fb99a09280ca9c33a89c5d60b93253617d2e088c1a40374d9` | CDLA-Permissive-2.0 at exact pinned tag; internal use scoped review recorded above. |
| TableFormer accurate | `model_artifacts/tableformer/accurate/tm_config.json` — same pinned repo/tag | `v2.3.0` / `fc0f2d45e2218ea24bce5045f58a389aed16dc23` | 7.06 kB observed in current repo view; pinned tag exact metadata pending | Not published | CDLA-Permissive-2.0 at exact pinned tag; hash pending. |
| RapidOCR detection | `onnx/PP-OCRv6/det/PP-OCRv6_det_small.onnx` — ModelScope v3.10.0 | RapidOCR source tag `v3.10.0`, source commit `bd941dae09da793e76c6ba15c7aaf40f8424232a` | Not recorded | `090f04abcd9d9a7498bc4ebf677e4cb9bdce1fe4197ddb7e529f1ef44e1ff94f` | RapidOCR v3.10.0 notice Section 6 lists PP-OCRv6 small detection under Apache-2.0; hash pending independent check. |
| RapidOCR recognition | `onnx/PP-OCRv6/rec/PP-OCRv6_rec_small.onnx` — ModelScope v3.10.0 | Same RapidOCR source tag/commit | Not recorded | `6f327246b50388f3c176ae304bd95767ea6dc0c9ae92153ef8cbe210b3c14884` | RapidOCR v3.10.0 notice Section 6 lists PP-OCRv6 small recognition under Apache-2.0; hash pending independent check. |
| RapidOCR dictionary (required resource, not model) | ModelScope `paddle/PP-OCRv6/rec/PP-OCRv6_rec_small/ppocrv6_dict.txt`; matching upstream source path `PaddlePaddle/PaddleOCR/ppocr/utils/dict/ppocrv6_dict.txt` | RapidOCR registry tag `v3.10.0`; upstream PaddleOCR snapshot `dab3fe35379033fdcb2d0e9572fac0b36c9a9ebf` | GitHub API content length 38,320 characters (not byte size); ModelScope object size pending | No SHA-256 published; GitHub blob SHA for pinned PaddleOCR source file: `270082aa29aec1ff3ac74d0d575c90399216f74d` (Git blob ID, not SHA-256) | PaddleOCR repo LICENSE at same commit is Apache-2.0. Source path and license established; byte-for-byte identity with ModelScope copy, exact bytes and SHA-256 still pending. Keep HOLD until the ModelScope copy is independently verified. |
| RapidOCR orientation classifier (optional) | `onnx/PP-OCRv4/cls/ch_ppocr_mobile_v2.0_cls_mobile.onnx` — ModelScope v3.10.0 | Same RapidOCR source tag/commit | Not recorded | `e47acedf663230f8863ff1ab0e64dd2d82b838fceb5957146dab185a89d6215c` | Apache-2.0 expressly listed in RapidOCR v3.10.0 notice Section 6; not needed if `use_cls=false`. |

**Important corrections from the source review**
- The prior inventory treated the orientation classifier as part of the minimal profile. It is optional; Docling's `RapidOcrOptions.use_cls` defaults to `None`, so the profile must explicitly disable it to avoid an implicit extra model.
- The PP-OCRv6 dictionary is required by the recognition route but is not a model artifact and is excluded from RapidOCR's model license notice. It cannot be treated as Apache-2.0 merely because the model weights are Apache-2.0.
- RapidOCR's v3.10.0 source-tag notice is narrower than the later mutable `main` notice. This review relies only on the exact v3.10.0 file, not later broad wording.
- The pinned Heron snapshot `8f39ad3c0b4c58e9c2d2c84a38465abf757272d8` lists `config.json`, `model.safetensors`, and `preprocessor_config.json`; the latter's presence is confirmed at the immutable snapshot. Exact raw-byte hashes for both configuration files remain pending.

## 5.2 Exact RapidOCR source behavior established

- Docling v2.154.0 `RapidOcrOptions` defaults to `backend="onnxruntime"`, `lang=["ch"]`, `model_size="small"`; it exposes `use_det`, `use_rec`, `use_cls`, explicit model paths, and `rec_keys_path`.
- The pinned RapidOCR v3.10.0 `default_models.yaml` maps `vi` to PP-OCRv6 multilingual `small` detection and recognition models.
- The same pinned registry attaches `dict_url` to PP-OCRv6 recognition; this is a separate text dictionary resource.
- Explicit `use_cls=false` avoids the legacy PP-OCRv4 classifier. If later enabled, include the optional classifier and its license notice in the artifact bundle.
- No model or dictionary has been downloaded, executed, or independently hashed.



## 5.3 Dictionary provenance and Heron snapshot verification — 01/12/2026

- RapidOCR v3.10.0 registry points the PP-OCRv6 small recognition dictionary to the ModelScope path `paddle/PP-OCRv6/rec/PP-OCRv6_rec_small/ppocrv6_dict.txt`. RapidOCR's model-license notice explicitly excludes `dict_url` resources, so the model weights' Apache-2.0 declaration is not used as the dictionary's license evidence.
- Located the corresponding source file in `PaddlePaddle/PaddleOCR/ppocr/utils/dict/ppocrv6_dict.txt` at immutable commit `dab3fe35379033fdcb2d0e9572fac0b36c9a9ebf`. The same commit's `LICENSE` file is Apache License 2.0. The dictionary source file's Git blob ID is `270082aa29aec1ff3ac74d0d575c90399216f74d`; this is a Git object ID, **not** a SHA-256 digest.
- Scope: this establishes a plausible upstream provenance and Apache-2.0 terms for the PaddleOCR source copy. It does **not** prove that the ModelScope-hosted bytes are identical to that source file, nor prove the exact redistribution chain. The ModelScope dictionary remains on HOLD pending byte-for-byte comparison, byte size and SHA-256.
- Verified the Heron pinned snapshot page at `8f39ad3c0b4c58e9c2d2c84a38465abf757272d8` lists `preprocessor_config.json` (444 Bytes), alongside `config.json` and `model.safetensors`. Per-file hashes still need local byte verification.
- No model weights or dictionary were downloaded; no document conversion/OCR was executed.


## 5.4 Critical Vietnamese OCR dictionary incompatibility — 01/12/2026

**Decision: the proposed PP-OCRv6 small + `ppocrv6_dict.txt` Vietnamese profile is NOT APPROVED. Keep Vietnamese OCR on HOLD.**

A direct inspection of the exact PaddleOCR source file at immutable commit `dab3fe35379033fdcb2d0e9572fac0b36c9a9ebf` confirms that `ppocr/utils/dict/ppocrv6_dict.txt` contains 38,320 characters but omits 88 precomposed Vietnamese tone-marked letters in Unicode range U+1EA0–U+1EF9. The missing set includes common forms such as `ớ`, `ở`, `ậ`, `ố`, and `ả`. Base letters `đ/Đ`, `ơ/Ơ`, and `ư/Ư` are present, but this is insufficient for faithful Vietnamese text.

The upstream PaddleOCR issue [#18254](https://github.com/PaddlePaddle/PaddleOCR/issues/18254) independently documents this dictionary limitation and explains that the recognizer output classes are indexed by dictionary entries; characters absent from the dictionary cannot be emitted by that recognition head. The pinned RapidOCR v3.10.0 registry routes `vi` to PP-OCRv6 small, so setting `lang=["vi"]` alone does not solve this incompatibility.

Evidence from the pinned source file:
- Repository: `PaddlePaddle/PaddleOCR`
- Commit: `dab3fe35379033fdcb2d0e9572fac0b36c9a9ebf`
- Path: `ppocr/utils/dict/ppocrv6_dict.txt`
- Git blob ID: `270082aa29aec1ff3ac74d0d575c90399216f74d` (Git blob ID, not SHA-256)
- Text length returned by GitHub source: 38,320 characters
- Missing precomposed Vietnamese characters in U+1EA0–U+1EF9: 88
- This source inspection is not a byte-for-byte comparison against ModelScope's dictionary copy and is not a downloaded-byte SHA-256 verification.

**Required remediation before Vietnamese OCR can be considered:**
1. Do not silently replace the dictionary under the existing PP-OCRv6 weights. The dictionary index-to-output-class mapping must match the model training/export contract; a patched dictionary can corrupt all class mappings.
2. Evaluate a Vietnamese-capable recognition model whose output vocabulary and dictionary are demonstrably aligned and include the complete required Vietnamese character set; obtain its exact model, dictionary, license, immutable revision and hashes.
3. Build a deterministic fixture set covering all 196 Vietnamese uppercase/lowercase letter forms, tone marks, punctuation, medical abbreviations, numerals and units. Test exact character coverage and recognition accuracy before acceptance.
4. Preserve raw OCR output and surface uncertain tokens; no automatic clinical term correction.
5. Keep PP-OCRv6 small as a candidate only for languages/uses where its actual vocabulary is adequate, not as the approved Vietnamese OCR engine.

This finding supersedes the earlier statement that RapidOCR's `lang=["vi"]` route is a suitable Vietnamese profile. It is not. No model was downloaded or run, and no OCR/conversion was executed.


## Latest CI evidence update — 2026-12-01 (PR #105 head `c6ee27b`)

The manual CI run [#88](https://github.com/t7kpmjbbnp-byte/my-personal-learning-system/actions/runs/46588203884) generated and validated the exact sandbox image/OS CycloneDX SBOM (`docling-image-sbom.cdx.json`, 3,867 components; Debian 12.15 identified) and the separate Python dependency SBOM (126 components). The artifact was inspected; image SBOM SHA-256 is included in the run artifact archive, whose SHA-256 is `095f8a563e67f0c2d57bf01f7a4153b8ca47251efce6181f35940f6f3391c800`. The OS/base-image SBOM generation/validation checklist item is therefore complete for this CI image. The SBOM contains zero vulnerability entries; this is not a complete independent OS-package CVE clearance.

The Vietnamese `vie.traineddata` file hash was fetched and verified from its immutable upstream raw URL in CI. It was not persisted into the image/runtime and OCR was not executed. All Heron/TableFormer/RapidOCR model artifacts, dictionary bytes, per-file hashes/license manifest, separate model-artifact SBOM, read-only model mount, and offline model execution remain HOLD. No Docling document conversion or private data use occurred.


## Automated guard for the Vietnamese dictionary incompatibility — 01/12/2026

- Added `scripts/audit_ppocrv6_vietnamese_dictionary.py` and wired it into the synthetic-only Docling review workflow.
- The check fetches only the small public dictionary source from immutable PaddleOCR commit `dab3fe35379033fdcb2d0e9572fac0b36c9a9ebf`, verifies its Git blob identity (`270082aa29aec1ff3ac74d0d575c90399216f74d`), computes SHA-256, and checks the precomposed Unicode range U+1EA0–U+1EF9. It writes a JSON report only; it does not persist dictionary bytes, download model weights, or execute OCR.
- Expected source finding: 88 of 90 code points in the checked range are absent. CI must preserve this finding; a source change or changed count fails the audit so the candidate cannot silently be treated as Vietnamese-capable.
- This is a guardrail documenting that PP-OCRv6 small is unsuitable for faithful Vietnamese output. It does not make the model suitable, patch the dictionary, or close the Vietnamese OCR HOLD.
- Validation on the new commit is pending. No OCR/model weights/private documents or production data are used.
