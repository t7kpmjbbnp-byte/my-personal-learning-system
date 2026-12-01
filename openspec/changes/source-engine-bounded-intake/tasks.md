# Implementation tasks: source-engine-bounded-intake

- [x] T001 Inspect the reader, schemas, docs and current tests.
- [x] T002 Add pure, dependency-free input and raster limit helpers.
- [x] T003 Apply preflight caps to PDF/image reader and expose CLI overrides.
- [x] T004 Add unit and synthetic PDF integration tests.
- [x] T005 Correct Source Engine documentation.
- [x] T006 Add the reader tests to CI using synthetic data only.
- [x] T007 Run tests and review the diff for source/data safety.
- [x] T008 Prepare PR with evidence and limitations.

## Verification matrix
| Acceptance criterion | Test / check | Expected evidence |
|---|---|---|
| File byte cap | unit test with temporary file | oversized file rejected |
| Page cap | unit test and PDF integration test | no iteration/render over cap |
| DPI/pixel caps | unit tests | invalid render rejected before rasterization |
| Image cap | unit test | excessive image candidates bounded |
| Provenance/review | synthetic PDF integration test | hash, page locator, needs_review |
| Data boundary | diff + CI workflow review | no external calls or learner-data writes |


## Verification evidence
- Open Source Lab validation [run 46703284209](https://github.com/t7kpmjbbnp-byte/my-personal-learning-system/actions/runs/46703284209): passed, including Source Engine tests and synthetic PDF integration.
- OpenSpec validation [run 46703285936](https://github.com/t7kpmjbbnp-byte/my-personal-learning-system/actions/runs/46703285936): initial failure was solely the missing delta header; corrected to `## ADDED Requirements`. Re-run after the delta-header correction [run 46703530067](https://github.com/t7kpmjbbnp-byte/my-personal-learning-system/actions/runs/46703530067): passed.
