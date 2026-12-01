import json
import tempfile
import unittest
from pathlib import Path

from dropbox_ocr_intake import load_state, quality_gate, run


class QualityGateTests(unittest.TestCase):
    def test_normal_text_is_only_ready_for_human_review(self):
        result = quality_gate("Nội dung OCR đủ dài để kiểm tra cấu trúc. " * 12)
        self.assertEqual(result["status"], "READY_FOR_HUMAN_REVIEW")
        self.assertTrue(result["human_review_required"])
        self.assertEqual(result["approval_status"], "PENDING_HUMAN")
        self.assertFalse(result["clinical_validation"])

    def test_empty_text_is_blocked(self):
        self.assertEqual(quality_gate("  \n\t")["status"], "EMPTY")

    def test_watcher_test_fixture_is_blocked(self):
        result = quality_gate("SACH TROI WATCHER TEST 12345")
        self.assertEqual(result["status"], "TEST_DATA")

    def test_mojibake_is_review_not_auto_approved(self):
        result = quality_gate("CÃ¢u há»i Bá»‡nh lÃ½ y khoa " * 20)
        self.assertEqual(result["status"], "REVIEW")
        self.assertGreater(result["mojibake_marker_count"], 0)
        self.assertTrue(result["human_review_required"])

    def test_short_text_requires_review_not_automatic_rejection(self):
        self.assertEqual(quality_gate("Câu 60: Chụp cột sống. A. Viêm khớp B. Thoát vị")["status"], "REVIEW")

    def test_repetitive_noise_is_blocked(self):
        self.assertEqual(quality_gate("x" * 300)["status"], "CORRUPT_NOISY")

    def test_replacement_characters_are_blocked(self):
        self.assertEqual(quality_gate("Nội dung " + "\ufffd" * 30)["status"], "CORRUPT_NOISY")


class IntakeStateTests(unittest.TestCase):
    def test_dry_run_needs_no_token_and_never_writes_checkpoint(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            results = root / "results"
            results.mkdir()
            (results / "scan.txt").write_text(
                "Nội dung OCR đủ dài. " * 20, encoding="utf-8"
            )
            state = root / "work" / "state.json"
            self.assertEqual(
                run(results, state, "", "unused", True, "scan.txt"), (1, 0)
            )
            self.assertFalse(state.exists())

    def test_blocked_fixture_never_uploads_or_creates_state(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            results = root / "results"
            results.mkdir()
            (results / "watcher.txt").write_text(
                "SACH TROI WATCHER TEST 12345", encoding="utf-8"
            )
            state = root / "work" / "state.json"
            self.assertEqual(
                run(results, state, "", "unused", False, "watcher.txt"), (0, 1)
            )
            self.assertFalse(state.exists())

    def test_single_file_is_mandatory(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            results = root / "results"
            results.mkdir()
            (results / "scan.txt").write_text(
                "Nội dung OCR đủ dài. " * 20, encoding="utf-8"
            )
            with self.assertRaisesRegex(RuntimeError, "single --file"):
                run(results, root / "state.json", "", "unused", True)

    def test_region_fragments_are_not_final_intake_reports(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            results = root / "results"
            results.mkdir()
            (results / "region_abcd_0.txt").write_text(
                "Một đoạn OCR vùng. " * 30, encoding="utf-8"
            )
            with self.assertRaisesRegex(RuntimeError, "intermediate OCR fragments"):
                run(
                    results, root / "state.json", "", "unused",
                    True, "region_abcd_0.txt"
                )

    def test_selection_cannot_escape_results_folder(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            results = root / "results"
            results.mkdir()
            (root / "outside.txt").write_text("outside", encoding="utf-8")
            with self.assertRaises(RuntimeError):
                run(results, root / "state.json", "", "unused", True, "../outside.txt")

    def test_v1_checkpoint_migrates_in_memory_without_overwriting_source(self):
        with tempfile.TemporaryDirectory() as tmp:
            state = Path(tmp) / "state.json"
            original = {"version": 1, "uploaded": {"a:hash": {"page_id": "page-1"}}}
            state.write_text(json.dumps(original), encoding="utf-8")
            migrated = load_state(state)
            self.assertEqual(migrated["version"], 2)
            self.assertEqual(migrated["records"]["a:hash"]["status"], "UPLOADED")
            self.assertEqual(json.loads(state.read_text(encoding="utf-8")), original)

    def test_corrupt_checkpoint_fails_closed(self):
        with tempfile.TemporaryDirectory() as tmp:
            state = Path(tmp) / "state.json"
            state.write_text("{bad", encoding="utf-8")
            with self.assertRaises(RuntimeError):
                load_state(state)


if __name__ == "__main__":
    unittest.main()
