# SÁCH TRỜI — LangGraph learning-core pilot

**Status: draft laptop-local app bridge in PR #195; not merged or deployed.**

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

## Local OCR artifact handoff

When the Windows OCR agent is explicitly configured to retain successful jobs under
`%LOCALAPPDATA%\\SACH_TROI\\SourceArtifacts` (the opt-in `--artifact-dir`
setting documented by PR #197), the laptop launcher now scans that one directory
before starting the bridge. Each valid `langgraph-import.json` is packaged into
`%LOCALAPPDATA%\\SACH_TROI\\LangGraph\\approved-source-bundles` using the
existing hash/provenance-validating packager.

- Import is local-only and create-only; an existing bundle is never overwritten.
- Only the documented artifact root is scanned; arbitrary folders/drives are not searched.
- Imported bundles remain `PENDING_HUMAN` with an unsigned `PENDING_REVIEW` attestation.
- The launcher never approves, signs, publishes, generates medical questions, or writes learner progress.
- A missing artifact directory is normal and produces an empty source list.
- A rejected handoff is reported and stops startup for review rather than silently ignoring it.

To test the importer with synthetic fixtures only:

```powershell
python -m pytest test_import_source_artifacts.py test_package_source_bundle.py
```

## Run locally

Python 3.14 is preferred when installed; Python 3.12 remains a supported fallback.

```bash
python -m pip install -r requirements.txt
python -m pytest -q
```

The tests use synthetic identifiers, an explicitly test-only source verifier, and Pydantic AI TestModel. They make no
network calls and do not need API keys.

## Workflow contract

1. Validate the request and source evidence using a mandatory trusted server-side verifier.
2. Block any source that is PENDING_HUMAN, REJECTED, unverifiable, or lacks the verifier.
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

- The graph now requires an injected `source_attestation_verifier` and fails
  closed if it is absent, raises, or returns anything other than literal `True`.
  CI/sandbox verifiers accept only synthetic fixtures. They are not production
  identity providers. The Source Engine JSON attestation's reviewer field is
  self-asserted text; a production verifier must validate a server-authenticated
  reviewer capability and bind it to source version + canonical unit hashes.
- Connect FSRS recommendations to an explicit review input; the graph attaches
  the recommendation only after human approval and never persists it.
- Extend tutor tests to cover hidden answer keys, competency retests and hint
  quality; the current adapter enforces turn count and reveal threshold only.
- Add observability only after a privacy-safe redaction test.
- A local SQLite checkpoint regression now closes the database, opens a fresh saver and graph, and resumes the same paused approval. The latest Windows and Ubuntu CI run passed 18/18 tests on each OS. This demonstrates local single-host close/reopen recovery only; it does not prove multi-process concurrency, backup/restore, multi-host durability, production operations or mobile sync.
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


## Reviewer identity and checkpoint safety gates

The loopback sandbox is **not authenticated reviewer approval**: Host/Origin checks do not identify a person, and the source-attestation `reviewer` field is self-asserted. See [REVIEWER_AUTHENTICATION_GATE.md](REVIEWER_AUTHENTICATION_GATE.md) for the required server-verified identity, scoped role, request-hash binding, freshness, replay protection, audit trail and fail-closed contract. Until those controls exist, keep real-source approval and all production writes disabled.

The process-level SQLite tests exercise lock contention, crash recovery and two independent LangGraph checkpoint writers using distinct thread IDs. This is narrow local evidence only; it does not prove same-thread concurrent updates, high-contention behavior, backup/restore, multi-host durability, Cloudflare Durable Object behavior, Notion consistency or production suitability.

## Learner-facing app bridge — laptop-local integration

The feature branch `feat/langgraph-real-app-bridge-20261202` adds a real browser-to-LangGraph bridge for the existing `03_KNOWLEDGE_GRAPH/universe.html` app.

- The app adds **LangGraph · Laptop** to the toolbar. It calls only `http://127.0.0.1:8766`; the Python service refuses non-loopback binding and accepts browser requests only from the configured GitHub Pages origin.
- `GET /api/learner/context` validates the current owner session by reading the exact topic from the existing Worker and returns only the strict allowlisted progress context. No complete Notion payload is passed to the graph.
- `POST /api/learning/request` requires a source bundle with sidecar, units and a separate human attestation. The attestation must carry a local HMAC signature bound to decision, source ID/version hash, unit hash, reviewer and review time. Source units and fingerprints are revalidated at the graph boundary.
- LangGraph runs with SQLite checkpoints. The plan provider is deterministic and offline; no paid API, hosted model or external inference is called.
- The app pauses for explicit owner approval. Approval creates only a `PROPOSED_NOT_WRITTEN` proposal. There is no route or adapter to write Topic State, Event Log, mastery, brightness, forget counts, question bank or Notion.
- The service never logs request headers or bearer tokens. The signed Worker session is sent from the app to loopback only, then used for authenticated read-only Worker GET calls.

### Local setup (Windows laptop)

From `05_OPEN_SOURCE_LAB/langgraph-core` after Python 3.12 and the pinned requirements are installed:

```powershell
python -m pip install -r requirements.txt
$env:SACH_TROI_REVIEWER_HMAC_KEY = "<generate and keep a private random key of at least 32 bytes>"
$env:SACH_TROI_SOURCE_BUNDLE_DIR = "$PWD\\approved-source-bundles"
python app_bridge_server.py
```

Keep the terminal running, open SÁCH TRỜI on that same laptop, sign in to Cloud, open a topic and select **LangGraph · Laptop**. On iPhone the address `127.0.0.1` refers to the iPhone itself, so this local bridge is intentionally laptop-only; the existing iPhone learning/sync flow remains unchanged.

### Preparing a source bundle — now automated

After running the existing Source Engine locally, package its outputs into the configured bundle folder. The packager verifies the original PDF/image SHA-256 against the manifest, checks every unit's source ID/version and evidence locator, rejects duplicate unit IDs, and refuses to overwrite an existing bundle.

```powershell
python package_source_bundle.py --manifest "C:\path\to\source-manifest.json" --units "C:\path\to\source-units.jsonl" --source "C:\path\to\original.pdf" --out-dir ".\approved-source-bundles" --bundle-id "SRC-EXAMPLE-01"
```

The command creates:
- `<id>.sidecar.json` with `approval_status: PENDING_HUMAN`
- `<id>.units.jsonl` with the validated Source Engine units
- `<id>.attestation.json` with `decision: PENDING_REVIEW` and no signature

**The packager does not approve or sign anything.** Inspect the original source and the extracted units/locators yourself. Only after review, edit the attestation: set `decision` to `APPROVED`, fill your reviewer identity and review timestamp, and keep all three hashes unchanged. Then sign it locally:

```powershell
python sign_source_attestation.py .\approved-source-bundles\<id>.attestation.json
```

The signing key is local and must never be committed, sent in chat or placed in the browser. A signature proves possession of the local key, not independent clinical validation. OCR status such as `Tam trich xuat` is not sufficient evidence for medical teaching.

### Current integration limits

- This is a laptop-local bridge, not a public or always-on service. It does not make Python/LangGraph run inside Cloudflare Workers or GitHub Pages.
- The graph currently orchestrates a typed learning-plan proposal; it does not generate the actual medical MCQ content. The plan must be followed by the existing tutor/question workflow and clinical source checks.
- Approval remains proposal-only. No production learning write, Worker deployment, Notion mutation or secret change is included.
- The HMAC reviewer key is a local single-owner attestation control, not a multi-user identity provider. Multi-user reviewer roles and mobile access need a separately reviewed service-hosting/auth design.


### One-click Windows laptop launcher

For the local bridge only, extract the complete source ZIP for this PR branch and open
`05_OPEN_SOURCE_LAB/langgraph-core`. Double-click
`START-SACH-TROI-LANGGRAPH.bat` (it invokes the companion PowerShell script with a process-scoped execution-policy bypass). The launcher:

- Requires Python 3.11+ and internet access for the first dependency install. The Windows launcher prefers Python 3.12, then Python 3.14, 3.13 or 3.11; it falls back to a suitable `python` command. If virtual-environment creation fails, it prints the interpreter and `ensurepip` diagnostics.
- Creates an isolated `.venv` beside the source code and installs only the pinned free requirements.
- Creates a 256-bit local HMAC key under `%LOCALAPPDATA%\SACH_TROI\LangGraph` and restricts its Windows file ACL.
- Keeps the SQLite checkpoint database and source-bundle folder under that same private local-data directory.
- Starts only `127.0.0.1:8766`; keep the PowerShell window open and press Ctrl+C to stop.

Open `http://127.0.0.1:8766/api/health` on the same laptop to confirm the local process is responding. A healthy response reports `LOCAL_LAPTOP`, `model_calls: false`, and `learner_data_writes: false`. This confirms only the local server health; it does not prove that the browser app, Worker session, or a reviewed source bundle is connected.

The launcher does not clone or merge branches, deploy Cloudflare, create R2, call paid APIs, or write learning records. The browser button is available only after the application branch is reviewed and integrated into the deployed app. This launcher does not make the still-draft PR live on GitHub Pages.
