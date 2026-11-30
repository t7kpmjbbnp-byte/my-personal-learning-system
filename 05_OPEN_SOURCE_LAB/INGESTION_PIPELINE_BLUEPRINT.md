# SÁCH TRỜI — scalable source ingestion pipeline

Status: architecture proposal; isolated from production.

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

## Throughput strategy
- Batch by document to preserve layout context.
- Use a bounded worker pool; benchmark memory before increasing concurrency.
- Cache by source SHA-256 + parser version + configuration hash; skip unchanged documents.
- Persist a checkpoint after each document/page batch; retry only failed units.
- Separate extraction, validation, and indexing queues.
- Use a fast path for digital-text PDFs and OCR only for scanned pages.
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
1. Synthetic fixture test passes.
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