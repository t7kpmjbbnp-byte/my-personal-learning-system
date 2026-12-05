#!/usr/bin/env python3
"""Evaluate Atlas source-mode MCP on the same SÁCH TRỜI checkout as Graphify."""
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


async def exercise(atlas_root: Path, repo_root: Path) -> dict[str, str]:
    from mcp import ClientSession, StdioServerParameters
    from mcp.client.stdio import stdio_client

    params = StdioServerParameters(
        command=sys.executable,
        args=["-m", "atlas_desktop.mcp_server"],
        cwd=str(atlas_root),
        env={**os.environ, "PYTHONUTF8": "1"},
    )
    async with stdio_client(params) as (read_stream, write_stream):
        async with ClientSession(read_stream, write_stream) as session:
            await session.initialize()
            listed = await session.list_tools()
            names = {item.name for item in listed.tools}
            required = {
                "atlas_scan_repo",
                "atlas_build_context_pack",
                "atlas_what_breaks",
                "atlas_root_cause",
                "atlas_repo_health",
            }
            missing = sorted(required - names)
            if missing:
                raise RuntimeError(f"Atlas MCP missing expected tools: {missing}")

            scan = _text(await session.call_tool(
                "atlas_scan_repo",
                arguments={"repo_path": str(repo_root)},
            ))
            if not scan.strip():
                raise RuntimeError("Atlas scan returned no content")

            context = _text(await session.call_tool(
                "atlas_build_context_pack",
                arguments={
                    "repo_path": str(repo_root),
                    "task": "Trace the SÁCH TRỜI cloud progress synchronization flow from the browser client through the Worker to persistent storage. Identify the relevant source files and tests.",
                    "max_files": 10,
                },
            ))
            if not context.strip():
                raise RuntimeError("Atlas context pack returned no content")

            impact = _text(await session.call_tool(
                "atlas_what_breaks",
                arguments={
                    "repo_path": str(repo_root),
                    "target": "sync-worker/src/index.js",
                },
            ))
            if not impact.strip():
                raise RuntimeError("Atlas impact analysis returned no content")

            root_cause = _text(await session.call_tool(
                "atlas_root_cause",
                arguments={
                    "repo_path": str(repo_root),
                    "error": "TypeError: Cannot read properties of undefined (reading 'topicId')\n    at SyncWriteCoordinator.handleRequest (sync-worker/src/index.js:666:15)\n    at Object.fetch (sync-worker/src/index.js:779:18)",
                },
            ))
            if not root_cause.strip():
                raise RuntimeError("Atlas root-cause analysis returned no content")

            health = _text(await session.call_tool(
                "atlas_repo_health",
                arguments={"repo_path": str(repo_root)},
            ))
            if not health.strip():
                raise RuntimeError("Atlas repository health returned no content")

            return {
                "tools": ", ".join(sorted(names)),
                "scan": scan[:1600],
                "context_pack": context[:5000],
                "what_breaks": impact[:3000],
                "root_cause": root_cause[:3000],
                "repo_health": health[:2000],
            }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--atlas-root", type=Path, required=True)
    parser.add_argument("--repo-root", type=Path, required=True)
    args = parser.parse_args()
    atlas_root = args.atlas_root.resolve()
    repo_root = args.repo_root.resolve()
    if not (atlas_root / "atlas_desktop" / "mcp_server").is_dir():
        raise FileNotFoundError("Atlas source checkout does not contain atlas_desktop/mcp_server")
    result = asyncio.run(exercise(atlas_root, repo_root))
    print("Atlas source-mode MCP candidate smoke test: PASS")
    for key, value in result.items():
        print(f"--- {key} ---")
        print(value)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
