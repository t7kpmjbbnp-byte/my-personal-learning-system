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

The MCP server is not just a viewer backend. Its query/impact tools are the more valuable integration point for JCode.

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
| [Code System Graph](https://github.com/dertin/code-system-graph) | 1.2.1; Apache-2.0 | Cross-repository services, API, event, schema, package, and architecture-contract graph | Local MCP; Windows x64 binary available; source build requires Rust 1.96 | **Future candidate** if the system spans multiple repositories |
| [Codebase Graph MCP](https://github.com/0xbyt4/codebase-graph-mcp) | 0.4.3; MIT | File dependency graph plus Git churn, co-change, and activity signals; 12 MCP tools reported | Local MCP; Node 20+; no paid API required | **Complementary candidate** for change-risk/history, not a replacement for symbol graph |
| [OpenFlowKit](https://github.com/openflowkit/openflowkit) | 2.2.0; MIT | Architecture canvas, code-as-diagram, agent/MCP editing, diagram validation | Local-first; Node 22.22+; broad application dependency tree | **Do not add by default**; overlaps with the current map and adds a large UI/runtime surface |
| [CodeFlow](https://github.com/codeflow-labs/codeflow) | Repository license and current release need a separate verification pass | Offline browser-based repository map, blast-radius and ownership views, security/health signals | Human-facing browser workflow; no verified JCode MCP path in this audit | **Watchlist**, not an agent backend |
| [GitDiagram](https://github.com/ahmedkhaleel2004/gitdiagram) | MIT | Fast repository architecture diagrams and hosted MCP workflow | Hosted workflow is not the default for private/offline source; self-hosting requires additional infrastructure | **Not selected** for the local-first setup |

### Candidate-specific caveats

- **Atlas:** its 62-task / 11-repository benchmark is an upstream claim, not an independent result. The source-mode MCP server and Windows desktop app are separate deployment paths. Test the source-mode MCP server on the actual Windows laptop before relying on it.
- **repo-graph-mcp:** the README's token-saving benchmark is self-reported. It is attractive for symbol-level call/test tracing, but language coverage and Windows installation need direct tests.
- **Code System Graph:** the strongest candidate for cross-repository architecture contracts, but that capability is not yet a demonstrated requirement for the current single-repository map. Do not install Rust tooling just to obtain another visualization.
- **Codebase Graph MCP:** potentially useful for Git churn and co-change risk that Graphify does not emphasize. Its file-level graph is not a substitute for symbol-level evidence.
- **OpenFlowKit:** a capable product, but the current problem is not a lack of diagramming UI. Adopting it now would add another interface and a large dependency surface.
- **CodeFlow / GitDiagram:** useful references for UX and visualization, but neither is currently selected as the JCode code-intelligence backend.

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

## Fair benchmark plan

Compare Graphify 0.9.124, Atlas source MCP at a pinned commit, and repo-graph-mcp 0.1.0 at a pinned commit on the same SÁCH TRỜI commit.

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
| Self-contained map builder | Unit tests added; CI validation in progress |
| Artifact packaging | Workflow updated to include the operational map and native viewer; awaiting final artifact inspection |
| JCode Graphify MCP skill | Added to project |
| Windows setup script and guide | Added; Windows parser/dry-run validation pending |
| Atlas / repo-graph-mcp benchmark | Not yet run |
| Merge to main / Pages deployment | Not performed |

## Sources

- Graphify: https://github.com/Graphify-Labs/graphify
- Atlas: https://github.com/yoavkozokabab-blip/atlas-repo
- repo-graph-mcp: https://github.com/MartinCastroAlvarez/repo-graph-mcp
- Code System Graph: https://github.com/dertin/code-system-graph
- Codebase Graph MCP: https://github.com/0xbyt4/codebase-graph-mcp
- OpenFlowKit: https://github.com/openflowkit/openflowkit
- CodeFlow: https://github.com/codeflow-labs/codeflow
- GitDiagram: https://github.com/ahmedkhaleel2004/gitdiagram
- JCode MCP configuration: https://github.com/cnjack/jcode
