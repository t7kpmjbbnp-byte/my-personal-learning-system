#!/usr/bin/env python3
"""Build a self-contained operational map from a Graphify code-only graph."""
from __future__ import annotations

import argparse
import json
import os
import shutil
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


NODE_FIELDS = (
    "id", "label", "name", "source_file", "source_location", "file_type",
    "type", "node_type", "community", "community_name", "description",
)
LINK_FIELDS = (
    "source", "target", "relation", "type", "label", "confidence",
    "confidence_score", "source_file", "source_location",
)
DATA_PLACEHOLDER = (
    '<script id="sach-troi-graphify-data" type="application/json">null</script>'
)
MODULE_TAG = '<script src="./graphify-code-intelligence.js"></script>'


def _endpoint_id(value: Any) -> str:
    if isinstance(value, dict):
        return str(value.get("id") or value.get("name") or "")
    return str(value or "")


def _compact_code_graph(graph: dict[str, Any], fallback_commit: str = "") -> dict[str, Any]:
    nodes = graph.get("nodes")
    links = graph.get("links", graph.get("edges", []))
    if not isinstance(nodes, list) or not nodes:
        raise ValueError("Graphify graph must contain a non-empty nodes array.")
    if not isinstance(links, list):
        raise ValueError("Graphify graph links/edges must be an array.")

    code_nodes = [
        {key: node[key] for key in NODE_FIELDS if key in node}
        for node in nodes
        if isinstance(node, dict)
        and str(node.get("file_type", "")).lower() == "code"
        and node.get("source_file")
        and node.get("id") is not None
    ]
    if not code_nodes:
        raise ValueError("Graphify graph contains no code nodes with source_file evidence.")

    code_ids = {str(node["id"]) for node in code_nodes}
    code_links = []
    for link in links:
        if not isinstance(link, dict):
            continue
        source = _endpoint_id(link.get("source", link.get("from")))
        target = _endpoint_id(link.get("target", link.get("to")))
        if source not in code_ids or target not in code_ids:
            continue
        item = {key: link[key] for key in LINK_FIELDS if key in link}
        item["source"] = source
        item["target"] = target
        code_links.append(item)

    graph_meta = graph.get("graph", {})
    if not isinstance(graph_meta, dict):
        graph_meta = {}
    commit = str(
        graph.get("built_at_commit")
        or graph.get("commit_sha")
        or fallback_commit
        or ""
    )
    payload = {
        "built_at_commit": commit,
        "graph": graph_meta,
        "nodes": code_nodes,
        "links": code_links,
    }
    return payload


def _safe_json_for_script(payload: dict[str, Any]) -> str:
    serialized = json.dumps(payload, ensure_ascii=False, separators=(",", ":"))
    # Prevent data values from terminating the application/json script element.
    return (
        serialized
        .replace("&", "\\u0026")
        .replace("<", "\\u003c")
        .replace(">", "\\u003e")
    )


def build_operational_map(
    *,
    repo_root: Path,
    graph_json: Path,
    command_center: Path | None = None,
    output_dir: Path,
    graph_html: Path | None = None,
    graph_report: Path | None = None,
    module_js: Path | None = None,
) -> Path:
    repo_root = Path(repo_root).resolve()
    graph_json = Path(graph_json).resolve()
    command_center = Path(command_center or (repo_root / "03_KNOWLEDGE_GRAPH" / "command-center.html")).resolve()
    output_dir = Path(output_dir).resolve()
    module_js = Path(module_js or (repo_root / "03_KNOWLEDGE_GRAPH" / "graphify-code-intelligence.js")).resolve()

    if output_dir == repo_root or repo_root in output_dir.parents:
        raise ValueError("Generated artifacts must be written outside the repository checkout.")
    if not graph_json.is_file():
        raise FileNotFoundError(f"Graphify graph JSON not found: {graph_json}")
    if not command_center.is_file():
        raise FileNotFoundError(f"Command center HTML not found: {command_center}")
    if not module_js.is_file():
        raise FileNotFoundError(f"Graphify code intelligence module not found: {module_js}")

    html = command_center.read_text(encoding="utf-8")
    if DATA_PLACEHOLDER not in html:
        raise ValueError("Command center is missing the Graphify data placeholder.")
    if MODULE_TAG not in html:
        raise ValueError("Command center is missing the Graphify code intelligence script tag.")

    graph = json.loads(graph_json.read_text(encoding="utf-8"))
    payload = _compact_code_graph(graph, fallback_commit=os.environ.get("GITHUB_SHA", ""))
    payload_json = _safe_json_for_script(payload)
    html = html.replace(DATA_PLACEHOLDER, DATA_PLACEHOLDER.replace(">null<", ">" + payload_json + "<"), 1)

    module_source = module_js.read_text(encoding="utf-8")
    if "</script" in module_source.lower():
        raise ValueError("Graphify code intelligence module contains a script-closing sequence.")
    html = html.replace(MODULE_TAG, "<script>\n" + module_source + "\n</script>", 1)

    output_dir.mkdir(parents=True, exist_ok=True)
    output_html = output_dir / "command-center.html"
    output_html.write_text(html, encoding="utf-8")

    shutil.copy2(graph_json, output_dir / "graph.json")
    if graph_html and Path(graph_html).is_file():
        shutil.copy2(Path(graph_html), output_dir / "graph.html")
    if graph_report and Path(graph_report).is_file():
        shutil.copy2(Path(graph_report), output_dir / "GRAPH_REPORT.md")

    code_files = sorted({
        str(node.get("source_file", "")).replace("\\", "/")
        for node in payload["nodes"]
        if node.get("source_file")
    })
    meta = {
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "built_at_commit": payload["built_at_commit"],
        "graphify_version": graph.get("graph", {}).get("graphify_version", ""),
        "total_node_count": len(graph.get("nodes", [])),
        "total_edge_count": len(graph.get("links", graph.get("edges", []))),
        "code_node_count": len(payload["nodes"]),
        "code_edge_count": len(payload["links"]),
        "code_source_file_count": len(code_files),
        "data_mode": "code-only",
        "llm_or_paid_api_required": False,
    }
    (output_dir / "graphify-meta.json").write_text(
        json.dumps(meta, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    (output_dir / "README.txt").write_text(
        "SÁCH TRỜI operational code map\n"
        "\n"
        "FAST PATH\n"
        "1. Open command-center.html first; search for and select the system component you plan to change.\n"
        "2. Expand Code intelligence to inspect indexed-file coverage, direct dependencies, direct dependents, symbol counts and unmapped files.\n"
        "3. Open a source link to inspect the exact file and line at the commit recorded in graphify-meta.json.\n"
        "4. Use graph.html when you need the full graph: search nodes, filter/reorder communities and change each community color.\n"
        "\n"
        "READ THE EVIDENCE CORRECTLY\n"
        "- Direct dependency panels show direct graph edges; they are not a complete transitive impact analysis.\n"
        "- INFERRED relations are hypotheses, not verified calls. Use source links and tests to confirm them.\n"
        "- Missing or unindexed files are unknown, not proof of no dependency.\n"
        "- Code-only mode excludes medical PDFs, images, learner progress and other non-code data.\n"
        "- Graphify MCP was smoke-tested in CI; it is not yet registered as an active JCode tool.\n"
        "- No LLM/API key or paid service is required to build this code-only map.\n",
        encoding="utf-8",
    )
    return output_html


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo-root", type=Path, required=True)
    parser.add_argument("--graph-json", type=Path, required=True)
    parser.add_argument("--command-center", type=Path)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--graph-html", type=Path)
    parser.add_argument("--graph-report", type=Path)
    args = parser.parse_args()
    output = build_operational_map(
        repo_root=args.repo_root,
        graph_json=args.graph_json,
        command_center=args.command_center,
        output_dir=args.output_dir,
        graph_html=args.graph_html,
        graph_report=args.graph_report,
    )
    print(f"Operational map: {output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
