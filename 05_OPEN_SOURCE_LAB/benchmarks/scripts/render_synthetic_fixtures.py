#!/usr/bin/env python3
"""Render only checked-in synthetic OCR fixtures to deterministic PDF/PNG test inputs.

No OCR engine is invoked. No Dropbox, Notion, network, or learner data is accessed.
Generated outputs belong in a temporary directory and must not be committed.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import platform
import re
import shutil
import subprocess
import xml.etree.ElementTree as ET
from html.parser import HTMLParser
from pathlib import Path
from xml.sax.saxutils import escape

from reportlab import Version as REPORTLAB_VERSION
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import PageBreak, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
from reportlab.pdfgen import canvas

ROOT = Path(__file__).resolve().parents[1]
FIXTURES = ROOT / "fixtures"
DEFAULT_OUT = Path("synthetic-render-output")


def invariant_canvas(*args, **kwargs):
    kwargs["invariant"] = 1
    return canvas.Canvas(*args, **kwargs)


FONT_FILE: Path | None = None
FONT_CANDIDATES = (
    Path("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"),
    Path("/usr/share/fonts/truetype/dejavu/DejaVuSansCondensed.ttf"),
)


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def safe_fixture(name: str) -> Path:
    path = (FIXTURES / name).resolve()
    if not path.is_relative_to(FIXTURES.resolve()) or not path.is_file():
        raise ValueError(f"Fixture path is missing or escapes the fixture folder: {name}")
    return path


def styles():
    global FONT_FILE
    font_path = next((path for path in FONT_CANDIDATES if path.is_file()), None)
    if font_path is None:
        raise RuntimeError("DejaVu Sans font is required for Vietnamese fixture rendering")
    FONT_FILE = font_path
    if "SACH_TROI_DejaVu" not in pdfmetrics.getRegisteredFontNames():
        pdfmetrics.registerFont(TTFont("SACH_TROI_DejaVu", str(font_path)))
    base = getSampleStyleSheet()
    return {
        "title": ParagraphStyle("STTitle", parent=base["Title"], fontName="SACH_TROI_DejaVu",
                                fontSize=17, leading=22, spaceAfter=10),
        "h1": ParagraphStyle("STH1", parent=base["Heading1"], fontName="SACH_TROI_DejaVu",
                             fontSize=15, leading=19, spaceBefore=7, spaceAfter=7),
        "h2": ParagraphStyle("STH2", parent=base["Heading2"], fontName="SACH_TROI_DejaVu",
                             fontSize=12, leading=16, spaceBefore=6, spaceAfter=5),
        "body": ParagraphStyle("STBody", parent=base["BodyText"], fontName="SACH_TROI_DejaVu",
                               fontSize=10, leading=15, spaceAfter=7),
        "small": ParagraphStyle("STSmall", parent=base["BodyText"], fontName="SACH_TROI_DejaVu",
                                fontSize=8, leading=11, spaceAfter=4),
        "center": ParagraphStyle("STCenter", parent=base["BodyText"], fontName="SACH_TROI_DejaVu",
                                 alignment=TA_CENTER, fontSize=10, leading=14),
    }


def para(text: str, style):
    return Paragraph(escape(text).replace("\n", "<br/>"), style)


def render_markdown(path: Path, target: Path, style_map: dict) -> int:
    story = []
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line:
            story.append(Spacer(1, 3))
        elif line.startswith("# "):
            story.append(para(line[2:], style_map["title"]))
        elif line.startswith("## "):
            story.append(para(line[3:], style_map["h1"]))
        elif line.startswith("### "):
            story.append(para(line[4:], style_map["h2"]))
        elif line.startswith("> "):
            story.append(para(line[2:], style_map["small"]))
        elif line.startswith("- "):
            story.append(para("• " + line[2:], style_map["body"]))
        else:
            story.append(para(line.replace("  ", " "), style_map["body"]))
    SimpleDocTemplate(str(target), pagesize=A4, rightMargin=20*mm, leftMargin=20*mm,
                      topMargin=18*mm, bottomMargin=18*mm).build(story, canvasmaker=invariant_canvas)
    return 1


def render_csv(path: Path, target: Path, style_map: dict) -> int:
    with path.open(encoding="utf-8-sig", newline="") as handle:
        rows = list(csv.reader(handle))
    data = [[para(cell, style_map["small"]) for cell in row] for row in rows]
    table = Table(data, repeatRows=1, colWidths=[29*mm, 31*mm, 24*mm, 24*mm, 42*mm])
    table.setStyle(TableStyle([
        ("GRID", (0,0), (-1,-1), 0.6, colors.black),
        ("BACKGROUND", (0,0), (-1,0), colors.lightgrey),
        ("VALIGN", (0,0), (-1,-1), "MIDDLE"),
        ("LEFTPADDING", (0,0), (-1,-1), 5),
        ("RIGHTPADDING", (0,0), (-1,-1), 5),
        ("TOPPADDING", (0,0), (-1,-1), 8),
        ("BOTTOMPADDING", (0,0), (-1,-1), 8),
    ]))
    story = [para("BẢNG SỐ LIỆU TỔNG HỢP VN-DOC-02 — DỮ LIỆU GIẢ LẬP", style_map["title"]), table]
    SimpleDocTemplate(str(target), pagesize=A4, rightMargin=15*mm, leftMargin=15*mm,
                      topMargin=18*mm, bottomMargin=18*mm).build(story)
    return 1


def render_svg(path: Path, target: Path, style_map: dict) -> int:
    root = ET.parse(path).getroot()
    width, height = int(root.attrib["width"]), int(root.attrib["height"])
    sx, sy = (A4[0] - 36*mm) / width, (A4[1] - 48*mm) / height
    c = canvas.Canvas(str(target), pagesize=A4, invariant=1)
    c.setTitle("VN-DOC-03 synthetic labelled diagram")
    c.setFont("SACH_TROI_DejaVu", 14)
    c.drawCentredString(A4[0]/2, A4[1]-20*mm, "Sơ đồ kiểm tra nhãn tiếng Việt — dữ liệu tổng hợp")
    c.setStrokeColor(colors.black)
    c.rect(18*mm, 28*mm, width*sx, height*sy, stroke=1, fill=0)
    # Reconstruct the 3x3 grid from the checked-in fixture's declared layout.
    for x in (width/3, 2*width/3):
        c.line(18*mm+x*sx, 28*mm, 18*mm+x*sx, 28*mm+height*sy)
    for y in (height/3, 2*height/3):
        c.line(18*mm, 28*mm+y*sy, 18*mm+width*sx, 28*mm+y*sy)
    labels = []
    for element in root.iter():
        if element.tag.endswith("text") and (element.text or "").strip():
            x = float(element.attrib.get("x", "0"))
            y = float(element.attrib.get("y", "0"))
            text = (element.text or "").strip()
            if text.startswith("VN-DOC-03"):
                continue
            if "Sơ đồ kiểm tra" in text:
                continue
            labels.append((x, y, text, element.attrib.get("text-anchor", "start")))
    for x, y, text, anchor in labels:
        px = 18*mm + x*sx
        py = 28*mm + (height-y)*sy
        c.setFont("SACH_TROI_DejaVu", 9)
        if anchor == "middle":
            c.drawCentredString(px, py, text)
        elif anchor == "end":
            c.drawRightString(px, py, text)
        else:
            c.drawString(px, py, text)
    c.showPage()
    c.save()
    return 1


class SectionParser(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.sections = []
        self.current = None
        self.block = None
        self.table = None
        self.row = None
        self.cell = None

    def handle_starttag(self, tag, attrs):
        tag = tag.lower()
        if tag == "section":
            self.current = {"blocks": [], "tables": []}
            self.sections.append(self.current)
        elif self.current is not None and tag in {"h1", "h2", "h3", "p", "li", "strong"}:
            self.block = {"tag": tag, "text": ""}
        elif self.current is not None and tag == "table":
            self.table = []
        elif self.table is not None and tag == "tr":
            self.row = []
        elif self.row is not None and tag in {"td", "th"}:
            self.cell = ""

    def handle_data(self, data):
        if self.cell is not None:
            self.cell += data
        elif self.block is not None:
            self.block["text"] += data

    def handle_endtag(self, tag):
        tag = tag.lower()
        if tag in {"h1", "h2", "h3", "p", "li", "strong"} and self.block is not None:
            text = re.sub(r"\s+", " ", self.block["text"]).strip()
            if text and self.current is not None:
                self.current["blocks"].append((self.block["tag"], text))
            self.block = None
        elif tag in {"td", "th"} and self.cell is not None and self.row is not None:
            self.row.append(self.cell.strip())
            self.cell = None
        elif tag == "tr" and self.row is not None and self.table is not None:
            self.table.append(self.row)
            self.row = None
        elif tag == "table" and self.table is not None and self.current is not None:
            self.current["tables"].append(self.table)
            self.table = None
        elif tag == "section":
            self.current = None


def render_html(path: Path, target: Path, style_map: dict) -> int:
    parser = SectionParser()
    parser.feed(path.read_text(encoding="utf-8"))
    parser.close()
    if len(parser.sections) != 3:
        raise RuntimeError(f"VN-DOC-05 expected 3 source sections, got {len(parser.sections)}")
    story = []
    for page_index, section in enumerate(parser.sections):
        if page_index:
            story.append(PageBreak())
        for tag, text in section["blocks"]:
            style = style_map["title"] if tag == "h1" else style_map["h1"] if tag == "h2" else style_map["body"]
            story.append(para(text, style))
        for rows in section["tables"]:
            data = [[para(cell, style_map["small"]) for cell in row] for row in rows]
            table = Table(data, repeatRows=1, colWidths=[28*mm, 48*mm, 34*mm, 36*mm])
            table.setStyle(TableStyle([
                ("GRID", (0,0), (-1,-1), 0.6, colors.black),
                ("BACKGROUND", (0,0), (-1,0), colors.lightgrey),
                ("VALIGN", (0,0), (-1,-1), "MIDDLE"),
                ("TOPPADDING", (0,0), (-1,-1), 7),
                ("BOTTOMPADDING", (0,0), (-1,-1), 7),
            ]))
            story.append(table)
    SimpleDocTemplate(str(target), pagesize=A4, rightMargin=20*mm, leftMargin=20*mm,
                      topMargin=18*mm, bottomMargin=18*mm).build(story)
    return len(parser.sections)


def render_fixture(fixture_id: str, name: str, manifest_expected_pages: int,
                   out: Path, style_map: dict) -> dict:
    source = safe_fixture(name)
    folder = out / fixture_id
    folder.mkdir(parents=True, exist_ok=True)
    pdf = folder / "document.pdf"
    if name.endswith(".csv"):
        expected_pages = render_csv(source, pdf, style_map)
    elif name.endswith(".svg"):
        expected_pages = render_svg(source, pdf, style_map)
    elif name.endswith(".html"):
        expected_pages = render_html(source, pdf, style_map)
    else:
        expected_pages = render_markdown(source, pdf, style_map)
    info = subprocess.run(["pdfinfo", str(pdf)], check=True, capture_output=True, text=True)
    match = re.search(r"^Pages:\s+(\d+)$", info.stdout, re.M)
    if not match:
        raise RuntimeError(f"{fixture_id}: pdfinfo did not report page count")
    page_count = int(match.group(1))
    if page_count != expected_pages:
        raise RuntimeError(f"{fixture_id}: renderer expected {expected_pages} PDF pages, got {page_count}")
    if page_count != manifest_expected_pages:
        raise RuntimeError(
            f"{fixture_id}: ground truth expected {manifest_expected_pages} PDF pages, got {page_count}"
        )
    prefix = folder / "page"
    subprocess.run(["pdftoppm", "-png", "-r", "180", str(pdf), str(prefix)],
                   check=True, capture_output=True, text=True)
    pngs = sorted(folder.glob("page-*.png"))
    if len(pngs) != page_count:
        raise RuntimeError(f"{fixture_id}: expected {page_count} PNG pages, got {len(pngs)}")
    return {
        "fixtureId": fixture_id,
        "syntheticOnly": True,
        "sourceFile": name,
        "sourceSha256": sha256(source),
        "pdf": {"path": pdf.name, "sha256": sha256(pdf), "pages": page_count},
        "pngPages": [
            {"pageIndex": index, "path": image.name, "sha256": sha256(image), "bytes": image.stat().st_size}
            for index, image in enumerate(pngs, start=1)
        ],
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT)
    args = parser.parse_args()
    if not shutil.which("pdfinfo") or not shutil.which("pdftoppm"):
        raise SystemExit("Poppler pdfinfo and pdftoppm are required")
    out = args.out.resolve()
    out.mkdir(parents=True, exist_ok=True)
    style_map = styles()
    ground_truth = json.loads((FIXTURES / "ground-truth.json").read_text(encoding="utf-8"))
    ids = {"VN-DOC-01": "vn-doc-01-clean-text.md", "VN-DOC-02": "vn-doc-02-table.csv",
           "VN-DOC-03": "vn-doc-03-labelled-diagram.svg", "VN-DOC-05": "vn-doc-05-multipage.html",
           "VN-DOC-06": "vn-doc-06-symbols.md"}
    expected = {item["id"]: item for item in ground_truth["fixtures"]}
    if set(expected) != set(ids) or any(expected[fid]["file"] != name for fid, name in ids.items()):
        raise SystemExit("Fixture manifest and renderer fixture allow-list do not match")
    results = [
        render_fixture(fid, name, int(expected[fid]["expectedPages"]), out, style_map)
        for fid, name in ids.items()
    ]
    version_result = subprocess.run(
        ["pdftoppm", "-v"], check=False, capture_output=True, text=True
    )
    poppler_version = (version_result.stderr or version_result.stdout).splitlines()[0]
    manifest = {
        "format": "SACH_TROI_SYNTHETIC_RENDER_MANIFEST_V1",
        "syntheticOnly": True,
        "ocrExecuted": False,
        "networkAccessed": False,
        "privateDataUsed": False,
        "renderer": {
            "python": platform.python_version(),
            "reportlab": REPORTLAB_VERSION,
            "poppler": poppler_version,
            "font": {
                "file": FONT_FILE.name if FONT_FILE else None,
                "sha256": sha256(FONT_FILE) if FONT_FILE else None,
            },
        },
        "fixtures": results,
    }
    manifest_path = out / "render-manifest.json"
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({
        "status": "PASS",
        "syntheticOnly": True,
        "ocrExecuted": False,
        "fixtures": len(results),
        "pdfs": sum(1 for _ in results),
        "pngPages": sum(len(item["pngPages"]) for item in results),
        "manifestSha256": sha256(manifest_path),
        "outputDirectory": str(out),
    }, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
