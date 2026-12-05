# Graphify operational workbench — SÁCH TRỜI

**Purpose:** turn the graph from a visualization into a practical codebase workbench. The HTML is for navigation; the CLI and MCP tools are for precise investigation.

## Daily commands (Windows PowerShell)

Install the same pinned version used by CI:

```powershell
py -3.12 -m pip install "graphifyy==0.9.126"
```

Run from the extracted artifact folder:

```powershell
# Find relevant files and relationships for a task
py -3.12 -m graphify query "where is session authentication handled?" --graph ".\graphify-out\graph.json"

# Explain one symbol or file
py -3.12 -m graphify explain "SyncWriteCoordinator" --graph ".\graphify-out\graph.json"

# Estimate blast radius before editing
py -3.12 -m graphify affected "src/path/to/file.py" --depth 2 --graph ".\graphify-out\graph.json"

# Trace the shortest connection between two components
py -3.12 -m graphify path "ComponentA" "ComponentB" --graph ".\graphify-out\graph.json"

# Find architectural hubs and circular imports
py -3.12 -m graphify god-nodes --top 20 --graph ".\graphify-out\graph.json"
py -3.12 -m graphify cycles --graph ".\graphify-out\graph.json"
```

Replace example names with labels or paths that exist in the generated graph. A successful command is evidence of a graph match, not proof that a code change is correct; inspect the cited source and run targeted tests.

## Keep a local checkout current

Run these from the repository checkout, not the extracted artifact:

```powershell
py -3.12 -m graphify update .
```

For an active development session, optionally run the watcher:

```powershell
py -3.12 -m graphify watch .
```

Do not run multiple rebuilders against the same output directory concurrently.

## Optional: connect an MCP-compatible agent

Graphify exposes read-only graph tools including query_graph, affected, get_node, get_neighbors, get_community, god_nodes, graph_stats, shortest_path and import_cycles.

Install the optional MCP dependency:

```powershell
py -3.12 -m pip install "graphifyy[mcp]==0.9.126"
py -3.12 -c "import sys; print(sys.executable)"
```

Use the printed Python executable and the absolute path to graphify-out/graph.json in the MCP client's stdio server configuration:

```json
{
  "mcpServers": {
    "graphify": {
      "command": "ABSOLUTE_PATH_TO_PYTHON",
      "args": ["-m", "graphify.serve", "ABSOLUTE_PATH_TO_GRAPH_JSON"]
    }
  }
}
```

This configures Graphify for an MCP-compatible client. It does not by itself prove JCode is connected; JCode requires a configured MCP client or explicit local-process adapter and an end-to-end test.

## Evidence feedback loop — only after real work

Graphify provides save-result and reflect to record the outcome of graph-assisted investigations and aggregate repeated signals. Use them only after a human or test verifies the result. Never create synthetic or unverified feedback, and keep this work-memory separate from SÁCH TRỜI learner progress and Event Log.

## Scope and limits

- This build indexes supported code files only. PDFs, images and medical learning content are intentionally outside this code graph.
- Graphify communities are structural clusters, not authoritative business domains such as JCode, Orchestrator or Learning Engine.
- Query results are navigation evidence, not proof of correctness. Inspect source lines and run targeted tests before changing or merging code.
- This pilot does not install MCP, start a daemon, merge to main, or deploy.
