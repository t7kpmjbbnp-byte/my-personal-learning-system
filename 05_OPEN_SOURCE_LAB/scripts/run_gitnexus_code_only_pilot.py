#!/usr/bin/env python3
"""Run a privacy-bounded GitNexus pilot against selected SÁCH TRỜI code only."""
from __future__ import annotations

import argparse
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
VERSION = "1.6.12"


def run(args: list[str], cwd: Path, timeout: int = 900) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        args, cwd=cwd, text=True, encoding="utf-8", errors="replace",
        stdout=subprocess.PIPE, stderr=subprocess.STDOUT, check=False, timeout=timeout,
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

    corpus = output / "corpus"
    if corpus.exists():
        shutil.rmtree(corpus)
    corpus.mkdir(parents=True)
    copied: list[str] = []
    for source in files:
        rel = source.relative_to(root)
        target = corpus / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, target)
        copied.append(rel.as_posix())

    output.mkdir(parents=True, exist_ok=True)
    git = run(["git", "init"], corpus)
    if git.returncode:
        raise SystemExit("git init failed:\n" + git.stdout)
    for args in (
        ["git", "config", "user.name", "SACH TROI Pilot"],
        ["git", "config", "user.email", "pilot@example.invalid"],
        ["git", "add", "."],
        ["git", "commit", "-m", "Create isolated code-only pilot corpus"],
    ):
        result = run(args, corpus)
        if result.returncode:
            raise SystemExit("Isolated corpus setup failed:\n" + result.stdout)

    npx = shutil.which("npx.cmd") or shutil.which("npx")
    if not npx:
        raise SystemExit("npx executable was not found after setup-node.")
    def gitnexus(args: list[str], timeout: int = 900) -> subprocess.CompletedProcess[str]:
        return run([npx, "--yes", f"gitnexus@{VERSION}", *args], corpus, timeout)

    started = time.perf_counter()
    install = gitnexus(["analyze", "--index-only"], 1200)
    elapsed = time.perf_counter() - started
    (output / "analyze.log").write_text(install.stdout, encoding="utf-8")
    if install.returncode:
        raise SystemExit(f"GitNexus analyze failed (exit {install.returncode}). Output:\\n{install.stdout[-12000:]}")

    commands = {
        "status": ["status"],
        "context": ["context", "SyncWriteCoordinator"],
        "impact": ["impact", "SyncWriteCoordinator", "--max-tokens", "2604"],
        "trace": ["trace", "handle", "verifySessionToken"],
    }
    results: dict[str, str] = {}
    failures: list[str] = []
    for name, args in commands.items():
        result = gitnexus(args, 300)
        results[name] = result.stdout
        if result.returncode:
            failures.append(f"{name}: exit {result.returncode}")

    report = [
        "# SÁCH TRỜI — GitNexus code-only pilot",
        "",
        f"- Timestamp (UTC): {datetime.now(timezone.utc).isoformat()}",
        f"- Platform: {platform.platform()}",
        f"- Python: {platform.python_version()}",
        f"- Node: {run(['node', '--version'], corpus).stdout.strip()}",
        f"- GitNexus: {VERSION}",
        f"- Analyze duration: {elapsed:.2f} seconds",
        f"- Input files copied: {len(copied)}",
        "- Mode: --index-only --skip-embeddings; no LLM, no remote embeddings, no MCP/editor setup",
        "- Data boundary: only allowlisted .js, .py, and sync-worker/package.json files copied to temporary isolated Git repo",
        "",
        "## Included files",
        *[f"- {name}" for name in copied],
        "",
        "## Analyze output",
        *[f"    {line}" for line in install.stdout[-16000:].splitlines()],
    ]
    for name, content in results.items():
        report.extend(["", f"## {name}", *[f"    {line}" for line in content[-12000:].splitlines()]])
    report.extend([
        "",
        "## Limitations",
        "- CI runner timings are not local laptop benchmarks.",
        "- The pilot uses an isolated temporary Git repository; it does not modify the SÁCH TRỜI checkout.",
        "- Optional embeddings, AI wiki generation, editor setup, MCP server, and production integration are not tested.",
        "- Windows full-text search may require VC++ 2015–2022 Redistributable and OpenSSL 3; graph indexing and symbol tools are assessed separately.",
        "- No PDFs, medical notes, learner progress, OCR outputs, Notion exports, credentials, Worker deployment, or application data are included.",
        "",
        "## Command failures",
        *([f"- {failure}" for failure in failures] if failures else ["- None"]),
    ])
    (output / "pilot-report.md").write_text("\n".join(report) + "\n", encoding="utf-8")
    print(f"GitNexus {VERSION}: {len(copied)} files; analyze {elapsed:.2f}s")
    print(f"Command failures: {len(failures)}")
    print(f"Report: {output / 'pilot-report.md'}")
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
