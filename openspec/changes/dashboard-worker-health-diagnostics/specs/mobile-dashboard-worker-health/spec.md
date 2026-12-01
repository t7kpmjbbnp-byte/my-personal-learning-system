# Capability: mobile-dashboard-worker-health

## ADDED Requirements

### Requirement: Distinguish an unverified health check from a confirmed HTTP response
The dashboard SHALL NOT label a browser fetch rejection or request timeout as a confirmed Cloudflare Worker outage. It SHALL communicate that the health status could not be verified and name plausible browser/network causes without asserting which cause occurred.

#### Scenario: Browser cannot read the cross-origin response
- GIVEN the browser rejects the fetch to the Worker /health endpoint without an HTTP response
- WHEN the dashboard renders the Worker status
- THEN it displays “Không xác minh được” and explains that CORS, network connectivity, or endpoint reachability may be involved
- AND it does not claim that the Worker is stopped

#### Scenario: Health request times out
- GIVEN the health request is aborted after its timeout
- WHEN the dashboard renders the Worker status
- THEN it displays a timeout-specific value and an unverified status

#### Scenario: Endpoint returns HTTP 403
- GIVEN the Worker endpoint returns HTTP 403
- WHEN the dashboard renders the Worker status
- THEN it states that the endpoint responded but rejected the request
- AND it advises checking CORS/APP_ORIGIN without claiming the Worker is down

#### Scenario: Endpoint returns another HTTP error
- GIVEN the endpoint returns a non-success HTTP status other than 403
- WHEN the dashboard renders the Worker status
- THEN it shows the HTTP status separately from browser fetch failures

## Compatibility and preservation
Successful /health responses retain their existing display. The dashboard remains read-only. No learning records, stable IDs, source links, Worker settings, secrets, or authentication behavior change.
