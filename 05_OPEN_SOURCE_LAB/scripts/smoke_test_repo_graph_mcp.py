#!/usr/bin/env python3
"""Evaluate repo-graph-mcp as a local symbol-level MCP candidate on SÁCH TRỜI."""
from __future__ import annotations

import argparse
import asyncio
import json
import os
import sys
from pathlib import Path
from typing import Any


def _text(result: Any) -> str:
    return "\n".join(
        str(getattr(block, "text", ""))
        for block in (getattr(result, "content", []) or [])
        if getattr(block, "text", None) is not None
    )


async def exercise(root: Path) -> dict[str, str]:
    from mcp import ClientSession, StdioServerParameters
    from mcp.client.stdio import stdio_client

    params = StdioServerParameters(
        command="repo-graph",
        args=["serve", "--root", str(root), "--no-index"],
        cwd=str(root),
        env={**os.environ, "PYTHONUTF8": "1"},
    )
    async with stdio_client(params) as (read_stream, write_stream):
        async with ClientSession(read_stream, write_stream) as session:
            await session.initialize()
            tools = await session.list_tools()
            names = {item.name for item in tools.tools}
            required = {"stats", "search", "find_symbol", "impact", "tests_for", "source"}
            missing = sorted(required - names)
            if missing:
                raise RuntimeError(f"repo-graph MCP missing expected tools: {missing}")

            stats = _text(await session.call_tool("stats", arguments={}))
            if not stats.strip():
                raise RuntimeError("stats returned no content")

            search = _text(await session.call_tool(
                "search", arguments={"query": "sync", "limit": 8}
            ))
            if not search.strip():
                raise RuntimeError("search returned no content")

            # Find a concrete symbol from indexed source, then use its stable ID
            # to exercise source, impact and test discovery without hard-coded symbols.
            payload = json.loads(search)
            candidates = payload.get("matches", []) if isinstance(payload, dict) else []
            if not candidates and isinstance(payload, list):
                candidates = payload
            symbol = next(
                (item.get("id") or item.get("symbol") for item in candidates
                 if isinstance(item, dict) and (item.get("id") or item.get("symbol"))),
                None,
            )
            if symbol:
                source = _text(await session.call_tool(
                    "source", arguments={"symbol": symbol, "context": 1, "max_lines": 40}
                ))
                impact = _text(await session.call_tool(
                    "impact", arguments={"symbol": symbol, "depth": 2, "limit": 30}
                ))
                tests = _text(await session.call_tool(
                    "tests_for", arguments={"symbol": symbol, "depth": 2, "limit": 20}
                ))
                if not source.strip() or not impact.strip() or not tests.strip():
                    raise RuntimeError("source/impact/tests_for returned empty output")
                if "sync-worker/src/index.js" not in source:
                    raise RuntimeError("source lookup did not resolve to the Worker source file")
                if "sync-worker/test/api.test.js" not in impact or "sync-worker/test/api.test.js" not in tests:
                    raise RuntimeError("impact/test discovery did not surface the Worker API tests")
            else:
                source = "SKIPPED: no symbol candidate returned by search"
                impact = "SKIPPED: no symbol candidate returned by search"
                tests = "SKIPPED: no symbol candidate returned by search"

            return {
                "tools": ", ".join(sorted(names)),
                "stats": stats[:1200],
                "search": search[:1800],
                "selected_symbol": str(symbol or "none"),
                "source": source[:1200],
                "impact": impact[:1200],
                "tests_for": tests[:1200],
            }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo-root", type=Path, required=True)
    args = parser.parse_args()
    root = args.repo_root.resolve()
    if not root.is_dir():
        raise NotADirectoryError(root)
    result = asyncio.run(exercise(root))
    print("repo-graph-mcp candidate smoke test: PASS")
    for key, value in result.items():
        print(f"--- {key} ---")
        print(value)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
