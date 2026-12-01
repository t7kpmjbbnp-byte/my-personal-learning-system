#!/usr/bin/env python3
"""Run a privacy-bounded Graphify pilot against selected SÁCH TRỜI code only."""
from __future__ import annotations

import argparse
import json
import platform
import shutil
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

ALLOWLIST = (
    ("03_KNOWLEDGE_GRAPH", "*.js"),
    ("04_SOURCE_ENGINE", "*.py"),
    ("sync-worker/src", "*.js"),
    ("sync-worker/test", "*.js"),
)
EXACT_FILES = ("sync-worker/package.json",)
QUESTION = (
    "Show the callers, callees, and test files connected to authentication, "
    "event validation, and the write coordinator in the Cloudflare sync worker."
)
SEEDS = ("SyncWriteCoordinator", "validateEventInput()", "verifySessionToken()")


def run(args: list[str]) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        args, text=True, encoding="utf-8", errors="replace",
        stdout=subprocess.PIPE, stderr=subprocess.STDOUT, check=False,
    )


def selected_files(root: Path) -> list[Path]:
    found: set[Path] = set()
    for folder, pattern in ALLOWLIST:
        base = root / folder
        if base.is_dir():
            found.update(p for p in base.glob(pattern) if p.is_file() and not p.is_symlink())
    for rel in EXACT_FILES:
        p = root / rel
        if p.is_file() and not p.is_symlink():
            found.add(p)
    return sorted(found)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--repo-root", type=Path, default=Path(__file__).resolve().parents[2])
    parser.add_argument("--output-dir", type=Path, required=True)
    ns = parser.parse_args()

    root = ns.repo_root.resolve()
    output = ns.output_dir.resolve()
    if not (root / ".git").exists():
        raise SystemExit(f"Not a Git checkout: {root}")
    if output == root or root in output.parents:
        raise SystemExit("Output directory must be outside the repository checkout.")

    files = selected_files(root)
    if not files:
        raise SystemExit("The allowlist matched zero code files; refusing an empty run.")

    input_dir = output / "input"
    if input_dir.exists():
        shutil.rmtree(input_dir)
    input_dir.mkdir(parents=True)
    copied: list[str] = []
    for source in files:
        rel = source.relative_to(root)
        target = input_dir / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, target)
        copied.append(rel.as_posix())

    output.mkdir(parents=True, exist_ok=True)
    graphify_out = output / "graphify-out"
    if graphify_out.exists():
        shutil.rmtree(graphify_out)
    version = run([sys.executable, "-m", "graphify", "--version"])
    if version.returncode != 0:
        raise SystemExit("Graphify is not installed in this Python environment.\n" + version.stdout)

    started = time.perf_counter()
    build = run([
        sys.executable, "-m", "graphify", "extract", str(input_dir),
        "--code-only", "--no-cluster", "--no-gitignore",
        "--out", str(output), "--timing",
    ])
    elapsed = time.perf_counter() - started
    (output / "build.log").write_text(build.stdout, encoding="utf-8")
    if build.returncode != 0:
        raise SystemExit(f"Graphify extraction failed (exit {build.returncode}). See {output / 'build.log'}")

    graph_path = output / "graphify-out" / "graph.json"
    if not graph_path.is_file():
        raise SystemExit(f"Graphify did not produce {graph_path}")
    graph = json.loads(graph_path.read_text(encoding="utf-8"))
    nodes = graph.get("nodes", [])
    edges = graph.get("links", graph.get("edges", []))
    if not nodes:
        raise SystemExit("Graphify produced an empty graph; pilot fails.")

    query = run([
        sys.executable, "-m", "graphify", "query", QUESTION,
        *[arg for seed in SEEDS for arg in ("--seed", seed)],
        "--graph", str(graph_path), "--budget", "2604",
    ])
    (output / "query.log").write_text(query.stdout, encoding="utf-8")
    if query.returncode != 0:
        raise SystemExit(f"Graphify query failed (exit {query.returncode}). See {output / 'query.log'}")

    report = [
        "# SÁCH TRỜI — Graphify code-only pilot",
        "",
        f"- Timestamp (UTC): {datetime.now(timezone.utc).isoformat()}",
        f"- Platform: {platform.platform()}",
        f"- Python: {platform.python_version()}",
        f"- Graphify: {version.stdout.strip()}",
        f"- Build duration: {elapsed:.2f} seconds",
        f"- Input files: {len(copied)}",
        f"- Graph nodes: {len(nodes)}",
        f"- Graph edges: {len(edges)}",
        "- Mode: --code-only --no-cluster (no LLM semantic extraction; clustering deferred)",
        "- Data boundary: only allowlisted .js, .py, and sync-worker/package.json files were copied",
        "",
        "## Included files",
        *[f"- {name}" for name in copied],
        "",
        "## Graphify build output",
        *[f"    {line}" for line in build.stdout[-12000:].splitlines()],
        "",
        "## Graph query",
        f"> {QUESTION}",
        "- Seeds: " + ", ".join(SEEDS),
        "",
        *[f"    {line}" for line in query.stdout[-12000:].splitlines()],
        "",
        "## Limitations",
        "- Tests deterministic code extraction and graph queries, not semantic document extraction.",
        "- Community detection is skipped in this first Windows/Linux smoke test.",
        "- No source PDFs, medical notes, learner progress, Notion exports, or credentials are included.",
    ]
    report_path = output / "pilot-report.md"
    report_path.write_text("\n".join(report) + "\n", encoding="utf-8")
    print(f"Graphify: {version.stdout.strip()}")
    print(f"Files copied: {len(copied)}")
    print(f"Nodes: {len(nodes)} | Edges: {len(edges)}")
    print(f"Build: {elapsed:.2f}s")
    print(f"Report: {report_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
