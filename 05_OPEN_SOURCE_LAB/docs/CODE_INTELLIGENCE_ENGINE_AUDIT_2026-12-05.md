# Code Intelligence Repository Audit — 2026-12-05

## Executive decision

Keep **Graphify as the current baseline**, not as a proven permanent winner. It already builds a local full-repository graph, exports a native interactive viewer, and exposes a broad MCP server that JCode can launch over `stdio`. Its MCP query engine, impact analysis, hot reload, and multi-project support were underused in the earlier implementation.

Keep the existing `command-center.html` as the primary work surface. Use Graphify's native `graph.html` only for deep graph exploration. Do not add a second custom graph renderer. Benchmark Atlas and repo-graph-mcp against the same SÁCH TRỜI tasks before deciding whether either should replace or complement Graphify.

No repository in this audit is approved for production integration solely because its README or benchmark claims look attractive.

## Current Graphify capability inventory

Repository: https://github.com/Graphify-Labs/graphify  
License: Apache-2.0  
Version used by the current full-repository pipeline: `graphifyy==0.9.124`  
Upstream v8 branch reports: `0.9.126` (not yet regression-tested on SÁCH TRỜI).

### Capabilities already verified or present in source

| Capability | Practical use |
|---|---|
| Code-only extraction | Build a local graph without an LLM or paid API |
| Community clustering | Identify structural clusters; these are not automatically business modules |
| Native HTML export | Full graph explorer with search, community filters, and the existing per-community color controls |
| `query_graph` | Retrieve a small task-oriented subgraph using BFS, depth, token budget, seeds, and context filters |
| `affected` | Reverse dependency / blast-radius analysis before editing |
| `shortest_path` | Trace a route between two symbols or components |
| `get_node`, `get_neighbors` | Inspect local graph relationships |
| `get_section` | Retrieve a bounded source section for evidence |
| `get_community`, `god_nodes` | Inspect structural clusters and high-centrality nodes |
| `graph_stats` | Check graph size and loaded state |
| `import_cycles` | Find import cycles |
| `list_prs`, `get_pr_impact`, `triage_prs` | Read-only PR and impact analysis when explicitly requested |
| Multi-project context | Query another repository/worktree that has its own Graphify graph |
| MCP hot reload | Reload changed graph JSON without restarting the MCP server |

The MCP server is not just a viewer backend. Its query/impact tools are the more valuable integration point for JCode. The Windows CI smoke test also verifies the pinned package can build the graph and serve source-backed MCP queries on Windows; it does not register the server in the user's local JCode config.

### Current repository evidence

The full-repository pipeline has completed successfully on the isolated branch using Graphify 0.9.124. The most recent verified run before this report recorded 1,722 nodes, 3,266 edges, and 146 represented source files. A preceding run recorded 1,707 nodes, 3,220 edges, and 145 files. Counts vary as the branch changes. These are represented graph entities, not a claim that every repository file is parsed.

The operational-map adapter now consumes Graphify's actual `source_file`, `source_location`, `file_type`, `community_name`, and edge `relation` / `confidence` fields. Missing graph coverage is shown as unknown, not as proof that a file has no dependencies.

Code-only extraction, clustering, and MCP graph queries do not require a paid API. Semantic extraction modes may have different model/provider requirements and are out of scope for this local code graph.

## Newly identified candidates

These repositories were not adequately considered in the earlier tool selection. License and version details below were checked against repository metadata/source files. Performance claims from their own READMEs are marked as self-reported until reproduced.

| Repository | Version / license | Unique capability | Local / MCP / cost | Decision |
|---|---|---|---|---|
| [Atlas](https://github.com/yoavkozokabab-blip/atlas-repo) | v1.0.6-beta.2 source branch; Apache-2.0 | Task-oriented context packs, repo health, impact analysis, test discovery, error tracing; 18 MCP tools reported | Source MCP mode is local and reports no LLM or third-party runtime dependency; Windows desktop app is beta; deep analysis focuses on Python and JS/TS | **Benchmark candidate 1** |
| [repo-graph-mcp](https://github.com/MartinCastroAlvarez/repo-graph-mcp) | 0.1.0; MIT; Beta | AST symbol graph, callers/callees, path-between, tests-for, impact, reindex | Local MCP; Python 3.11+; optional tree-sitter packages for JS/TS; no embeddings or LLM | **Benchmark candidate 2** |
| [GitNexus](https://github.com/nxpatterns/gitnexus) | 1.6.12; PolyForm Noncommercial 1.0.0 | Functional execution-process graph, symbol/call graph, hybrid search, `impact`, `trace`, Git diff analysis, semantic rename; optional PDG and taint analysis | Local Node.js MCP; Node 22.18+ or 24.11+; native LadybugDB + Tree-sitter; no paid API when embeddings remain disabled (default in index-only mode) | **Benchmark candidate 3**; license restricts use to noncommercial purposes |
| [Code System Graph](https://github.com/dertin/code-system-graph) | 1.2.1; Apache-2.0 | Cross-repository services, API, event, schema, package, and architecture-contract graph | Local MCP; Windows x64 binary available; source build requires Rust 1.96 | **Future candidate** if the system spans multiple repositories |
| [Codebase Graph MCP](https://github.com/0xbyt4/codebase-graph-mcp) | 0.4.3; MIT | File dependency graph plus Git churn, co-change, and activity signals; 12 MCP tools reported | Local MCP; Node 20+; no paid API required | **Complementary candidate** for change-risk/history, not a replacement for symbol graph |
| [OpenFlowKit](https://github.com/openflowkit/openflowkit) | 2.2.0; MIT | Architecture canvas, code-as-diagram, agent/MCP editing, diagram validation | Local-first; Node 22.22+; broad application dependency tree | **Do not add by default**; overlaps with the current map and adds a large UI/runtime surface |
| [Codebase Graph MCP](https://github.com/0xbyt4/codebase-graph-mcp) | 0.4.3; MIT; Node 20+ | File dependency graph, recursive/multi-file impact, cycles, package map, Python class hierarchy, Git churn/co-change, interactive atlas and Python live pulse | Local MCP; only MCP SDK, JSON5 and Zod runtime deps; Git history requires full clone | **Candidate 4**; potentially valuable as a Git-history risk layer, not a symbol graph replacement |
| [GitDiagram](https://github.com/ahmedkhaleel2004/gitdiagram) | MIT | Fast repository architecture diagrams and hosted MCP workflow | Hosted workflow is not the default for private/offline source; self-hosting requires additional infrastructure | **Not selected** for the local-first setup |

### Candidate-specific caveats

- **Atlas:** its 62-task / 11-repository benchmark is an upstream claim, not an independent result. The source-mode MCP server and Windows desktop app are separate deployment paths. Test the source-mode MCP server on the actual Windows laptop before relying on it.
- **repo-graph-mcp:** the README's token-saving benchmark is self-reported. Its Linux and Windows smoke tests passed on SÁCH TRỜI, including source, impact, and test discovery. It is attractive for symbol-level call/test tracing; 103 name-matched edges still require accuracy review.
- **GitNexus:** unusually broad process/route, diff-impact, rename, and optional PDG/taint capabilities. It may cover features that are not present in the current baseline, but its native dependency footprint and PolyForm Noncommercial license require explicit evaluation. Benchmark it in index-only mode; do not run its setup hooks or write generated instruction files during evaluation.
  - Same-repository Linux smoke (GitNexus Analyzer 1.6.12): indexed 264 files into 3,163 nodes, 6,265 edges, 105 clusters and 113 flows in 11.9 s; MCP query/context/impact/diff smoke passed and impact reported 17 affected elements for the selected symbol. This is a smoke result, not a precision/recall score.
  - **Important degradation:** LadybugDB's FTS extension could not be downloaded (HTTP 404); GitNexus explicitly disabled full-text/BM25 search. The MCP process still started and the smoke passed, but keyword search is not usable in this environment until FTS is installed/repaired. Do not present this run as a fully healthy search index.
  - Windows first attempt exposed an invalid `--skip-embeddings` flag; the workflow was corrected to use the supported `--index-only` mode and is being rerun. Windows support remains unverified until that run passes.
- **Code System Graph:** the strongest candidate for cross-repository architecture contracts, but that capability is not yet a demonstrated requirement for the current single-repository map. Do not install Rust tooling just to obtain another visualization.
- **Codebase Graph MCP:** potentially useful for Git churn and co-change risk that Graphify does not emphasize. Its file-level graph is not a substitute for symbol-level evidence.
- **OpenFlowKit:** a capable product, but the current problem is not a lack of diagramming UI. Adopting it now would add another interface and a large dependency surface.
- **GitDiagram:** useful reference for fast public-repository diagrams, but the hosted workflow is not selected for private/local source code.
- **Codebase Graph MCP:** pinned to upstream commit `02a6f3c08b9bbe1135ef61c971dfade260576f44` (v0.4.3, MIT). Its distinctive value is Git-history `file_churn` / `co_change`, combined multi-file impact, and per-directory HTML atlas; these complement Graphify's visual code communities and repo-graph-mcp's symbol graph. It is a small, relatively new project (3 GitHub stars at inspection), so run upstream tests plus a same-repository smoke before considering adoption. Do not index its generated atlas or candidate checkout into the source graph.
  - Clean isolated Linux run passed: upstream `npm test` 42/42; all 12 MCP tools listed and exercised. It indexed 114 supported files and 73 dependency edges; impact on `sync-worker/src/index.js` identified 11 directly affected test files; cycle detector reported none in the supported-file graph.
  - Git-history value was demonstrated on 678 commits: `sync-worker/src/index.js` changed 11 times in 365 days; `sync-worker/test/source-intake.test.js` co-changed 4/5 times (0.80 correlation), and `sync-worker/test/api.test.js` 2/3 times (0.67). This surfaces test coupling that the import graph alone does not encode.
  - Generated a per-directory HTML atlas successfully. The first contaminated run was discarded; the clean rerun keeps the candidate checkout outside SÁCH TRỜI and verifies no candidate paths leak into the target graph.
  - Scope remains file-level, not symbol-level; 114 files is the supported/indexed subset, not the full repository. Windows MCP stdio smoke passed, but the upstream unit suite had 17 failures out of 42 (25/42 passed). Windows `co_change` included `sync-worker/src/index.js` as its own co-change row, consistent with a forward-slash/backslash normalization defect in upstream `src/git-history.ts`. Do not rely on Windows co-change rankings until upstream fixes this; personal laptop not tested.

## Recommended composition

### Primary map

- `command-center.html` remains the single default entry point.
- Selecting a component reveals code-file coverage, symbols, direct dependencies, direct dependents, exact-commit source links, and extracted/inferred evidence.
- The code panel is collapsed by default so the existing workflow map stays uncluttered.
- The native Graphify `graph.html` is the only advanced full-graph view. Its community color controls are retained.
- The unlinked custom `graphify-map.html` prototype was retired to avoid maintaining a second graph renderer.

### JCode integration

- Use Graphify MCP over local `stdio`; no HTTP service or hosted graph database.
- The project skill `.jcode/skills/graphify-code-intelligence/SKILL.md` instructs agents to query before editing, inspect exact source sections, run `affected`, and re-check impact after edits.
- The Windows setup script installs Graphify into an isolated Local AppData virtual environment and registers the MCP server with JCode. It has `-DryRun` and `-RefreshOnly` modes and backs up JCode configuration before registration.
- Graphify MCP's hot reload means the graph can be rebuilt without restarting the JCode session.
- Query logs are explicitly disabled in the setup configuration. JCode approval remains enabled; no auto-approval is configured.
- The setup script has not been executed on the user's laptop. JCode must not be described as connected until the user runs it and verifies `jcode mcp list`.

## Same-repository candidate benchmark — executed 2026-12-05

Four engines were tested against the same SÁCH TRỜI checkout and Worker symbol SyncWriteCoordinator. Codebase Graph MCP was added as a Git-history/file-level complement. These are real smoke tests of their local MCP interfaces, not README-only evaluations. They are not yet a full precision/recall benchmark against a manually labeled ground-truth set.

| Engine | Index result | MCP behavior observed | Main limitation / interpretation |
|---|---|---|---|
| Graphify 0.9.124 | 1,844 nodes, 3,486 edges, 91 communities; 154 represented source files; 5.55 s full build | Expanded MCP smoke passed for graph_stats, query_graph, affected, get_node, neighbors, community, hubs, cycles and shortest_path; Playwright browser test passed recolor, persistence, reload, visibility and reset | Best combined repository map + native visual explorer + impact query. Code-only scope excludes PDFs/images and other non-code content. 13 detected code files yielded no symbols; 6 files were unclassified. |
| repo-graph-mcp 0.1.0 | 3,332 nodes, 9,800 edges; 113 files (62 JS, 51 Python); 1.129 s Linux | Linux + Windows MCP smoke passed; exact source lines 653–692; impact and tests_for found Worker API tests | Strongest specialist symbol/call/test index in this run. Direct test list was empty for the class, while indirect tests were found. JS/Python only; no native full-repository visual map. |
| Atlas v1.0.6-beta.2 | 335 files / 35 production modules; only 1 resolved internal dependency edge | 18 tools; context pack reported 74.4% token reduction (MEDIUM confidence); impact LOW confidence; supplied stack trace root-cause mapped 2/2 frames (HIGH confidence) | Potential context-pack helper, but dependency graph is partial/degraded and impact is weak. Root-cause result used a supplied synthetic trace, not autonomous discovery. Not the primary dependency graph. |
| Codebase Graph MCP 0.4.3 | 114 supported files, 73 dependency edges; 678 Git commits in 365-day history | Linux: upstream tests 42/42 and all 12 MCP tools passed. Windows: MCP smoke passed, but upstream tests only 25/42 passed; atlas and impact returned. | Distinctive Git-history risk layer: source-intake.test.js co-changed 4/5 times (0.80); api.test.js 2/3 (0.67). Windows `co_change` also returned the target file as its own co-change, indicating a path-separator bug. File-level, not symbol-level. |

### Decision from the first benchmark

1. Keep Graphify as the default map and baseline MCP server. It combines broad repository coverage, native graph viewer, communities, exact source locations, reverse impact, and successful Windows + Linux stdio smoke tests.
2. Keep repo-graph-mcp as the strongest specialist candidate for symbol-level lookup, callers/callees and test discovery. Linux and Windows smoke tests pass; do not register it in JCode by default until impact/test precision is checked against hand-verified ground truth.
3. Evaluate Codebase Graph MCP as an optional Git-history risk layer, not a default always-on server. Its co-change and file-churn signals add information absent from static imports, but the project is small/new and file-level only; test Windows and compare its rankings against real PR outcomes.
4. Do not select Atlas as the primary dependency graph. Its context pack may be useful later as an optional task-context tool, but its current dependency graph and impact confidence are too weak for safe change planning.
5. Avoid running several graph servers for every routine task. JCode should query Graphify first; invoke repo-graph-mcp only for symbol-level caller/callee or test discovery if the second engine proves a measurable gain.
6. Do not treat raw node/edge counts as accuracy. The engines index different abstractions and languages; counts are not directly comparable.

### Reproducibility and run evidence

- Graphify full-repository build, native browser regression and expanded MCP smoke: https://github.com/t7kpmjbbnp-byte/my-personal-learning-system/actions/runs/47547720758 (commit 3d180661).
- Graphify Windows runtime smoke, setup-script parse/dry-run, JS/Python unit tests, and desktop/mobile command-center Playwright tests: https://github.com/t7kpmjbbnp-byte/my-personal-learning-system/actions/runs/47544506584 (commit 909d211f).
- Atlas, repo-graph-mcp, GitNexus and Codebase Graph MCP same-repository candidate benchmark: https://github.com/t7kpmjbbnp-byte/my-personal-learning-system/actions/runs/47546911103 (GitNexus Windows still running at the time of this report).
- repo-graph-mcp passed MCP smoke on Linux and Windows; Codebase Graph MCP and Atlas passed on Linux; GitNexus Linux passed with FTS degraded and Windows remains under test.
- Graphify Windows runtime validation used a GitHub-hosted Windows runner, not the user's personal laptop.

### Next benchmark stage

Use a manually checked gold set of 10–15 SÁCH TRỜI tasks. Record expected files, symbols, source ranges, affected tests, and dependency paths before comparing engines. Score exact-file precision/recall, symbol accuracy, source-range accuracy, test recall, impact false positives, latency, memory, and setup friction. Include negative controls where the correct answer is not indexed / unknown. Only then decide whether repo-graph-mcp should become an on-demand specialist backend.

## Fair benchmark plan

Compare Graphify 0.9.124, Atlas source MCP, repo-graph-mcp 0.1.0, and Codebase Graph MCP 0.4.3 at pinned commits on the same SÁCH TRỜI commit.

Use identical tasks:

1. Trace the progress-sync flow from the browser/UI to the Worker and persistence boundary.
2. Identify the exact implementation and tests for Question Bank API.
3. Given a changed Worker source file, enumerate direct and transitive affected files.
4. Find the tests most relevant to a proposed change.
5. Trace a path between a UI entry point and a backend handler.
6. Detect import cycles or high-centrality code nodes.
7. Build a bounded context pack for a concrete task under a fixed token budget.
8. Identify source files that are absent from the graph and explicitly report uncertainty.

Measure:

- exact file precision/recall against a manually checked ground-truth list;
- symbol and relation direction accuracy;
- source line/evidence accuracy;
- blast-radius completeness and false positives;
- test-discovery accuracy;
- query latency and cold-start/refresh time;
- token/context size;
- peak memory and CPU;
- Windows compatibility and installation friction;
- network egress, API requirements, and privacy behavior.

Do not adopt a second engine unless it produces a measurable improvement on these tasks without materially increasing setup, runtime, or privacy risk. Prefer one primary MCP server. Keep complementary tools only when their unique capability is demonstrated.

## Current implementation status

| Work item | Status |
|---|---|
| Graphify full-repository code-only build | Verified in GitHub Actions |
| Graphify schema adapter and unit tests | Verified |
| Command-center code-evidence panel | Verified in desktop and 390px Playwright tests |
| Self-contained map builder | Unit tests passed in CI |
| Artifact packaging | Built and inspected; command-center.html, graph.html, graph.json and reports included |
| JCode Graphify MCP skill | Added to project |
| Windows setup script and guide | Added; PowerShell parser and dry-run passed on Windows runner |
| Atlas / repo-graph-mcp benchmark | Linux MCP smoke tests passed; comparative limitations documented; gold-set evaluation pending |
| Merge to main / Pages deployment | Not performed |

## Sources

- Graphify: https://github.com/Graphify-Labs/graphify
- Atlas: https://github.com/yoavkozokabab-blip/atlas-repo
- repo-graph-mcp: https://github.com/MartinCastroAlvarez/repo-graph-mcp
- Code System Graph: https://github.com/dertin/code-system-graph
- Codebase Graph MCP: https://github.com/0xbyt4/codebase-graph-mcp
- OpenFlowKit: https://github.com/openflowkit/openflowkit
- GitDiagram: https://github.com/ahmedkhaleel2004/gitdiagram
- JCode MCP configuration: https://github.com/cnjack/jcode

## Reproduced candidate tests on the same SÁCH TRỜI checkout

The following are CI smoke tests, not a complete accuracy benchmark. Candidates are pinned and launched as local MCP servers against the same checked-out repository. Their outputs are evidence for tool availability and fit; they do not establish an overall winner.

| Engine | Pin | CI result | What was actually exercised | Important observation |
|---|---|---|---|---|
| Graphify | `graphifyy[mcp]==0.9.124` | PASS, Linux run 47544575995 and Windows run 47544770531 | `graph_stats`, `query_graph`, `affected`, `get_node` over stdio; source node resolved from the repo on both operating systems | Latest full map: 1,787 nodes, 3,377 edges, 88 communities, 151 source files. The query found 37 nodes and 87 edges around `SyncWriteCoordinator`; impact surfaced Worker API tests including Question Bank API coverage |
| repo-graph-mcp | commit `b7defe48ad38f73c234c7a4565cc1f2476bae1c2` | PASS, run 47545024041 (Linux + Windows) | indexed same checkout; MCP `stats`, `search`, `source`, `impact`, `tests_for` | 111 files, 3,325 nodes, 9,780 edges; 103 name-matched edges. Index took 1.136 s Linux / 1.516 s Windows. Correctly found `SyncWriteCoordinator` at `sync-worker/src/index.js:654`, returned its source and related API tests |
| Atlas | commit `e3d42f0135adaa9e66f5c6de127e4d71d9b2ca5f` | PASS, run 47544672411 | `atlas_scan_repo`, `atlas_build_context_pack`, `atlas_what_breaks`, `atlas_root_cause`, `atlas_repo_health` | Scanned 333 files / 34 production modules; task context pack reported 74.4% token reduction on a recommended source slice; stack-frame resolver mapped 2/2 supplied frames to source |
| GitNexus | stable `1.6.12`; RC `1.6.13-rc.256` | RC Linux smoke PASS, run 47545943465; Windows retest pending | `list_repos`, `query`, `context`, `impact`, `detect_changes` over local MCP. RC query works in keyword-only mode; context resolves `SyncWriteCoordinator`; impact returns 37 symbols, HIGH risk, and Worker API tests | Stable 1.6.12 has a reproducible FTS URL 404. RC .256 avoids that failure on Linux but has no embedding vectors (expected because embeddings are off); impact response reports 923 unverified reference edges, so source-site provenance still needs caution |

### Findings that change the selection

**Atlas has a valuable capability that Graphify's current workflow does not provide as directly:** task-scoped context packs with ranked files, symbol slices, confidence, token estimates, a change-plan workflow, and stack-trace root-cause triage. This is worth preserving as a candidate feature even if Atlas is not selected as the primary graph engine.

However, on this repository Atlas reported only **1 resolved dependency edge** in its production dependency graph. Its impact response for `sync-worker/src/index.js` therefore had **low confidence**, no direct resolved impact, and relied on same-subsystem coupling to list likely files. The context pack also ranked `sync-worker/laptop-ocr-agent/agent.py` first for the cloud progress-sync task. Atlas's stack-frame test used a synthetic trace whose two file/line frames were deliberately drawn from existing source; it verifies frame resolution, not diagnosis of a real production incident. Its 74.4% token-reduction figure is an output from this single test task, not an independently measured saving against Graphify.

**repo-graph-mcp demonstrated stronger symbol-level test tracing** on this checkout: it found `SyncWriteCoordinator` and surfaced API tests that reach it through the test helper. Its graph is deterministic and useful for source/caller/test navigation. It should still be treated cautiously: 103 edges were name-matched rather than exactly resolved, and the smoke test does not yet measure precision/recall against a manually curated gold set. The first CI run before the search-response parser fix did not exercise symbol follow-up calls; the later pinned run did and is the result reported above.

### Updated decision

1. **Keep Graphify as the primary graph and visualization baseline.** It has the broadest demonstrated fit for the current command-center and local MCP workflow.
2. **Keep repo-graph-mcp as a focused symbol/test-tracing candidate.** Do not register it as a second always-on MCP server yet; benchmark its impact/test results against manually verified expected files.
3. **Keep Atlas as a context-pack / debugging candidate, not the primary dependency graph.** Its task retrieval and stack-frame handling are useful; its dependency graph and impact confidence are currently too weak on this repository to trust for change safety.
4. Do not install all three on the user's laptop at once. The next decision should be based on a fixed gold set of real tasks and false-positive/false-negative review, then integrate only the best-performing capabilities.


The GitNexus smoke harness was corrected to match the published 1.6.12 MCP schema (the newer `response_sections` / `chain_depth` arguments are not accepted by that published binary) and its source syntax was fixed after CI exposed an escaped-newline issue. The next candidate workflow run checks context/impact independently of the FTS warning.
