#!/usr/bin/env python3
"""Smoke-test codebase-graph-mcp against the SÁCH TRỜI repository."""
from __future__ import annotations

import argparse
import asyncio
import os
import sys
from pathlib import Path
from typing import Any


def result_text(result: Any) -> str:
    if getattr(result, "isError", False):
        raise RuntimeError("\n".join(
            str(getattr(block, "text", ""))
            for block in (getattr(result, "content", []) or [])
        ))
    return "\n".join(
        str(getattr(block, "text", ""))
        for block in (getattr(result, "content", []) or [])
        if getattr(block, "text", None) is not None
    )


async def exercise(server_dir: Path, repo_root: Path) -> dict[str, str]:
    from mcp import ClientSession, StdioServerParameters
    from mcp.client.stdio import stdio_client

    env = {**os.environ, "PROJECT_ROOT": str(repo_root), "NO_COLOR": "1"}
    params = StdioServerParameters(
        command="node",
        args=[str(server_dir / "build" / "index.js")],
        cwd=str(server_dir),
        env=env,
    )
    async with stdio_client(params) as (read_stream, write_stream):
        async with ClientSession(read_stream, write_stream) as session:
            await session.initialize()
            listed = await session.list_tools()
            names = {tool.name for tool in listed.tools}
            required = {
                "get_dependencies", "get_dependents", "impact_analysis",
                "multi_file_impact", "project_overview", "refresh_graph",
                "package_dependencies", "detect_cycles", "class_hierarchy",
                "file_churn", "co_change", "visualize_graph",
            }
            missing = sorted(required - names)
            if missing:
                raise RuntimeError(f"Missing MCP tools: {missing}")

            outputs: dict[str, str] = {}
            async def call(name: str, args: dict[str, Any] | None = None) -> str:
                value = result_text(await session.call_tool(name, arguments=args or {}))
                if not value.strip():
                    raise RuntimeError(f"{name} returned empty content")
                outputs[name] = value
                return value

            source = "sync-worker/src/index.js"
            overview = await call("project_overview")
            deps = await call("get_dependencies", {"file": source})
            dependents = await call("get_dependents", {"file": source, "limit": 30})
            impact = await call("impact_analysis", {"file": source, "limit": 30})
            multi = await call("multi_file_impact", {
                "files": [source, "sync-worker/src/source-intake.js"],
                "limit": 30,
            })
            cycles = await call("detect_cycles")
            packages = await call("package_dependencies", {"depth": 2})
            hierarchy = await call("class_hierarchy", {"class_name": "IntakeClient"})
            churn = await call("file_churn", {"days": 365})
            cochange = await call("co_change", {"file": source, "days": 365})

            # path.relative uses native separators on Windows; normalize only
            # for assertions so the same evidence check works on both OSes.
            dependents_normalized = dependents.replace("\\", "/")
            impact_normalized = impact.replace("\\", "/")
            multi_normalized = multi.replace("\\", "/")
            if "sync-worker/test/api.test.js" not in dependents_normalized:
                raise RuntimeError(f"get_dependents did not surface Worker API tests: {dependents[:1200]}")
            if "sync-worker/test/api.test.js" not in impact_normalized:
                raise RuntimeError(f"impact_analysis did not surface Worker API tests: {impact[:1200]}")
            if "Files:" not in overview or "Dependencies:" not in overview:
                raise RuntimeError("project_overview did not return project totals")
            if ".candidate" in overview or "codebase-graph-mcp" in overview:
                raise RuntimeError("candidate checkout contaminated the target repository graph")
            if ".candidate" in cycles or "codebase-graph-mcp" in cycles:
                raise RuntimeError("cycle report contains candidate fixture files, not target-repository cycles")
            if "sync-worker/src/index.js" not in multi_normalized:
                raise RuntimeError("multi_file_impact did not identify changed source file")

            atlas_dir = repo_root / ".codebase-graph-eval-atlas"
            atlas = await call("visualize_graph", {
                "atlas": True,
                "max_scopes": 5,
                "output": ".codebase-graph-eval-atlas",
                "open_browser": False,
            })
            if "Atlas saved to" not in atlas:
                raise RuntimeError("visualize_graph did not report an atlas output path")
            if not (atlas_dir / "index.html").is_file() or not (atlas_dir / "all.html").is_file():
                raise RuntimeError("visualize_graph did not create the atlas index and whole-project graph")

            refreshed = await call("refresh_graph")
            if "Graph refreshed" not in refreshed:
                raise RuntimeError("refresh_graph did not confirm cache refresh")

            return {
                "tools": ", ".join(sorted(names)),
                "overview": overview[:1800],
                "dependencies": deps[:1400],
                "dependents": dependents[:1800],
                "impact": impact[:1800],
                "multi_file_impact": multi[:1800],
                "cycles": cycles[:1200],
                "package_dependencies": packages[:1800],
                "class_hierarchy": hierarchy[:1200],
                "file_churn": churn[:1800],
                "co_change": cochange[:1800],
                "visualize_graph": atlas[:1800],
                "refresh_graph": refreshed[:500],
            }


def main() -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    if hasattr(sys.stderr, "reconfigure"):
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--server-dir", type=Path, required=True)
    parser.add_argument("--repo-root", type=Path, required=True)
    args = parser.parse_args()
    server_dir = args.server_dir.resolve()
    repo_root = args.repo_root.resolve()
    if not (server_dir / "build" / "index.js").is_file():
        raise FileNotFoundError(server_dir / "build" / "index.js")
    if not (repo_root / ".git").exists():
        raise FileNotFoundError(repo_root / ".git")
    if server_dir == repo_root or repo_root in server_dir.parents:
        raise ValueError("Candidate checkout must stay outside the repository being indexed")
    results = asyncio.run(exercise(server_dir, repo_root))
    print("codebase-graph-mcp candidate smoke test: PASS")
    for key, value in results.items():
        print(f"--- {key} ---")
        print(value)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
