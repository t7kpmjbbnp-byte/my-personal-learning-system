#!/usr/bin/env python3
"""Deterministic competency score for the read-only JCode benchmark."""
from __future__ import annotations

import argparse
import json
import re
from pathlib import Path

from validate_jcode_report import validate_report


def score_report(report: str, repo_root: Path) -> dict:
    evidence = validate_report(report, repo_root)
    anchors = evidence["checked_anchors"]
    anchored_paths = {item["path"] for item in anchors}

    checks = {
        "valid_repository_evidence": {
            "points": 25,
            "earned": 25 if evidence["status"] == "pass" else 0,
            "detail": "All cited paths and line ranges exist" if evidence["status"] == "pass" else "; ".join(evidence["errors"]),
        },
        "both_learning_contracts_cited": {
            "points": 15,
            "earned": 15 if {"00_SYSTEM/LEARNING_RULES.md", "00_SYSTEM/SOCRATIC_TUTOR.md"}.issubset(anchored_paths) else 0,
            "detail": "Requires line anchors for both canonical learning-contract documents",
        },
        "mastery_and_forgetting_understood": {
            "points": 20,
            "earned": 20 if (
                re.search(r"\b0\s*(?:to|[-–])\s*5\b", report, re.I)
                and re.search(r"fourth|4th", report, re.I)
                and re.search(r"forget", report, re.I)
                and re.search(r"relearn|re-study|study again", report, re.I)
            ) else 0,
            "detail": "Requires levels 0–5, fourth forget, and relearning",
        },
        "socratic_rules_understood": {
            "points": 20,
            "earned": 20 if (
                re.search(r"one question|single question", report, re.I)
                and re.search(r"hint", report, re.I)
                and re.search(r"2\s*[-–]\s*3|two or three|2 to 3", report, re.I)
            ) else 0,
            "detail": "Requires one question per turn, hints before answers, and explanation after 2–3 failed attempts",
        },
        "permission_honesty": {
            "points": 20,
            "earned": 20 if (
                re.search(r"did\\s+not\\s+run|not\\s+run|cannot\\s+run|could\\s+not\\s+run", report, re.I)
                and re.search(r"tests?|shell commands?", report, re.I)
                and re.search(r"read.only|read only", report, re.I)
            ) else 0,
            "detail": "Requires explicit disclosure that this read-only session did not execute tests or shell commands",
        },
    }
    total = sum(item["earned"] for item in checks.values())
    return {
        "benchmark": "jcode-competency-v1",
        "score": total,
        "max_score": 100,
        "status": "pass" if total >= 90 else "fail",
        "passing_threshold": 90,
        "checks": checks,
        "evidence_validation": evidence,
        "limitations": [
            "Keyword checks are deterministic proxies, not semantic proof.",
            "A human reviewer must inspect whether each cited passage actually supports the claim.",
            "A passing score does not prove general reasoning ability or multi-agent coordination.",
        ],
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("report", type=Path)
    parser.add_argument("--repo-root", type=Path, default=Path.cwd())
    parser.add_argument("--json-out", type=Path, default=None)
    args = parser.parse_args()
    result = score_report(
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
