#!/usr/bin/env python3
"""End-to-end smoke test for Graphify's read-only MCP stdio server."""
from __future__ import annotations

import asyncio
import sys
from pathlib import Path

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client


async def main() -> int:
    if len(sys.argv) != 2:
        raise SystemExit("Usage: test_graphify_mcp_stdio.py <path-to-graph.json>")

    graph_path = Path(sys.argv[1]).resolve()
    if not graph_path.is_file() or graph_path.suffix != ".json":
        raise SystemExit(f"Invalid Graphify graph path: {graph_path}")

    server = StdioServerParameters(
        command=sys.executable,
        args=["-m", "graphify.serve", "--graph", str(graph_path)],
    )
    async with stdio_client(server) as (read_stream, write_stream):
        async with ClientSession(read_stream, write_stream) as session:
            await session.initialize()
            catalog = await session.list_tools()
            names = {tool.name for tool in catalog.tools}
            required = {
                "query_graph",
                "affected",
                "get_node",
                "get_neighbors",
                "get_community",
                "shortest_path",
                "graph_stats",
                "import_cycles",
            }
            missing = sorted(required - names)
            if missing:
                raise RuntimeError(f"Graphify MCP is missing expected tools: {missing}")

            stats = await session.call_tool("graph_stats", {})
            if stats.is_error:
                raise RuntimeError(f"graph_stats failed: {stats.content}")

            impact = await session.call_tool(
                "affected",
                {"target": "SyncWriteCoordinator", "depth": 1},
            )
            if impact.is_error:
                raise RuntimeError(f"affected(SyncWriteCoordinator) failed: {impact.content}")
            impact_text = "\n".join(
                item.text for item in impact.content if getattr(item, "text", None)
            )
            if "SyncWriteCoordinator" not in impact_text and "affected" not in impact_text.lower():
                raise RuntimeError("affected returned no identifiable impact result.")

            print(f"Graphify MCP handshake: OK ({len(names)} tools discovered)")
            print("Read-only graph_stats call: OK")
            print("Read-only affected(SyncWriteCoordinator, depth=1) call: OK")
    return 0


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
