# SÁCH TRỜI — LangGraph learning-core pilot

**Status: isolated engineering pilot; not connected to the learner-facing app.**

## Why LangGraph is the coordinator

LangGraph owns the explicit workflow state, source gate, checkpoint, interrupt,
human approval and resume path. It is the single coordinator; specialist
frameworks do not create competing orchestration graphs.

## Core responsibilities

| Core | Role in this pilot | Boundary |
|---|---|---|
| LangGraph | Workflow coordinator, state, checkpoint, pause/resume and approval | Does not own canonical learner records |
| Pydantic AI | Typed specialist plan; TestModel is used for offline CI only | No live inference in CI; production model/provider is not configured |
| Socratic Tutor adapter | Enforces one MCQ per turn, hint-first, explanation after 3 failed attempts | Does not award mastery; competency evidence still requires independent checks |
| FSRS 6.3.4 | Calculates next-review recommendations from review ratings | Emits proposal-only card state; cannot change mastery, brightness, forget counts or Event Log |
| Source Engine adapter | Verifies source/unit hashes and explicit human approval attestation before evidence enters the graph | Bridge sidecar is always PENDING_HUMAN; no automatic approval or publishing |
| Pydantic | Validate request, plan and source evidence contracts | Invalid or ungrounded source refs are rejected |
| Source Engine / review bridge | Supplies source IDs, page locators and review status | Only APPROVED evidence can enter the planner |
| Socratic Tutor skill | Governs one-question-per-turn, hints, delayed explanation and competency evidence | The workflow must not override pedagogy rules |
| FSRS | Future review-date recommendation adapter | Must not write mastery, brightness, forget counts or learning history |
| OpenAI Agents SDK / CrewAI / Microsoft Agent Framework | Alternative specialist runtimes | Not stacked into this graph; retain as candidates until a concrete task proves added value |
| Langfuse / Phoenix | Optional run tracing/evaluation | Not enabled; never log private sources, patient data or learner records |

## Run locally

Python 3.12 recommended.

```bash
python -m pip install -r requirements.txt
python -m pytest -q
```

The tests use synthetic identifiers and Pydantic AI TestModel. They make no
network calls and do not need API keys.

## Workflow contract

1. Validate the request and source evidence.
2. Block any source that is PENDING_HUMAN or REJECTED.
3. Ask Pydantic AI for a typed plan; verify every source reference belongs to
   the approved request.
4. Apply the Socratic Tutor contract: one MCQ per turn, hints before answers, and direct explanation after three failed attempts.
5. Optionally calculate an FSRS due-date proposal from an explicit review input; it is not a mastery or forget-count update.
6. Pause using a LangGraph interrupt for explicit human review.
7. If rejected, stop with no proposal.
8. If approved, create an append-only event proposal marked NOT_WRITTEN.

**Important:** even approval in this pilot does not write Topic State, Event Log,
Notion, question-bank records, Dropbox, local browser state or Cloudflare.
A separate authorized persistence adapter and read-back verification are
required before any real learner-data mutation.

## Next integration gates

- Connect the Source Engine review bridge to the graph using a separate human
  attestation that matches the original source hash and canonical unit hash.
  The attestation's reviewer field is currently self-asserted text, not a
  cryptographically authenticated identity; production review must add an
  authenticated approval channel.
- Connect FSRS recommendations to an explicit review input; the graph attaches
  the recommendation only after human approval and never persists it.
- Extend tutor tests to cover hidden answer keys, competency retests and hint
  quality; the current adapter enforces turn count and reveal threshold only.
- Treat the current sandbox approval endpoint as unauthenticated: loopback Host/Origin checks are not reviewer identity. Read [REVIEWER_AUTHENTICATION_GATE.md](REVIEWER_AUTHENTICATION_GATE.md) for the fail-closed identity, role, request-binding, replay, audit and concurrency requirements. Do not use the sandbox to approve real sources.
- Add observability only after a privacy-safe redaction test.
- SQLite checkpoint evidence has two distinct levels: close/reopen recovery of a paused graph, plus a narrow process-level LangGraph test in which two independent processes write distinct thread IDs to one SQLite database and a fresh saver reads both. CI run `46807972937` passed the current PR #179 test suite on Windows and Ubuntu. This does not establish same-thread concurrent updates, high-contention behavior, backup/restore, multi-host durability, production operations or mobile sync.
- Benchmark SQLite or another durable checkpoint backend against the actual
  server-side deployment target before selecting production storage; in-memory
  checkpoints remain CI/test-only and SQLite is not yet production-approved.
- Keep browser app, Cloudflare Worker, Notion schema and learning-history
  authority unchanged until a separately reviewed integration PR.


## Local UI sandbox

Run `python sandbox_server.py` from this directory after installing the pinned
requirements. Open `http://127.0.0.1:8765` on the same computer. The loopback-only
server uses synthetic evidence and Pydantic AI TestModel; approve/reject only
creates an in-memory NOT_WRITTEN proposal. See [SANDBOX.md](SANDBOX.md).
The sandbox is not deployed to GitHub Pages and has no real learner-data adapters.


## Integration boundary

Read [INTEGRATION_BOUNDARY.md](INTEGRATION_BOUNDARY.md) before proposing any
connection to the learner-facing app. The current Worker remains the only
authenticated Notion API boundary; LangGraph may return a proposal but cannot
write Topic State, Event Log, mastery, brightness, forgetting counts or history.
