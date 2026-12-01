import tempfile
import unittest
from pathlib import Path
from dropbox_ocr_intake import load_state, quality_gate, run

class QualityGateTests(unittest.TestCase):
    def test_normal_text_is_only_ready_for_human_review(self):
        result = quality_gate("Nội dung OCR đủ dài để kiểm tra cấu trúc. " * 4)
        self.assertEqual(result["status"], "ready_for_human_review")
        self.assertFalse(result["clinical_validation"])
        self.assertFalse(result["knowledge_publication"])

    def test_short_or_corrupt_text_requires_manual_review(self):
        self.assertEqual(quality_gate("abc")["status"], "manual_review_required")
        self.assertIn("Tỷ lệ ký tự lỗi vượt 1%", quality_gate("\ufffd" * 100)["reasons"])

    def test_repetitive_noise_requires_manual_review(self):
        self.assertEqual(quality_gate("x" * 300)["status"], "manual_review_required")

class IntakeStateTests(unittest.TestCase):
    def test_dry_run_needs_no_token_and_never_writes_checkpoint(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp); results = root / "results"; results.mkdir()
            (results / "scan.txt").write_text("Nội dung OCR đủ dài. " * 10, encoding="utf-8")
            (results / "other.txt").write_text("Báo cáo khác đủ dài. " * 10, encoding="utf-8")
            state = root / "state.json"
            self.assertEqual(run(results, state, "", "unused", True, "scan.txt"), (1, 0))
            self.assertFalse(state.exists())

    def test_single_file_is_mandatory(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp); results = root / "results"; results.mkdir()
            (results / "scan.txt").write_text("Nội dung OCR đủ dài. " * 10, encoding="utf-8")
            with self.assertRaisesRegex(RuntimeError, "single --file"):
                run(results, root / "state.json", "", "unused", True)

    def test_selection_cannot_escape_results_folder(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp); results = root / "results"; results.mkdir()
            outside = root / "outside.txt"; outside.write_text("x" * 100, encoding="utf-8")
            with self.assertRaises(RuntimeError):
                run(results, root / "state.json", "", "unused", True, "../outside.txt")

    def test_corrupt_checkpoint_fails_closed(self):
        with tempfile.TemporaryDirectory() as tmp:
            state = Path(tmp) / "state.json"; state.write_text("{bad", encoding="utf-8")
            with self.assertRaises(RuntimeError): load_state(state)

if __name__ == "__main__":
    unittest.main()
