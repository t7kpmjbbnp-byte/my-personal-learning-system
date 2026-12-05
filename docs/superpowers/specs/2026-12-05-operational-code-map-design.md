# Operational Code Intelligence Map — Design

## Intent

Turn the existing SÁCH TRỜI architecture map into a practical work surface. A user or coding agent should be able to move from a system component to the exact source files, symbols, direct dependencies, dependents, and evidence without opening a 1,671-node graph first.

## Why this change

The repository already has a curated operational map in `03_KNOWLEDGE_GRAPH/command-center.html`. It groups components by workflow stage and shows responsibilities, declared inputs/outputs, relationships, and source-file references. This is a better default entry point than a raw code graph.

The Graphify pilot has already produced a full-repository graph (1,671 nodes, 3,172 edges, 78 structural communities; 141 source files represented in the previous run). However, the separate `graphify-map.html` adapter does not match Graphify's actual JSON schema:
- Graphify nodes use `source_file` and `source_location`; the adapter ignores both.
- Graphify edges use `relation`; the adapter ignores it.
- The existing browser test uses a different mock schema and therefore does not catch the mismatch.
- The Graphify workflow uploads the native Graphify HTML/JSON but not the custom operational map.

The current workflow pins Graphify 0.9.124. Upstream branch `v8` currently reports 0.9.126. The pin will not be upgraded until the same-repository regression checks are run against the candidate version.

## Goals

1. Keep `command-center.html` as the simple primary map.
2. Enrich each selected component with Graphify-derived code evidence:
   - declared source-file coverage versus files represented in the code graph;
   - symbols found in those files;
   - direct cross-file calls/imports/references and their direction;
   - exact source file and line links;
   - Graphify confidence and structural community metadata.
3. Distinguish missing graph evidence from proof that no dependency exists.
4. Make the generated map self-contained so opening the HTML does not require manually selecting `graph.json`.
5. Keep the full Graphify graph as an optional advanced view, not the default interface.
6. Prepare a local stdio MCP integration path for JCode, using its existing MCP support and default user approval.
7. Audit promising alternatives (Atlas, repo-graph-mcp, Code System Graph, Codebase Graph MCP, OpenFlowKit, CodeFlow) and benchmark only the candidates that add measurable value.

## Non-goals

- No new hosted graph service, cloud database, paid API, or LLM requirement for code-only extraction.
- No automatic upload of private source code.
- No deployment to GitHub Pages, Worker deployment, merge to `main`, or changes to learner progress/data.
- No adoption of React Flow, Cytoscape, ELK, or another renderer unless a benchmark demonstrates a real UX/performance benefit.
- No claim that Graphify structural communities are business/domain modules.
- No transitive-impact claim from a simple one-hop UI calculation; use the engine's impact query for full impact analysis.

## Approaches considered

### A. Use the raw Graphify viewer as the only map

This preserves upstream behavior and its community-color picker, but leaves the user to navigate a large code graph and does not connect code evidence to the curated system components.

### B. Replace Graphify with Atlas or another MCP graph engine

Atlas offers task-oriented context packs and impact analysis; repo-graph-mcp offers symbol callers/callees and test tracing. Both are promising, but neither has yet been independently benchmarked on SÁCH TRỜI. Replacing the existing engine now would be premature.

### C. Keep the curated command center and use Graphify as its evidence layer (selected)

This preserves the simple workflow-oriented map, adds source-backed code intelligence only when a component is selected, and keeps the full code graph available as an advanced view. Atlas and repo-graph-mcp are benchmark candidates; production integration will use one primary engine unless evidence justifies a complementary role.

## Architecture

- `command-center.html`: user-facing system map and component inspector.
- `graphify-code-intelligence.js`: pure normalization and aggregation helpers for Graphify's real `nodes` / `links` schema.
- `build_operational_map.py`: generates a self-contained HTML artifact by embedding a compact, code-only Graphify graph and build metadata; generated data is not committed to the repository.
- Native Graphify `graph.html`: advanced code-graph view, including the existing per-community color controls. Do not maintain a second custom graph viewer.
- JCode: local stdio MCP connection to the selected code-intelligence engine. Do not commit a project-level MCP config that silently launches third-party tools for every contributor; provide an explicit local setup guide/script instead.
- CI: build the graph, generate the operational map artifact, run schema/unit/browser checks, and upload the artifact. Do not deploy it.

## Data and trust rules

- Read Graphify node fields `id`, `label`, `source_file`, `source_location`, `file_type`, `community`, and `community_name`.
- Read edge fields `source`, `target`, `relation`, `confidence`, and `confidence_score`.
- Exclude structural `contains` / `method` edges from cross-file dependency summaries; preserve them in the advanced graph.
- Show `EXTRACTED` and `INFERRED` as distinct evidence states.
- A declared source file absent from the graph is “not indexed / unknown”, never “no dependencies”.
- Generate GitHub source links against the exact `built_at_commit` SHA and the parsed line number.
- Code-only mode remains the default; documents, PDFs, images, and learner data are not added to this graph.

## Acceptance criteria

1. The operational map loads its embedded graph without a manual file-picker action.
2. Selecting a component shows mapped/unmapped source-file counts, symbol count, direct dependency/dependent summaries, and source links with line anchors.
3. The map displays evidence confidence and does not convert missing graph data into a “safe/no dependency” assertion.
4. A fixture using Graphify's actual `source_file`, `source_location`, `community_name`, and `relation` fields passes tests.
5. The redundant custom `graphify-map.html` prototype and its schema-mismatched test are retired; the native Graphify viewer remains the only advanced graph view.
6. The generated artifact includes the self-contained operational map, native Graphify viewer, graph report, and build metadata.
7. JCode's local MCP setup is documented with stdio transport, read-only usage guidance, and approval preserved.
8. Atlas and repo-graph-mcp are evaluated on the same SÁCH TRỜI tasks before any replacement decision.
9. All changes remain on the isolated working branch; no merge or deployment occurs.
