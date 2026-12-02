# SÁCH TRỜI — Orchestration and repository capability matrix

**Updated:** 2026-12-02  
**Purpose:** preserve the distinct strengths of every evaluated repository; do not install overlapping frameworks merely to increase the tool count.  
**Scope:** engineering workflow orchestration and project governance. This is separate from the learner-facing browser app and its authoritative learning data.

## 1. What has already been tested

The existing synthetic benchmark at this directory compares five execution paths:

1. Plain Python deterministic routing + schema validation + simulated approval.
2. Pydantic AI with deterministic TestModel.
3. LangGraph with explicit state, in-memory checkpoint, interrupt and resume.
4. LangGraph + Pydantic AI typed plan inside the graph.
5. LangGraph + SQLite checkpoint, closing and reopening the database/session before resuming the same thread.

All five paths passed correctness checks on Windows and Ubuntu in PRs #166/#167; the result was recorded in merged PR #168. Five iterations per path only: timing is a smoke-test signal, not a stable performance benchmark.

| Path | Ubuntu p50 | Windows p50 | What it demonstrates |
|---|---:|---:|---|
| Python baseline | 0.004 ms | 0.006 ms | Simple deterministic workflow |
| Pydantic AI TestModel | 3.373 ms | 5.070 ms | Typed output validation |
| LangGraph in-memory approval | 2.852 ms | 4.358 ms | Explicit state graph + pause/resume |
| LangGraph + Pydantic AI | 6.335 ms | 9.510 ms | Typed specialist inside orchestrated flow |
| LangGraph + SQLite restart/resume | 8.737 ms | 127.955 ms | Checkpoint survives close/reopen on same local SQLite DB |

Limitations:
- No real model inference, provider calls, token usage, production concurrency or cloud deployment.
- SQLite test does not establish multi-process concurrency, backup/restore, production durability or mobile synchronization.
- TestModel validates framework wiring, not agent reasoning quality.
- Five samples are insufficient for robust latency conclusions; the Windows SQLite result needs more repeated runs if it becomes a real use case.

**Current decision:** keep the benchmark as an engineering tool. Do not add LangGraph, Pydantic AI or SQLite checkpointing to the learner-facing app until a separately scoped server-side workflow justifies it.

## 2. Repository capability map — no tool is discarded

| Repository / project | Distinct strength | Best SÁCH TRỜI role | Current status |
|---|---|---|---|
| [LangGraph](https://github.com/langchain-ai/langgraph) | Explicit state graph, deterministic + agentic nodes, checkpoints, interrupt, resume and durable workflow control | Primary orchestration candidate for long-running engineering tasks that need pause/review/recovery | **Tested** in the five-path synthetic benchmark; best fit for explicit workflow control |
| [Pydantic AI](https://github.com/pydantic/pydantic-ai) | Typed agent outputs, validation, dependency injection and deterministic test model | Specialist/tool adapter that returns validated plans, source metadata and structured reports | **Tested** standalone and combined with LangGraph; optional, not a second orchestrator |
| [OpenAI Agents SDK](https://github.com/openai/openai-agents-python) | Lightweight agent runtime, tools, handoffs, guardrails, sessions and tracing; deterministic ScriptedModel testing | Alternative runtime for delegated specialist work/MCP tools where handoffs and tracing matter more than explicit graph topology | **Not yet benchmarked** in this repository; next comparison candidate. Test utilities can exercise SDK-owned workflows without a live model/API |
| [CrewAI](https://github.com/crewAIInc/crewAI) | Role-based Crews plus event-driven Flows, routing, state and human feedback | Candidate for a genuinely collaborative multi-specialist research task where role delegation adds measurable value | **Not yet benchmarked**. Do not duplicate LangGraph until a concrete multi-agent use case exists; use offline stubs, not model-graded CLI tests |
| [Microsoft Agent Framework](https://github.com/microsoft/agent-framework) | Explicit workflow executors, sequential/concurrent/group-chat orchestration, request/response human approval and checkpoint resume | Alternative for Windows/.NET/Python-heavy automation and workflows integrated with Microsoft ecosystem | **Not yet benchmarked**. Worth a bounded synthetic test; verify package maturity, dependency footprint and Windows behavior |
| [OpenSpec](https://github.com/Fission-AI/OpenSpec) | Change proposals, specs, tasks and verification workflow | Engineering change governance and traceable implementation plans | Already represented in the repository; not an agent runtime |
| [GitHub Spec Kit](https://github.com/github/spec-kit) | Spec-driven development structure and quality gates | Requirements/acceptance criteria and implementation discipline | Already represented in the repository hybrid workflow; not a runtime orchestrator |
| [Backstage](https://github.com/backstage/backstage) | Software catalog, ownership, dependency relations, TechDocs and plugin portal | Optional developer portal/catalog if the tool inventory becomes hard to navigate | Assessment tracked separately in BACKSTAGE_FIT_ASSESSMENT.md; evaluate-only |
| [Graphify](https://github.com/Graphify-Labs/graphify) | Lightweight code graph and symbol/relationship exploration | Repository context provider for the coordinator | Bounded Windows/Linux code-only pilot completed; preferred lightweight graph candidate, incremental rebuild and actual laptop still to verify |
| [GitNexus](https://github.com/abhigyanpatwari/GitNexus) | Richer code graph, clusters and execution flows | Deeper code-impact analysis when Graphify is insufficient | Pilot completed; slower in measured corpus, search feature unavailable; PolyForm Noncommercial 1.0.0 requires intended-use license review |
| [Playwright](https://github.com/microsoft/playwright) | Browser regression automation | Test executor for app and admin workflows | Chromium smoke tests merged; not iOS Safari certification |
| [LlamaIndex](https://github.com/run-llama/llama_index) / [Haystack](https://github.com/deepset-ai/haystack) | Source-grounded retrieval pipelines | Retrieval specialist used by an orchestrator | Evaluate only; benchmark citations/recall separately |
| [Langfuse](https://github.com/langfuse/langfuse) / [Arize Phoenix](https://github.com/Arize-ai/phoenix) | Tracing, evaluation and observability | Optional evidence/diagnostics for multi-agent runs | Not required until workflow complexity warrants it |

Other candidates such as OCR engines, FSRS, local model runtimes and RAG platforms retain their distinct roles in the main roadmap; they are not substitutes for workflow orchestration.

## 3. Follow-up comparison: remaining agent runtimes

The next benchmark should add OpenAI Agents SDK, CrewAI and Microsoft Agent Framework as separate isolated jobs, not combine all frameworks in one Python environment.

Use the same synthetic task and acceptance contract:
- receive a request with a unique idempotency key;
- route to one specialist;
- return a schema-valid plan;
- pause for explicit human approval;
- persist enough state to resume after a process/session restart where the framework claims to support it;
- inject one transient failure and verify bounded retry without duplicate side effects;
- produce an auditable event sequence;
- reject an unapproved write;
- run on Windows and Ubuntu.

Testing rules:
- No live model/API calls, paid keys, external MCP services or private data.
- OpenAI Agents SDK: use its documented scripted test model utilities; disable tracing/network exporters during tests.
- CrewAI: test deterministic Flow/state behavior with stubbed model dependencies; do not use the model-graded `crewai test` CLI as a CI gate.
- Microsoft Agent Framework: use a deterministic/fake model client and local evaluator/check functions; do not configure Azure/OpenAI endpoints.
- Pin versions per isolated job; capture package resolution, license, SBOM, cold start, peak RAM, run latency, restart/resume correctness and test logs.
- If an offline path cannot be exercised without external services, record it as untested rather than silently substituting a mock that bypasses the framework behavior.
- Compare workflow semantics, not only speed. Require evidence that a candidate does something materially better than Python/LangGraph for a real SÁCH TRỜI task.

## 4. Selection policy

- **Simple fixed automation:** Python functions + schema validation; avoid an agent framework.
- **Long-running graph with pause/resume, branches and explicit control:** LangGraph is the current first choice.
- **Typed specialist output:** add Pydantic AI only when schema/dependency validation benefits justify it.
- **Lightweight delegated agent handoffs/tools/guardrails:** evaluate OpenAI Agents SDK as an alternative runtime, not an automatic addition beside LangGraph.
- **Role-based collaboration / event-driven crews:** evaluate CrewAI only against a real task that needs that collaboration.
- **Microsoft-centric or Windows/.NET workflow:** evaluate Microsoft Agent Framework as an alternative, not another layer.
- **Requirements and change tracking:** OpenSpec + Spec Kit.
- **Tool/repository catalog:** GitHub/Open Source Lab first; Backstage only if a measured need remains.
- **Code understanding:** Graphify first; GitNexus only for a justified deeper analysis with license clearance.
- **Browser acceptance:** Playwright.

Do not create an agent swarm by default. Prefer one coordinator, a few narrowly scoped specialist functions, deterministic validation, a human approval gate and a test report.

## 5. Safety boundary

No framework may autonomously:
- modify Topic State, Event Log, mastery brightness, forgetting counts or learning history;
- publish medical content or question banks without source provenance and human review;
- change Notion learning records or private source files;
- expose credentials, run arbitrary shell commands or fetch arbitrary URLs;
- deploy the Cloudflare Worker or production services;
- merge its own code changes.

All experiments use synthetic fixtures and isolated CI runners with read-only repository permissions. Integration requires a separate reviewed PR, rollback plan and explicit approval.

## 6. Additional capability evidence checked on 2026-12-02

This is capability/documentation evidence, not a claim that the three untested runtimes have passed our benchmark.

- **OpenAI Agents SDK:** current documentation describes agents, tools, handoffs, guardrails, sessions and tracing. Its testing utilities include scripted deterministic model behavior for exercising SDK-owned tool workflows without a live model/API key. The Python package metadata currently identifies version 0.24.0 and MIT licensing. This makes it a strong next offline benchmark candidate, especially for lightweight delegation and tool/MCP handoffs. Disable tracing/exporters in CI to avoid unintended telemetry.
- **Microsoft Agent Framework:** current Python package metadata identifies version 1.21.0, Python 3.10+, and MIT licensing. Its workflow documentation describes request/response human approval, pause/resume, and checkpoints that preserve pending approval requests. This is a meaningful candidate for Windows-centric workflow automation, but dependency footprint and Windows runtime behavior must be measured in our isolated runner.
- **CrewAI:** current documentation describes Flows, persistent state, event-driven routing, human feedback, and checkpoint/restart support. Its package release was 1.15.47 on 2026-11-30 and its repository declares MIT licensing. However, a recent public issue groups multiple reported Flow checkpoint restore, pending-resume, human-feedback and concurrent-listener bugs (issue #9290, opened 2026-11-09). Treat it as a worthwhile but higher-validation-risk candidate; pin versions and write regression tests for every resume/parallel path before any adoption. Do not use the model-graded `crewai test` CLI as a deterministic CI substitute.

Official references:
- OpenAI SDK testing: https://openai.github.io/openai-agents-python/testing/
- OpenAI SDK package metadata/license: https://github.com/openai/openai-agents-python/blob/main/pyproject.toml
- Microsoft Agent Framework HITL/checkpoint: https://learn.microsoft.com/en-us/agent-framework/workflows/human-in-the-loop
- Microsoft Python package metadata: https://github.com/microsoft/agent-framework/blob/main/python/pyproject.toml
- CrewAI Flow/checkpoint: https://docs.crewai.com/en/concepts/checkpointing
- CrewAI release: https://pypi.org/project/crewai/
- CrewAI reported Flow issues: https://github.com/crewAIInc/crewAI/issues/9290

## 7. Execution order for the next benchmark batch

1. **OpenAI Agents SDK first:** it has deterministic scripted testing support and directly tests agent handoff/tool/guardrail behavior. Isolate its dependency environment and tracing.
2. **Microsoft Agent Framework second:** test a no-model workflow graph with a request/response approval and checkpoint restore; record Python package footprint and Windows compatibility.
3. **CrewAI third:** test Flow routing/state and persistence with deterministic stub dependencies; include regression cases for restore, pending feedback and concurrent listeners. Stop if the framework cannot run the same workflow safely without a live provider.
4. Compare all three with the already-tested Python and LangGraph baselines. Keep each as an alternative role; do not stack all runtimes together.

The user asked that no candidate's capabilities be wasted. This matrix therefore records each candidate's unique potential and the exact evidence still needed. A candidate can remain useful as a specialist or optional alternative even if it is not selected as the main coordinator.


## 8. OpenAI Agents SDK benchmark implementation

A separate, pinned offline job has now been added to the existing benchmark workflow:
- Package pin: `openai-agents==0.26.2` (MIT; Python 3.10+).
- OS matrix: Ubuntu + Windows, Python 3.12, isolated from the LangGraph/Pydantic AI baseline environment.
- Uses the SDK's documented `ScriptedModel` and `RunState.approve()/reject()` path.
- Exercises a real SDK tool-call interruption, verifies no synthetic side effect before the human decision, then verifies approve executes once and reject executes zero times.
- Tracing disabled; API key deliberately empty; no live model, network, external MCP, private files or learner data.
- CI uploads one JSON report per OS, retained for 14 days.

**Status at this commit:** implementation and CI workflow are committed to this PR branch; the new Ubuntu/Windows jobs have not yet completed. Do not mark the SDK benchmark passed until both reports show all assertions passing. This test covers in-process approval/resume; it does not establish durable process-restart persistence. It also validates SDK orchestration mechanics, not reasoning quality of a live model.

The SDK's own official test guidance explicitly supports scripted models and approval/rejection of tool calls without a provider request: https://openai.github.io/openai-agents-python/testing/


### OpenAI Agents SDK — CI result (2026-12-02)

The isolated CI run completed successfully on both operating systems (workflow run #12, all four jobs green):
- Windows Server 2025 / Python 3.12.10 / `openai-agents==0.26.2`: **5/5 iterations passed**, p50 10.793 ms per approve+reject pair.
- Ubuntu / Python 3.12.16 / `openai-agents==0.26.2`: **5/5 iterations passed**, p50 14.071 ms per approve+reject pair.
- Both reports confirm zero network calls, no live model inference, tracing disabled, no private/learner data, and `all_passed=true`.
- In every approval case, the side effect occurred exactly once and only after explicit approval. In every rejection case, it occurred zero times.
- The same CI run also re-ran the existing Python/LangGraph/Pydantic AI baseline successfully on both operating systems.

**Assessment:** OpenAI Agents SDK is now **tested for its in-process tool approval/rejection orchestration path** and is a credible lightweight delegated-agent alternative. Do not compare these p50 values directly with the earlier five-path benchmark: the measured task and included SDK operations differ. The test does not establish durable process-restart persistence, real-model reasoning quality, provider reliability or production concurrency. Keep it as an alternative/specialist runtime; do not install it into the SÁCH TRỜI learner app by default.


## 9. Microsoft Agent Framework benchmark implementation

A separate CI job has been added for the Microsoft runtime:
- Package pin: `agent-framework-core==1.26.0`; Python 3.12; Ubuntu + Windows; isolated job environment.
- Uses the framework's actual `Executor`, `WorkflowBuilder`, `ctx.request_info()`, `@response_handler`, and `FileCheckpointStorage` APIs.
- Starts a synthetic approval request, verifies no effect before approval, writes a local checkpoint, constructs a fresh workflow/executor instance, restores the pending request and supplies approve/reject response.
- Tests both decisions: approval must apply exactly one synthetic effect; rejection must apply none.
- No model client, provider, Azure resource, network call, private data or learner data. Checkpoint files live only in a temporary runner directory.

**Status at this commit:** benchmark implementation and Windows/Ubuntu CI jobs are queued/running; no pass is claimed yet. The file checkpoint path uses local temporary storage and the framework's checkpoint serializer, so this is a single-runner restart test—not proof of cross-host durability, concurrency, production checkpoint security or mobile sync. The SDK documentation warns that checkpoint files are a trusted-storage boundary; this experiment uses only synthetic, locally generated values.


## 10. CrewAI Flow benchmark implementation

A third isolated CI job now probes CrewAI without creating any agent or invoking an LLM:
- Package pin: `crewai==1.15.47`; Python 3.12; Ubuntu + Windows; separate dependency environment.
- Exercises a linear `Flow` with `@human_feedback`, a custom provider that pauses, SQLiteFlowPersistence, `from_pending()`, and resume for both approve and reject.
- Adds a second regression probe for concurrent listeners plus an `and_()` join across a human-feedback pause. This specifically checks the class of bug reported in CrewAI issues #8439 and #9290.
- Five repetitions per OS; the JSON report distinguishes `benchmark_completed`, `linear_approval_passed`, `parallel_pause_join_passed`, and `candidate_passed_all_checks`.
- A green CI job means the probe ran and produced evidence. It does **not** imply the candidate passed: the report's per-capability fields must be reviewed, because a known regression should be recorded rather than hidden by failing to upload the artifact.
- No CrewAI agent, live model, provider API, network, private data or learner data is used.

**Status at this commit:** benchmark implementation and Windows/Ubuntu CI jobs are queued/running; no pass is claimed yet. The parallel pause/join probe is a bounded regression test, not proof that all concurrent schedules are race-free. Keep CrewAI as a candidate for role-based Flow orchestration, but require a clean report on both platforms before any adoption.
