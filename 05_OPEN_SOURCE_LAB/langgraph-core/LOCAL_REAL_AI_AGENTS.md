# SÁCH TRỜI — Local Real AI Agents (experimental)

This adds an opt-in local inference worker, not a hosted or always-on agent service. The existing LangGraph learner workflow remains separate and unchanged.

## Hardware decision

For the reported laptop (8 GB system RAM; GPU unknown), prefer the already-installed **qwen3:4b-lite** if it appears in `ollama list`; do not download another model just for this pilot. Qwen3 supports tool calling, but this exact local variant must still pass the real smoke test. The worker defaults to a 2K context to reduce memory pressure; run one model/worker at a time. Avoid 8B+ until RAM/VRAM and performance are measured. If qwen3:4b-lite is not installed, choose whether to download qwen3:4b only after checking available disk space.

Ollama local execution is free; model storage and electricity are local resource costs. Review the model card/license before redistribution or commercial use.

## Windows setup

1. Install Ollama from its official website and leave its local service running.
2. Open PowerShell in this folder.
3. Verify the model already installed on this laptop. This should show qwen3:4b-lite; no new download is required:

```powershell
ollama list
ollama show qwen3:4b-lite
```

If the model is not present, stop here rather than pulling another model automatically. Exit interactive chat with /bye if you opened a session with `ollama run`.

4. Run the tests (the runtime uses Python standard-library modules; no paid API or extra package):

```powershell
python -m unittest -v test_local_agent_runtime.py
```

## Queue a safe task

The queue defaults to %USERPROFILE%\.sach-troi\agents.sqlite3. Do not put secrets, patient information, private learner records, or source PDFs in task payloads.

```powershell
python local_agent_runtime.py enqueue --role repository_auditor --payload '{ "goal": "Review the LangGraph pilot for missing tests and security boundaries", "files": ["README.md", "runtime.py", "app_bridge_server.py"] }'
python local_agent_runtime.py status
python local_agent_runtime.py worker --workspace "C:\path\to\my-personal-learning-system" --role repository_auditor --model qwen3:4b-lite --num-ctx 2048 --once
python local_agent_runtime.py status
```

Use --once for a single task. The qwen3:4b-lite command above uses 2048 context to match the current low-memory laptop setup. Omit --once to poll continuously; stop with Ctrl+C. QA tasks use --role qa_reviewer. Both roles share one local model; this is a two-specialist pilot, not eight independent model instances.

## Safety and limits

- Ollama endpoint is hard-coded to 127.0.0.1:11434; no cloud fallback.
- SQLite queue supports atomic claims, owner-bound unexpired leases, heartbeat/complete/fail fencing, expired-lease recovery, bounded retries and persistent results. A worker whose lease expires cannot heartbeat or commit/fail a task, even before another worker reclaims it.
- Repository access is read-only: one UTF-8 file per tool call, maximum 48 KB. Common credential directories/files (including GitHub CLI and Google Cloud local auth folders), generated/vendor folders, parent traversal and any symlink component are denied. This is a path-based denylist, not a guarantee that arbitrary repository text contains no secrets.
- No shell, arbitrary HTTP, Git write, PR creation, merge, deployment, Worker/Notion access or learner-data write is available.
- Task payloads are untrusted input and cannot override the specialist role.
- Reports are proposals, not trusted reviews; independent human review and CI remain mandatory.
- Not connected to GitHub issue intake, LangGraph learning graph, deployed UI, iPhone or background service. No model was downloaded and no inference was run in this repository change.
- Do not feed medical source material or identifiable learner/patient data to this experimental code until separate privacy and clinical validation.

## Acceptance checks

Unit tests cover task claim/ownership, heartbeat, expiry, retry limits, read-only path boundaries, worker handoff, Ollama model/context request construction and context bounds. CI must run these tests on Windows and Ubuntu. A real local inference smoke test still needs to be run on the owner's laptop after Ollama and the model are installed.
