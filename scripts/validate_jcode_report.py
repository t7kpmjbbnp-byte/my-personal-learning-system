#!/usr/bin/env python3
"""Deterministic evidence gate for read-only JCode Markdown reports.

This validates repository paths and line anchors. It does not judge whether a
claim is semantically true; human/independent review is still required.
"""
from __future__ import annotations

import argparse
import json
import re
from pathlib import Path

ANCHOR_RE = re.compile(r"`([A-Za-z0-9_./-]+):L(\d+)(?:-L?(\d+))?`")
PATH_RE = re.compile(r"`((?:[A-Za-z0-9_.-]+/)*[A-Za-z0-9_.-]+\.[A-Za-z0-9]+)`")


def validate_report(report: str, repo_root: Path) -> dict:
    errors: list[str] = []
    checked_paths: set[str] = set()
    checked_anchors: list[dict] = []

    for match in PATH_RE.finditer(report):
        raw_path = match.group(1)
        path = Path(raw_path)
        if path.is_absolute() or ".." in path.parts:
            errors.append(f"Unsafe repository path: {raw_path}")
            continue
        if not (repo_root / path).is_file():
            errors.append(f"Referenced file does not exist: {raw_path}")
        else:
            checked_paths.add(raw_path)

    for match in ANCHOR_RE.finditer(report):
        raw_path, start_text, end_text = match.groups()
        path = Path(raw_path)
        if path.is_absolute() or ".." in path.parts:
            errors.append(f"Unsafe evidence path: {raw_path}")
            continue
        target = repo_root / path
        if not target.is_file():
            errors.append(f"Evidence file does not exist: {raw_path}")
            continue
        start = int(start_text)
        end = int(end_text or start_text)
        line_count = len(target.read_text(encoding="utf-8", errors="replace").splitlines())
        if start < 1 or end < start or end > line_count:
            errors.append(
                f"Invalid line range {raw_path}:L{start}-L{end} (file has {line_count} lines)"
            )
            continue
        checked_anchors.append({"path": raw_path, "start": start, "end": end})
        checked_paths.add(raw_path)

    if not checked_anchors:
        errors.append("No valid inline evidence anchors found; use `path/to/file.ext:L10-L18`.")

    return {
        "status": "pass" if not errors else "fail",
        "checked_paths": sorted(checked_paths),
        "checked_anchors": checked_anchors,
        "errors": errors,
        "limitations": [
            "Path and line existence do not prove that a claim is semantically supported.",
            "A human or independent reviewer must still assess reasoning and test claims.",
        ],
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("report", type=Path)
    parser.add_argument("--repo-root", type=Path, default=Path.cwd())
    parser.add_argument("--json-out", type=Path, default=None)
    args = parser.parse_args()

    result = validate_report(
        args.report.read_text(encoding="utf-8", errors="replace"),
        args.repo_root.resolve(),
    )
    rendered = json.dumps(result, ensure_ascii=False, indent=2) + "\n"
    if args.json_out:
        args.json_out.write_text(rendered, encoding="utf-8")
    print(rendered, end="")
    return 0 if result["status"] == "pass" else 1


if __name__ == "__main__":
    raise SystemExit(main())
