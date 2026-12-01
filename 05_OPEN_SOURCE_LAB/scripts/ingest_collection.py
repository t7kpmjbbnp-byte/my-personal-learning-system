#!/usr/bin/env python3
"""Resumable, local-only batch intake for authorized document collections.

Outputs immutable per-source Docling JSON/Markdown plus a checkpoint manifest.
No network upload, clinical validation, indexing, or production publication occurs.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

# Raster images are first-class sources: Docling's image pipeline applies OCR.
SUPPORTED = {'.pdf', '.docx', '.pptx', '.xlsx', '.html', '.md', '.txt',
             '.png', '.jpg', '.jpeg', '.tif', '.tiff', '.bmp'}
IMAGE_FORMATS = {'.png', '.jpg', '.jpeg', '.tif', '.tiff', '.bmp'}
CONFIG = {
    'export': 'docling-json+markdown-v1',
    'page_provenance': 'preserve',
    'image_ocr': 'docling-default',
}

def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open('rb') as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b''):
            digest.update(chunk)
    return digest.hexdigest()

def atomic_json(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, temporary = tempfile.mkstemp(prefix=path.name + '.', suffix='.tmp', dir=path.parent)
    try:
        with os.fdopen(fd, 'w', encoding='utf-8') as stream:
            json.dump(value, stream, ensure_ascii=False, indent=2)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, path)
    except Exception:
        try: os.unlink(temporary)
        except FileNotFoundError: pass
        raise

def atomic_text(path: Path, value: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, temporary = tempfile.mkstemp(prefix=path.name + '.', suffix='.tmp', dir=path.parent)
    try:
        with os.fdopen(fd, 'w', encoding='utf-8') as stream:
            stream.write(value)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, path)
    except Exception:
        try: os.unlink(temporary)
        except FileNotFoundError: pass
        raise

def main() -> int:
    parser = argparse.ArgumentParser(description='Local resumable Docling collection intake')
    parser.add_argument('input_dir', type=Path)
    parser.add_argument('--out', type=Path, default=Path('docling-intake'))
    args = parser.parse_args()
    source_root = args.input_dir.expanduser().resolve(strict=True)
    output = args.out.expanduser().resolve()
    if not source_root.is_dir(): parser.error('input_dir must be a directory')
    if output == source_root or source_root in output.parents:
        parser.error('output directory must be outside the input directory')
    try:
        from docling.document_converter import DocumentConverter
        from importlib.metadata import version
        docling_version = version('docling')
    except ImportError:
        parser.error('Docling is not installed in this isolated environment')
    config_hash = hashlib.sha256(json.dumps(CONFIG, sort_keys=True).encode()).hexdigest()
    checkpoint_path = output / 'checkpoint.json'
    checkpoint = json.loads(checkpoint_path.read_text(encoding='utf-8')) if checkpoint_path.exists() else {'format': 'SACH_TROI_INGESTION_CHECKPOINT_V1', 'items': {}}
    checkpoint.setdefault('items', {})
    files = sorted(p for p in source_root.rglob('*') if p.is_file() and p.suffix.lower() in SUPPORTED)
    failures = []
    counts = {'discovered': len(files), 'processed': 0, 'cached': 0, 'failed': 0}
    converter = DocumentConverter()
    for source in files:
        try:
            digest = sha256_file(source)
            source_id = 'src_' + digest[:20]
            key = hashlib.sha256(f'{digest}:{docling_version}:{config_hash}'.encode()).hexdigest()
            relative = str(source.relative_to(source_root))
            previous = checkpoint['items'].get(relative)
            record_path = output / 'records' / f'{source_id}.json'
            markdown_path = output / 'records' / f'{source_id}.md'
            if previous and previous.get('cache_key') == key and record_path.exists() and markdown_path.exists():
                counts['cached'] += 1
                continue
            result = converter.convert(str(source))
            document = result.document
            structured = document.export_to_dict()
            markdown = document.export_to_markdown()
            pages = getattr(document, 'pages', {})
            record = {
                'format': 'SACH_TROI_SOURCE_RECORD_V1',
                'source_id': source_id,
                'source_name': source.name,
                'source_relative_path': relative,
                'source_sha256': digest,
                'source_size_bytes': source.stat().st_size,
                'source_media_type': 'image' if source.suffix.lower() in IMAGE_FORMATS else 'document',
                'parser': 'docling',
                'parser_version': docling_version,
                'config_hash': config_hash,
                'page_count': len(pages),
                'extracted_at_utc': datetime.now(timezone.utc).isoformat(),
                'review_status': 'pending-human-review',
                'clinical_validation': False,
                'indexed': False,
                'published': False,
                'structured_document': structured,
            }
            atomic_json(record_path, record)
            atomic_text(markdown_path, markdown)
            checkpoint['items'][relative] = {
                'source_id': source_id, 'source_sha256': digest, 'cache_key': key,
                'record': str(record_path.relative_to(output)),
                'markdown': str(markdown_path.relative_to(output)),
                'status': 'extracted-pending-review',
            }
            atomic_json(checkpoint_path, checkpoint)
            counts['processed'] += 1
        except Exception as exc:
            counts['failed'] += 1
            failures.append({'source': str(source.relative_to(source_root)), 'error_type': type(exc).__name__, 'message': str(exc)[:500]})
            atomic_json(output / 'failures.json', failures)
    atomic_json(output / 'summary.json', {
        'format': 'SACH_TROI_INGESTION_SUMMARY_V1', 'created_at_utc': datetime.now(timezone.utc).isoformat(),
        'counts': counts, 'review_required': True, 'automatic_indexing': False,
        'automatic_publication': False, 'source_upload': False, 'failures_file': 'failures.json' if failures else None,
    })
    print(json.dumps(counts, ensure_ascii=False))
    return 1 if failures else 0

if __name__ == '__main__':
    raise SystemExit(main())
