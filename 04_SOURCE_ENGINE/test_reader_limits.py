"""Tests for bounded local reader preflight; no external OCR or private documents."""
import tempfile
import unittest
from pathlib import Path

from reader_limits import (
    bounded_image_count,
    raster_pixel_dimensions,
    validate_image_dimensions,
    validate_page_count,
    validate_reader_limits,
    validate_source_file,
)


class ReaderLimitTests(unittest.TestCase):
    def test_default_limits_are_valid(self):
        validate_reader_limits(220, 500, 25_000_000, 20)

    def test_dpi_outside_safe_range_is_rejected(self):
        for dpi in (0, 71, 301, 600):
            with self.subTest(dpi=dpi), self.assertRaises(ValueError):
                validate_reader_limits(dpi, 500, 25_000_000, 20)

    def test_nonpositive_limits_are_rejected(self):
        for values in ((0, 25_000_000, 20), (500, 0, 20), (500, 25_000_000, 0)):
            with self.subTest(values=values), self.assertRaises(ValueError):
                validate_reader_limits(220, *values)

    def test_oversized_file_is_rejected_before_processing(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "source.pdf"
            path.write_bytes(b"12345")
            with self.assertRaisesRegex(ValueError, "quá lớn"):
                validate_source_file(path, 4)

    def test_file_at_limit_is_accepted(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "source.pdf"
            path.write_bytes(b"1234")
            validate_source_file(path, 4)

    def test_page_count_limit(self):
        validate_page_count(10, 10)
        with self.assertRaisesRegex(ValueError, "10 trang"):
            validate_page_count(11, 10)

    def test_pdf_raster_dimensions_are_bounded(self):
        self.assertEqual(raster_pixel_dimensions(612, 792, 72, 1_000_000), (612, 792))
        with self.assertRaisesRegex(ValueError, "vượt giới hạn"):
            raster_pixel_dimensions(612, 792, 300, 1_000_000)

    def test_image_dimensions_are_bounded(self):
        validate_image_dimensions(100, 100, 10_000)
        with self.assertRaisesRegex(ValueError, "pixel"):
            validate_image_dimensions(101, 100, 10_000)

    def test_embedded_image_candidates_are_capped(self):
        self.assertEqual(bounded_image_count(25, 20), 20)
        self.assertEqual(bounded_image_count(4, 20), 4)


if __name__ == "__main__":
    unittest.main()
