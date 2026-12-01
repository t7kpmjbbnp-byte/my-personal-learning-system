# Proposal: dashboard-worker-health-diagnostics

## Problem
The mobile operations dashboard currently labels every failed browser request to the Cloudflare Worker /health endpoint as “Không kết nối”. A browser fetch rejection can be caused by CORS, a local/network failure, or an unavailable endpoint; the dashboard cannot distinguish these causes. This can incorrectly imply that the Worker is down.

## Desired outcome
Show uncertainty honestly for browser/network/timeout failures, and distinguish an HTTP response (including 403) from a failure to obtain any response.

## Acceptance criteria
- [x] Fetch TypeError and timeout are shown as “Không xác minh được”, not as confirmed Worker outage.
- [x] HTTP 403 is shown as an endpoint response with guidance to inspect CORS/APP_ORIGIN.
- [x] Other HTTP errors remain distinguishable from browser fetch failures.
- [x] Focused automated tests cover the failure classifications.
- [x] Existing successful /health rendering and dashboard read-only behavior remain unchanged.

## Scope
### In scope
- Mobile dashboard Worker health failure messaging.
- A small pure classification helper and Node built-in tests.
- OpenSpec change records and existing static-check workflow.

### Out of scope
- Cloudflare Worker code, deployment, APP_ORIGIN, secrets, authentication, or CORS configuration.
- Notion, Topic State, Event Log, learning history, OCR intake, and sync writes.
- Dashboard redesign or new production dependencies.

## Impact
- Affected pages, modules, workflows, data contracts: mobile-dashboard.html, a small status helper, its tests, and universe static-check workflow.
- Existing user data or learning history: none; no data writes.
- External services and permissions: no changes; health endpoint remains read-only.
- Accessibility and iPhone/Windows behavior: existing responsive layout and status card remain; labels become more accurate.

## Risks and rollback
- Main risks: browser-specific errors may not all be TypeError; fallback remains explicitly unverified.
- Safe disable/rollback: revert the dashboard helper/import and workflow/test changes; no data migration or service change is required.
