# SÁCH TRỜI — LangGraph integration boundary

Status: design contract only. No production adapter is implemented by this document.

## 1. Existing sources of truth

- The browser app owns the current interaction and local topic record in its existing schema.
- The Cloudflare Worker is the authenticated API boundary for the existing Notion Topic State and append-only Event Log.
- Notion remains canonical for cloud learning snapshots and learning events.
- LangGraph is an orchestration service candidate. It is not a new source of truth and must not become the owner of mastery, brightness, forgetting counts, or learning history.

Do not replace the existing app sync path or create a second Notion writer.

## 2. Required direction of data flow

Proposed future flow (not yet implemented):

1. The iPhone/browser authenticates through the existing owner login and obtains its existing short-lived/session bearer token.
2. The browser calls a new authenticated route on the existing Cloudflare Worker.
3. The Worker validates the owner session, then forwards a narrowly scoped request to a separately hosted Python/LangGraph service using a server-to-server credential held only in Worker secrets.
4. The Python service validates the request, retrieves only source evidence that has passed the Source Engine review process, creates a typed plan, and returns a plan plus an opaque approval/task handle.
5. The browser displays the plan and collects the owner's explicit decision.
6. The Worker forwards that decision to the Python service. The graph may return a proposal; it cannot commit learner progress.
7. The learner-facing app remains responsible for showing the MCQ, collecting the learner's answer, and running the existing assessment rules.
8. Only the existing app-owned learning transition may update the local topic record and enqueue its immutable activity event. The existing authenticated Worker routes remain responsible for cloud synchronization.

The browser must never receive the service-to-service credential. The Python service must not receive the Notion integration token or owner login password.

## 3. What approval means — and does not mean

- Approval of a generated plan means only "allow this proposed learning activity to be shown".
- It is not evidence that the learner studied, answered correctly, recalled independently, or demonstrated competency.
- It cannot raise or lower a five-level mastery/brightness value.
- It cannot increment forgetting counts, mark a lesson complete, create a learning event, or update Topic State.
- A learner's answer and the app's existing assessment/competency rules remain separate steps.
- Any eventual activity event must be created once by the existing app transition path with its stable immutable event ID.

## 4. Source and privacy boundary

- The browser must not be allowed to self-assert that arbitrary source material is approved.
- The Python service must verify a trusted review record, source version hash, canonical unit fingerprint, and stable page/unit locator before planning.
- The current pilot's reviewer string is self-asserted and is not an authenticated identity. It is not acceptable for production approvals.
- Do not send raw patient data, private learner records, bearer tokens, Notion secrets, or full source documents to tracing/analytics tools.
- The pilot's synthetic source and offline TestModel remain the default until a separately approved provider and privacy review exist.

## 5. Runtime placement

LangGraph in this pilot is Python-based. It is not part of the static GitHub Pages bundle and must not be copied into browser JavaScript.

The current Cloudflare Worker is the existing authentication/data API, not the Python graph runtime. A future Python service host must be selected and security-reviewed separately. Do not deploy a public unauthenticated graph endpoint, expose a laptop's LAN port, or add an unreviewed Worker route merely to make a demo reachable from iPhone.

For iPhone-only work before a laptop is available, continue using GitHub Actions synthetic tests and source review. This does not substitute for real browser/device acceptance.

## 6. Release gates before any production connection

- [ ] Define an authenticated Worker-to-Python service contract, including short-lived task IDs, request limits, replay protection, timeout, and retry semantics.
- [ ] Select a Python hosting target and confirm its cost, data region, secrets model, availability, and rollback procedure.
- [ ] Implement authenticated Source Engine review identity; reject self-asserted reviewer text.
- [ ] Verify source hash and unit fingerprint server-side; do not trust browser-supplied approval flags.
- [ ] Prove no Topic State/Event Log/Notion write occurs when a plan is generated, approved, rejected, or retried.
- [ ] Prove generated plans cite only approved source units.
- [ ] Prove learner answers and assessment outcomes remain under existing app rules.
- [ ] Test duplicate/replayed decisions and transient failures without duplicate learning events.
- [ ] Test invalid/expired sessions, CORS, origin validation, rate limits, payload limits, and audit-safe logging.
- [ ] Back up both devices and run the full two-device acceptance suite before any production data write.
- [ ] Obtain explicit owner approval for a separate integration PR and deployment.

## 7. Explicitly out of scope for this pilot

- No change to `universe.html`, the current Pages app, or its local progress schema.
- No change to Cloudflare Worker code, routes, secrets, or deployment.
- No Notion reads/writes and no learner-data migration.
- No live model calls, telemetry, or medical-content publishing.
- No merge or production release implied by passing synthetic CI.
