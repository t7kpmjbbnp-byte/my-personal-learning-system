# Agent orchestration benchmark (synthetic only)

This is an isolated engineering experiment, not an application integration.

## Compared paths
1. Python baseline: deterministic routing, schema check, and simulated approval.
2. Pydantic AI: structured output using its deterministic TestModel.
3. LangGraph: explicit state graph, in-memory checkpoint, interrupt, and resume.
4. LangGraph + Pydantic AI: typed plan inside the graph, followed by approval/resume.

## Reproducibility
- Python 3.12 on Ubuntu and Windows runners.
- Pinned langgraph==1.2.24 and pydantic-ai==2.77.0.
- Five iterations per path; JSON reports median/min/max time and correctness.
- CI uploads a report artifact per operating system.
- No provider credentials, API calls, real model inference, private files, medical source documents, patient data, learner records, Notion, Dropbox, or Worker.

## Limitations
TestModel validates framework wiring and typed-output behavior without inference cost. It does not measure real-model quality, token usage, production latency, or actual LLM reasoning. Timings include framework invocation and in-memory checkpoint overhead, not package installation.

## Adoption gate
Do not integrate just because the tests pass. Require correctness on both OSes, concrete pause/resume or typed-output benefit over Python baseline, acceptable dependency/cold-start footprint, license/security/data-flow review, and a separate human-reviewed integration PR with rollback. If Python is sufficient, keep the frameworks out; if one is enough, prefer one dependency over a combined stack.


Latest run note: the combined-path assertion is under diagnostic rerun; do not treat the initial failure as a final framework verdict.
