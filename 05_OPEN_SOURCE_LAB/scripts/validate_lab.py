#!/usr/bin/env python3
"""Dependency-free checks for the isolated Open Source Lab; no source PDFs are read."""
from __future__ import annotations
import ast, json
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
def main() -> int:
    registry = json.loads((ROOT / 'registry.json').read_text(encoding='utf-8'))
    assert registry['status'] == 'research-candidates-not-approved'
    assert registry['reviewPolicy']['productionAutoImport'] is False
    assert registry['reviewPolicy']['productionDataAccess'] is False
    for script in ('run_docling_local.py', 'docling_pdf_smoke_test.py', 'ingest_collection.py'):
        ast.parse((ROOT / 'scripts' / script).read_text(encoding='utf-8'))
    fixture = (ROOT / 'fixtures' / 'SYN_CLS_TIEU_HOA.md').read_text(encoding='utf-8')
    for token in ('SYN-CLS-GI-001', '37,0', '°C', 'mmHg', 'thượng vị'):
        assert token in fixture, f'Missing fixture token: {token}'
    blueprint = (ROOT / 'INGESTION_PIPELINE_BLUEPRINT.md').read_text(encoding='utf-8')
    for token in ('Idempotency key', 'checkpoint', 'rollback', 'Local/offline'):
        assert token.lower() in blueprint.lower(), f'Missing pipeline safeguard: {token}'
    intake = (ROOT / 'scripts' / 'ingest_collection.py').read_text(encoding='utf-8')
    for token in ('source_sha256', 'cache_key', 'pending-human-review', 'automatic_indexing', 'atomic_json'):
        assert token in intake, f'Missing intake safeguard: {token}'
    print('Open Source Lab static validation: PASS')
    return 0
if __name__ == '__main__':
    raise SystemExit(main())