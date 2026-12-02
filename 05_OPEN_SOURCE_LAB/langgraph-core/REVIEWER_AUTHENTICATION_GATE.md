# Reviewer authentication and approval gate

Status: design gate only. This document does not implement authentication and does not authorize production use.

## Current evidence

The LangGraph pilot's local HTTP sandbox accepts an `approved: boolean` decision after loopback Host/Origin checks. Those checks reduce browser-origin and DNS-rebinding exposure; they do **not** identify the human making the decision.

The `reviewer` text in source-review metadata is self-asserted in the current pilot. It is not a verified account, role, device identity, or cryptographic attestation. A local process with access to the loopback endpoint can submit an approval. The sandbox therefore remains synthetic-only and must not approve real source material or write real learner data.


## Existing SÁCH TRỜI owner-session evidence

The current Worker implementation uses one fixed subject, `sach-troi-owner`, for sessions issued after the shared owner-password login. The signed claims include issue/expiry times and, for newly issued device sessions, a session ID and browser-profile device ID/name. The maximum token lifetime is 365 days. The Worker verifies the HMAC signature and expiry before protected API routes.

This is useful authentication for the current single-owner application, but it does not establish a distinct reviewer identity or role:
- All holders of the owner password authenticate as the same subject.
- Device ID/name identify a browser profile for session inventory/revocation; they are not proof of a natural person's identity.
- The current claims do not contain a reviewer role, action scope, or source-review capability.
- The long session lifetime is not a short-lived approval assertion. Approval still needs its own freshness, request binding, nonce and replay checks.
- Existing learner API authorization must not be broadened to treat every valid owner session as an unrestricted reviewer/commit permission.

A future single-owner implementation may reuse the verified owner session as the authenticated principal **only if** the Worker adds a separate server-side reviewer capability for the exact review action and the approval is bound to the immutable source/unit hashes. It must still require an explicit owner decision and keep persistence authorization separate. If multiple reviewers are ever introduced, this single shared-password subject is insufficient; use individually authenticated identities and server-side roles.


## Existing sync write coordinator boundary

The current Worker already routes `POST /v1/events` and `POST /v1/state` through one globally named `SyncWriteCoordinator` Durable Object. Its request queue serializes operations within that coordinator instance, and its Durable Object storage records pending event-recovery markers and device-session state. This is an existing sync safety boundary; the LangGraph pilot must not write Notion or bypass it.

Important limits:
- The coordinator serializes Worker sync requests; it is not a LangGraph checkpoint backend.
- Event Log append and Topic State snapshot update remain two separate Notion writes, not a transaction.
- The coordinator's in-memory fallback used by unit tests is not persistent. Production durability depends on the configured Cloudflare Durable Object storage binding.
- A local SQLite test cannot establish Durable Object behavior or Notion consistency. Keep those as separate evidence tracks.
- Any future LangGraph adapter should submit a reviewed, immutable proposal to the existing authorized Worker route only after explicit approval. The Worker must independently validate the owner session, request hashes, event ID/idempotency and revision; the agent must never hold Notion credentials.

## Required production contract

A future approval bridge must reject by default unless all of the following are verified server-side:

1. **Authenticated principal** — an identity issued by a trusted authentication provider, not a client-supplied name, email, GitHub handle, or free-text reviewer field.
2. **Authorization** — an explicit reviewer role and scope for the requested action (for example, source review versus learning-event publication). Authentication alone is insufficient.
3. **Session/device binding** — the assertion is bound to the active authenticated session/device and protected against CSRF and token substitution. Do not put long-lived signing secrets in browser code or a PWA bundle.
4. **Request binding** — the approval covers the exact immutable review payload: source ID, source version/hash, canonical unit ID/hash, evidence locator, requested action, and task ID. A changed payload requires a new review.
5. **Freshness and replay protection** — short expiry, unique nonce/decision ID, one-time consumption, and durable duplicate detection. Replaying the same approval must not create a second event.
6. **Auditability** — record verified principal ID, role, decision, timestamp, payload hashes, authentication method, and correlation ID in an append-only audit trail. Never log bearer tokens or secrets.
7. **Separation of duties** — source approval, learning-plan approval, and persistence authorization are distinct capabilities. An approval to review content must not implicitly authorize Topic State/Event Log writes.
8. **Fail-closed behavior** — missing identity, unknown role, expired assertion, hash mismatch, duplicate nonce, unavailable identity provider, or audit-write failure means no approval and no downstream proposal/commit.

## Preferred integration direction

- Reuse the existing SÁCH TRỜI authentication/session boundary only after its claims, device revocation, expiry, and server-side verification behavior have been audited. Do not invent a second user directory or trust a client-provided identity.
- Add a narrowly scoped reviewer capability/role to a server-verified session. Keep reviewer authorization separate from ordinary learner login.
- Verify the assertion in a server-side adapter behind the existing Worker boundary. The browser sends a decision reference/assertion; it never gets a signing key.
- Keep LangGraph as an orchestration candidate. It may pause and produce a proposal, but the existing authorized persistence path remains the only writer.
- If the current Worker cannot provide the required identity and authorization guarantees, stop at proposal-only and evaluate a free/open-source identity provider or a carefully scoped server-side extension before implementation. Any new service must be assessed for hosting, maintenance, and operational cost first.

## Required security tests before any real-source pilot

- No identity / missing bearer session -> denied.
- Forged or client-invented reviewer identity -> denied.
- Valid learner session without reviewer role -> denied.
- Reviewer role outside its scope -> denied.
- Expired, revoked, or wrong-device session -> denied.
- Source hash, unit hash, task ID, or action mismatch -> denied.
- Expired assertion and replayed nonce -> denied.
- Two concurrent submissions of the same decision -> at most one accepted.
- Audit sink unavailable -> fail closed; no proposal or persistence.
- Approval for source review cannot authorize a learning event or data commit.
- Successful review records the verified principal and exact reviewed hashes, not a user-supplied display name.

## SQLite / concurrency boundary

The pilot now has a narrow process-level LangGraph check: two independent processes, each with its own SQLite saver, concurrently write distinct thread IDs into one database; a fresh saver then reads both states. CI run `46807282344` passed 21/21 tests on Windows and Ubuntu. This does not establish same-thread concurrent update semantics, high-contention behavior, backup/restore, multi-host durability or production suitability. Production acceptance still requires deployment-target-specific testing of the intended topology, including backup/restore and operational recovery.

## Release decision

**Not production-ready.** Do not connect real sources, Notion, Topic State, Event Log, the question bank, or Cloudflare writes to this pilot until the identity, authorization, replay, audit, concurrency, and operational gates above are implemented and independently tested. No Worker deployment or learner-data migration is part of this document.
