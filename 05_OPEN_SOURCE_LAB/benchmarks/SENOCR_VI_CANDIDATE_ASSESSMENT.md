# SenOCR-Vi — static candidate assessment

**Review date:** 2026-12-01  
**Disposition:** EVALUATE-ONLY; no model download, installation, inference, or integration approved.  
**Scope:** public model-card, repository metadata, and preliminary source inspection only. No private exam pages, medical PDFs, learner records, or model weights were accessed.

## What it is

SenOCR-Vi is a Vietnamese-specialized document OCR model fine-tuned from PaddleOCR-VL-1.6. The FP32 repository is approximately 3.85 GB, including a 3.83 GB checkpoint. The model card reports 958,588,736 parameters.

The model card reports results on a corrected 160-page Vietnamese evaluation population:
- Vietnamese document composite: 82.83.
- Text recognition: 86.7% under `1 - Edit_dist`.
- Table: 70.7 TEDS.
- Formula: 72.5 CDM.

These are upstream author-reported figures, not a SÁCH TRỜI reproduction. The card notes that complex/irregular tables, formula-heavy pages, dense multi-column layouts, colourful material, and severe degradation remain difficult. It does not provide independently verified inference latency, pages/second, or optimized BF16 peak VRAM.

## FP32 and INT8 variants

| Variant | Publicly reported size | Runtime/security note | Accuracy evidence |
|---|---:|---|---|
| SenOCR-Vi FP32 | 3.83 GB weights; ~3.85 GB repository | Transformers instructions use `trust_remote_code=True`; custom Python model/processor/config code must be pinned and audited before execution | Author-reported 82.83 document composite and 86.7% text recognition |
| SenOCR-Vi-INT8 | ~1.56 GB weights/repository | Card describes decoder INT8 weights with vision encoder/projector/embeddings/output head in BF16; recommends `dtype=torch.bfloat16`; card says native Transformers loading without remote code | No separate INT8 accuracy score; FP32 scores must not be attributed to INT8 |

The INT8 variant is the more sensible candidate for a later constrained-device experiment because it is smaller and its card describes a no-remote-code loading path. It is **not** approved for use: BF16 support, peak memory, CPU fallback, latency, and accuracy on SÁCH TRỜI fixtures are unverified. Smaller checkpoint size does not imply that the model can run in the laptop's available RAM/VRAM.

## License, model code, and data boundary

- Both model cards declare Apache-2.0. The FP32 repository exposes a LICENSE file and the public source files carry PaddlePaddle Apache-2.0 headers. The exact full LICENSE text and immutable full commit hashes still need to be captured and verified before adoption.
- The FP32 documented Transformers inference path uses `trust_remote_code=True`. A preliminary static inspection of the public `modeling_paddleocr_vl.py` source found no literal `subprocess`, `requests`, `os.system`, or `open(` matches in the inspected rendered source. This is only a narrow search, not a complete security audit or proof of safety.
- The INT8 model card says its Transformers path loads without remote code. This reduces one execution risk, but dependencies, quantization implementation, model config, tokenizer and image processor still require pinned-source and dependency review.
- The model card reports 42,254 training records, including 2,808 restricted archival records. Those restricted materials are not redistributed; public dataset licenses vary. This review does not access or reproduce any training data.
- Neither model is listed as deployed by an inference provider. Local inference requires downloading model files and installing the runtime stack.
- The 1 x NVIDIA A10G noted in the FP32 model card is training hardware, not a stated minimum for inference. Do not infer laptop suitability from that training detail.

## Comparison against SÁCH TRỜI needs

| Need | SenOCR-Vi evidence | Assessment |
|---|---|---|
| Vietnamese prose and photographed pages | Author-reported 86.7% text recognition on a 160-page population | Promising candidate; must reproduce on fixed synthetic ground truth |
| Numeric/clinical fidelity | No separate verified medical-numeral metric in the reviewed card | Must measure every number, decimal separator, unit, negation, and abbreviation |
| Tables | 70.7 TEDS; complex tables listed as difficult | Not proven superior to the current Tesseract synthetic baseline |
| Diagrams and labels | No separate diagram-label/edge metric | Not a diagram solution by itself |
| Formula/symbol content | 72.5 CDM | Keep separate from ordinary text score; needs dedicated tests |
| Windows laptop operation | FP32 ~3.83 GB; INT8 ~1.56 GB; no verified inference memory/latency report | Hardware fit unknown; no download until resource gate is known |
| Cost | Apache-2.0 model; local inference still costs storage, RAM/VRAM, electricity and setup | No paid API is required by the described local path, but “free” does not mean zero resource cost |

## Recommended experiment — only after hardware gate

1. Record the actual Windows laptop CPU, RAM, GPU and available VRAM.
2. Prefer to assess INT8 first, but pin an immutable full model revision; verify weight, tokenizer, processor, config, and quantization-code hashes.
3. Verify exact Apache-2.0 license texts. Review all executable Python source and audit/lock dependencies; generate SBOM and vulnerability report.
4. Keep model execution in a disposable environment with no network during inference, read-only model assets, strict input/output quotas, and synthetic fixtures only.
5. Compare INT8 (and FP32 only if resources permit) with Tesseract 5.5.5 using both `tessdata_fast` and `tessdata_best`, on the same deterministic synthetic pages.
6. Report CER/WER, exact numbers/units, table-cell accuracy, diagram labels separately, page provenance, repeatability, cold-start, runtime, peak RAM/VRAM, and CPU-only feasibility.
7. Require a clear improvement in SÁCH TRỜI's weighted task mix before considering any integration. Keep OCR output pending human review; never auto-publish medical content.

## Current benchmark evidence

The synthetic renderer workflow run #46692106936 completed successfully. Its job tested deterministic synthetic diagram geometry/candidate detection and rendered PDF/page PNG fixtures; it did **not** execute SenOCR-Vi or any OCR engine. The workflow uploaded a synthetic fixture artifact. This is useful fixture/geometry evidence only, not an OCR accuracy result.

## Decision

Retain SenOCR-Vi and SenOCR-Vi-INT8 as research candidates. The INT8 variant is the first one to consider for a resource-gated experiment, because its published checkpoint is smaller and its card describes loading without remote code. Neither variant is a practical default yet: INT8 accuracy and runtime requirements are unknown, the source/dependency audit is incomplete, and structured-table/diagram performance is not established. Keep the existing OCR path unchanged. Do not download or run either model on the user's laptop until the hardware/resource gate is satisfied.

## Primary sources

- FP32 model card and evaluation: https://huggingface.co/VietAlphaLabs/SenOCR-Vi
- FP32 model files and LICENSE: https://huggingface.co/VietAlphaLabs/SenOCR-Vi/tree/main
- FP32 custom model source: https://huggingface.co/VietAlphaLabs/SenOCR-Vi/blob/main/modeling_paddleocr_vl.py
- INT8 model card, size, loading path and accuracy caveat: https://huggingface.co/VietAlphaLabs/SenOCR-Vi-INT8
- INT8 model files: https://huggingface.co/VietAlphaLabs/SenOCR-Vi-INT8/tree/main
- Synthetic fixture workflow evidence: https://github.com/t7kpmjbbnp-byte/my-personal-learning-system/actions/runs/46692106936
