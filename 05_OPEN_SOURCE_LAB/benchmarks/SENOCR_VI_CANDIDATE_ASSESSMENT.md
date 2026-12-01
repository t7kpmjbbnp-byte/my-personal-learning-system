# SenOCR-Vi — static candidate assessment

**Review date:** 2026-12-01  
**Disposition:** EVALUATE-ONLY; no model download, installation, inference, or integration approved.  
**Scope:** public model-card and repository metadata only. No private exam pages, medical PDFs, learner records, or model weights were accessed.

## What it is

SenOCR-Vi is a Vietnamese-specialized document OCR model fine-tuned from PaddleOCR-VL-1.6. The model card reports 958,588,736 parameters and an FP32 checkpoint of approximately 3.83 GB. The repository's total size is approximately 3.85 GB. A separate SenOCR-Vi-INT8 repository is approximately 1.57 GB, but the INT8 card explicitly says the published FP32 evaluation scores do not establish INT8 accuracy.

The model card reports results on a corrected 160-page Vietnamese evaluation population:
- Vietnamese document composite: 82.83.
- Text recognition: 86.7% under `1 - Edit_dist`.
- Table: 70.7 TEDS.
- Formula: 72.5 CDM.

These are upstream author-reported figures, not a SÁCH TRỜI reproduction. The card notes that complex/irregular tables, formula-heavy pages, dense multi-column layouts, colourful material, and severe degradation remain difficult. It does not provide independently verified inference latency, pages/second, or optimized BF16 peak VRAM.

## License, model code, and data boundary

- The model card declares Apache-2.0 for SenOCR-Vi and its PaddleOCR-VL-1.6 base. Confirm the exact LICENSE files at a pinned immutable revision before adoption.
- The documented Transformers inference path uses `trust_remote_code=True`. This is a material execution boundary: inspect and pin the custom model, processor, and configuration code before loading weights.
- The model card reports 42,254 training records, including 2,808 restricted archival records. Those restricted materials are not redistributed; public dataset licenses vary. This review does not access or reproduce any training data.
- The model is not listed as deployed by an inference provider. A local run requires downloading and storing large model files and installing the required runtime stack.
- The 1 x NVIDIA A10G noted in the model card is training hardware, not a stated minimum for inference. Do not infer laptop suitability from that training detail.

## Comparison against SÁCH TRỜI needs

| Need | SenOCR-Vi evidence | Assessment |
|---|---|---|
| Vietnamese prose and photographed pages | Author-reported 86.7% text recognition on a 160-page population | Promising candidate; must reproduce on fixed synthetic ground truth |
| Numeric/clinical fidelity | No separate verified medical-numeral metric in the reviewed card | Must measure every number, decimal separator, unit, negation, and abbreviation |
| Tables | 70.7 TEDS; complex tables listed as difficult | Not proven superior to the current Tesseract synthetic baseline |
| Diagrams and labels | No separate diagram-label/edge metric | Not a diagram solution by itself |
| Formula/symbol content | 72.5 CDM | Keep separate from ordinary text score; needs dedicated tests |
| Windows laptop operation | 3.83 GB FP32 / 1.56 GB INT8 repository; no inference memory/latency report | Hardware fit unknown; no download until laptop specs and resource gate are known |
| Cost | Apache-2.0 model; local inference still costs storage, RAM/VRAM, electricity and setup | No paid API is required by the described local path, but “free” does not mean zero resource cost |

## Recommended experiment — only after hardware gate

1. Record the actual Windows laptop CPU, RAM, GPU and available VRAM.
2. Pin an immutable model revision; verify all weight, tokenizer, processor and custom-code hashes.
3. Review custom Python files and the exact Apache-2.0 license text. Audit and lock dependencies; generate SBOM and vulnerability report.
4. Keep model execution in a disposable environment with no network during inference, read-only model assets, strict input/output quotas, and synthetic fixtures only.
5. Compare FP32 and INT8 SenOCR-Vi, and Tesseract 5.5.5 with both `tessdata_fast` and `tessdata_best`, on the same deterministic synthetic pages.
6. Report CER/WER, exact numbers/units, table-cell accuracy, diagram labels separately, page provenance, repeatability, cold-start, runtime, peak RAM/VRAM, and CPU-only feasibility.
7. Require a clear improvement in SÁCH TRỜI's weighted task mix before considering any integration. Keep OCR output pending human review; never auto-publish medical content.

## Decision

SenOCR-Vi is worth retaining as a research candidate because it is Vietnamese-specialized and permissively licensed. It is **not yet a practical default for this project**: the FP32 weights are large, the INT8 variant has no separately reported accuracy, custom code must be reviewed, and structured-table/diagram performance is not established. Keep the existing OCR path unchanged. Do not download or run the model on the user's laptop until the hardware/resource gate is satisfied.

## Primary sources

- Model card and evaluation: https://huggingface.co/VietAlphaLabs/SenOCR-Vi
- FP32 model files: https://huggingface.co/VietAlphaLabs/SenOCR-Vi/tree/main
- INT8 model card and caveat: https://huggingface.co/VietAlphaLabs/SenOCR-Vi-INT8
- INT8 model files: https://huggingface.co/VietAlphaLabs/SenOCR-Vi-INT8/tree/main
