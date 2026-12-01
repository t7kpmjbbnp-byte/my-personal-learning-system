# SÁCH TRỜI — scalable source ingestion pipeline

Status: research blueprint only; not approved for execution or production. The local intake prototype now implements fail-closed preflight quotas (file count, per-file/aggregate bytes, PDF page count, image pixels, aggregate pages), process CPU/address-space/file-size limits, a wall-clock alarm, and bounded output writes. Unit tests for byte/page/pixel/symlink/output-quota rejection pass in GitHub Actions; a later manual-only container run is configured to execute the same tests under the Docker resource/network/filesystem policy. The actual intake entrypoint has not yet been run in that container. The pipeline therefore remains HOLD.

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

A prototype exists at `scripts/ingest_collection.py`. It can enumerate local documents and raster images, calculate source checksums, export Docling JSON/Markdown, and checkpoint completed files. It is **not approved to run**. The prototype now contains local preflight and process/output quota controls. Twelve unit tests passed in Run #55; additional tests have since been added for unsupported inputs, output symlinks, replacement accounting and interrupted atomic writes, and await CI confirmation. Malformed-file fuzzing and timeout/recovery coverage still need more work. The exact intake entrypoint has not yet been run as a constrained container workload, so end-to-end isolation and quota enforcement are not accepted. It also has not been accepted against authorized source material.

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