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

- Add a source adapter that reads the existing Source Engine bridge report and
  preserves exact source/page anchors.
- Add a separate FSRS adapter using synthetic review history, returning only a
  due-date recommendation.
- Add a tutor adapter that enforces the existing Socratic Tutor and assessment
  contracts, with hidden answer-key handling.
- Add observability only after a privacy-safe redaction test.
- Benchmark SQLite or another durable checkpoint backend for the actual
  server-side deployment target; in-memory checkpoints are CI/test only.
- Keep browser app, Cloudflare Worker, Notion schema and learning-history
  authority unchanged until a separately reviewed integration PR.
