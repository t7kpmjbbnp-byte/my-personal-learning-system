#!/usr/bin/env python3
"""Smoke-test Graphify's local stdio MCP server against a real repository graph."""
from __future__ import annotations

import argparse
import asyncio
import json
import os
import shutil
import sys
from pathlib import Path
from typing import Any


def _result_text(result: Any) -> str:
    blocks = getattr(result, "content", []) or []
    return "\n".join(
        str(getattr(block, "text", ""))
        for block in blocks
        if getattr(block, "text", None) is not None
    )


async def _exercise_server(repo_root: Path, graph_path: Path, graph: dict[str, Any]) -> dict[str, str]:
    from mcp import ClientSession, StdioServerParameters
    from mcp.client.stdio import stdio_client

    server = StdioServerParameters(
        command=sys.executable,
        args=["-m", "graphify.serve", str(graph_path)],
        env={**os.environ, "GRAPHIFY_QUERY_LOG_DISABLE": "1"},
        cwd=str(repo_root),
    )
    async with stdio_client(server) as (read_stream, write_stream):
        async with ClientSession(read_stream, write_stream) as session:
            await session.initialize()
            listed = await session.list_tools()
            tool_names = {tool.name for tool in listed.tools}
            required = {"graph_stats", "query_graph", "affected", "get_node", "get_neighbors", "get_community", "god_nodes", "import_cycles", "shortest_path"}
            missing = sorted(required - tool_names)
            if missing:
                raise RuntimeError(f"Graphify MCP is missing expected tools: {missing}")

            stats = _result_text(await session.call_tool("graph_stats", arguments={}))
            if not stats.strip():
                raise RuntimeError("Graphify MCP graph_stats returned no content.")

            source_node = next(
                (
                    node for node in graph.get("nodes", [])
                    if node.get("source_file") == "sync-worker/src/index.js"
                    and node.get("source_location")
                    and node.get("file_type") == "code"
                ),
                None,
            )
            if source_node is None:
                raise RuntimeError("No source-backed Graphify node found for sync-worker/src/index.js.")

            query = _result_text(await session.call_tool(
                "query_graph",
                arguments={
                    "question": "Trace the Question Bank API implementation and its related tests",
                    "mode": "bfs",
                    "depth": 2,
                    "token_budget": 6000,
                    "seeds": [str(source_node["id"])],
                    "demote_docs": True,
                },
            ))
            if not query.strip() or "NODE " not in query:
                raise RuntimeError(f"Graphify MCP query_graph did not return graph nodes: {query[:500]}")

            affected = _result_text(await session.call_tool(
                "affected",
                arguments={"target": "sync-worker/src/index.js", "depth": 2},
            ))
            if not affected.strip() or "Affected nodes" not in affected:
                raise RuntimeError(f"Graphify MCP affected returned no impact result: {affected[:500]}")

            if "question-bank-api.test.js" not in query and "question-bank-api.test.js" not in affected:
                raise RuntimeError("Graphify impact context did not surface the Question Bank API test.")
            if "sync-worker/test/api.test.js" not in affected:
                raise RuntimeError("Graphify impact analysis did not surface the Worker API test suite.")

            node_details = _result_text(await session.call_tool(
                "get_node",
                arguments={"node_id": str(source_node["id"])},
            ))
            if "sync-worker/src/index.js" not in node_details or "Source:" not in node_details:
                raise RuntimeError(
                    f"Graphify MCP get_node did not resolve source-backed code node: {node_details[:500]}"
                )

            neighbors = _result_text(await session.call_tool(
                "get_neighbors",
                arguments={"node_id": str(source_node["id"]), "token_budget": 1200},
            ))
            if not neighbors.strip():
                raise RuntimeError("Graphify MCP get_neighbors returned no content.")

            community_id = source_node.get("community")
            if community_id is None:
                raise RuntimeError("Source node has no Graphify community ID.")
            community = _result_text(await session.call_tool(
                "get_community",
                arguments={"community_id": int(community_id), "token_budget": 1200},
            ))
            if not community.strip():
                raise RuntimeError("Graphify MCP get_community returned no content.")

            hubs = _result_text(await session.call_tool(
                "god_nodes", arguments={"top_n": 5}
            ))
            if not hubs.strip():
                raise RuntimeError("Graphify MCP god_nodes returned no content.")

            cycles = _result_text(await session.call_tool(
                "import_cycles", arguments={"max_cycle_length": 5, "top_n": 5}
            ))
            if not cycles.strip():
                raise RuntimeError("Graphify MCP import_cycles returned no content.")

            path_result = _result_text(await session.call_tool(
                "shortest_path",
                arguments={
                    "source": "SyncWriteCoordinator",
                    "target": "question-bank-api.test.js",
                    "max_hops": 6,
                    "undirected": True,
                },
            ))
            if not path_result.strip():
                raise RuntimeError("Graphify MCP shortest_path returned no content.")

            return {
                "tools": ", ".join(sorted(tool_names)),
                "graph_stats": stats[:1200],
                "query_graph": query[:1800],
                "affected": affected[:1800],
                "get_node": node_details[:1200],
                "get_neighbors": neighbors[:1200],
                "get_community": community[:1200],
                "god_nodes": hubs[:1200],
                "import_cycles": cycles[:1200],
                "shortest_path": path_result[:1200],
            }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo-root", type=Path, required=True)
    parser.add_argument("--graph-json", type=Path, required=True)
    args = parser.parse_args()

    repo_root = args.repo_root.resolve()
    source_graph = args.graph_json.resolve()
    if not source_graph.is_file():
        raise FileNotFoundError(source_graph)

    local_graph_dir = repo_root / "graphify-out"
    local_graph_path = local_graph_dir / "graph.json"
    if local_graph_dir.exists():
        raise RuntimeError(
            f"Refusing to overwrite existing {local_graph_dir}; "
            "the CI smoke test expects a clean ignored output directory."
        )

    graph = json.loads(source_graph.read_text(encoding="utf-8"))
    local_graph_dir.mkdir(parents=True)
    shutil.copy2(source_graph, local_graph_path)
    try:
        results = asyncio.run(_exercise_server(repo_root, local_graph_path, graph))
        print("Graphify MCP stdio smoke test: PASS")
        for key, value in results.items():
            print(f"--- {key} ---")
            print(value)
        return 0
    finally:
        shutil.rmtree(local_graph_dir, ignore_errors=True)


if __name__ == "__main__":
    raise SystemExit(main())
