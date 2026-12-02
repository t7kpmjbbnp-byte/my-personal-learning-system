# Proposal: Independent Triệu chứng học tiêu hóa Galaxy

## Problem
The universe already lists CLS Tiêu hóa and Triệu chứng học tiêu hóa as separate galaxies, and the latter has its own source-map JSON. However, runtime implementation still uses a shared CLS-named satellite catalog, merges the two source-note arrays into one global map, and requires the CLS source map and CLS coverage report before either source integration becomes usable. Symptom-topic IDs also differ between the runtime-generated ID for "Đau bụng" and the legacy source-map ID.

## Desired outcome
Keep one shared Universe Engine and 3D navigation while making Triệu chứng học tiêu hóa independently configured and loaded: its curriculum/satellite catalog, source map, coverage report, provenance, and progress namespace remain distinct from CLS Tiêu hóa.

## Acceptance criteria
- Symptom satellites are loaded from a dedicated versioned JSON curriculum file, not the CLS satellite catalog.
- CLS and symptom source maps and coverage reports are loaded, validated, and stored independently.
- Failure to fetch or validate one galaxy's source files does not block the other galaxy.
- Each galaxy's source-note and coverage lookup is scoped to that galaxy.
- The existing eight symptom mother-topic IDs remain stable; the known source-map alias for "Đau bụng" is reconciled without changing learner progress IDs.
- The 24 existing symptom satellite source mappings remain traceable; no new learning or mastery events are fabricated.
- Existing CLS topic catalog, source map, coverage, satellite IDs, and progress behavior remain unchanged.
- The shared Universe Engine, navigation, visual rendering, and assessment behavior remain shared.
- Automated tests cover source isolation, load-failure isolation, topic/satellite aliases, and CLS regression.
- No Cloudflare Worker deploy, Notion mutation, secret/auth change, or production learner-data write occurs.

## Scope
### In scope
- universe.html source catalog and source/coverage lookup refactor.
- Dedicated trieu_chung_tieu_hoa_curriculum.json and trieu_chung_tieu_hoa_coverage.json.
- OpenSpec tests and documentation for independent source loading and stable ID aliases.

### Out of scope
- Rewriting medical teaching content or claiming source verification.
- Changing the eight mother-topic names or their runtime topic IDs.
- Changing CLS curriculum or its 57-satellite coverage.
- Migrating local/cloud learner records or deploying the Cloudflare Worker.
- Changing the galaxy layout or visual design.

## Protected assets and rollback
Protect sach_troi_universe_v1 topic records, satellite progress/history, Event Log, source-note IDs/URLs/page locators, CLS coverage, Notion, and Worker state. Rollback is a revert of this feature branch/PR; no persistent learner-data migration is required.
