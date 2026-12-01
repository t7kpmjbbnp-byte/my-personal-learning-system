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
    for script in ('run_docling_local.py', 'docling_pdf_smoke_test.py', 'ingest_collection.py', 'audit_docling_core_advisories.py'):
        ast.parse((ROOT / 'scripts' / script).read_text(encoding='utf-8'))
    ast.parse((ROOT / 'sandbox' / 'probe.py').read_text(encoding='utf-8'))
    ast.parse((ROOT / 'tests' / 'test_intake_quotas.py').read_text(encoding='utf-8'))
    ast.parse((ROOT / 'tests' / 'test_intake_entrypoint.py').read_text(encoding='utf-8'))
    intake_tests = (ROOT / 'tests' / 'test_intake_quotas.py').read_text(encoding='utf-8')
    entrypoint_tests = (ROOT / 'tests' / 'test_intake_entrypoint.py').read_text(encoding='utf-8')
    for token in ('test_rejects_unsupported_file_instead_of_silently_skipping', 'test_output_symlink_is_rejected', 'test_budgeted_replacement_accounts_for_old_size', 'test_atomic_write_cleans_temp_file_after_replace_failure', 'test_malformed_pdfinfo_output_corpus_fails_closed', 'test_malformed_raster_decoder_corpus_fails_closed'):
        assert token in intake_tests, f'Missing intake regression test: {token}'
    assert 'test_interrupted_checkpoint_commit_recovers_without_duplicate_records' in entrypoint_tests, 'Missing interrupted-checkpoint recovery regression test'
    review_workflow = (ROOT.parent / '.github' / 'workflows' / 'docling-dependency-sandbox-review.yml').read_text(encoding='utf-8')
    for token in ('workflow_dispatch:', 'workflow_call:', 'contents: read', '--generate-hashes', '--require-hashes',
                  '--vulnerability-service osv', '--vulnerability-service pypi',
                  '--network none', '--read-only', '--user 65532:65532', '--cap-drop ALL',
                  '--memory 2g', '--pids-limit 128', '--tmpfs /output',
                  'steps.hash_audit.outcome', 'docker wait "$container_id"',
                  'docker logs "$container_id" > out/runtime/probe.json',
                  'docker rm "$container_id"', 'python -m json.tool out/runtime/probe.json',
                  '"format": "SACH_TROI_SANDBOX_PROBE_V1"', 'probe_exit_code',
                  'actions/upload-artifact@'):
        assert token in review_workflow, f'Missing manual security-review safeguard: {token}'
    assert 'pull_request:' not in review_workflow, 'Security review workflow must remain manual-only'
    assert 'Run intake quota unit tests inside the constrained container' in review_workflow
    assert 'unittest discover -s /opt/05_OPEN_SOURCE_LAB/tests' in review_workflow
    advisory_script = (ROOT / 'scripts' / 'audit_docling_core_advisories.py').read_text(encoding='utf-8')
    for token in ('api.osv.dev/v1/vulns/{ghsa}', 'api.github.com/advisories/{ghsa}',
                  'https://github.com/docling-project/docling-core/security/advisories/{ghsa}',
                  'Affected versions', 'Patched versions', 'GitHub advisory HTML',
                  'GHSA-w7x5-jm2j-2r6j', 'GHSA-v733-v3hf-mhjr',
                  'GHSA-m9jh-h32w-5f76', 'GHSA-h5cf-6wr9-74qr',
                  'range-unmapped', 'lookup-failed'):
        assert token in advisory_script, f'Missing advisory lookup safeguard: {token}'
    disabled_docling = (ROOT.parent / '.github' / 'workflows' / 'docling-synthetic-smoke.yml').read_text(encoding='utf-8')
    assert 'if: ${{ false }}' in disabled_docling, 'Legacy Docling smoke workflow must remain hard-disabled'
    private_ocr = (ROOT.parent / '.github' / 'workflows' / 'private-dropbox-exam-ocr.yml').read_text(encoding='utf-8')
    assert 'if: ${{ false }}' in private_ocr, 'Private Dropbox OCR workflow must remain hard-disabled'
    assert 'DROPBOX_ACCESS_TOKEN' not in private_ocr, 'Private Dropbox workflow must not expose a token in workflow YAML'
    blueprint = (ROOT / 'INGESTION_PIPELINE_BLUEPRINT.md').read_text(encoding='utf-8').lower()
    assert 'local batch runner — hold' in blueprint, 'Local ingestion prototype must remain on HOLD'
    for token in ('per-file/aggregate bytes', 'pdf page count', 'image pixels', 'process cpu/address-space/file-size limits',
                  'wall-clock alarm', 'bounded output writes', 'docker resource/network/filesystem policy'):
        assert token in blueprint, f'Missing intake HOLD condition: {token}'
    fixture = (ROOT / 'fixtures' / 'SYN_CLS_TIEU_HOA.md').read_text(encoding='utf-8')
    for token in ('SYN-CLS-GI-001', '37,0', '°C', 'mmHg', 'thượng vị'):
        assert token in fixture, f'Missing fixture token: {token}'
    blueprint = (ROOT / 'INGESTION_PIPELINE_BLUEPRINT.md').read_text(encoding='utf-8')
    for token in ('Idempotency key', 'checkpoint', 'rollback', 'Local/offline'):
        assert token.lower() in blueprint.lower(), f'Missing pipeline safeguard: {token}'
    intake = (ROOT / 'scripts' / 'ingest_collection.py').read_text(encoding='utf-8')
    for token in ('source_sha256', 'cache_key', 'pending-human-review', 'automatic_indexing', 'atomic_json', 'measure_output_bytes', 'write_json_budgeted', 'max_file_bytes', 'max_total_bytes', 'max_pages_per_file', 'max_total_pages', 'max_image_pixels', 'max_output_bytes', 'cpu_seconds', 'wall_seconds', 'address_space_bytes', 'RLIMIT_CPU', 'RLIMIT_AS', 'RLIMIT_FSIZE', 'pdfinfo unavailable', 'Pillow unavailable', 'preflight rejected collection', 'unsupported input type (refusing silent skip)', 'measure_output_bytes', 'write_text_budgeted'):
        assert token in intake, f'Missing intake safeguard: {token}'
    print('Open Source Lab static validation: PASS')
    return 0
if __name__ == '__main__':
    raise SystemExit(main())
