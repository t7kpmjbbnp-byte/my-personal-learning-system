# SÁCH TRỜI LangGraph UI sandbox

This is a deliberately isolated local demonstration. It is not the SÁCH TRỜI
learner app and is not deployed to GitHub Pages.

## Run on Windows

From the repository root, open PowerShell:

```powershell
py -3.12 -m venv .venv-sach-troi
.\.venv-sach-troi\Scripts\Activate.ps1
python -m pip install -r 05_OPEN_SOURCE_LAB/langgraph-core/requirements.txt
Set-Location 05_OPEN_SOURCE_LAB/langgraph-core
python sandbox_server.py
```

Open http://127.0.0.1:8765 in the same computer's browser. Stop with Ctrl+C.

## Run on macOS / Linux

```bash
python3.12 -m venv .venv-sach-troi
. .venv-sach-troi/bin/activate
python -m pip install -r 05_OPEN_SOURCE_LAB/langgraph-core/requirements.txt
cd 05_OPEN_SOURCE_LAB/langgraph-core
python sandbox_server.py
```

Open http://127.0.0.1:8765 in the same computer's browser. Stop with Ctrl+C.

## Scenarios

1. Submit a synthetic topic and objective.
2. Inspect the Pydantic AI typed plan and initial Socratic Tutor turn.
3. Approve: LangGraph resumes and returns a proposal marked `NOT_WRITTEN`.
4. Restart and reject: LangGraph returns `REJECTED_BY_HUMAN` with no proposal.
5. A duplicate approval is rejected.

## Isolation and limitations

- The server binds only to loopback (127.0.0.1); it refuses public interfaces.
- Host validation rejects non-loopback/DNS-rebinding hostnames; browser Origin must match the local origin. No CORS is enabled.
- Request bodies are size-limited, require JSON, reject transfer-encoding, and incomplete bodies are rejected.
- Transient graph-resume failures restore the pending approval state so the local operator can retry.
- The planner uses Pydantic AI's deterministic offline `TestModel`, not a live AI model.
- The source evidence is synthetic and clearly labelled as non-real.
- The graph requires an injected source-attestation verifier; this sandbox injects a test-only verifier that accepts only its exact fixed synthetic source reference and locator. It is not a production reviewer identity or authorization mechanism.
- In-memory checkpointing and sessions disappear when the server stops.
- No connection exists to the real SÁCH TRỜI app, Topic State, Event Log, Notion,
  Dropbox, question bank, Cloudflare Worker, browser localStorage or GitHub Pages.
- This demo must not be used for real learning records or real source approvals.
- To test from an iPhone, the laptop would need to expose the server over a LAN;
  that is intentionally disabled in this safe default. Do not change the bind
  address to 0.0.0.0 for real learner data.
