import hashlib
import json

from import_source_artifacts import import_handoffs


def make_handoff(root, job_id="12345678-1234-1234-1234-123456789abc"):
    handoffs = root / "SourceArtifacts"
    folder = handoffs / job_id
    folder.mkdir(parents=True)
    source = folder / "uploaded-original.pdf"
    source.write_bytes(b"synthetic OCR source bytes")
    digest = hashlib.sha256(source.read_bytes()).hexdigest()
    source_id = "SRC-0123456789ABCDEF"
    manifest = {
        "source_id": source_id,
        "title": "Synthetic test source",
        "original_asset": {"name": source.name, "sha256": digest},
        "ingestion_status": "needs_review",
        "coverage": {"expected_units": 1, "extracted_units": 1, "verified_units": 0},
    }
    unit = {
        "unit_id": "PAGE-0001",
        "source_id": source_id,
        "source_version": digest,
        "content_type": "text",
        "content": "Synthetic text only; not medical content.",
        "locator": {"kind": "page", "page": 1},
    }
    (folder / "source-manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
    (folder / "source-units.jsonl").write_text(json.dumps(unit) + "\n", encoding="utf-8")
    index = {
        "format": "SACH_TROI_LANGGRAPH_LOCAL_HANDOFF_V1",
        "intake_job_id": job_id,
        "source_id": source_id,
        "approval_status": "PENDING_HUMAN",
        "clinical_validation": False,
        "knowledge_publication": False,
        "learner_progress_write": False,
        "source_engine_input": source.name,
        "manifest": "source-manifest.json",
        "units": "source-units.jsonl",
        "langgraph_bundle_id": "INTAKE-" + job_id,
    }
    (folder / "langgraph-import.json").write_text(json.dumps(index), encoding="utf-8")
    return handoffs, folder, source_id


def test_imports_only_unsigned_pending_bundle_and_is_idempotent(tmp_path):
    handoffs, folder, source_id = make_handoff(tmp_path)
    bundles = tmp_path / "LangGraph" / "approved-source-bundles"

    first = import_handoffs(handoffs, bundles)
    assert len(first["imported"]) == 1
    bundle_id = "INTAKE-12345678-1234-1234-1234-123456789abc"
    sidecar = json.loads((bundles / f"{bundle_id}.sidecar.json").read_text(encoding="utf-8"))
    attestation = json.loads((bundles / f"{bundle_id}.attestation.json").read_text(encoding="utf-8"))
    assert sidecar["source_id"] == source_id
    assert sidecar["approval_status"] == "PENDING_HUMAN"
    assert sidecar["clinical_validation"] is False
    assert sidecar["learner_progress_write"] is False
    assert attestation["decision"] == "PENDING_REVIEW"
    assert attestation["signature_hmac_sha256"] == ""

    second = import_handoffs(handoffs, bundles)
    assert second["imported"] == []
    assert len(second["already_present"]) == 1
    assert not second["rejected"]


def test_rejects_handoff_with_unsafe_safety_flags(tmp_path):
    handoffs, folder, _ = make_handoff(tmp_path)
    index_path = folder / "langgraph-import.json"
    index = json.loads(index_path.read_text(encoding="utf-8"))
    index["learner_progress_write"] = True
    index_path.write_text(json.dumps(index), encoding="utf-8")

    result = import_handoffs(handoffs, tmp_path / "bundles")
    assert result["imported"] == []
    assert len(result["rejected"]) == 1
    assert not list((tmp_path / "bundles").glob("*.sidecar.json"))


def test_rejects_source_hash_mismatch_without_creating_bundle(tmp_path):
    handoffs, folder, _ = make_handoff(tmp_path)
    (folder / "uploaded-original.pdf").write_bytes(b"tampered source")
    bundles = tmp_path / "bundles"

    result = import_handoffs(handoffs, bundles)
    assert result["imported"] == []
    assert len(result["rejected"]) == 1
    assert not list(bundles.glob("*"))


def test_missing_artifact_directory_is_a_clean_empty_result(tmp_path):
    result = import_handoffs(tmp_path / "not-created", tmp_path / "bundles")
    assert result == {"imported": [], "already_present": [], "rejected": []}
