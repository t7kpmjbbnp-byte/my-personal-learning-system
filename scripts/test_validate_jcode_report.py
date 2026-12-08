import tempfile
import unittest
from pathlib import Path

from validate_jcode_report import validate_report


class ValidateJCodeReportTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        (self.root / "docs").mkdir()
        (self.root / "docs" / "rules.md").write_text(
            "\n".join(f"line {i}" for i in range(1, 21)) + "\n",
            encoding="utf-8",
        )

    def tearDown(self):
        self.tmp.cleanup()

    def test_accepts_existing_file_and_valid_line_range(self):
        report = "Evidence: `docs/rules.md:L2-L8`"
        result = validate_report(report, self.root)
        self.assertEqual(result["status"], "pass")
        self.assertEqual(result["checked_anchors"][0]["start"], 2)

    def test_rejects_hallucinated_file(self):
        report = "Evidence: `docs/missing.md:L2-L8`"
        result = validate_report(report, self.root)
        self.assertEqual(result["status"], "fail")
        self.assertTrue(any("does not exist" in e for e in result["errors"]))

    def test_rejects_line_range_past_end_of_file(self):
        report = "Evidence: `docs/rules.md:L2-L99`"
        result = validate_report(report, self.root)
        self.assertEqual(result["status"], "fail")
        self.assertTrue(any("Invalid line range" in e for e in result["errors"]))

    def test_rejects_report_without_line_anchors(self):
        report = "I inspected `docs/rules.md` and it looks good."
        result = validate_report(report, self.root)
        self.assertEqual(result["status"], "fail")
        self.assertTrue(any("No valid inline evidence anchors" in e for e in result["errors"]))

    def test_rejects_parent_directory_traversal(self):
        report = "Evidence: `../outside.md:L1-L2`"
        result = validate_report(report, self.root)
        self.assertEqual(result["status"], "fail")


if __name__ == "__main__":
    unittest.main()
