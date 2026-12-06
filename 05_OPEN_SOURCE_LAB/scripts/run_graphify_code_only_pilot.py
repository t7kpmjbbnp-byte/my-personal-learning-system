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

    # Run narrow, task-oriented queries with explicit seed nodes. This avoids
    # returning a large generic subgraph that wastes agent context.
    queries = [
        (
            "core-orchestrator",
            "Trace the Core Registry plan creation and execution dependencies, including its direct tests.",
            ("core-orchestrator.mjs",),
        ),
        (
            "permission-gate",
            "Trace permission capability checks, direct callers and tests.",
            ("authorizeCapabilities()",),
        ),
        (
            "github-event-inbox",
            "Trace GitHub event inbox audit packet validation and its direct tests.",
            ("build-audit-packet.mjs",),
        ),
        (
            "sync-worker",
            "Trace the sync worker write coordinator, direct authentication dependencies and tests.",
            ("SyncWriteCoordinator",),
        ),
    ]
    query_outputs: list[tuple[str, str, str]] = []
    for query_id, question, seeds in queries:
        args = [sys.executable, "-m", "graphify", "query", question]
        for seed in seeds:
            args.extend(["--seed", seed])
        args.extend(["--graph", str(graph_path), "--depth", "1", "--budget", "750"])
        result = run(args)
        (output / f"query-{query_id}.log").write_text(result.stdout, encoding="utf-8")
        if result.returncode:
            raise SystemExit(
                f"Graphify query {query_id} failed (exit {result.returncode}). "
                f"See {output / f'query-{query_id}.log'}"
            )
        query_outputs.append((query_id, question, result.stdout))
    (output / "query.log").write_text(
        "\n\n".join(
            f"## {query_id}\n> {question}\n{content}"
            for query_id, question, content in query_outputs
        ) + "\n",
        encoding="utf-8",
    )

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

    # Add editable, persistent community colors to Graphify's native HTML viewer.
    # This is presentation-only: graph.json and graph topology remain unchanged.
    html = html_path.read_text(encoding="utf-8")
    legend_marker = "const LEGEND = [];"
    legend_bootstrap = r"""
const LEGEND = [];
// Build the community legend from extracted nodes (Graphify's export can leave
// LEGEND empty). Preserve original colors so users can restore the defaults.
const COMMUNITY_DEFAULT_COLORS = new Map();
for (const n of RAW_NODES) {
  if (!Number.isInteger(n.community)) continue;
  const cid = n.community;
  if (!COMMUNITY_DEFAULT_COLORS.has(cid)) {
    COMMUNITY_DEFAULT_COLORS.set(cid, n.color && n.color.background || '#4E79A7');
  }
}
const COMMUNITY_COLOR_KEY = 'graphify-community-colors:' + location.pathname;
let COMMUNITY_SAVED_COLORS = {};
try { COMMUNITY_SAVED_COLORS = JSON.parse(localStorage.getItem(COMMUNITY_COLOR_KEY) || '{}') || {}; } catch (_) {}
const COMMUNITY_COUNTS = new Map();
const COMMUNITY_AREAS = new Map();
function areaForSource(source) {
  const p = String(source || '').replace(/\\/g, '/');
  if (p.startsWith('.github/workflows/')) return 'GitHub Actions';
  if (p.startsWith('05_OPEN_SOURCE_LAB/core-registry/')) return 'Core Registry';
  if (p.startsWith('05_OPEN_SOURCE_LAB/event-inbox/')) return 'Event Inbox';
  if (p.startsWith('05_OPEN_SOURCE_LAB/langgraph-core/')) return 'LangGraph Core';
  if (p.startsWith('05_OPEN_SOURCE_LAB/benchmarks/')) return 'Agent Benchmarks';
  if (p.startsWith('05_OPEN_SOURCE_LAB/windows-ocr-agent/')) return 'Windows OCR Agent';
  if (p.startsWith('05_OPEN_SOURCE_LAB/scripts/')) return 'Open Source Lab';
  if (p.startsWith('03_KNOWLEDGE_GRAPH/')) return 'Knowledge Graph UI';
  if (p.startsWith('04_SOURCE_ENGINE/')) return 'Source Engine';
  if (p.startsWith('04_SOURCE_BRIDGE/')) return 'Source Bridge';
  if (p.startsWith('sync-worker/')) return 'Sync Worker';
  if (p.startsWith('tests/')) return 'App Tests';
  if (p.startsWith('scripts/')) return 'Project Scripts';
  return p.split('/').slice(0, 2).join('/') || 'Other';
}
for (const n of RAW_NODES) {
  if (!Number.isInteger(n.community)) continue;
  const cid = n.community;
  COMMUNITY_COUNTS.set(cid, (COMMUNITY_COUNTS.get(cid) || 0) + 1);
  const area = areaForSource(n.source_file || n.file_path || n.file);
  if (!COMMUNITY_AREAS.has(cid)) COMMUNITY_AREAS.set(cid, new Map());
  const areas = COMMUNITY_AREAS.get(cid);
  areas.set(area, (areas.get(area) || 0) + 1);
}
for (const [cid, count] of COMMUNITY_COUNTS) {
  const rankedAreas = [...(COMMUNITY_AREAS.get(cid) || new Map()).entries()]
    .sort((a, b) => b[1] - a[1]);
  const dominant = rankedAreas[0]?.[0] || 'Other';
  const secondary = rankedAreas[1];
  const areaLabel = secondary && secondary[1] >= Math.ceil(count * 0.3)
    ? dominant + ' + ' + secondary[0]
    : dominant;
  LEGEND.push({cid, label: areaLabel + ' · C' + cid, count,
    color: COMMUNITY_SAVED_COLORS[cid] || COMMUNITY_DEFAULT_COLORS.get(cid)});
}
// Reapply saved choices to node data before vis.DataSet is constructed.
for (const n of RAW_NODES) {
  const saved = COMMUNITY_SAVED_COLORS[n.community];
  if (saved) n.color = {background: saved, border: saved,
    highlight: {background: '#ffffff', border: saved}};
}
"""
    if legend_marker not in html:
        raise SystemExit("Graphify HTML structure changed: LEGEND marker not found.")
    html = html.replace(legend_marker, legend_bootstrap.strip(), 1)
    color_css = """
  .legend-color { width: 24px; height: 22px; padding: 0; border: 1px solid var(--input-border); border-radius: 4px; background: transparent; cursor: pointer; flex-shrink: 0; }
  .legend-color::-webkit-color-swatch-wrapper { padding: 2px; }
  .legend-color::-webkit-color-swatch { border: 0; border-radius: 2px; }
  #reset-community-colors { margin-left: auto; border: 1px solid var(--input-border); border-radius: 4px; background: var(--bg); color: var(--text-2); padding: 3px 7px; font-size: 11px; cursor: pointer; }
"""
    html = html.replace('  #theme-wrap { display: flex;', color_css + '  #theme-wrap { display: flex;', 1)
    html = html.replace(
        '<label><input type="checkbox" id="select-all-cb" checked onchange="toggleAllCommunities(!this.checked)">Select All</label>',
        '<label><input type="checkbox" id="select-all-cb" checked onchange="toggleAllCommunities(!this.checked)">Select All</label><button type="button" id="reset-community-colors" title="Restore Graphify default colors">Reset colors</button>',
        1,
    )
    old_row = '''  item.innerHTML = `<div class="legend-dot" style="background:${c.color}"></div>
    <span class="legend-label">${c.label}</span>
    <span class="legend-count">${c.count}</span>`;'''
    new_row = '''  item.innerHTML = `<div class="legend-dot" style="background:${c.color}"></div>
    <span class="legend-label">${c.label}</span>
    <span class="legend-count">${c.count}</span>
    <input class="legend-color" type="color" value="${c.color}" title="Change color for ${c.label}" aria-label="Change color for ${c.label}">`;
  const colorPicker = item.querySelector('.legend-color');
  colorPicker.addEventListener('click', event => event.stopPropagation());
  colorPicker.addEventListener('input', event => {
    event.stopPropagation();
    const color = colorPicker.value;
    c.color = color;
    item.querySelector('.legend-dot').style.background = color;
    const patch = RAW_NODES.filter(n => n.community === c.cid).map(n => ({
      id: n.id, color: {background: color, border: color,
        highlight: {background: '#ffffff', border: color}}
    }));
    nodesDS.update(patch);
    COMMUNITY_SAVED_COLORS[c.cid] = color;
    try { localStorage.setItem(COMMUNITY_COLOR_KEY, JSON.stringify(COMMUNITY_SAVED_COLORS)); } catch (_) {}
  });'''
    if old_row not in html:
        raise SystemExit("Graphify HTML structure changed: community row template not found.")
    html = html.replace(old_row, new_row, 1)
    html = html.replace(
        'enableLegendReordering(legendEl);',
        """enableLegendReordering(legendEl);
document.getElementById('reset-community-colors').addEventListener('click', () => {
  COMMUNITY_SAVED_COLORS = {};
  try { localStorage.removeItem(COMMUNITY_COLOR_KEY); } catch (_) {}
  LEGEND.forEach(c => {
    c.color = COMMUNITY_DEFAULT_COLORS.get(c.cid) || '#4E79A7';
    const row = legendEl.querySelector('[data-community="' + c.cid + '"]');
    if (row) {
      row.querySelector('.legend-dot').style.background = c.color;
      row.querySelector('.legend-color').value = c.color;
    }
    nodesDS.update(RAW_NODES.filter(n => n.community === c.cid).map(n => ({
      id: n.id, color: {background: c.color, border: c.color,
        highlight: {background: '#ffffff', border: c.color}}
    })));
  });
});""",
        1,
    )
    html_path.write_text(html, encoding="utf-8")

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
        "## Focused operational graph queries",
        *[
            line
            for query_id, question, content in query_outputs
            for line in ([f"### {query_id}", f"> {question}"] + [f"    {x}" for x in content[-5000:].splitlines()] + [""])
        ],
        "- The upstream MCP server is documented separately; this CI workflow does not connect JCode.",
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
