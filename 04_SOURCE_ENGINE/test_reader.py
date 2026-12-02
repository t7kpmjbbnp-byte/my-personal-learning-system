"""Fast unit tests for deterministic reader helpers; run with python -m unittest discover -s 04_SOURCE_ENGINE."""
import tempfile
import unittest
from pathlib import Path

from reader import classify_pdf_profile, pdf_units, sha256_bytes


class ReaderHelperTests(unittest.TestCase):
    def test_text_pdf_is_not_misclassified_as_scan(self):
        self.assertEqual(classify_pdf_profile(35, 0), "text")

    def test_scan_pdf_profile(self):
        self.assertEqual(classify_pdf_profile(0, 35), "scan")

    def test_mixed_pdf_profile(self):
        self.assertEqual(classify_pdf_profile(34, 1), "mixed")

    def test_image_hash_is_content_based(self):
        self.assertEqual(sha256_bytes(b"same image"), sha256_bytes(b"same image"))
        self.assertNotEqual(sha256_bytes(b"image A"), sha256_bytes(b"image B"))

    def test_synthetic_text_pdf_preserves_page_locator_and_review_status(self):
        try:
            import fitz
        except ImportError:
            self.skipTest("PyMuPDF is not installed")

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root / "synthetic.pdf"
            output = root / "output"
            doc = fitz.open()
            page = doc.new_page()
            page.insert_text((72, 72), "Synthetic SACH TROI source page with enough native text.")
            doc.save(source)
            doc.close()

            units, manifest = pdf_units(
                source, output, "vie+eng", "SRC-SYNTHETIC",
                dpi=220, max_pages=10, max_pixels=25_000_000,
                max_images_per_page=20
            )

            text_unit = next(unit for unit in units if unit["content_type"] == "text")
            self.assertEqual(text_unit["locator"], {"kind": "page", "page": 1})
            self.assertEqual(text_unit["verification_status"], "unreviewed")
            self.assertEqual(manifest["coverage"]["expected_units"], 1)
            self.assertEqual(manifest["coverage"]["verified_units"], 0)
            self.assertEqual(manifest["ingestion_status"], "needs_review")

    def test_pdf_page_limit_rejects_before_creating_assets(self):
        try:
            import fitz
        except ImportError:
            self.skipTest("PyMuPDF is not installed")

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root / "synthetic.pdf"
            output = root / "output"
            doc = fitz.open()
            doc.new_page()
            doc.save(source)
            doc.close()

            with self.assertRaisesRegex(ValueError, "1 trang"):
                pdf_units(
                    source, output, "vie+eng", "SRC-SYNTHETIC",
                    dpi=220, max_pages=0, max_pixels=25_000_000,
                    max_images_per_page=20
                )
            self.assertFalse((output / "assets").exists())


if __name__ == "__main__":
    unittest.main()
