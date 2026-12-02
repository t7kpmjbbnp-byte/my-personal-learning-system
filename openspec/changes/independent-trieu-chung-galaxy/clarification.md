# Clarification: Independent Triệu chứng học tiêu hóa Galaxy

## Blocking questions
None. The user confirmed the proposed architecture: one shared Universe Engine with independent domain data and logic for Triệu chứng học tiêu hóa.

## Decisions
- Retain the existing galaxy ID trieuchung, group ID symptoms, eight mother-topic display names, and runtime-generated topic IDs.
- Preserve the runtime-generated canonical topic ID for "Đau bụng" (trieuchung.symptoms.dau-bung). Treat the existing source-map ID (trieuchung.symptoms.au-bung) as a legacy provenance alias; do not rename learner records.
- Preserve the existing runtime satellite ID format (SRC-TRIEUCHUNG-trieuchung.symptoms.<canonical-topic-slug>-<n>). Translate legacy source-map satellite IDs during source lookup only.
- Store symptom satellite definitions in a dedicated JSON curriculum/catalog file. Do not keep symptom entries in the CLS satellite catalog.
- Keep CLS source map and CLS coverage loading independent from symptom source map and symptom coverage loading.
- One galaxy's source failure must not block another galaxy's source UI.
- Keep source verification states unchanged (in_progress); source links are provenance, not medical validation.
- No progress migration, Worker deployment, Notion write, or production data mutation is authorized or needed.

## Assumptions
- The current eight symptom topic names and 24 three-per-topic satellite definitions are accepted as the existing catalog baseline; this change extracts and isolates them without rewriting their medical claims.
- The source map's 24 legacy satellite IDs are references, not learner progress IDs. Runtime aliasing can preserve these references without mutating saved progress.
- Browser local/cloud progress records may contain legacy lesson arrays; runtime must prefer existing saved lessons and must not overwrite them when the catalog loads.
