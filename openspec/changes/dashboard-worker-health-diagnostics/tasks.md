# Implementation tasks: dashboard-worker-health-diagnostics

- [x] T001 Inspect the dashboard, repository contracts, OpenSpec schema/templates, and existing static-check workflow.
- [x] T002 Implement the presentation-only Worker failure classifier and dashboard integration.
- [x] T003 Add focused Node built-in tests for timeout, fetch/CORS rejection, HTTP errors, and fallback.
- [x] T004 Run OpenSpec strict validation, JavaScript syntax checks, and focused tests; record exact CI results.
- [x] T005 Review diff for data preservation, privacy, security, and mobile regressions.
- [x] T006 Prepare PR with changed files, test evidence, limitations, and rollback notes.

## Verification evidence
- OpenSpec schema validation: passed, schema `sach-troi-hybrid` valid.
- OpenSpec strict validation: passed, 1 change passed, 0 failed. [Run #46690709804](https://github.com/t7kpmjbbnp-byte/my-personal-learning-system/actions/runs/46690709804)
- Dashboard static checks: passed, inline/module syntax checks and focused tests all successful. [Run #46690710155](https://github.com/t7kpmjbbnp-byte/my-personal-learning-system/actions/runs/46690710155)
- Unit tests: 5 passed, 0 failed (TypeError/CORS, timeout, HTTP 403, other HTTP errors, unknown fallback).
- Review: no Worker code/configuration, secrets, authentication, Notion, OCR queue, Topic State, Event Log, or learning history changed.
- Device/browser verification: pending deployment and iPhone/Windows smoke test.

## Verification matrix
| Acceptance criterion | Test / check | Result |
|---|---|---|
| Browser fetch rejection is unverified | Node test for TypeError | Passed |
| Timeout is unverified | Node test for AbortError | Passed |
| HTTP 403 is distinct | Node test for HTTP 403 | Passed |
| Other HTTP failures are distinct | Node test for HTTP 503 | Passed |
| Existing success path is preserved | Diff review + static syntax check | Passed; success branch unchanged |
| No learning data/service mutation | Diff review | Passed; no data or Worker changes |
