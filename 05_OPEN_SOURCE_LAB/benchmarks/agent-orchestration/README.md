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
- Each path has only five iterations. Treat timing as a smoke-test signal, not a stable performance estimate.

## Results: PR #166 and PR #167

All five paths passed on both Windows and Ubuntu. Median latency (p50, ms):

| Path | Ubuntu | Windows |
|---|---:|---:|
| Python baseline | 0.004 | 0.006 |
| Pydantic AI TestModel | 3.373 | 5.070 |
| LangGraph in-memory approval checkpoint | 2.852 | 4.358 |
| LangGraph + Pydantic AI | 6.335 | 9.510 |
| LangGraph + SQLite close/reopen/resume | 8.737 | 127.955 |

The SQLite restart/resume path passed correctness checks on both platforms, but its Windows p50 was materially higher in this small run. This needs repeated measurement before drawing a performance conclusion. The Python baseline remains fastest for simple deterministic work. The framework paths demonstrate orchestration/checkpoint mechanics only; TestModel does not perform real inference.

## SÁCH TRỜI adoption decision

**Do not add LangGraph, Pydantic AI, or SQLite checkpointing to the learner-facing app at this stage.** The current benchmark does not demonstrate a production use case that justifies a Python runtime or added dependencies in the browser-first app with Cloudflare Worker/Notion sync. Keep the harness as an engineering evaluation tool. Reconsider only if a separately scoped server-side agent workflow needs durable human approval and restart/resume, and then benchmark that real workflow with realistic persistence, concurrency, security, resource use, and rollback tests.

## Adoption gate
Do not integrate just because tests pass. Require correctness on both OSes, demonstrated restart/resume value, acceptable dependency/cold-start footprint, license/security/data-flow review, and a separate human-reviewed integration PR with rollback. If Python is sufficient, keep frameworks out; if one is enough, prefer one dependency over a combined stack.
