#!/usr/bin/env python3
"""Local-only Docling ingestion smoke test for synthetic or explicitly authorized files.

Install Docling separately in an isolated environment. This script never uploads input.
It writes JSON and Markdown exports plus a SHA-256 manifest to a chosen local directory.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
from datetime import datetime, timezone


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("input", type=Path, help="Local PDF/DOCX/MD fixture or authorized source")
    parser.add_argument("--out", type=Path, default=Path("docling-output"))
    args = parser.parse_args()

    source = args.input.expanduser().resolve(strict=True)
    output = args.out.expanduser().resolve()
    if not source.is_file():
        parser.error("input must be a regular file")
    output.mkdir(parents=True, exist_ok=True)

    try:
        from docling.document_converter import DocumentConverter
    except ImportError:
        parser.error("Docling is not installed. Install it in an isolated environment first.")

    converter = DocumentConverter()
    result = converter.convert(str(source))
    document = result.document

    # Docling v2 structured export; retain the complete structure rather than
    # flattening the document into text and losing table/layout relationships.
    document_dict = document.export_to_dict()
    markdown = document.export_to_markdown()

    json_path = output / "document.json"
    markdown_path = output / "document.md"
    manifest_path = output / "manifest.json"

    json_path.write_text(
        json.dumps(document_dict, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    markdown_path.write_text(markdown, encoding="utf-8")

    manifest = {
        "source_name": source.name,
        "source_sha256": sha256(source),
        "source_size_bytes": source.stat().st_size,
        "parser": "docling",
        "docling_version": __import__("importlib.metadata", fromlist=["version"]).version("docling"),
        "exported_at_utc": datetime.now(timezone.utc).isoformat(),
        "outputs": {
            "structured_json": json_path.name,
            "markdown": markdown_path.name,
        },
        "review_status": "human-review-required",
        "clinical_validation": False,
        "source_uploaded": False,
    }
    manifest_path.write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    print(f"Exported local-only files to: {output}")
    print("Review page provenance, Vietnamese diacritics, table cells, units, and figure captions.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
