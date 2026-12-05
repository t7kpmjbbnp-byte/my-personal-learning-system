#!/usr/bin/env python3
"""Evaluate GitNexus local MCP on SÁCH TRỜI without modifying agent instruction files."""
from __future__ import annotations

import argparse
import asyncio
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
        command="npx",
        args=["--yes", "gitnexus@1.6.13-rc.256", "mcp"],
        cwd=str(root),
        env={**os.environ, "CI": "1", "GITNEXUS_MCP_DEFAULT_MAX_TOKENS": "6000"},
    )
    async with stdio_client(params) as (read_stream, write_stream):
        async with ClientSession(read_stream, write_stream) as session:
            await session.initialize()
            listed = await session.list_tools()
            names = {item.name for item in listed.tools}
            required = {"list_repos", "query", "context", "impact", "trace", "detect_changes"}
            missing = sorted(required - names)
            if missing:
                raise RuntimeError(f"GitNexus MCP missing expected tools: {missing}")

            repos = _text(await session.call_tool("list_repos", arguments={"limit": 10, "offset": 0}))
            if not repos.strip() or root.name not in repos:
                raise RuntimeError(f"GitNexus MCP did not discover the indexed checkout: {repos[:500]}")

            query = _text(await session.call_tool(
                "query",
                arguments={
                    "search_query": "Question Bank API cloud progress synchronization",
                    "task_context": "Trace the browser-to-Worker progress sync and identify relevant tests",
                    "goal": "Find Worker API implementation, callers, and tests",
                    "limit": 5,
                    "max_symbols": 15,
                    "include_content": False,
                },
            ))
            if not query.strip():
                raise RuntimeError("GitNexus query returned no content")
            query_status = (
                "DEGRADED: FTS extension unavailable; keyword search is not usable"
                if "FTS extension failed to load" in query or "keyword search degraded" in query
                else ("PASS: Worker-related search results returned" if "sync-worker" in query else "CHECK: query returned content but did not identify the Worker path")
            )
            if query_status.startswith("CHECK:"):
                raise RuntimeError(f"GitNexus query did not return Worker-related results: {query[:800]}")

            context = _text(await session.call_tool(
                "context",
                arguments={
                    "name": "SyncWriteCoordinator",
                    "file_path": "sync-worker/src/index.js",
                    "include_content": True,
                },
            ))
            if not context.strip() or "sync-worker/src/index.js" not in context:
                raise RuntimeError(f"GitNexus context did not resolve the Worker symbol: {context[:800]}")

            impact = _text(await session.call_tool(
                "impact",
                arguments={
                    "target": "SyncWriteCoordinator",
                    "file_path": "sync-worker/src/index.js",
                    "direction": "upstream",
                    "maxDepth": 2,
                    "includeTests": True,
                    "limit": 40,
                },
            ))
            if not impact.strip():
                raise RuntimeError("GitNexus impact returned no content")
            if "api.test.js" not in impact and "question-bank-api.test.js" not in impact:
                raise RuntimeError(f"GitNexus impact did not surface Worker API tests: {impact[:1000]}")

            changes = _text(await session.call_tool(
                "detect_changes",
                arguments={"scope": "all"},
            ))
            if not changes.strip():
                raise RuntimeError("GitNexus detect_changes returned no content")

            return {
                "tools": ", ".join(sorted(names)),
                "list_repos": repos[:1600],
                "query_status": query_status,
                "query": query[:4000],
                "context": context[:4000],
                "impact": impact[:4000],
                "detect_changes": changes[:2000],
            }


def main() -> int:
    # GitNexus emits Unicode arrows and other symbols; Windows runners may
    # default to a legacy console code page unless stdout is explicitly UTF-8.
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    if hasattr(sys.stderr, "reconfigure"):
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo-root", type=Path, required=True)
    args = parser.parse_args()
    root = args.repo_root.resolve()
    if not (root / ".git").exists():
        raise RuntimeError("GitNexus test requires a Git checkout")
    result = asyncio.run(exercise(root))
    print("GitNexus MCP candidate smoke test: PASS")
    for key, value in result.items():
        print(f"--- {key} ---")
        print(value)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
