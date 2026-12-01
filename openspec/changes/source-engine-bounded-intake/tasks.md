# Implementation tasks: source-engine-bounded-intake

- [x] T001 Inspect the reader, schemas, docs and current tests.
- [ ] T002 Add pure, dependency-free input and raster limit helpers.
- [ ] T003 Apply preflight caps to PDF/image reader and expose CLI overrides.
- [ ] T004 Add unit and synthetic PDF integration tests.
- [ ] T005 Correct Source Engine documentation.
- [ ] T006 Add the reader tests to CI using synthetic data only.
- [ ] T007 Run tests and review the diff for source/data safety.
- [ ] T008 Prepare PR with evidence and limitations.

## Verification matrix
| Acceptance criterion | Test / check | Expected evidence |
|---|---|---|
| File byte cap | unit test with temporary file | oversized file rejected |
| Page cap | unit test and PDF integration test | no iteration/render over cap |
| DPI/pixel caps | unit tests | invalid render rejected before rasterization |
| Image cap | unit test | excessive image candidates bounded |
| Provenance/review | synthetic PDF integration test | hash, page locator, needs_review |
| Data boundary | diff + CI workflow review | no external calls or learner-data writes |
