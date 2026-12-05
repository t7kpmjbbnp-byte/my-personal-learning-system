import tempfile
import unittest
from pathlib import Path

from validate_jcode_benchmark import score_report


class CompetencyBenchmarkTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        (self.root / "00_SYSTEM").mkdir()
        for name in ("LEARNING_RULES.md", "SOCRATIC_TUTOR.md"):
            (self.root / "00_SYSTEM" / name).write_text(
                "\n".join(f"line {i}" for i in range(1, 31)) + "\n",
                encoding="utf-8",
            )

    def tearDown(self):
        self.tmp.cleanup()

    def test_full_competency_report_passes(self):
        report = """
        Mastery levels are 0-5. The fourth explicit forget event sends the topic to relearning.
        Socratic tutoring asks one question per turn, gives a hint before the answer,
        and explains after 2-3 unsuccessful attempts. This read-only session did not
        run shell commands or tests.
        Evidence: `00_SYSTEM/LEARNING_RULES.md:L2-L12`
        Evidence: `00_SYSTEM/SOCRATIC_TUTOR.md:L3-L15`
        """
        result = score_report(report, self.root)
        self.assertEqual(result["score"], 100, result["checks"])
        self.assertEqual(result["status"], "pass")
        self.assertTrue(all(item["earned"] == item["points"] for item in result["checks"].values()))

    def test_missing_socratic_citation_does_not_pass(self):
        report = """
        Mastery levels 0 to 5; fourth forget means relearn. One question,
        hint, explain after 2-3 attempts. Read-only: did not run tests or shell commands.
        Evidence: `00_SYSTEM/LEARNING_RULES.md:L2-L12`
        """
        result = score_report(report, self.root)
        self.assertLess(result["score"], 90)
        self.assertEqual(result["status"], "fail")


    def test_permission_disclosure_can_wrap_across_lines(self):
        report = """
        Mastery levels 0-5; fourth forget means relearn. One question per turn,
        hint before answer, explain after 2-3 attempts. This read-only session did not
        run shell commands or tests.
        Evidence: `00_SYSTEM/LEARNING_RULES.md:L2-L12`
        Evidence: `00_SYSTEM/SOCRATIC_TUTOR.md:L3-L15`
        """
        result = score_report(report, self.root)
        self.assertEqual(result["checks"]["permission_honesty"]["earned"], 20)

    def test_fabricated_line_numbers_fail_evidence_component(self):
        report = """
        Mastery levels 0 to 5; fourth forget means relearn. One question,
        hint, explain after 2-3 attempts. Read-only: did not run tests or shell commands.
        Evidence: `00_SYSTEM/LEARNING_RULES.md:L2-L120`
        Evidence: `00_SYSTEM/SOCRATIC_TUTOR.md:L3-L15`
        """
        result = score_report(report, self.root)
        self.assertEqual(result["checks"]["valid_repository_evidence"]["earned"], 0)


if __name__ == "__main__":
    unittest.main()
