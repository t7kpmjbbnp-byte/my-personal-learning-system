# SÁCH TRỜI — scalable source ingestion pipeline

Status: research blueprint only; not approved for execution or production. The local intake prototype implements fail-closed preflight quotas (file count, per-file/aggregate bytes, PDF page count, image pixels, aggregate pages), process CPU/address-space/file-size limits, a wall-clock alarm, and bounded output writes with atomic replacement. CI now runs quota/preflight tests plus the actual CLI lifecycle harness using a deterministic synthetic Docling stub inside the constrained container; the harness covers checkpoint resume, changed-source invalidation, converter failure/timeout, and interrupted checkpoint-commit recovery. A small malformed PDF page-metadata and raster-decoder rejection corpus is included. These are synthetic rejection-path tests, not real parser fuzzing or real document conversion. The pipeline therefore remains HOLD under the Docker resource/network/filesystem policy; no private or production documents are permitted.

## Windows operator compatibility — HOLD

The current `scripts/ingest_collection.py` is a Linux-container prototype, not a Windows-native PowerShell/Python runner: it imports the POSIX `resource` module and uses `signal.SIGALRM`/POSIX resource limits. Do not run it directly from Windows, even if Python and Docling are installed. The reviewed target is a Linux Docker container with the pinned image, read-only root/input mounts, no network, non-root identity, and explicit CPU/memory/PID/output quotas. Windows can only be considered as an operator host after Docker Desktop/WSL2 availability and the exact container command are tested; this has not been verified on the user's laptop. A native Windows implementation would need equivalent Job Object/process, wall-clock, file, and output limits and a separate review. No conversion is authorized by this note.

## Priority
Reduce the time from a large authorized source collection to a searchable, page-cited knowledge corpus. Optimize throughput without sacrificing source fidelity, provenance, privacy, or reviewability.

## Target flow
1. Register — assign stable source ID; record title, owner, license/permission, source location, checksum, and version.
2. Preflight — detect file type, page count, encryption, corruption, duplicates, and size. Reject unsupported or unauthorized inputs before parsing.
3. Plan — split collections into independent documents and page-bounded chunks where supported; preserve order and page numbering.
4. Extract — run Docling locally in an isolated worker. Parallelize across documents first; cap worker count by available memory.
5. Normalize — preserve raw extraction, hierarchy, tables, captions, footnotes, page labels, and parser warnings in a versioned schema.
6. Validate — check missing pages, duplicate blocks, empty extraction, table structure, numeric/unit anomalies, and missing provenance.
7. Index — create/update search chunks and knowledge-graph candidates using stable IDs and source/page anchors. Never infer mastery.
8. Review — show extracted text beside its source page; record reviewer and timestamp for corrections.
9. Publish — atomically promote approved source versions. Keep prior version for rollback.
10. Monitor — track throughput, failures, OCR warnings, review backlog, cost, and reprocessing.

## Local batch runner — HOLD

A prototype exists at `scripts/ingest_collection.py`. It can enumerate local documents and raster images, calculate source checksums, export Docling JSON/Markdown, and checkpoint completed files. It is **not approved to run**. The prototype contains local preflight and process/output quota controls. Tests cover file/page/pixel/byte/symlink/output-quota rejection, malformed PDF/raster rejection paths, and the exact CLI lifecycle with a synthetic converter stub, including timeout and interrupted checkpoint recovery. CI runs these tests inside the constrained container. This validates the bounded test harness and CLI orchestration, not Docling's real parser/conversion behavior or OCR accuracy; full parser fuzzing and real conversion remain outstanding. It also has not been accepted against authorized source material.

Do not install Docling or invoke this script from an ordinary workstation or a runner with access to private files or credentials. Do not use a direct `pip install docling` command. Execution requires a separate reviewed, hash-locked environment, SBOM/advisory review, quota tests, and an approved isolated runtime that invokes this exact intake entrypoint under the reviewed Docker policy. The successful dependency/sandbox policy probe in Run #32 tested the container boundary and Docling import only; it did not execute document conversion or approve this intake prototype.

All extracted records must remain pending human review. Indexing, publication, and learner-history updates are out of scope.

## Throughput strategy
- Batch by document to preserve layout context. The first runner is sequential and resumable; bounded parallel workers are deferred until peak-memory benchmarking on an authorized sample.
- Use a bounded worker pool; benchmark memory before increasing concurrency.
- Cache by source SHA-256 + parser version + configuration hash; skip unchanged documents.
- Persist a checkpoint after each document/page batch; retry only failed units.
- Separate extraction, validation, and indexing queues.
- Use a fast path for digital-text PDFs and OCR only for scanned pages. Treat standalone raster exam photographs as OCR inputs; preserve each original image checksum and source filename.
- Route low-confidence pages to OCR fallback instead of re-running the corpus.
- Measure timing and resource usage; do not promise an ETA before representative benchmarking.

## Canonical extraction record
Each unit includes source_id, source_sha256, source_version, parser_name/version, config hash, zero-based page index, printed page label, section path, unit type, content, table/caption relationships, warnings, confidence, review status, and review provenance.
Raw extraction is immutable. Human corrections are separate, attributable overlays.

## Failure and recovery
- Idempotency key: source checksum + parser version + configuration checksum.
- Retry transient failures with bounded exponential backoff.
- Quarantine malformed, encrypted, or suspicious files; never silently skip them.
- Resume from last committed document/page checkpoint.
- Publish atomically; failed batches must not partially replace a live source version.
- Keep a rollback pointer to the last approved corpus snapshot.

## Security and privacy
- Local/offline processing by default.
- Public CI receives synthetic fixtures only, never source PDFs, credentials, learner data, or patient data.
- Real ingestion runs only in an approved private environment.
- Pin parser and OCR versions; inventory model weights and separate licenses.
- Do not execute macros, embedded scripts, or active content from source documents.

## Pilot acceptance gates
1. Synthetic PDF and raster-image OCR fixtures pass, including OCR text, numeric strings, provenance, and idempotent collection intake.
2. Digital PDF and scanned-page paths are measured separately.
3. Every output unit has valid source/page provenance.
4. No silent loss of numbers, units, or Vietnamese diacritics in fixtures.
5. Identical inputs produce idempotent output.
6. Interrupted runs resume without duplicate records.
7. Throughput and peak memory are measured on a representative authorized sample.
8. Human review approves before indexing/publishing.

## Rollout sequence
- Phase A: synthetic fixtures and static CI checks.
- Phase B: local Docling installation and repeatable benchmark.
- Phase C: authorized private sample, offline, with approved handling.
- Phase D: adapter to Knowledge Source Engine in a separate reviewed PR.
- Phase E: controlled pilot, backup, monitoring, and rollback.

No phase automatically authorizes the next.

## Model-artifact and offline acceptance gate — HOLD

Docling's PDF pipeline uses model weights. The official documentation states that models may be fetched automatically on first use; the supported prefetch utility is `docling-tools models download`, and the runtime can be pointed to a local artifact directory with `DOCLING_ARTIFACTS_PATH` or an explicit pipeline `artifacts_path`. See the [official model prefetch/offline guidance](https://docling-project.github.io/docling/usage/advanced_options/) and [pipeline options reference](https://docling-project.github.io/docling/reference/pipeline_options/).

Before any synthetic conversion is considered:
- Resolve the exact model catalog used by the pinned Docling 2.154.0 default PDF + OCR configuration; do not assume the latest documentation's model list is identical to this pin.
- Prefetch only the required model repositories in a controlled, network-enabled build stage; pin each repository revision/commit.
- Record every artifact file's repository, revision, path, byte size, SHA-256, upstream license/SPDX identifier, and required attribution/notice. Treat model licenses separately from the Python package license; unknown or conflicting terms fail closed.
- Build a separate model-artifact inventory/SBOM and verify hashes before mounting the artifact directory read-only.
- Run the conversion test with the artifact directory pre-mounted, no network, non-root, read-only root/input, bounded output and resource limits. Prove that missing artifacts fail closed rather than triggering an attempted download.
- Keep the artifact directory out of the public repository and GitHub Actions artifacts unless redistribution rights and size/security review explicitly permit it.

No model files have been downloaded, licensed, hashed, or tested in this PR. This section records an acceptance plan only; model-artifact and real conversion gates remain HOLD.
