#!/usr/bin/env python3
"""Build the native Graphify code graph for the complete SÁCH TRỜI checkout."""
from __future__ import annotations

import json
import platform
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

def run(args: list[str]) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        args, text=True, encoding="utf-8", errors="replace",
        stdout=subprocess.PIPE, stderr=subprocess.STDOUT, check=False,
    )

def main() -> int:
    import argparse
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
    output.mkdir(parents=True, exist_ok=True)

    version = run([sys.executable, "-m", "graphify", "--version"])
    if version.returncode:
        raise SystemExit("Graphify is not installed.\n" + version.stdout)

    # Scan the whole checkout, not a hand-maintained allowlist. Keep the graph
    # focused on authored source by excluding the vendored minified renderer.
    started = time.perf_counter()
    build = run([
        sys.executable, "-m", "graphify", "extract", str(root),
        "--code-only", "--force", "--out", str(output), "--timing",
        "--exclude", "03_KNOWLEDGE_GRAPH/vendor/**",
    ])
    elapsed = time.perf_counter() - started
    (output / "build.log").write_text(build.stdout, encoding="utf-8")
    if build.returncode:
        raise SystemExit(f"Graphify extraction failed (exit {build.returncode}). See {output / 'build.log'}")

    graph_path = output / "graphify-out" / "graph.json"
    if not graph_path.is_file():
        raise SystemExit(f"Graphify did not produce {graph_path}")
    graph = json.loads(graph_path.read_text(encoding="utf-8"))
    nodes = graph.get("nodes", [])
    edges = graph.get("links", graph.get("edges", []))
    if not nodes:
        raise SystemExit("Graphify produced an empty graph; refusing to publish an empty map.")

    # Produce the report and named structural communities without a model call.
    cluster = run([
        sys.executable, "-m", "graphify", "cluster-only", str(output), "--no-label",
    ])
    (output / "cluster.log").write_text(cluster.stdout, encoding="utf-8")
    if cluster.returncode:
        raise SystemExit(f"Graphify clustering/report failed (exit {cluster.returncode}). See {output / 'cluster.log'}")

    # Export Graphify's own interactive force-directed viewer.
    export = run([
        sys.executable, "-m", "graphify", "export", "html",
        "--graph", str(graph_path),
    ])
    (output / "export-html.log").write_text(export.stdout, encoding="utf-8")
    if export.returncode:
        raise SystemExit(f"Graphify HTML export failed (exit {export.returncode}). See {output / 'export-html.log'}")

    html_candidates = [
        output / "graphify-out" / "graph.html",
        graph_path.parent / "graph.html",
        output / "graph.html",
    ]
    html_path = next((p for p in html_candidates if p.is_file()), None)
    report_path = output / "graphify-out" / "GRAPH_REPORT.md"
    if html_path is None:
        raise SystemExit("Graphify export command succeeded but graph.html was not found.")
    if not report_path.is_file():
        raise SystemExit("Graphify cluster-only completed but GRAPH_REPORT.md was not found.")

    source_files = sorted({
        str(n.get("source_file", "")).replace("\\", "/")
        for n in nodes if isinstance(n, dict) and n.get("source_file")
    })
    report = [
        "# SÁCH TRỜI — Full-repository Graphify code graph",
        "",
        f"- Generated (UTC): {datetime.now(timezone.utc).isoformat()}",
        f"- Platform: {platform.platform()}",
        f"- Python: {platform.python_version()}",
        f"- Graphify: {version.stdout.strip()}",
        f"- Build duration: {elapsed:.2f}s",
        f"- Indexed source files represented in graph: {len(source_files)}",
        f"- Nodes: {len(nodes)}",
        f"- Edges: {len(edges)}",
        f"- Native viewer: {html_path.name}",
        "- Scope: complete Git checkout, Graphify-supported code files only; repository ignore rules honored.",
        "- Excluded: vendored minified Three.js bundle to reduce third-party noise.",
        "- Excluded by mode: learner progress, medical/source PDFs, images and other non-code content.",
        "- No LLM/API key used for code AST extraction, clustering or HTML export.",
        "",
        "## Graphify build output",
        *[f"    {line}" for line in build.stdout[-10000:].splitlines()],
        "",
        "## Clustering/report output",
        *[f"    {line}" for line in cluster.stdout[-5000:].splitlines()],
        "",
        "## HTML export output",
        *[f"    {line}" for line in export.stdout[-5000:].splitlines()],
        "",
        "## Indexed source paths",
        *[f"- {path}" for path in source_files],
    ]
    (output / "full-repository-report.md").write_text("\n".join(report) + "\n", encoding="utf-8")
    print(f"Graphify: {version.stdout.strip()}")
    print(f"Files represented: {len(source_files)}")
    print(f"Nodes: {len(nodes)} | Edges: {len(edges)}")
    print(f"Build: {elapsed:.2f}s")
    print(f"Native HTML: {html_path}")
    print(f"Graph report: {report_path}")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
