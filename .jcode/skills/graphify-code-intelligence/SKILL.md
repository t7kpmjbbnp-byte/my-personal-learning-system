---
name: graphify-code-intelligence
description: Use the local Graphify MCP graph to find source evidence, dependencies, call paths, and change impact before editing code.
slash: /graphify
---

# Graphify Code Intelligence

Use this skill when a task touches code, architecture, debugging, tests, or pull-request impact.

## Operating rule

Use the graph to narrow the search, then verify every important conclusion in the actual source and tests. The graph is an index, not a substitute for reading code or running tests.

## Before changing code

1. Check whether the Graphify MCP tools are available. If they are unavailable, say so briefly and use targeted repository search; do not pretend the graph was queried.
2. Call `graph_stats` to understand graph size and confirm that a graph is loaded.
3. Call `query_graph` with the task as the question. Prefer a small result:
   - `mode="bfs"`
   - `depth=2` initially
   - `token_budget=6000` initially
   - `context_filter=["code"]` when the task is code-focused
   - pass known file paths or symbols in `seeds` when available
4. For each candidate file to change, call `affected(file_path, depth=2)` before editing. Use the result to identify direct and transitive dependents and likely tests.
5. Use `shortest_path(source, target)` when the task requires tracing a flow between two known symbols or files.
6. Use `get_neighbors(node_id, direction="both", limit=20)` and `get_node(node_id)` for local relationships.
7. Use `get_section(file_path, start_line, end_line, max_chars=12000)` to inspect the exact source range. Confirm important claims against the actual file and tests.

## During implementation

- Do not dump the entire graph into context. Query the smallest useful subgraph.
- Report file paths, symbol names, relation types, and line evidence.
- Distinguish `EXTRACTED` from `INFERRED`. Treat inferred edges as hypotheses until verified in source.
- Treat `contains` and `method` as structural relations, not automatically as cross-file dependencies.
- A Graphify `community_name` is an algorithmic cluster, not necessarily a business domain or software module.
- A file missing from the graph is `not indexed / unknown`, not proof that it has no dependencies.
- Do not use the graph alone to declare a change safe.

## After implementation

1. Re-run `affected` for changed files and review whether the predicted impact matches the actual diff.
2. Use `query_graph` to locate relevant tests, then run the tests themselves.
3. If the graph is stale, refresh it with:
   `Setup-Graphify-JCode-MCP.ps1 -RefreshOnly`
   The Graphify MCP server watches the graph file and reloads changed graph data; a JCode restart should not be necessary. For this repository, omit `project_path` to use the configured default graph. To query another worktree/repository, pass its absolute root as `project_path`; that directory must contain `graphify-out/graph.json`.
4. Report which tests ran and which impact claims were verified. Do not claim a test passed unless it actually ran.

## Useful tools

- `graph_stats`: graph size and health.
- `query_graph`: task-oriented subgraph retrieval.
- `affected`: reverse dependency / blast-radius analysis.
- `shortest_path`: trace a route between two nodes.
- `get_node`, `get_neighbors`, `get_section`: inspect exact evidence.
- `get_community`, `god_nodes`: use only when cluster structure or high-centrality nodes help answer the task.
- `import_cycles`: use for dependency-cycle audits.
- `get_pr_impact`, `triage_prs`, `list_prs`: use only when the user explicitly asks for PR analysis; never post or modify a PR without authorization.

## Required task summary

Before a code change, summarize:
- target files and symbols;
- important incoming/outgoing relations;
- likely affected files and tests;
- any unindexed or inferred evidence.

After a code change, summarize:
- files changed;
- impact rechecked;
- tests actually executed;
- remaining unknowns.
