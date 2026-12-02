import hashlib
import json
import tempfile
import unittest
from pathlib import Path

from agent import AgentError, build_page_report, json_bytes, persist_source_engine_artifacts


def fixture_manifest():
    return {
        "source_id": "SRC-0123456789ABCDEF",
        "title": "Synthetic Vietnamese fixture",
        "original_asset": {"name": "fixture.pdf", "sha256": "a" * 64},
        "ingestion_status": "needs_review",
        "coverage": {"expected_units": 2, "extracted_units": 2, "verified_units": 0, "failed_units": 0},
        "metadata": {"pdf_profile": "mixed"},
        "extraction_runs": [{"method": "native_parser+ocr_fallback"}],
    }


def fixture_units():
    return [
        {
            "unit_id": "P2", "source_id": "SRC-0123456789ABCDEF", "source_version": "a" * 64,
            "content_type": "text", "content": "Trang hai",
            "locator": {"kind": "page", "page": 2},
        },
        {
            "unit_id": "P1", "source_id": "SRC-0123456789ABCDEF", "source_version": "a" * 64,
            "content_type": "text", "content": "Thượng vị",
            "locator": {"kind": "page", "page": 1},
        },
        {
            "unit_id": "FIG1", "source_id": "SRC-0123456789ABCDEF", "source_version": "a" * 64,
            "content_type": "figure", "content": {"asset_path": "assets/figure.png"},
            "locator": {"kind": "page", "page": 1},
        },
    ]


class AgentContractTests(unittest.TestCase):
    def test_json_preserves_vietnamese(self):
        encoded = json_bytes({"text": "Đau bụng vùng thượng vị"})
        self.assertIn("thượng vị".encode("utf-8"), encoded)
        self.assertNotIn(b"\\u", encoded)

    def test_pages_are_ordered_and_figures_flagged_for_review(self):
        pages, metadata = build_page_report(fixture_manifest(), fixture_units(), 2, "b" * 64)
        self.assertEqual([page["pageNumber"] for page in pages], [1, 2])
        self.assertIn("Thượng vị", pages[0]["text"])
        self.assertIn("NEEDS VISUAL REVIEW", pages[0]["text"])
        self.assertEqual(pages[1]["text"], "[P2]\nTrang hai")
        self.assertEqual(metadata["transportSourceSha256"], "b" * 64)
        self.assertEqual(metadata["coverage"]["verified_units"], 0)

    def test_source_version_mismatch_fails_closed(self):
        units = fixture_units()
        units[0]["source_version"] = "c" * 64
        with self.assertRaises(AgentError):
            build_page_report(fixture_manifest(), units, 2, "b" * 64)

    def test_page_count_mismatch_fails_closed(self):
        with self.assertRaises(AgentError):
            build_page_report(fixture_manifest(), fixture_units(), 3, "b" * 64)

    def test_persists_create_only_human_review_handoff(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            source = root / "upload.pdf"
            source.write_bytes(b"synthetic original PDF bytes")
            digest = hashlib.sha256(source.read_bytes()).hexdigest()
            engine_out = root / "engine"
            engine_out.mkdir()
            manifest = {"source_id": "SRC-0123456789ABCDEF", "original_asset": {"name": "upload.pdf", "sha256": digest}, "ingestion_status": "needs_review"}
            (engine_out / "source-manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
            unit = {"unit_id": "P1", "source_id": manifest["source_id"], "source_version": digest, "content_type": "text", "content": "Fixture only", "locator": {"kind": "page", "page": 1}}
            (engine_out / "source-units.jsonl").write_text(json.dumps(unit) + "\n", encoding="utf-8")
            (engine_out / "source-engine-review.txt").write_text("PENDING HUMAN REVIEW", encoding="utf-8")
            (engine_out / "source-engine-review.review.json").write_text(json.dumps({"approval_status": "PENDING_HUMAN"}), encoding="utf-8")
            handoff = persist_source_engine_artifacts(root / "retained", "12345678-1234-1234-1234-123456789abc", source, source, engine_out, manifest, {"sourceSha256": digest})
            index = json.loads((handoff / "langgraph-import.json").read_text(encoding="utf-8"))
            self.assertEqual(index["approval_status"], "PENDING_HUMAN")
            self.assertFalse(index["clinical_validation"])
            self.assertTrue((handoff / "uploaded-original.pdf").is_file())
            self.assertTrue((handoff / "source-units.jsonl").is_file())
            self.assertEqual(hashlib.sha256((handoff / "uploaded-original.pdf").read_bytes()).hexdigest(), digest)
            retained_manifest = json.loads((handoff / "source-manifest.json").read_text(encoding="utf-8"))
            retained_unit = json.loads((handoff / "source-units.jsonl").read_text(encoding="utf-8"))
            self.assertEqual(retained_manifest["original_asset"]["sha256"], digest)
            self.assertEqual(retained_unit["source_version"], digest)
            self.assertTrue((handoff / index["source_engine_input"]).is_file())
            with self.assertRaises(AgentError):
                persist_source_engine_artifacts(root / "retained", "12345678-1234-1234-1234-123456789abc", source, source, engine_out, manifest, {"sourceSha256": digest})
    def test_preserves_original_heic_and_converted_engine_input_separately(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            original = root / "upload.heic"
            converted = root / "engine-input.png"
            original.write_bytes(b"synthetic HEIC transport bytes")
            converted.write_bytes(b"synthetic converted PNG bytes")
            transport_hash = hashlib.sha256(original.read_bytes()).hexdigest()
            engine_hash = hashlib.sha256(converted.read_bytes()).hexdigest()
            engine_out = root / "engine"
            engine_out.mkdir()
            manifest = {"source_id": "SRC-0123456789ABCDEF", "original_asset": {"name": "engine-input.png", "sha256": engine_hash}, "ingestion_status": "needs_review"}
            (engine_out / "source-manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
            unit = {"unit_id": "P1", "source_id": manifest["source_id"], "source_version": engine_hash, "content_type": "text", "content": "Converted image fixture", "locator": {"kind": "page", "page": 1}}
            (engine_out / "source-units.jsonl").write_text(json.dumps(unit) + "\\n", encoding="utf-8")
            (engine_out / "source-engine-review.txt").write_text("review", encoding="utf-8")
            (engine_out / "source-engine-review.review.json").write_text("{}", encoding="utf-8")
            handoff = persist_source_engine_artifacts(root / "retained", "abcdef12-1234-1234-1234-123456789abc", original, converted, engine_out, manifest, {"sourceSha256": transport_hash})
            index = json.loads((handoff / "langgraph-import.json").read_text(encoding="utf-8"))
            self.assertEqual(index["original_upload"], "uploaded-original.heic")
            self.assertEqual(index["source_engine_input"], "source-engine-input.png")
            self.assertEqual(hashlib.sha256((handoff / index["original_upload"]).read_bytes()).hexdigest(), transport_hash)
            self.assertEqual(hashlib.sha256((handoff / index["source_engine_input"]).read_bytes()).hexdigest(), engine_hash)
    def test_duplicate_unit_id_fails_closed(self):
        units = fixture_units()
        units.append(dict(units[0]))
        with self.assertRaises(AgentError):
            build_page_report(fixture_manifest(), units, 2, "b" * 64)


if __name__ == "__main__":
    unittest.main()
