import hashlib
import json
from datetime import datetime, timezone

import pytest

from app_bridge_server import verify_attestation_signature
from package_source_bundle import package_bundle
from sign_source_attestation import sign
from source_adapter import build_learning_request_from_source_artifacts

TEST_KEY = "test-only-local-reviewer-key-0123456789abcdef"


def make_inputs(tmp_path):
    source = tmp_path / "original.pdf"
    source.write_bytes(b"synthetic original source")
    digest = hashlib.sha256(source.read_bytes()).hexdigest()
    source_id = "SRC-0123456789ABCDEF"
    manifest = {
        "source_id": source_id,
        "title": "Synthetic fixture",
        "original_asset": {"name": source.name, "sha256": digest},
        "ingestion_status": "needs_review",
        "coverage": {"expected_units": 1, "extracted_units": 1, "verified_units": 0},
    }
    unit = {
        "unit_id": "PAGE-0001", "source_id": source_id, "source_version": digest,
        "content_type": "text", "content": "Nội dung thử nghiệm, chưa duyệt.",
        "locator": {"kind": "page", "page": 1},
    }
    manifest_path = tmp_path / "source-manifest.json"
    units_path = tmp_path / "source-units.jsonl"
    manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
    units_path.write_text(json.dumps(unit, ensure_ascii=False) + "\n", encoding="utf-8")
    out = tmp_path / "bundles"
    out.mkdir()
    return manifest_path, units_path, source, out, unit


def test_packages_only_pending_unsigned_bundle(tmp_path):
    manifest, units, source, out, unit = make_inputs(tmp_path)
    paths = package_bundle(manifest, units, source, out, "TEST-SOURCE-01")
    sidecar = json.loads(open(paths["sidecar"], encoding="utf-8").read())
    attestation = json.loads(open(paths["attestation"], encoding="utf-8").read())
    assert sidecar["approval_status"] == "PENDING_HUMAN"
    assert sidecar["source_units_sha256"] == hashlib.sha256(
        json.dumps([unit], ensure_ascii=False, sort_keys=True).encode("utf-8")
    ).hexdigest()
    assert attestation["decision"] == "PENDING_REVIEW"
    assert attestation["signature_hmac_sha256"] == ""
    assert "APPROVED" not in attestation["decision"]


def test_refuses_source_hash_mismatch(tmp_path):
    manifest, units, source, out, _ = make_inputs(tmp_path)
    source.write_bytes(b"changed original")
    with pytest.raises(ValueError, match="SHA-256"):
        package_bundle(manifest, units, source, out, "TEST-SOURCE-02")


def test_refuses_unit_provenance_mismatch(tmp_path):
    manifest, units, source, out, _ = make_inputs(tmp_path)
    value = json.loads(units.read_text(encoding="utf-8"))
    value["source_version"] = "f" * 64
    units.write_text(json.dumps(value), encoding="utf-8")
    with pytest.raises(ValueError, match="provenance"):
        package_bundle(manifest, units, source, out, "TEST-SOURCE-03")


def test_refuses_overwrite(tmp_path):
    manifest, units, source, out, _ = make_inputs(tmp_path)
    package_bundle(manifest, units, source, out, "TEST-SOURCE-04")
    with pytest.raises(FileExistsError):
        package_bundle(manifest, units, source, out, "TEST-SOURCE-04")



def test_human_signed_package_is_consumable_by_langgraph_source_adapter(tmp_path):
    manifest, units, source, out, _ = make_inputs(tmp_path)
    paths = package_bundle(manifest, units, source, out, "TEST-SOURCE-E2E")
    attestation_path = out / "TEST-SOURCE-E2E.attestation.json"
    attestation = json.loads(attestation_path.read_text(encoding="utf-8"))
    attestation["decision"] = "APPROVED"
    attestation["reviewer"] = "Synthetic CI reviewer"
    attestation["reviewed_at"] = datetime.now(timezone.utc).isoformat()
    attestation_path.write_text(json.dumps(attestation, ensure_ascii=False), encoding="utf-8")

    sign(attestation_path, TEST_KEY)
    signed = json.loads(attestation_path.read_text(encoding="utf-8"))
    assert verify_attestation_signature(signed, TEST_KEY)

    request = build_learning_request_from_source_artifacts(
        task_id="TEST-TASK-001",
        topic_id="synthetic-topic",
        objective="Test source adapter interoperability",
        sidecar_path=out / "TEST-SOURCE-E2E.sidecar.json",
        units_path=out / "TEST-SOURCE-E2E.units.jsonl",
        attestation_path=attestation_path,
    )
    assert request.topic_id == "synthetic-topic"
    assert [item.source_ref for item in request.source_evidence] == [
        "SRC-0123456789ABCDEF:PAGE-0001"
    ]
