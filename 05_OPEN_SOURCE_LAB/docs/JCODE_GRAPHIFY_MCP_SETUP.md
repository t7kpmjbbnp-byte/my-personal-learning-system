# Graphify MCP for JCode

## What this adds

This connects JCode to the repository's local Graphify code graph through MCP `stdio`. JCode can query dependencies, call paths, source sections, communities, and change impact before a worker starts editing files.

- No hosted graph service or HTTP port.
- No paid API or LLM is required for code-only extraction, clustering, or MCP queries.
- Source code and graph data stay on the local machine.
- The Python virtual environment and previous-graph backup are stored under `%LOCALAPPDATA%\SachTroi\graphify-mcp`.
- The generated graph is stored in the ignored repository folder `graphify-out/graph.json` so Graphify can resolve source-file paths correctly. It is regenerated and must not be committed.
- The MCP server reloads the graph when the graph JSON changes.
- JCode's normal tool approval behavior remains enabled; this setup does not enable auto-approval.

## One-time setup (Windows)

Prerequisites:
- JCode CLI available in `PATH`.
- Python 3.11.5 or newer.
- The repository checked out locally.

From the repository root, run:

```powershell
pwsh -ExecutionPolicy Bypass -File .\05_OPEN_SOURCE_LAB\windows\Setup-Graphify-JCode-MCP.ps1
```

The script:
1. Creates an isolated Python virtual environment under Local AppData.
2. Creates the ignored `graphify-out/` folder in the repository for the graph.
3. Installs the currently tested pin `graphifyy[mcp]==0.9.124`.
4. Builds a code-only graph and clusters without LLM labeling.
5. Backs up the existing JCode config before registering the local MCP server.
6. Adds a server named `graphify` using `stdio`. JCode tests the MCP connection and loads its tool list before saving the server configuration.

Use `-DryRun` to inspect the paths and commands without installing or changing configuration:

```powershell
pwsh -ExecutionPolicy Bypass -File .\05_OPEN_SOURCE_LAB\windows\Setup-Graphify-JCode-MCP.ps1 -DryRun
```

If a Graphify server already exists in JCode, the script asks before replacing it. Use `-Force` only when replacement is intended; the config is backed up first.

## Refresh after code changes

```powershell
pwsh -ExecutionPolicy Bypass -File .\05_OPEN_SOURCE_LAB\windows\Setup-Graphify-JCode-MCP.ps1 -RefreshOnly
```

This rebuilds `graphify-out/graph.json` without changing JCode configuration. Graphify MCP reloads the updated graph JSON, so the running JCode session should not need to be restarted. Keep the graph in this repository folder: moving it to Local AppData breaks source-section path resolution.

## Recommended agent behavior

The project skill at `.jcode/skills/graphify-code-intelligence/SKILL.md` tells JCode to:
- query a small subgraph before opening many files;
- run `affected` before editing a file;
- inspect exact source ranges with `get_section`;
- distinguish extracted from inferred edges;
- treat missing graph coverage as unknown;
- re-run impact analysis and targeted tests after changes.

Useful MCP tools include `query_graph`, `affected`, `shortest_path`, `get_neighbors`, `get_section`, `graph_stats`, and `import_cycles`.

After setup, verify with `jcode mcp list` and `jcode doctor`. In a JCode session, `/graphify` loads the project skill; ordinary code tasks should also trigger it from its description. The skill requires graph evidence before edits and source/test verification after edits.

## Version and verification status

The local setup deliberately pins Graphify 0.9.124, the version used by the current full-repository CI run. Upstream v8 reports 0.9.126; it will be considered after a same-repository regression comparison. The MCP setup script is prepared for Windows but has not been run on the user's laptop. Do not describe JCode as connected until the user runs the setup and confirms that `jcode mcp list` shows `graphify`.

## Rollback

The script creates a timestamped backup of `~/.jcode/config.json` before registration. The ignored `graphify-out/` folder can be deleted to remove generated graph data; the Python environment is separate under Local AppData. To remove the server, use:

```powershell
jcode mcp remove graphify
```

Restore the backup config if needed. Delete the ignored `graphify-out/` folder to remove generated graph data. Delete `%LOCALAPPDATA%\SachTroi\graphify-mcp` to remove the isolated Python environment and previous-graph backup. Neither action affects tracked source or learning data.
