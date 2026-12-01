# Implementation tasks: dashboard-worker-health-diagnostics

- [x] T001 Inspect the dashboard, repository contracts, OpenSpec schema/templates, and existing static-check workflow.
- [x] T002 Implement the presentation-only Worker failure classifier and dashboard integration.
- [x] T003 Add focused Node built-in tests for timeout, fetch/CORS rejection, HTTP errors, and fallback.
- [ ] T004 Run OpenSpec strict validation, JavaScript syntax checks, and focused tests; record exact CI results.
- [ ] T005 Review diff for data preservation, privacy, security, and mobile regressions.
- [ ] T006 Prepare PR with changed files, test evidence, limitations, and rollback notes.

## Verification matrix
| Acceptance criterion | Test / check | Expected evidence |
|---|---|---|
| Browser fetch rejection is unverified | Node test for TypeError | “Không xác minh được”, warning |
| Timeout is unverified | Node test for AbortError | Timeout-specific value, warning |
| HTTP 403 is distinct | Node test for HTTP 403 | Endpoint response + CORS guidance |
| Other HTTP failures are distinct | Node test for HTTP 503 | HTTP status preserved |
| Existing success path is preserved | Diff review + static syntax check | Success branch unchanged |
| No learning data/service mutation | Diff review | No data, Worker, secrets, or Notion changes |
