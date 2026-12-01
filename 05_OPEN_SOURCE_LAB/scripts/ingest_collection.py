#!/usr/bin/env python3
"""Fail-closed, bounded local intake prototype. HOLD until run in reviewed sandbox."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import resource
import signal
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

SUPPORTED = {".pdf", ".png", ".jpg", ".jpeg", ".tif", ".tiff", ".bmp"}
IMAGE_FORMATS = {".png", ".jpg", ".jpeg", ".tif", ".tiff", ".bmp"}
CONFIG = {"export": "docling-json+markdown-v2", "page_provenance": "preserve",
          "image_ocr": "docling-default", "preflight": "bounded-v1"}

# Conservative defaults; operators may lower but cannot raise them from CLI.
LIMITS = {
    "max_files": 20,
    "max_file_bytes": 20 * 1024 * 1024,
    "max_total_bytes": 100 * 1024 * 1024,
    "max_pages_per_file": 50,
    "max_total_pages": 200,
    "max_image_pixels": 25_000_000,
    "max_output_bytes": 250 * 1024 * 1024,
    "cpu_seconds": 300,
    "wall_seconds": 600,
    "address_space_bytes": 2 * 1024 * 1024 * 1024,
}

class IntakeRejected(Exception):
    pass

def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()

def atomic_json(path: Path, value: Any, max_bytes: int | None = None) -> int:
    payload = json.dumps(value, ensure_ascii=False, indent=2).encode("utf-8")
    if max_bytes is not None and len(payload) > max_bytes:
        raise IntakeRejected(f"output quota exceeded: {len(payload)} > {max_bytes}")
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, temporary = tempfile.mkstemp(prefix=path.name + ".", suffix=".tmp", dir=path.parent)
    try:
        with os.fdopen(fd, "wb") as stream:
            stream.write(payload)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, path)
    except Exception:
        try: os.unlink(temporary)
        except FileNotFoundError: pass
        raise
    return len(payload)

def atomic_text(path: Path, value: str, max_bytes: int | None = None) -> int:
    payload = value.encode("utf-8")
    if max_bytes is not None and len(payload) > max_bytes:
        raise IntakeRejected(f"output quota exceeded: {len(payload)} > {max_bytes}")
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, temporary = tempfile.mkstemp(prefix=path.name + ".", suffix=".tmp", dir=path.parent)
    try:
        with os.fdopen(fd, "wb") as stream:
            stream.write(payload)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, path)
    except Exception:
        try: os.unlink(temporary)
        except FileNotFoundError: pass
        raise
    return len(payload)

def measure_output_bytes(root: Path) -> int:
    if not root.exists():
        return 0
    total = 0
    for path in root.rglob("*"):
        if path.is_symlink():
            raise IntakeRejected(f"output symlink rejected: {path}")
        if path.is_file():
            total += path.stat().st_size
            if total > LIMITS["max_output_bytes"]:
                raise IntakeRejected("existing output exceeds aggregate output quota")
    return total

def write_json_budgeted(path: Path, value: Any, used: int) -> int:
    old_size = path.stat().st_size if path.exists() else 0
    remaining = LIMITS["max_output_bytes"] - used + old_size
    new_size = atomic_json(path, value, remaining)
    return used - old_size + new_size

def write_text_budgeted(path: Path, value: str, used: int) -> int:
    old_size = path.stat().st_size if path.exists() else 0
    remaining = LIMITS["max_output_bytes"] - used + old_size
    new_size = atomic_text(path, value, remaining)
    return used - old_size + new_size

def image_metadata(path: Path) -> tuple[int, int, int]:
    try:
        from PIL import Image
    except ImportError as exc:
        raise IntakeRejected("Pillow unavailable; refusing image without pixel preflight") from exc
    try:
        with Image.open(path) as image:
            image.verify()
        with Image.open(path) as image:
            return image.width, image.height, int(getattr(image, "n_frames", 1))
    except Exception as exc:
        raise IntakeRejected(f"invalid or unsupported raster image: {type(exc).__name__}") from exc

def pdf_pages(path: Path) -> int:
    import shutil
    import subprocess
    binary = shutil.which("pdfinfo")
    if not binary:
        raise IntakeRejected("pdfinfo unavailable; refusing PDF without page-count preflight")
    try:
        result = subprocess.run([binary, str(path)], capture_output=True, text=True,
                                timeout=10, check=True, env={"PATH": os.environ.get("PATH", "")})
    except Exception as exc:
        raise IntakeRejected(f"PDF preflight failed: {type(exc).__name__}") from exc
    for line in result.stdout.splitlines():
        if line.startswith("Pages:"):
            try:
                count = int(line.split(":", 1)[1].strip())
                if count > 0:
                    return count
            except ValueError:
                break
    raise IntakeRejected("PDF page count missing or invalid")

def preflight(root: Path) -> tuple[list[Path], dict[str, Any]]:
    candidates = []
    for path in root.rglob("*"):
        if path.is_symlink():
            raise IntakeRejected(f"symlink rejected: {path.relative_to(root)}")
        if path.is_file():
            if path.suffix.lower() not in SUPPORTED:
                raise IntakeRejected(f"unsupported input type (refusing silent skip): {path.relative_to(root)}")
            candidates.append(path)
            if len(candidates) > LIMITS["max_files"]:
                raise IntakeRejected("file-count quota exceeded")
    candidates.sort()
    if not candidates:
        raise IntakeRejected("no supported input files found")
    total_bytes = 0
    total_pages = 0
    entries = []
    for path in candidates:
        size = path.stat().st_size
        if size <= 0 or size > LIMITS["max_file_bytes"]:
            raise IntakeRejected(f"per-file byte quota/empty file: {path.relative_to(root)}")
        total_bytes += size
        if total_bytes > LIMITS["max_total_bytes"]:
            raise IntakeRejected("aggregate byte quota exceeded")
        if path.suffix.lower() == ".pdf":
            pages = pdf_pages(path)
        else:
            width, height, pages = image_metadata(path)
            pixels = width * height
            if width <= 0 or height <= 0 or pixels > LIMITS["max_image_pixels"]:
                raise IntakeRejected(f"image pixel quota exceeded: {path.relative_to(root)}")
            if pages <= 0:
                raise IntakeRejected(f"invalid image frame count: {path.relative_to(root)}")
        if pages > LIMITS["max_pages_per_file"]:
            raise IntakeRejected(f"per-file page quota exceeded: {path.relative_to(root)}")
        total_pages += pages
        if total_pages > LIMITS["max_total_pages"]:
            raise IntakeRejected("aggregate page quota exceeded")
        entries.append({"path": path, "size": size, "pages": pages})
    return [entry["path"] for entry in entries], {
        "fileCount": len(entries), "totalBytes": total_bytes, "totalPages": total_pages,
        "limits": LIMITS.copy(), "preflight": "PASS"
    }

def apply_process_limits() -> None:
    resource.setrlimit(resource.RLIMIT_CPU, (LIMITS["cpu_seconds"], LIMITS["cpu_seconds"] + 5))
    resource.setrlimit(resource.RLIMIT_AS, (LIMITS["address_space_bytes"], LIMITS["address_space_bytes"]))
    resource.setrlimit(resource.RLIMIT_FSIZE, (LIMITS["max_output_bytes"], LIMITS["max_output_bytes"]))
    resource.setrlimit(resource.RLIMIT_NOFILE, (128, 128))
    if hasattr(resource, "RLIMIT_NPROC"):
        resource.setrlimit(resource.RLIMIT_NPROC, (128, 128))
    signal.signal(signal.SIGALRM, lambda *_: (_ for _ in ()).throw(TimeoutError("wall-clock quota exceeded")))
    signal.alarm(LIMITS["wall_seconds"])

def main() -> int:
    parser = argparse.ArgumentParser(description="Bounded local Docling intake prototype (HOLD)")
    parser.add_argument("input_dir", type=Path)
    parser.add_argument("--out", type=Path, default=Path("docling-intake"))
    args = parser.parse_args()
    source_root = args.input_dir.expanduser().resolve(strict=True)
    output = args.out.expanduser().resolve()
    if not source_root.is_dir():
        parser.error("input_dir must be a directory")
    if output == source_root or source_root in output.parents or source_root in output.resolve().parents:
        parser.error("output directory must be outside the input directory")
    apply_process_limits()
    try:
        files, preflight_report = preflight(source_root)
    except IntakeRejected as exc:
        parser.error(f"preflight rejected collection: {exc}")
    # Resource limits are already active before parsing begins.
    try:
        from docling.document_converter import DocumentConverter
        from importlib.metadata import version
        docling_version = version("docling")
    except ImportError:
        parser.error("Docling is not installed in this isolated environment")
    config_hash = hashlib.sha256(json.dumps(CONFIG, sort_keys=True).encode()).hexdigest()
    output.mkdir(parents=True, exist_ok=True)
    output_bytes = measure_output_bytes(output)
    checkpoint_path = output / "checkpoint.json"
    checkpoint = json.loads(checkpoint_path.read_text(encoding="utf-8")) if checkpoint_path.exists() else {
        "format": "SACH_TROI_INGESTION_CHECKPOINT_V2", "items": {}}
    checkpoint.setdefault("items", {})
    failures = []
    failure_path = output / "failures.json"
    counts = {"discovered": len(files), "processed": 0, "cached": 0, "failed": 0}
    started = time.monotonic()
    converter = DocumentConverter()
    for source in files:
        try:
            if time.monotonic() - started > LIMITS["wall_seconds"]:
                raise TimeoutError("collection wall-clock quota exceeded")
            digest = sha256_file(source)
            source_id = "src_" + digest[:20]
            key = hashlib.sha256(f"{digest}:{docling_version}:{config_hash}".encode()).hexdigest()
            relative = str(source.relative_to(source_root))
            previous = checkpoint["items"].get(relative)
            record_path = output / "records" / f"{source_id}.json"
            markdown_path = output / "records" / f"{source_id}.md"
            if previous and previous.get("cache_key") == key and record_path.exists() and markdown_path.exists():
                counts["cached"] += 1
                continue
            result = converter.convert(str(source))
            document = result.document
            structured = document.export_to_dict()
            markdown = document.export_to_markdown()
            pages = getattr(document, "pages", {})
            record = {
                "format": "SACH_TROI_SOURCE_RECORD_V2", "source_id": source_id,
                "source_name": source.name, "source_relative_path": relative,
                "source_sha256": digest, "source_size_bytes": source.stat().st_size,
                "source_media_type": "image" if source.suffix.lower() in IMAGE_FORMATS else "document",
                "parser": "docling", "parser_version": docling_version, "config_hash": config_hash,
                "page_count": len(pages), "extracted_at_utc": datetime.now(timezone.utc).isoformat(),
                "review_status": "pending-human-review", "clinical_validation": False,
                "indexed": False, "published": False, "structured_document": structured,
            }
            output_bytes = write_json_budgeted(record_path, record, output_bytes)
            output_bytes = write_text_budgeted(markdown_path, markdown, output_bytes)
            checkpoint["items"][relative] = {
                "source_id": source_id, "source_sha256": digest, "cache_key": key,
                "record": str(record_path.relative_to(output)),
                "markdown": str(markdown_path.relative_to(output)),
                "status": "extracted-pending-review",
            }
            output_bytes = write_json_budgeted(checkpoint_path, checkpoint, output_bytes)
            counts["processed"] += 1
        except Exception as exc:
            counts["failed"] += 1
            failures.append({"source": str(source.relative_to(source_root)),
                             "error_type": type(exc).__name__, "message": str(exc)[:300]})
            output_bytes = write_json_budgeted(failure_path, failures, output_bytes)
    # A successful retry must not leave a stale failure report from an older run.
    if not failures and failure_path.exists():
        stale_failure_bytes = failure_path.stat().st_size
        failure_path.unlink()
        output_bytes -= stale_failure_bytes
    summary = {
        "format": "SACH_TROI_INGESTION_SUMMARY_V2",
        "created_at_utc": datetime.now(timezone.utc).isoformat(),
        "counts": counts, "preflight": preflight_report,
        "outputBytes": output_bytes, "outputQuotaBytes": LIMITS["max_output_bytes"],
        "review_required": True, "automatic_indexing": False,
        "automatic_publication": False, "source_upload": False,
        "failures_file": "failures.json" if failures else None,
    }
    output_bytes = write_json_budgeted(output / "summary.json", summary, output_bytes)
    print(json.dumps({"counts": counts, "preflight": preflight_report,
                      "outputBytes": output_bytes}, ensure_ascii=False))
    return 1 if failures else 0

if __name__ == "__main__":
    raise SystemExit(main())
