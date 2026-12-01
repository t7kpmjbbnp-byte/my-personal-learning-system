# Design: dashboard-worker-health-diagnostics

## Current-state evidence
- `03_KNOWLEDGE_GRAPH/mobile-dashboard.html`: Worker health check catches all failures and displays “Không kết nối” with the exception message.
- `sync-worker/src/index.js` (inspected in earlier project work): Worker enforces an origin allowlist and emits CORS headers; current Worker deployment/configuration is not modified in this change.
- `.github/workflows/universe-static-check.yml`: checks inline JavaScript syntax and the 3D lobby module.
- `AGENTS.md`, `00_SYSTEM/AI_ASSISTANT_CONTRACT.md`, and `SYSTEM_RECOVERY.md`: require small reversible changes, data preservation, and honest verification claims.

## Proposed design
Add a pure ES module helper that maps an error to a display value, status label, severity, and explanatory detail. The dashboard imports it and uses it only in the Worker check's catch branch. Successful response handling remains unchanged. Add Node built-in tests for browser fetch rejection, timeout, HTTP 403, other HTTP errors, and unknown errors.

## Data flow and contracts
The health request remains GET /health. No request body, credentials, writes, persistent state, or new identifiers are introduced. The helper returns presentation-only strings and a status class.

## Security, privacy, and accessibility
No secrets, tokens, or user data are read or displayed. No new permissions or third-party dependencies. Existing semantic status text and responsive card layout are retained. The helper is a static same-origin asset.

## Migration and backward compatibility
No data or schema migration. Successful Worker response display and all other dashboard cards remain unchanged. The new helper is loaded as a same-origin ES module.

## Test strategy
- Unit tests: `node --test tests/mobile-dashboard-status.test.mjs`.
- Syntax: existing inline-script extraction plus Node syntax checks for the helper module.
- CI: existing GitHub Actions static-check workflow.
- Browser/device smoke test remains necessary to verify GitHub Pages module loading on iPhone and Windows.

## Rollback
Revert the dashboard module import, helper, test, workflow update, and OpenSpec change directory. No production data or service rollback is needed.
