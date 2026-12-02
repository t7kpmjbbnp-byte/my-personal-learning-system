# SÁCH TRỜI — Local Real AI Agents (experimental)

This adds an opt-in local inference worker, not a hosted or always-on agent service. The existing LangGraph learner workflow remains separate and unchanged.

## Hardware decision

For the reported laptop (8 GB system RAM; GPU unknown), start with **Ollama qwen3:4b**. The official Ollama library lists this variant at about 2.5 GB and marks Qwen3 as supporting tools. It is a practical first CPU-capable model, not a promise of fast inference. Keep context at 4K and run one model/worker at a time. Avoid 8B+ until RAM/VRAM and performance are measured.

Ollama local execution is free; model storage and electricity are local resource costs. Review the model card/license before redistribution or commercial use.

## Windows setup

1. Install Ollama from its official website and leave its local service running.
2. Open PowerShell in this folder.
3. Pull the selected model (about 2.5 GB download):

```powershell
ollama pull qwen3:4b
ollama run qwen3:4b
```

Exit interactive chat with /bye. Verify with:

```powershell
ollama list
```

4. Run the tests (the runtime uses Python standard-library modules; no paid API or extra package):

```powershell
python -m unittest -v test_local_agent_runtime.py
```

## Queue a safe task

The queue defaults to %USERPROFILE%\.sach-troi\agents.sqlite3. Do not put secrets, patient information, private learner records, or source PDFs in task payloads.

```powershell
python local_agent_runtime.py enqueue --role repository_auditor --payload '{ "goal": "Review the LangGraph pilot for missing tests and security boundaries", "files": ["README.md", "runtime.py", "app_bridge_server.py"] }'
python local_agent_runtime.py status
python local_agent_runtime.py worker --workspace "C:\path\to\my-personal-learning-system" --role repository_auditor --once
python local_agent_runtime.py status
```

Use --once for a single task. Omit --once to poll continuously; stop with Ctrl+C. QA tasks use --role qa_reviewer. Both roles share one local model; this is a two-specialist pilot, not eight independent model instances.

## Safety and limits

- Ollama endpoint is hard-coded to 127.0.0.1:11434; no cloud fallback.
- SQLite queue supports atomic claims, owner-bound leases, heartbeats, expired-lease recovery, bounded retries and persistent results.
- Repository access is read-only: one UTF-8 file per tool call, maximum 48 KB. Secret-like files, generated/vendor folders, traversal and symlink escapes are denied.
- No shell, arbitrary HTTP, Git write, PR creation, merge, deployment, Worker/Notion access or learner-data write is available.
- Task payloads are untrusted input and cannot override the specialist role.
- Reports are proposals, not trusted reviews; independent human review and CI remain mandatory.
- Not connected to GitHub issue intake, LangGraph learning graph, deployed UI, iPhone or background service. No model was downloaded and no inference was run in this repository change.
- Do not feed medical source material or identifiable learner/patient data to this experimental code until separate privacy and clinical validation.

## Acceptance checks

Unit tests cover task claim/ownership, heartbeat, expiry, retry limits, read-only path boundaries and worker handoff. CI must run these tests on Windows and Ubuntu. A real local inference smoke test still needs to be run on the owner's laptop after Ollama and the model are installed.
