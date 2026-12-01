# SÁCH TRỜI — Multi-AI & Open-Source Technology Roadmap

**Status:** research plan / candidate register. No candidate in this document is approved for production integration.
**Created:** 2026-12-01
**Target:** improve learning effectiveness and reduce engineering time without compromising learner data, source provenance, or the current application.

## 1. Executive decisions

1. Treat SÁCH TRỜI as a multi-AI system, but begin with a small, testable orchestration layer rather than deploying a large autonomous agent swarm.
2. Prefer local-first, permissively licensed, Windows-compatible tools. Software being free does not make model inference, hosted services, storage, or compute free.
3. Use the existing Open Source Intelligence Lab and its synthetic-only security gates. Do not create a parallel research pipeline.
4. Do not copy third-party repositories wholesale. Integrate a pinned dependency or a narrow adapter only after a comparative benchmark, security review, human-reviewed PR, and rollback plan.
5. Keep learning progress, five-level mastery/brightness, forgetting rules, Event Log, Topic State, Notion records, and Cloudflare sync authoritative and independent of AI orchestration.
6. No AI agent may autonomously publish medical facts, award mastery, rewrite sources, mutate learner history, or deploy the Worker.

## 2. SÁCH TRỜI system map and candidate technologies

| Layer | Candidate repositories / projects | Fit and proposed disposition |
|---|---|---|
| Agent orchestration | [LangGraph](https://github.com/langchain-ai/langgraph), [OpenAI Agents SDK](https://github.com/openai/openai-agents-python), [CrewAI](https://github.com/crewAIInc/crewAI), [Microsoft Agent Framework](https://github.com/microsoft/agent-framework), [Pydantic AI](https://github.com/pydantic/pydantic-ai) | Compare on a small synthetic workflow. LangGraph is the leading candidate for explicit state, checkpoints and human approval. Pydantic AI is a useful typed-output layer, not a reason to create a second orchestrator. OpenAI Agents SDK is attractive for simple handoffs but is OpenAI-first. CrewAI is easy for role-based prototypes but may duplicate orchestration. Microsoft Agent Framework is a future Windows/.NET/Python option; assess maturity and footprint before adoption. |
| Code intelligence | [Graphify](https://github.com/Graphify-Labs/graphify), [GitNexus](https://github.com/abhigyanpatwari/GitNexus) | Evaluate Graphify first for local code/document graph generation. GitNexus is a strong code-impact-analysis candidate, but its current PolyForm Noncommercial 1.0.0 license requires a clear non-commercial-use decision and future commercial-use review. Do not run both continuously unless benchmarks show complementary value. |
| Document parsing and OCR | [Docling](https://github.com/docling-project/docling), [PaddleOCR](https://github.com/PaddlePaddle/PaddleOCR), [Tesseract](https://github.com/tesseract-ocr/tesseract), [MinerU](https://github.com/opendatalab/MinerU), [Marker](https://github.com/datalab-to/marker) | Continue the existing Docling/Tesseract synthetic benchmark. Add PaddleOCR as a Vietnamese OCR comparison. MinerU and Marker are secondary candidates because model/runtime size and license boundaries need review. No real private or copyrighted source conversion until the existing Lab HOLD gates are cleared. |
| Source-grounded retrieval / RAG | [LlamaIndex](https://github.com/run-llama/llama_index), [Haystack](https://github.com/deepset-ai/haystack), [RAGFlow](https://github.com/infiniflow/ragflow), [PageIndex](https://github.com/VectifyAI/PageIndex) | Prefer a lightweight library/adapter experiment (LlamaIndex or Haystack) over deploying a full RAG platform. RAGFlow and PageIndex remain evaluate-only until resource, security, citation-faithfulness and privacy benchmarks pass. Retrieval must return source/page anchors and distinguish source text from AI interpretation. |
| Spaced repetition | [FSRS](https://github.com/open-spaced-repetition/fsrs-rs) | Evaluate scheduling quality on synthetic histories first. FSRS may recommend when to review; it must not replace or modify SÁCH TRỜI mastery/brightness, forgetting counts, competency evidence, or historical events. |
| Browser / regression testing | [Playwright](https://github.com/microsoft/playwright) | Extend existing browser smoke tests for iPhone-sized and desktop layouts, navigation, accessibility and critical learning flows. Avoid replacing current tests before coverage comparison. |
| Specification and change control | [GitHub Spec Kit](https://github.com/github/spec-kit), [OpenSpec](https://github.com/Fission-AI/OpenSpec) | Both are already represented in the repository (.specify and openspec). Preserve the existing hybrid workflow; do not add a second competing specification system. |
| Local inference / model routing | [Ollama](https://github.com/ollama/ollama), [llama.cpp](https://github.com/ggml-org/llama.cpp), [LiteLLM](https://github.com/BerriAI/litellm) | Optional future local model/runtime and provider-routing experiments. Hardware, model weight license, RAM/VRAM, latency and electricity costs must be measured on the actual Windows laptop. Do not make local inference a prerequisite for the current app. |
| Agent evaluation / observability | [Langfuse](https://github.com/langfuse/langfuse), [Arize Phoenix](https://github.com/Arize-ai/phoenix) | Candidate for offline/local tracing and evaluation only if multi-agent complexity justifies it. Never log source PDFs, credentials, patient data or private learner records. |

## 3. First-choice architecture

Keep the current product architecture intact:

- GitHub: source code, tests, versioned policy, reviewed changes.
- Notion: canonical source catalog, human-readable knowledge and authorized learning records.
- Dropbox / approved Library storage: original private source files.
- Cloudflare Worker: existing sync boundary; deployment remains manual and separately approved.
- SÁCH TRỜI web app: learner-facing universe and study interface.

Add a separate engineering-time AI layer, not a replacement data plane:

1. **Coordinator:** initially one explicit workflow graph (LangGraph candidate), with fixed steps and human approval gates.
2. **Specialist agents:** repository analyst, source/document analyst, learning-content reviewer, test engineer. Start as role prompts/tools; do not instantiate agents that have no measurable work.
3. **Knowledge context:** Graphify-generated local, rebuildable analysis artifacts. Do not treat generated graphs as canonical learning data.
4. **Code impact context:** optionally GitNexus after license review and a measured comparison with Graphify.
5. **Evidence and review:** structured outputs, source links, test logs, change proposal and human approval before writes.
6. **Execution boundary:** agents work on a feature branch or synthetic sandbox. No production data writes, secrets changes, Worker deployment, or automatic merges.

## 4. Prioritized implementation sequence

### Phase 0 — Baseline and inventory
- Record the current main commit, active branches/PRs, existing tests and protected files.
- Reuse the existing `05_OPEN_SOURCE_LAB`; reconcile outstanding Lab PRs before adding overlapping workflows.
- Capture baseline timings for one representative code-understanding task, one synthetic Vietnamese document, and one browser regression task.

### Phase 1 — Local codebase intelligence (low risk)
- Compare Graphify and GitNexus on a clean clone of the current repository.
- Measure language/file coverage, index time, peak RAM, index freshness after edits, query usefulness and Windows setup.
- Confirm generated outputs stay local or are explicitly excluded from commits.
- Decision gate: select one primary tool, or neither. GitNexus requires license approval for the intended use.

### Phase 2 — Document pipeline benchmark (existing Lab)
- Keep Docling dependency/security and sandbox review separate from actual conversion approval.
- Add PaddleOCR to synthetic Vietnamese fixtures and compare with Tesseract.
- Measure CER/WER, headings, tables, diagrams, page provenance, numeric/unit fidelity, runtime and peak RAM.
- Do not use real learner/source PDFs until private handling, model licenses/hashes, offline execution and the exact entrypoint have separate approval.

### Phase 3 — Multi-AI coordinator prototype
- Build a tiny synthetic-only workflow: intake request → inspect repo/source → specialist analysis → independent critique → test/evidence report → human approval.
- Treat **LangGraph as the orchestration candidate** (explicit state, branching, checkpoints and approval pauses) and **Pydantic AI as an optional typed specialist/tool layer** (validated inputs/outputs). They are complementary roles, not two competing orchestrators.
- Run the same deterministic synthetic task in two configurations: (A) LangGraph with plain typed Python functions; (B) LangGraph calling one Pydantic AI specialist. Use Pydantic AI's test model or deterministic fake dependencies; no paid model/API is required for this baseline.
- Measure setup/lockfile size, cold-start/runtime, peak RAM, state/checkpoint recovery, schema-validation failures, retry/timeout behavior, Windows compatibility, and lines of project-specific glue code. Record package versions, license files, dependency/SBOM results and test logs.
- Keep the simpler configuration unless Pydantic AI materially improves validation/reliability enough to justify its extra dependency and maintenance cost. Do not add CrewAI or Microsoft Agent Framework to this same pilot.
- Require deterministic schemas, bounded tool permissions, timeouts, retry limits, audit trail and human approval for every write.
- Test failure recovery and provider portability before selecting a framework.

### Comparative code-intelligence evidence — 2026-12-01

Both tools were run on the same 20-file allowlisted JavaScript/Python corpus on Windows and Linux CI runners. No documents, source maps, learner data, credentials, or production systems were included.

| Measure | Graphify 0.9.124 | GitNexus 1.6.12 |
|---|---:|---:|
| Windows analyze/build time | 6.21s | 169.58s |
| Linux analyze/build time | 3.29s | 27.33s |
| Nodes / edges | 143 / 322 | 528 / 1,319 |
| Additional graph structures | No clustering in pilot | 31 clusters / 17 flows |
| Search | Graph query available; broad query exceeded requested token budget | FTS/BM25 unavailable; extension not installed |
| License gate | Review exact upstream license before adoption | PolyForm Noncommercial 1.0.0; non-commercial restriction |

Interpretation: GitNexus produced a denser graph, but was materially slower in this bounded run and its full-text search feature was unavailable. Graphify is the more practical first candidate for lightweight code navigation, but it also missed AST symbols in two test files and its broad query exceeded the requested token budget. Neither tool is yet integrated into the app or verified on the user's physical laptop. Do not run both continuously. Re-test only if the corpus, version, or a concrete use case changes.

Artifacts:
- Graphify Windows report: [run #46694850414](https://github.com/t7kpmjbbnp-byte/my-personal-learning-system/actions/runs/46694850414)
- GitNexus Windows report: [run #46698529083](https://github.com/t7kpmjbbnp-byte/my-personal-learning-system/actions/runs/46698529083)

### Current execution ledger — 2026-12-02
This ledger prevents duplicate pilots. All items below remain **draft / unmerged** unless explicitly stated otherwise.

| PR | Work already represented | Evidence / current boundary | Next action |
|---|---|---|---|
| [#105](https://github.com/t7kpmjbbnp-byte/my-personal-learning-system/pull/105) | Open Source Lab, synthetic Vietnamese OCR fixtures, Tesseract baseline, Docling security/sandbox gates | Lab branch contains useful work, but document conversion remains HOLD; private Dropbox OCR workflow is hard-disabled | Reconcile and validate this Lab foundation before starting another OCR pipeline |
| [#158](https://github.com/t7kpmjbbnp-byte/my-personal-learning-system/pull/158) | This roadmap and Spec Kit + OpenSpec hybrid pilot | Documentation and schema validation passed; no runtime AI integration | Keep as the single planning source; extend rather than create a duplicate roadmap |
| [#159](https://github.com/t7kpmjbbnp-byte/my-personal-learning-system/pull/159) | Graphify code-only pilot | Windows/Linux: same 143 nodes / 322 edges on 20 allowlisted files; build 6.21s Windows / 3.29s Linux. Two test files had no AST symbols. | Keep as preferred lightweight code-graph candidate; test incremental rebuild and local laptop before adoption |
| [#160](https://github.com/t7kpmjbbnp-byte/my-personal-learning-system/pull/160) | GitNexus code-only pilot | Windows/Linux: 528 nodes, 1,319 edges, 31 clusters, 17 flows; analyze 169.58s Windows / 27.33s Linux. FTS/BM25 unavailable on both. PolyForm Noncommercial 1.0.0. | Evaluate-only; richer graph but much slower in this pilot, search unavailable, license restricts commercial use |
| [#161](https://github.com/t7kpmjbbnp-byte/my-personal-learning-system/pull/161) | Playwright Chromium smoke tests | **Merged** as `1072c49a143af8c702bc1848c744c52736d0b52e`; desktop, 390px phone viewport and fullscreen smoke tests passed. Not iOS Safari certification. | Extend only for new critical interactions such as planet/orbit tapping |

**Immediate order after this ledger**
1. Review/reconcile #105 and its latest CI before any OCR engine install or document conversion.
2. Run the bounded LangGraph vs LangGraph+Pydantic AI synthetic comparison described above; keep both out of app runtime until measured.
3. Only then proceed to PaddleOCR on the already-defined synthetic OCR fixtures, reusing the existing Lab and never copying private medical PDFs into CI.
4. Review existing Graphify/GitNexus/Playwright evidence once; avoid repeating successful smoke tests without a changed hypothesis.

### Phase 4 — Learning effectiveness experiments
- Evaluate FSRS only as a review scheduler using synthetic or explicitly authorized data.
- Prototype source-grounded question generation with page citations and a human review queue.
- Evaluate retrieval using question sets with known answers and exact source/page evidence.
- Keep one-question-per-turn Socratic tutoring, MCQ default, learner-selected topics, five mastery levels, and forgetting/re-study rules unchanged.

### Phase 5 — Controlled adoption
- For each accepted candidate: pin exact version/commit, record license and notices, lock dependencies, generate SBOM, scan advisories, run tests, document privacy/data flow, provide rollback and open a focused PR.
- Integrate only one subsystem at a time.
- Merge only after human review and current CI passes. Production deployment and device acceptance are separate gates.

## 5. Selection rubric and hard stops

Score each candidate from 0–5 for: learning/product value, technical fit, evidence quality, maintenance, security, license, privacy, Windows operability/resource use, total cost, and exit/rollback path. Record evidence links and review date. A high average cannot override a hard stop.

Hard stops:
- unclear, incompatible or restrictive license for intended use;
- unresolved critical security issue or unbounded parser execution;
- private data leaving the approved boundary;
- secrets exposed to agents, logs, artifacts or third-party services;
- no reproducible test or no rollback path;
- tool attempts to write Topic State/Event Log, change mastery, publish unreviewed medical content, or deploy production services.

## 6. First experiment acceptance criteria

A candidate passes its first experiment only when:
- setup is reproducible on the Windows laptop or a clearly documented isolated CI runner;
- software version, license and dependency inventory are recorded;
- no paid API is required for the claimed free baseline;
- synthetic test fixtures only are used;
- output quality is measured against ground truth;
- CPU/RAM/time and data-egress behavior are recorded;
- output is useful enough to reduce a defined task's time or error rate;
- no existing learning records, source files, authentication or production service is modified.

## 7. Current decisions and non-decisions

**Prioritize for evaluation:** Graphify, LangGraph, PaddleOCR, LlamaIndex/Haystack comparison, FSRS, Playwright coverage.

**Keep evaluate-only / gated:** GitNexus (license), Docling real conversion (existing Lab HOLD), RAGFlow, PageIndex, MinerU, Marker, CrewAI, Microsoft Agent Framework, local model runtimes.

**Already present; do not duplicate:** Spec Kit-compatible constitution, OpenSpec hybrid schema, existing browser smoke tests, Docling/Tesseract research, source integrity controls, learning rules, sync contracts and manual Worker deployment boundary.

**Not approved:** importing external repositories wholesale, installing every candidate, enabling private Dropbox OCR, processing private/copyrighted medical PDFs in public CI, automatic AI writes to Notion, changing the current learning algorithm, or production deployment.

## 8. Reference links

- LangGraph: https://github.com/langchain-ai/langgraph
- OpenAI Agents SDK: https://github.com/openai/openai-agents-python
- CrewAI: https://github.com/crewAIInc/crewAI
- Microsoft Agent Framework: https://github.com/microsoft/agent-framework
- Pydantic AI: https://github.com/pydantic/pydantic-ai
- Graphify: https://github.com/Graphify-Labs/graphify
- GitNexus: https://github.com/abhigyanpatwari/GitNexus
- Docling: https://github.com/docling-project/docling
- PaddleOCR: https://github.com/PaddlePaddle/PaddleOCR
- Tesseract: https://github.com/tesseract-ocr/tesseract
- LlamaIndex: https://github.com/run-llama/llama_index
- Haystack: https://github.com/deepset-ai/haystack
- RAGFlow: https://github.com/infiniflow/ragflow
- PageIndex: https://github.com/VectifyAI/PageIndex
- FSRS: https://github.com/open-spaced-repetition/fsrs-rs
- Playwright: https://github.com/microsoft/playwright
- Spec Kit: https://github.com/github/spec-kit
- OpenSpec: https://github.com/Fission-AI/OpenSpec
- Ollama: https://github.com/ollama/ollama
- llama.cpp: https://github.com/ggml-org/llama.cpp
- LiteLLM: https://github.com/BerriAI/litellm
- Langfuse: https://github.com/langfuse/langfuse
- Arize Phoenix: https://github.com/Arize-ai/phoenix


## 9. ChatGPT-first integration and easy build workflow (new core requirement)

**User requirement:** selected tools must connect to the user's own ChatGPT workflow and make SÁCH TRỜI easy to inspect, modify, test and build. A technically powerful tool that forces frequent manual app switching is lower priority.

### Supported connection paths (do not conflate them)

1. **GitHub app in ChatGPT:** use for repository search, reading and code analysis where the user's plan/surface supports it. Official documentation says the GitHub app is read-only; direct code edits/pushes require Codex or another explicitly authorized write-capable workflow. Repository access is controlled by the user's GitHub authorization.
2. **ChatGPT custom remote MCP app:** preferred long-term SÁCH TRỜI control surface if the user's ChatGPT plan/workspace supports the required permissions. ChatGPT connects to remote MCP servers over HTTPS; write/modify actions may require confirmation. Current OpenAI documentation distinguishes read/fetch access from full write-capable MCP availability by plan/workspace. Do not promise that every individual plan can use write-capable custom MCP.
3. **Codex on Windows / IDE / CLI:** preferred local development path for editing files, running tests and preparing commits/PRs when the user wants the laptop to do the work. Local MCP servers can be used by supported Codex clients; this is distinct from ChatGPT web's remote MCP connection.
4. **Current connected GitHub tools / ChatGPT Work:** use available connected capabilities for repository operations and multi-step work where enabled. Do not assume a GitHub read connector can push code.
5. **SÁCH TRỜI MCP Bridge (candidate to build):** a separate, narrowly scoped integration service that exposes safe SÁCH TRỜI project operations to ChatGPT/Codex. Do not overload or replace the existing Cloudflare sync Worker.

### Proposed SÁCH TRỜI MCP Bridge tools

Start read-only:
- `project_status`: report current main SHA, open PRs, CI state and known blockers.
- `search_project`: search approved repository files and documentation.
- `inspect_file`: return selected file content with path, commit SHA and line references.
- `inspect_dependencies`: show module relationships / Graphify analysis artifacts.
- `run_safe_checks`: invoke allowlisted tests or static checks in an isolated runner and return logs.

After authentication, authorization and audit tests pass, add opt-in write tools:
- `create_feature_branch`
- `propose_file_patch` (diff preview only)
- `apply_approved_patch` (only after explicit user confirmation)
- `open_pull_request`

Never expose arbitrary shell execution, arbitrary URL fetch, raw secrets, unrestricted repository writes, production Notion mutations, learner-history edits, or Worker deployment through MCP. Every write must be branch-scoped, least-privilege, logged, reversible and confirmed by the user. Do not store a GitHub personal access token in prompts, source code, repository files or logs; use OAuth/GitHub App credentials with minimal permissions and a managed secret store.

### User experience target

The user should be able to ask in ChatGPT, in natural Vietnamese:
- "SÁCH TRỜI đang vướng gì?"
- "Tìm nguyên nhân lỗi vệ tinh và đề xuất bản sửa."
- "Sửa trên nhánh riêng, chạy test, gửi tôi PR."
- "So sánh hai repo này và cập nhật bảng công nghệ."

The assistant should return evidence, proposed diff, test results and a review link. It must not claim to have changed the laptop's local files unless a connected local execution tool actually did so.

### Implementation order

1. Confirm the user's ChatGPT plan/surface and available GitHub/Codex connections; do not assume write-capable custom MCP access.
2. Use existing GitHub integration for current repository work; test Codex local workflow on Windows as the most direct editing/testing path.
3. Specify a separate SÁCH TRỜI MCP Bridge with read-only tools, OAuth, allowlists, audit logs, rate limits and threat model.
4. Run security tests and a synthetic repo sandbox. Verify prompt-injection resistance and tool permission boundaries.
5. Add branch/PR write tools only after the user can see and approve diffs. Keep production deployment and learning-data mutation excluded.
6. Provide a one-page Vietnamese setup guide and a single stable entrypoint; avoid requiring the user to manually coordinate multiple agents.

### Official OpenAI references reviewed 2026-12-01

- ChatGPT custom MCP connections and plan/workspace limitations: https://help.openai.com/en/articles/12584461-connecting-custom-mcp-servers-in-chatgpt
- OpenAI custom MCP server guide: https://developers.openai.com/api/docs/guides/custom-mcp-server
- MCP server and Secure MCP Tunnel guide: https://developers.openai.com/api/docs/guides/tools-connectors-mcp
- GitHub app for ChatGPT (read-only; Codex for direct code edits/pushes): https://help.openai.com/en/articles/11145903-connecting-github-to-chatgpt
- MCP server and UI quickstart: https://developers.openai.com/plugins/build/app-quickstart

**Important account caveat:** the user's currently known plan is Free. Do not promise custom MCP or write-capable ChatGPT app access on that plan. Verify actual UI eligibility before designing the final connection steps. The architecture must still offer a usable route through the connected GitHub tools and/or a supported Codex local workflow, without requiring a paid API.
