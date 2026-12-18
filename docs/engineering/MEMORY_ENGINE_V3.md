# Memory Engine V3 — candidate, not enabled

Task-ID: ST-P1-LEARNING-001 / #221. Accountable: @t7kpmjbbnp-byte.
Base: 7be5bb12a7a1529c896395edfe39dd0b49bdef52.
Scope: sync-worker source and synthetic unit tests; this engineering document.
Authorization: branch and review only; no main merge, deploy, schema, secrets, or production records.
Lifecycle: verifying in isolated environment; production integration awaiting separate approval.

## Patch and invariants
- Existing snapshot and event endpoints preserve nested appRecord.fsrs and legacy top-level fsrs byte-equivalent as JSON values. Reject creation, changes, omission, and invalid stored payload with 409, including event reconciliation. Existing clients without FSRS are unchanged. Legacy clients with a stale/missing FSRS field must refresh rather than overwrite. No migration. Existing event type and mastery rules are unchanged.
- This patch does not enable a review write endpoint. The independent candidate domain API is not imported into Worker routing. No configuration flag can turn it on.
- Intended authoritative projection: existing Notion Topic State payload.appRecord.fsrs, version 1, algorithm FSRS-6, stable card map. Do not duplicate real source content or logs. Existing Event Log is the proposed append-only journal. No new database or select option is created.
- A review is independent from mastery, light level, forget counter and existing history. The candidate only changes revision and the chosen FSRS card. It cannot modify arbitrary state supplied by an AI.

## API proposal (not registered)
POST /v1/reviews/prepare and POST /v1/reviews/commit. Input exactly:
```json
{"reviewId":"review-001","topicId":"topic-001","cardId":"card-001","baseRevision":4,"reviewedAt":"2026-12-18T07:00:00.000Z","rating":3,"evidenceId":"verified-answer-001"}
```
No arbitrary payload, scheduler output, mastery or JWT fields. Prepare uses read scope and returns PROPOSAL_ONLY; commit is separately authorized for exact subject, topic, immutable input/approval. A production evidence resolver checks canonical source, question/zone mapping, confirmed key, actual independent retrieval, and rating. No guessing or assisted answer treated as independent. Use the existing upstream FSRS adapter as the reference; independent server-side pinned implementation and parity test still required. Test output uses a synthetic upstream FSRS-6 card, not a scheduler implementation in JS. Validate UTC timestamp, rating, exact fields and card state. A separate receipt lookup is a future scoped read.

The candidate is a dependency-injected domain service, not an HTTP or auth implementation. Its trusted executor must enforce schema including duplicate JSON keys, identity, scoped authorization, signed immutable approval and atomic consumption, bounded retry, a global coordinator across ALL existing writers, unique event lookup, durable pending intent, compare-and-set, and independent readback. Tests inject a mock, not Notion/Cloudflare production. Any ambiguous append status without a visible event blocks further writes for manual reconciliation. Same ID/different input or subject rejects; exact retry recovers after interrupted journal or snapshot write; newer revision or mismatched state is not proof of application. Prepare never mutates state.

Production journal mapping is deliberately unresolved: existing Event Log type select describes learning/mastery events, not FSRS review. Do not mislabel an event or introduce/select a new option without decision. Investigate whether omission of optional select is compatible with every existing consumer; otherwise ask before schema changes. The mock uses a distinct kind=fsrs_review, not a real Notion select. It retains full before/after witnesses to test exact recovery; production implementation must use compact deltas and deterministic projection witnesses to avoid duplicating snapshots, while preserving history. Validate actual combined property size; candidate limits snapshot payload to 150000 characters (existing Worker limit: 162000). Existing card initialization/migration, due listing, source mapping, long-history retrieval and receipt API are not delivered here.

## MCP security research
OpenAI requires OAuth protected-resource discovery, authorization-code + PKCE S256, exact redirect URI, resource audience, scopes, and issuer/expiry checks. Current owner JWT is broad and must never be supplied to ChatGPT. Separate memory:read and review:write; review write also requires proof of evidence and narrowly scoped approval, no generic state write tool.
- https://developers.openai.com/plugins/build/auth
- https://developers.cloudflare.com/changelog/post/2026-10-01-workers-oauth-provider-1x/
- https://github.com/cloudflare/workers-oauth-provider
Cloudflare OAuth provider v1 supports split authorization/resource roles and MCP CIMD but still documents OAUTH_KV for the authorization server. No documented drop-in Durable Object replacement verified. Using external OAuth issuer is possible in principle but no existing compatible issuer is confirmed, and no new service/storage is approved. Do not implement a custom OAuth server or reuse an owner token; investigate an already configured issuer, or obtain specific approval for any required architectural change. OAuth cannot be declared connected. No private keys, session tokens or personal learning content in tests.

## Acceptance and rollback
Run `cd sync-worker && node --test` using exact base files plus patch. Verify regression, protected namespace, old client safe failure, no exposed candidate route, evidence/scope denial, replay/conflict, recovery, transaction readback, and capacity. Before any activation: production journal mapping approved; deterministic FSRS parity including Again/Hard/Good/Easy; approved migration and card initialization; durable coordinator integration and conflict testing; signed-approval/replay gate; OAuth interoperability, revocation and least privilege; snapshot backup/recovery in isolated environment; real iPhone/laptop legacy behavior; exact read-only live handshake separately authorized. No production write until all release gates and separate approval. Revert branch patch before merge if rejected; no production rollback is necessary.

Local test evidence (Node 24.24.0): 140/140 original tests on base; 156/156 tests on patched copy (16 new). Includes all existing sync-worker test files, not whole-repository CI. Synthetic fixtures only. No dependency install or production network request from tests.

## V3.1 offline integration
Run node scripts/check-memory-fsrs.mjs from sync-worker with Python and the existing lab pin fsrs==6.3.4 available. PYTHON selects the interpreter. The harness calls the actual lab adapter, checks first due dates for all four ratings, interrupts after append, restores in a fresh Node process and repeats the request before another review. Synthetic state crosses processes via stdin only. All four scenarios passed locally. This harness requires Python and cannot run as a Workers subprocess. No live scheduler has been registered.

The separate review-delta codec proposes a compact Event Log Payload JSON representation. It includes one updated card and SHA-256 witnesses for the two projections. It rejects unrelated projection mutations. It requires a trusted journal and stable normalized state, since a checksum alone cannot establish authenticity. It has no Notion binding. Existing select semantics remain unresolved. Local Node suite passed 157/157 including compact replay and corruption checks.

Cloudflare Access Managed OAuth is another candidate if an existing same-account Zero Trust organization and compatible MCP application are available. Verify account eligibility, hostname, redirect and PKCE interoperability, JWT signature, issuer, audience, expiry and resource-level authorization before read-only testing. Block alternate direct origins. No account settings changed. See https://developers.cloudflare.com/cloudflare-one/access-controls/applications/http-apps/managed-oauth/
