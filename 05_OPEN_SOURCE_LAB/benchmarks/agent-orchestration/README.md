# Agent orchestration benchmark (synthetic only)

This is an isolated engineering experiment, not an application integration.

## Compared paths
1. Python baseline: deterministic routing, schema check, and simulated approval.
2. Pydantic AI: structured output using its deterministic TestModel.
3. LangGraph: explicit state graph, in-memory checkpoint, interrupt, and resume.
4. LangGraph + Pydantic AI: typed plan inside the graph, followed by approval/resume.
5. LangGraph + SQLite: pause, close the checkpoint database, reopen it in a new saver/session, then resume the same synthetic thread.

## Reproducibility
- Python 3.12 on Ubuntu and Windows runners.
- Pinned langgraph==1.2.24, pydantic-ai==2.77.0, and langgraph-checkpoint-sqlite==3.1.3.
- Five iterations per path; JSON reports median/min/max time and correctness.
- CI uploads a report artifact per operating system.
- SQLite checkpoint database is temporary synthetic test data and is deleted after the run.
- No provider credentials, API calls, real model inference, private files, medical source documents, patient data, learner records, Notion, Dropbox, or Worker.

## Security and limitations
- The benchmark sets LANGGRAPH_STRICT_MSGPACK=true for the SQLite checkpoint path.
- SQLite saver is tested only for local/lightweight persistence. This does not establish multi-process concurrency, backup/restore, production durability, or mobile sync suitability.
- TestModel validates framework wiring and typed-output behavior without inference cost. It does not measure real-model quality, token usage, production latency, or actual LLM reasoning.
- Timings include framework invocation and checkpoint overhead, not package installation.

## Initial benchmark result (PR #166)
All four original paths passed on Windows and Ubuntu. Median timings (ms): Python 0.004 on both; Pydantic AI 4.215 Windows / 3.933 Ubuntu; LangGraph in-memory 3.762 / 2.494; combined 8.719 / 6.173. The baseline is fastest. LangGraph's possible value is durable pause/resume, not raw speed.

## Adoption gate
Do not integrate just because tests pass. Require correctness on both OSes, demonstrated restart/resume value, acceptable dependency/cold-start footprint, license/security/data-flow review, and a separate human-reviewed integration PR with rollback. If Python is sufficient, keep frameworks out; if one is enough, prefer one dependency over a combined stack.
