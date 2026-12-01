#!/usr/bin/env python3
"""Offline integrity checks for synthetic OCR benchmark fixtures.

This validator reads only local, synthetic fixture files. It does not render,
execute, fetch, or submit document contents to any service.
"""
from __future__ import annotations

import argparse
import csv
import json
import re
import sys
import xml.etree.ElementTree as ET
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urlparse


class FixtureError(Exception):
    pass


class HTMLGuard(HTMLParser):
    """Collect structure while rejecting active or remotely-loaded content."""

    BLOCKED_TAGS = {"script", "iframe", "object", "embed", "applet"}
    URL_ATTRS = {"src", "href", "action", "formaction", "poster", "data"}

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.sections = 0
        self.errors: list[str] = []
        self.text: list[str] = []
        self._section_depth = 0

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        tag = tag.lower()
        if tag == "section":
            self.sections += 1
        if tag in self.BLOCKED_TAGS:
            self.errors.append(f"active/embedded tag is not allowed: <{tag}>")
        for key, value in attrs:
            key = key.lower()
            value = value or ""
            if key.startswith("on"):
                self.errors.append(f"event-handler attribute is not allowed: {key}")
            if key in self.URL_ATTRS and value.strip():
                parsed = urlparse(value.strip())
                if parsed.scheme or parsed.netloc or value.strip().lower().startswith(("javascript:", "data:")):
                    self.errors.append(f"non-local resource/action is not allowed: {key}={value!r}")
            if key == "style" and re.search(r"url\s*\(", value, re.I):
                self.errors.append("CSS url() is not allowed in inline style")

    def handle_data(self, data: str) -> None:
        self.text.append(data)


def require(condition: bool, message: str) -> None:
    if not condition:
        raise FixtureError(message)


def safe_fixture_path(root: Path, name: str) -> Path:
    candidate = (root / name).resolve()
    base = root.resolve()
    require(candidate.is_relative_to(base), f"fixture path escapes fixture directory: {name}")
    require(candidate.is_file(), f"fixture file missing: {name}")
    return candidate


def check_text_fixture(root: Path, fixture: dict) -> None:
    path = safe_fixture_path(root, fixture["file"])
    content = path.read_text(encoding="utf-8")
    for token in fixture.get("requiredStrings", []):
        require(token in content, f"{fixture['id']}: missing required text {token!r}")
    headings = re.findall(r"^(#{1,6})\s+(.+?)\s*$", content, re.M)
    if "expectedHeadingOrder" in fixture:
        actual = [heading for _, heading in headings]
        require(actual == fixture["expectedHeadingOrder"],
                f"{fixture['id']}: heading order mismatch: {actual!r}")


def check_csv_fixture(root: Path, fixture: dict) -> None:
    path = safe_fixture_path(root, fixture["file"])
    with path.open(encoding="utf-8-sig", newline="") as handle:
        rows = list(csv.reader(handle))
    require(bool(rows), f"{fixture['id']}: CSV is empty")
    require(len(rows[0]) == fixture["expectedColumns"],
            f"{fixture['id']}: expected {fixture['expectedColumns']} columns, got {len(rows[0])}")
    require(rows[0] == fixture["requiredHeaders"],
            f"{fixture['id']}: CSV header mismatch: {rows[0]!r}")
    require(len(rows) == fixture["expectedRows"],
            f"{fixture['id']}: expected {fixture['expectedRows']} rows including header, got {len(rows)}")
    require(all(len(row) == len(rows[0]) for row in rows),
            f"{fixture['id']}: inconsistent CSV row width")
    require(len(rows) - 1 == fixture["expectedRecordCount"],
            f"{fixture['id']}: record count mismatch")


def check_svg_fixture(root: Path, fixture: dict) -> None:
    path = safe_fixture_path(root, fixture["file"])
    tree = ET.parse(path)
    svg = tree.getroot()
    require(svg.tag.endswith("svg"), f"{fixture['id']}: root element is not SVG")
    canvas = fixture["expectedCanvas"]
    require(svg.attrib.get("width") == str(canvas["width"]),
            f"{fixture['id']}: SVG width mismatch")
    require(svg.attrib.get("height") == str(canvas["height"]),
            f"{fixture['id']}: SVG height mismatch")
    text_content = "\n".join(part.strip() for part in svg.itertext() if part.strip())
    for label in fixture.get("requiredLabels", []):
        require(label in text_content, f"{fixture['id']}: missing SVG label {label!r}")


def check_html_fixture(root: Path, fixture: dict) -> None:
    path = safe_fixture_path(root, fixture["file"])
    parser = HTMLGuard()
    parser.feed(path.read_text(encoding="utf-8"))
    parser.close()
    require(not parser.errors, f"{fixture['id']}: " + "; ".join(parser.errors))
    require(parser.sections == fixture["expectedPages"],
            f"{fixture['id']}: expected {fixture['expectedPages']} page sections, got {parser.sections}")
    text_content = "\n".join(parser.text)
    for token in fixture.get("requiredStrings", []):
        require(token in text_content, f"{fixture['id']}: missing HTML text {token!r}")
    table = fixture.get("expectedTable")
    if table:
        table_match = re.search(r"<table\b[^>]*>(.*?)</table>", path.read_text(encoding="utf-8"), re.I | re.S)
        require(table_match is not None, f"{fixture['id']}: expected table not found")
        rows = re.findall(r"<tr\b[^>]*>(.*?)</tr>", table_match.group(1), re.I | re.S)
        require(len(rows) == table["rows"], f"{fixture['id']}: table row count mismatch")
        first_row_cells = re.findall(r"<t[hd]\b", rows[0], re.I)
        require(len(first_row_cells) == table["columns"],
                f"{fixture['id']}: table column count mismatch")


def check_round2_ground_truth(path: Path) -> None:
    """Validate the page/element manifest for the second synthetic PDF."""
    manifest = json.loads(path.read_text(encoding="utf-8"))
    require(manifest.get("schemaVersion") == 1, "round2 ground truth: unsupported schemaVersion")
    require(manifest.get("syntheticOnly") is True, "round2 ground truth must be syntheticOnly")
    pages = manifest.get("pages")
    require(isinstance(pages, list) and len(pages) == 3,
            "round2 ground truth: expected exactly 3 pages")
    require([page.get("pageIndex") for page in pages] == [1, 2, 3],
            "round2 ground truth: page indices must be ordered and 1-based")
    all_ids: set[str] = set()
    for page in pages:
        elements = page.get("elements")
        require(isinstance(elements, list) and elements,
                f"round2 page {page.get('pageIndex')}: missing elements")
        for element in elements:
            element_id = element.get("id")
            require(isinstance(element_id, str) and element_id not in all_ids,
                    f"round2 ground truth: missing or duplicate element id {element_id!r}")
            all_ids.add(element_id)
            require(isinstance(element.get("type"), str),
                    f"round2 element {element_id}: missing type")
    table_elements = [
        element
        for page in pages
        for element in page["elements"]
        if element.get("type") == "table"
    ]
    require(len(table_elements) == 1, "round2 ground truth: expected exactly one table")
    cells = table_elements[0].get("cells")
    require(isinstance(cells, list) and len(cells) == 5,
            "round2 ground truth: table must have 5 rows including header")
    require(all(isinstance(row, list) and len(row) == 4 for row in cells),
            "round2 ground truth: table must have exactly 4 columns per row")
    diagram_elements = [
        element
        for page in pages
        for element in page["elements"]
        if element.get("type") == "diagram"
    ]
    require(len(diagram_elements) == 1, "round2 ground truth: expected exactly one diagram")
    labels = diagram_elements[0].get("labels")
    edges = diagram_elements[0].get("directedEdges")
    require(isinstance(labels, list) and len(labels) == 3 and len(set(labels)) == 3,
            "round2 ground truth: diagram must have 3 unique labels")
    require(isinstance(edges, list) and len(edges) == 2
            and all(isinstance(edge, list) and len(edge) == 2
                    and edge[0] in labels and edge[1] in labels for edge in edges),
            "round2 ground truth: diagram edges must reference known labels")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ground-truth", type=Path, default=None)
    args = parser.parse_args()
    fixture_root = Path(__file__).resolve().parent
    ground_truth_path = args.ground_truth or fixture_root / "ground-truth.json"

    try:
        manifest = json.loads(ground_truth_path.read_text(encoding="utf-8"))
        require(manifest.get("schemaVersion") == 1, "unsupported ground-truth schemaVersion")
        require(manifest.get("syntheticOnly") is True, "manifest must explicitly be syntheticOnly")
        checks = {
            "VN-DOC-01": check_text_fixture,
            "VN-DOC-02": check_csv_fixture,
            "VN-DOC-03": check_svg_fixture,
            "VN-DOC-05": check_html_fixture,
            "VN-DOC-06": check_text_fixture,
        }
        seen: set[str] = set()
        for fixture in manifest["fixtures"]:
            fixture_id = fixture["id"]
            require(fixture_id in checks, f"no validator registered for {fixture_id}")
            require(fixture_id not in seen, f"duplicate fixture id: {fixture_id}")
            checks[fixture_id](fixture_root, fixture)
            seen.add(fixture_id)
            print(f"PASS {fixture_id}: {fixture['file']}")
        require(seen == set(checks), f"fixture coverage mismatch: {sorted(seen)}")
        print(f"PASS manifest: {len(seen)} synthetic fixtures checked")
        check_round2_ground_truth(fixture_root / "ground-truth-round2.json")
        print("PASS VN-DOC-ROUND2: 3 pages, 5x4 table, 3 diagram labels and 2 directed edges")
        return 0
    except (OSError, KeyError, TypeError, ValueError, ET.ParseError, FixtureError) as exc:
        print(f"FAIL: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
