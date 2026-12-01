#!/usr/bin/env python3
"""Fetch four known Docling Core advisories and compare their published ranges to a lock."""
from __future__ import annotations
import argparse, json, re, sys
from datetime import datetime, timezone
from pathlib import Path
from urllib.request import Request, urlopen
from packaging.specifiers import SpecifierSet
from packaging.version import Version

ADVISORIES = (
    "GHSA-w7x5-jm2j-2r6j",
    "GHSA-v733-v3hf-mhjr",
    "GHSA-m9jh-h32w-5f76",
    "GHSA-h5cf-6wr9-74qr",
)

def resolved_core_version(lock_path: Path) -> str:
    text = lock_path.read_text(encoding="utf-8")
    matches = re.findall(r"(?im)^docling[-_]core==([^\\s\\\\]+)", text)
    unique = sorted(set(matches))
    if len(unique) != 1:
        raise RuntimeError(f"Expected exactly one locked docling-core version, found: {unique}")
    return unique[0]

def fetch_advisory(ghsa: str) -> dict:
    request = Request(
        f"https://api.github.com/advisories/{ghsa}",
        headers={
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28",
            "User-Agent": "sach-troi-open-source-lab-security-review",
        },
    )
    with urlopen(request, timeout=20) as response:
        return json.loads(response.read().decode("utf-8"))

def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--lock", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    current = resolved_core_version(args.lock)
    current_version = Version(current)
    results = []
    failed = False
    for ghsa in ADVISORIES:
        try:
            advisory = fetch_advisory(ghsa)
            matches = [
                item for item in advisory.get("vulnerabilities", [])
                if item.get("package", {}).get("ecosystem", "").lower() == "pypi"
                and item.get("package", {}).get("name", "").lower().replace("_", "-") == "docling-core"
            ]
            ranges = []
            if not matches:
                status = "range-unmapped"
                failed = True
            else:
                for item in matches:
                    raw_range = (item.get("vulnerable_version_range") or "").strip()
                    fixed = item.get("first_patched_version") or {}
                    fixed_version = fixed.get("identifier") if isinstance(fixed, dict) else str(fixed or "")
                    try:
                        if not raw_range:
                            raise ValueError("empty vulnerable_version_range")
                        spec = SpecifierSet(raw_range)
                        affected = current_version in spec
                        ranges.append({
                            "affectedRange": raw_range,
                            "firstPatchedVersion": fixed_version or None,
                            "lockedVersionAffected": affected,
                            "status": "affected" if affected else "not-affected-by-published-range",
                        })
                        if affected:
                            failed = True
                    except Exception as exc:
                        ranges.append({
                            "affectedRange": raw_range or None,
                            "firstPatchedVersion": fixed_version or None,
                            "status": "range-unmapped",
                            "parseError": str(exc),
                        })
                        failed = True
                status = "affected" if any(r["status"] == "affected" for r in ranges) else (
                    "range-unmapped" if any(r["status"] == "range-unmapped" for r in ranges)
                    else "not-affected-by-published-range"
                )
            results.append({
                "advisory": ghsa,
                "url": f"https://github.com/advisories/{ghsa}",
                "package": "docling-core",
                "lockedVersion": current,
                "status": status,
                "publishedRanges": ranges,
            })
        except Exception as exc:
            failed = True
            results.append({
                "advisory": ghsa,
                "package": "docling-core",
                "lockedVersion": current,
                "status": "lookup-failed",
                "error": f"{type(exc).__name__}: {exc}",
            })
    report = {
        "format": "SACH_TROI_DOCLING_CORE_ADVISORY_CHECK_V1",
        "checkedAtUtc": datetime.now(timezone.utc).isoformat(),
        "source": "GitHub REST Security Advisory Database",
        "doclingCoreLockedVersion": current,
        "results": results,
        "gate": "HOLD" if failed else "PASS_FOR_THESE_FOUR_ADVISORIES_ONLY",
        "limitations": [
            "This checks only the four named Docling Core advisories.",
            "A PASS does not clear other packages, advisories, model artifacts, or runtime risks.",
            "The complete dependency graph must also pass pip-audit/OSV.",
        ],
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 1 if failed else 0

if __name__ == "__main__":
    raise SystemExit(main())
