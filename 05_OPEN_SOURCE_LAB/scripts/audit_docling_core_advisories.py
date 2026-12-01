#!/usr/bin/env python3
"""Map named Docling Core GHSAs to the exact locked version; fail closed on missing ranges."""
from __future__ import annotations

import argparse
import json
import re
from datetime import datetime, timezone
from html.parser import HTMLParser
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from packaging.specifiers import SpecifierSet
from packaging.version import Version

ADVISORIES = (
    "GHSA-w7x5-jm2j-2r6j",
    "GHSA-v733-v3hf-mhjr",
    "GHSA-m9jh-h32w-5f76",
    "GHSA-h5cf-6wr9-74qr",
)
SOURCES = (
    ("OSV", "https://api.osv.dev/v1/vulns/{ghsa}"),
    ("GitHub Global Advisory", "https://api.github.com/advisories/{ghsa}"),
    ("GitHub Docling Core repository advisory", "https://api.github.com/repos/docling-project/docling-core/security/advisories/{ghsa}"),
    ("GitHub advisory HTML", "https://github.com/docling-project/docling-core/security/advisories/{ghsa}"),
)


def resolved_core_version(lock_path: Path) -> str:
    lock_text = lock_path.read_text(encoding="utf-8")
    matches = re.findall(r"(?im)^docling[-_]core==([^\s\\]+)", lock_text)
    unique = sorted(set(matches))
    if len(unique) != 1:
        raise RuntimeError(f"Expected exactly one locked docling-core version, found: {unique}")
    return unique[0]


def fetch_json(url: str, source: str) -> dict:
    request = Request(
        url,
        headers={
            "Accept": "application/json",
            "X-GitHub-Api-Version": "2022-11-28",
            "User-Agent": "sach-troi-open-source-lab-security-review",
        },
    )
    with urlopen(request, timeout=25) as response:
        return json.loads(response.read().decode("utf-8"))


class AdvisoryTextParser(HTMLParser):
    """Extract visible advisory text without depending on third-party HTML packages."""
    BLOCK_TAGS = {"br", "p", "div", "li", "h1", "h2", "h3", "h4", "section"}

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.parts: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag.lower() in self.BLOCK_TAGS:
            self.parts.append("\n")

    def handle_endtag(self, tag: str) -> None:
        if tag.lower() in self.BLOCK_TAGS:
            self.parts.append("\n")

    def handle_data(self, data: str) -> None:
        value = data.strip()
        if value:
            self.parts.append(value)


def fetch_advisory_html(url: str) -> dict:
    request = Request(
        url,
        headers={
            "Accept": "text/html",
            "User-Agent": "sach-troi-open-source-lab-security-review",
        },
    )
    with urlopen(request, timeout=25) as response:
        html = response.read().decode("utf-8", errors="replace")
    parser = AdvisoryTextParser()
    parser.feed(html)
    lines = [re.sub(r"\s+", " ", line).strip() for line in "".join(parser.parts).splitlines()]
    lines = [line for line in lines if line]
    def value_after(label: str) -> str:
        for index, line in enumerate(lines):
            if line.casefold() == label.casefold():
                for candidate in lines[index + 1:]:
                    if candidate.casefold() not in {"package", "description", "impact", "patches"}:
                        return candidate
        raise ValueError(f"Could not extract {label!r} from official advisory HTML")
    affected_range = value_after("Affected versions")
    patched_version = value_after("Patched versions")
    # The official page publishes PEP 440-compatible bounds, e.g. ">= 2.74.1, <= 2.101.0".
    SpecifierSet(affected_range)
    Version(patched_version)
    return {
        "vulnerabilities": [{
            "package": {"ecosystem": "pip", "name": "docling-core"},
            "vulnerable_version_range": affected_range,
            "first_patched_version": {"identifier": patched_version},
        }]
    }


def get_advisory(ghsa: str) -> tuple[dict | None, list[dict]]:
    attempts = []
    for source, template in SOURCES:
        url = template.format(ghsa=ghsa)
        try:
            advisory = fetch_advisory_html(url) if source == "GitHub advisory HTML" else fetch_json(url, source)
            return advisory, [{"source": source, "url": url, "status": "found"}]
        except (HTTPError, URLError, TimeoutError, json.JSONDecodeError, ValueError) as exc:
            code = getattr(exc, "code", None)
            attempts.append({
                "source": source,
                "url": url,
                "httpStatus": code,
                "error": f"{type(exc).__name__}: {exc}",
            })
    return None, attempts


def osv_range_status(affected: dict, current: Version) -> tuple[str, list[dict]]:
    details = []
    explicit = affected.get("versions") or []
    if explicit:
        matched = any(Version(v) == current for v in explicit)
        details.append({
            "rangeType": "explicit-versions",
            "versionsListed": len(explicit),
            "lockedVersionAffected": matched,
            "status": "affected" if matched else "not-affected-by-explicit-versions",
        })
        if matched:
            return "affected", details

    for item in affected.get("ranges") or []:
        range_type = item.get("type", "")
        if range_type != "ECOSYSTEM":
            continue
        lower = None
        range_mapped = True
        for event in item.get("events") or []:
            if "introduced" in event:
                raw = event["introduced"]
                lower = None if raw == "0" else Version(raw)
            elif "fixed" in event:
                upper = Version(event["fixed"])
                affected_now = (lower is None or current >= lower) and current < upper
                details.append({
                    "rangeType": range_type,
                    "introduced": str(lower) if lower is not None else "0",
                    "fixed": str(upper),
                    "lockedVersionAffected": affected_now,
                    "status": "affected" if affected_now else "not-affected-by-range",
                })
                if affected_now:
                    return "affected", details
                lower = None
            elif "last_affected" in event:
                upper = Version(event["last_affected"])
                affected_now = (lower is None or current >= lower) and current <= upper
                details.append({
                    "rangeType": range_type,
                    "introduced": str(lower) if lower is not None else "0",
                    "lastAffected": str(upper),
                    "lockedVersionAffected": affected_now,
                    "status": "affected" if affected_now else "not-affected-by-range",
                })
                if affected_now:
                    return "affected", details
                lower = None
            elif "limit" in event:
                # OSV limit events need a source-specific interpretation; do not guess.
                range_mapped = False
        if not item.get("events") or not range_mapped:
            details.append({"rangeType": range_type, "status": "range-unmapped"})
    if details and all(x.get("status", "").startswith("not-affected") for x in details):
        return "not-affected-by-published-range", details
    return "range-unmapped", details


def map_osv(advisory: dict, current: Version) -> tuple[str, list[dict]]:
    matches = [
        item for item in advisory.get("affected", [])
        if item.get("package", {}).get("ecosystem", "").lower() in {"pip", "pypi"}
        and item.get("package", {}).get("name", "").lower().replace("_", "-") == "docling-core"
    ]
    if not matches:
        return "range-unmapped", []
    all_details = []
    statuses = []
    for item in matches:
        status, details = osv_range_status(item, current)
        statuses.append(status)
        all_details.extend(details)
    if "affected" in statuses:
        return "affected", all_details
    if "range-unmapped" in statuses:
        return "range-unmapped", all_details
    return "not-affected-by-published-range", all_details


def map_github(advisory: dict, current: Version) -> tuple[str, list[dict]]:
    matches = [
        item for item in advisory.get("vulnerabilities", [])
        if item.get("package", {}).get("ecosystem", "").lower() in {"pip", "pypi"}
        and item.get("package", {}).get("name", "").lower().replace("_", "-") == "docling-core"
    ]
    if not matches:
        return "range-unmapped", []
    details = []
    for item in matches:
        raw_range = (item.get("vulnerable_version_range") or "").strip()
        fixed = item.get("first_patched_version") or {}
        fixed_version = fixed.get("identifier") if isinstance(fixed, dict) else str(fixed or "")
        try:
            if not raw_range:
                raise ValueError("empty vulnerable_version_range")
            affected = current in SpecifierSet(raw_range)
            details.append({
                "affectedRange": raw_range,
                "firstPatchedVersion": fixed_version or None,
                "lockedVersionAffected": affected,
                "status": "affected" if affected else "not-affected-by-published-range",
            })
        except Exception as exc:
            details.append({
                "affectedRange": raw_range or None,
                "firstPatchedVersion": fixed_version or None,
                "status": "range-unmapped",
                "parseError": str(exc),
            })
    if any(x["status"] == "affected" for x in details):
        return "affected", details
    if any(x["status"] == "range-unmapped" for x in details):
        return "range-unmapped", details
    return "not-affected-by-published-range", details


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--lock", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    current_text = resolved_core_version(args.lock)
    current = Version(current_text)
    results = []
    failed = False

    for ghsa in ADVISORIES:
        advisory, attempts = get_advisory(ghsa)
        if advisory is None:
            failed = True
            results.append({
                "advisory": ghsa,
                "url": f"https://github.com/docling-project/docling-core/security",
                "package": "docling-core",
                "lockedVersion": current_text,
                "status": "lookup-failed",
                "lookupAttempts": attempts,
            })
            continue

        source = attempts[0]["source"]
        try:
            if source == "OSV":
                status, ranges = map_osv(advisory, current)
            else:
                status, ranges = map_github(advisory, current)
        except Exception as exc:
            status, ranges = "range-unmapped", [{"error": f"{type(exc).__name__}: {exc}"}]
        if status != "not-affected-by-published-range":
            failed = True
        results.append({
            "advisory": ghsa,
            "url": f"https://github.com/docling-project/docling-core/security",
            "package": "docling-core",
            "lockedVersion": current_text,
            "sourceUsed": source,
            "lookupAttempts": attempts,
            "status": status,
            "publishedRanges": ranges,
        })

    report = {
        "format": "SACH_TROI_DOCLING_CORE_ADVISORY_CHECK_V2",
        "checkedAtUtc": datetime.now(timezone.utc).isoformat(),
        "sourcesTried": [source for source, _ in SOURCES],
        "doclingCoreLockedVersion": current_text,
        "results": results,
        "gate": "HOLD" if failed else "PASS_FOR_THESE_FOUR_ADVISORIES_ONLY",
        "limitations": [
            "A PASS applies only to these four named Docling Core advisories.",
            "A PASS does not clear other packages, advisories, model artifacts, or runtime risks.",
            "The complete dependency graph must also pass both OSV vulnerability review and independent PyPI hash validation.",
            "Lookup failures and missing or unparseable ranges fail closed.",
        ],
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
