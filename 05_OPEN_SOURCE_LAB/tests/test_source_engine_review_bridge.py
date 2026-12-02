import json
import tempfile
import unittest
from pathlib import Path

from source_engine_review_bridge import build_review_report, main


class SourceEngineReviewBridgeTests(unittest.TestCase):
    def setUp(self):
        self.manifest = {
            "source_id": "SRC-ABC123",
            "title": "Synthetic Vietnamese test source",
            "source_type": "pdf_scan",
            "original_asset": {
                "name": "synthetic.pdf",
                "mime_type": "application/pdf",
                "sha256": "a" * 64,
            },
            "ingestion_status": "needs_review",
            "coverage": {
                "unit_kind": "pages",
                "expected_units": 2,
                "discovered_units": 2,
                "extracted_units": 2,
                "verified_units": 0,
                "failed_units": 0,
            },
        }
        self.units = [
            {
                "source_id": "SRC-ABC123",
                "source_version": "a" * 64,
                "unit_id": "SRC-ABC123-P0002-TEXT",
                "content_type": "text",
                "content": "Trang hai: 4,1 mmol/L.",
                "locator": {"kind": "page", "page": 2},
                "verification_status": "needs_review",
            },
            {
                "source_id": "SRC-ABC123",
                "source_version": "a" * 64,
                "unit_id": "SRC-ABC123-P0001-TEXT",
                "content_type": "text",
                "content": "Trang một: nhiệt độ 37,8 °C.",
                "locator": {"kind": "page", "page": 1},
                "verification_status": "needs_review",
            },
            {
                "source_id": "SRC-ABC123",
                "source_version": "a" * 64,
                "unit_id": "SRC-ABC123-P0002-FIG01",
                "content_type": "figure",
                "content": {"asset_path": "assets/figure.png"},
                "locator": {"kind": "page", "page": 2, "label": "figure.png"},
                "verification_status": "needs_review",
            },
        ]

    def test_report_preserves_page_order_and_marks_non_text_assets(self):
        report, summary = build_review_report(self.manifest, self.units)
        self.assertLess(report.index("TRANG PDF 1"), report.index("TRANG PDF 2"))
        self.assertIn("37,8 °C", report)
        self.assertIn("4,1 mmol/L", report)
        self.assertIn("FIG01", report)
        self.assertEqual(summary["text_unit_count"], 2)
        self.assertEqual(summary["non_text_unit_count"], 1)
        self.assertEqual(summary["approval_status"], "PENDING_HUMAN")
        self.assertFalse(summary["clinical_validation"])
        self.assertFalse(summary["knowledge_publication"])
        self.assertFalse(summary["learner_progress_write"])

    def test_rejects_mixed_source_ids(self):
        units = [dict(self.units[0], source_id="SRC-OTHER")]
        with self.assertRaisesRegex(ValueError, "different source_id"):
            build_review_report(self.manifest, units)

    def test_rejects_source_version_mismatch(self):
        units = [dict(self.units[0], source_version="b" * 64)]
        with self.assertRaisesRegex(ValueError, "source_version"):
            build_review_report(self.manifest, units)

    def test_rejects_duplicate_unit_ids(self):
        units = [self.units[0], dict(self.units[0])]
        with self.assertRaisesRegex(ValueError, "Duplicate unit_id"):
            build_review_report(self.manifest, units)

    def test_rejects_missing_evidence_locator(self):
        units = [dict(self.units[0], locator=None)]
        with self.assertRaisesRegex(ValueError, "evidence locator"):
            build_review_report(self.manifest, units)

    def test_rejects_failed_manifest(self):
        manifest = dict(self.manifest, ingestion_status="failed")
        with self.assertRaisesRegex(ValueError, "Failed extraction"):
            build_review_report(manifest, self.units)

    def test_rejects_no_text_units(self):
        units = [self.units[2]]
        with self.assertRaisesRegex(ValueError, "No non-empty text units"):
            build_review_report(self.manifest, units)

    def test_cli_creates_report_and_sidecar_without_overwrite(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            manifest_path = root / "manifest.json"
            units_path = root / "units.jsonl"
            output_path = root / "results" / "final-report.txt"
            manifest_path.write_text(json.dumps(self.manifest), encoding="utf-8")
            units_path.write_text(
                "".join(json.dumps(unit) + "\n" for unit in self.units),
                encoding="utf-8",
            )
            import sys
            from unittest.mock import patch
            with patch.object(sys, "argv", [
                "source_engine_review_bridge",
                "--manifest", str(manifest_path),
                "--units", str(units_path),
                "--out", str(output_path),
            ]):
                self.assertEqual(main(), 0)
            self.assertTrue(output_path.is_file())
            self.assertTrue(output_path.with_suffix(".review.json").is_file())
            with patch.object(sys, "argv", [
                "source_engine_review_bridge",
                "--manifest", str(manifest_path),
                "--units", str(units_path),
                "--out", str(output_path),
            ]):
                with self.assertRaises(FileExistsError):
                    main()


if __name__ == "__main__":
    unittest.main()
