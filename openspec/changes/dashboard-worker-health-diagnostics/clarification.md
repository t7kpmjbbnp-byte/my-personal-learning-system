# Clarification: dashboard-worker-health-diagnostics

## Blocking questions
None. The change is a read-only presentation correction and does not require altering the Worker.

## Decisions
- Keep the Worker endpoint and all server configuration untouched.
- Treat browser fetch rejection and timeout as unverified rather than proof of service outage.
- Treat an HTTP status as evidence that an endpoint responded, while preserving the actual error code.

## Assumptions
| Assumption | Evidence | Risk if wrong | How to verify |
|---|---|---|---|
| Browser fetch rejection cannot reliably identify CORS vs network outage from this page alone. | Fetch API rejects without exposing a readable response for CORS/network failures. | Some browser-specific failure may be classified broadly. | Unit-test TypeError and timeout; verify copy in browser later. |
| The dashboard is public, read-only static HTML. | Current page and repository contract. | A future auth-protected deployment could require different copy. | Inspect deployment workflow and page source. |
