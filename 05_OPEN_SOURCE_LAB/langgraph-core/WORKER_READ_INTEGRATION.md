# LangGraph ↔ SÁCH TRỜI Worker: read-only integration

## Implemented boundary

worker_read_adapter.py is a Python read-only client for the existing authenticated Cloudflare Worker:

- Calls only GET /v1/states and follows hasMore / nextCursor pagination.
- Sends an owner-issued signed session in the Authorization header; it never asks for or stores the owner password.
- Requires HTTPS except for explicit localhost development endpoints.
- Rejects malformed pages, missing/repeated cursors, duplicate topic IDs, invalid revisions, invalid mastery values, and invalid/missing complete app-record payloads.
- Preserves the complete payload.appRecord as opaque data for local application logic.
- Exposes a separate learning_context() containing only stable topic metadata and progress counters. The full record is deliberately not copied into a model prompt.
- Has no POST, PATCH, DELETE, Notion, or direct database method.

## Local configuration

Set these environment variables on the trusted machine that runs the Python service:

- SACH_TROI_WORKER_URL: defaults to the current SÁCH TRỜI Worker URL.
- SACH_TROI_WORKER_SESSION: an owner-issued signed session token. Treat it as a password: never commit it, paste it into chat, put it in a URL, or print it in logs.

Example PowerShell:

    $env:SACH_TROI_WORKER_SESSION = "<paste locally; do not share>"
    python -c "from worker_read_adapter import WorkerReadClient; c=WorkerReadClient.from_environment(); print([(x.topic_id, x.title, x.light_level) for x in c.list_topic_snapshots()])"

The adapter does not perform login. The owner signs in through the existing app and supplies the signed session locally through a secure environment mechanism. Do not copy a token from browser storage into source code or a repository secret.

## Use in a learning request

The caller may load a topic snapshot and use snapshot.learning_context() as a minimal context object. Source evidence must still be independently supplied through the existing Source Engine attestation path; a topic snapshot is not a teaching source and does not authorize OCR content.

The current planner remains the offline Pydantic AI TestModel in CI. This integration does not activate a live model, expose a public Python server, or connect the browser app directly to Python.

## Safety and release boundary

- Read-only only; no learning history, Topic State, Event Log, question-bank, mastery, brightness, forget-count, or review schedule writes.
- No Worker deployment, Notion schema change, secret change, or production-data migration.
- GitHub Actions tests use injected synthetic responses and make no network calls.
- Before any learner-facing runtime connection, separately implement authenticated local-service access, durable checkpointing, source-content retrieval with provenance, and explicit user consent for any model processing.
- Before any write path, use the Worker as the only persistence boundary, add idempotency/audit tests, and obtain a separate explicit approval.
