# Implementation tasks

- [x] T001 Inspect current curriculum, source maps, coverage, stable ID generation, and runtime source-loading paths.
- [x] T002 Create the dedicated feature branch and record the accepted architecture.
- [x] T003 Extract the eight symptom mother-topic satellite catalogs into a versioned dedicated JSON file without changing content.
- [x] T004 Generate an independent 24-satellite symptom coverage report from explicit source-map references.
- [x] T005 Refactor runtime catalog lookup to be galaxy-scoped while preserving saved lessons.
- [x] T006 Refactor source-note and coverage lookup to per-galaxy maps.
- [x] T007 Verify abdominal-pain topic and satellite IDs match under topicId(); no alias or migration is needed.
- [x] T008 Add automated tests for catalog/source isolation, symmetric failure isolation, stable ID consistency, and CLS regression.
- [x] T009 Run syntax, JSON, contract, and repository CI validation.
- [x] T010 Review changed files for learner data, source provenance, secrets, and Worker isolation; open PR #177 for review.
- [ ] T011 Verify browser behavior on iPhone and Windows when devices are available.

## Verification evidence
- PR #177: https://github.com/t7kpmjbbnp-byte/my-personal-learning-system/pull/177 (open; not merged or deployed).
- Galaxy Data Isolation Validation run #46796362762: passed; 6/6 tests, including symmetric source/coverage fetch failure simulation.
- SÁCH TRỜI hybrid SDD run #46796362781: passed.
- Universe Map validation run #46796362758: passed.
- SÁCH TRỜI Sync Tests run #46796362754: passed.
- Open Source Lab validation run #46796362851: passed; optional Playwright smoke job was skipped by its workflow condition.
- CLS baseline retained: 17 catalog topics, 38 source notes, 57 coverage satellites.
- Symptom catalog: 8 topics, 24 satellites, 8 source notes, 24 direct source mappings; all source notes remain in_progress.
- iPhone/Windows interactive browser acceptance remains pending; GitHub Pages production deployment has not been triggered.
