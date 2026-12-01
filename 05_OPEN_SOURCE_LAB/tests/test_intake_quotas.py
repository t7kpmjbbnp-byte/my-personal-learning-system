#!/usr/bin/env python3
"""Unit tests for intake preflight/quota gates; no Docling or source documents."""
from __future__ import annotations
import importlib.util
import subprocess
import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest.mock import patch

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "ingest_collection.py"
SPEC = importlib.util.spec_from_file_location("sach_troi_intake", SCRIPT)
MODULE = importlib.util.module_from_spec(SPEC)
assert SPEC and SPEC.loader
SPEC.loader.exec_module(MODULE)

class IntakeQuotaTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name) / "input"
        self.root.mkdir()

    def tearDown(self):
        self.tmp.cleanup()

    def test_pdf_preflight_counts_pages_and_bytes(self):
        (self.root / "sample.pdf").write_bytes(b"%PDF-synthetic")
        with patch.object(MODULE, "pdf_pages", return_value=3):
            files, report = MODULE.preflight(self.root)
        self.assertEqual(len(files), 1)
        self.assertEqual(report["totalPages"], 3)
        self.assertEqual(report["preflight"], "PASS")

    def test_rejects_per_file_byte_over_limit(self):
        path = self.root / "large.pdf"
        path.write_bytes(b"x" * 11)
        old = MODULE.LIMITS["max_file_bytes"]
        MODULE.LIMITS["max_file_bytes"] = 10
        try:
            with self.assertRaises(MODULE.IntakeRejected):
                MODULE.preflight(self.root)
        finally:
            MODULE.LIMITS["max_file_bytes"] = old

    def test_rejects_aggregate_byte_over_limit(self):
        (self.root / "a.pdf").write_bytes(b"123456")
        (self.root / "b.pdf").write_bytes(b"123456")
        old = MODULE.LIMITS["max_total_bytes"]
        MODULE.LIMITS["max_total_bytes"] = 10
        try:
            with patch.object(MODULE, "pdf_pages", return_value=1):
                with self.assertRaises(MODULE.IntakeRejected):
                    MODULE.preflight(self.root)
        finally:
            MODULE.LIMITS["max_total_bytes"] = old

    def test_rejects_page_count_over_limit(self):
        (self.root / "many.pdf").write_bytes(b"%PDF-synthetic")
        old = MODULE.LIMITS["max_pages_per_file"]
        MODULE.LIMITS["max_pages_per_file"] = 2
        try:
            with patch.object(MODULE, "pdf_pages", return_value=3):
                with self.assertRaises(MODULE.IntakeRejected):
                    MODULE.preflight(self.root)
        finally:
            MODULE.LIMITS["max_pages_per_file"] = old

    def test_rejects_image_pixel_over_limit(self):
        (self.root / "large.png").write_bytes(b"synthetic")
        old = MODULE.LIMITS["max_image_pixels"]
        MODULE.LIMITS["max_image_pixels"] = 100
        try:
            with patch.object(MODULE, "image_metadata", return_value=(20, 20, 1)):
                with self.assertRaises(MODULE.IntakeRejected):
                    MODULE.preflight(self.root)
        finally:
            MODULE.LIMITS["max_image_pixels"] = old


    def test_rejects_multipage_raster_over_page_limit(self):
        (self.root / "multipage.tif").write_bytes(b"synthetic")
        old = MODULE.LIMITS["max_pages_per_file"]
        MODULE.LIMITS["max_pages_per_file"] = 2
        try:
            with patch.object(MODULE, "image_metadata", return_value=(10, 10, 3)):
                with self.assertRaises(MODULE.IntakeRejected):
                    MODULE.preflight(self.root)
        finally:
            MODULE.LIMITS["max_pages_per_file"] = old

    def test_rejects_symlink(self):
        target = self.root / "target.pdf"
        target.write_bytes(b"%PDF-synthetic")
        link = self.root / "link.pdf"
        link.symlink_to(target)
        with self.assertRaises(MODULE.IntakeRejected):
            MODULE.preflight(self.root)



    def test_rejects_unsupported_file_instead_of_silently_skipping(self):
        (self.root / "notes.docx").write_bytes(b"synthetic")
        with self.assertRaisesRegex(MODULE.IntakeRejected, "unsupported input type"):
            MODULE.preflight(self.root)

    def test_rejects_file_count_over_limit(self):
        (self.root / "a.pdf").write_bytes(b"a")
        (self.root / "b.pdf").write_bytes(b"b")
        old = MODULE.LIMITS["max_files"]
        MODULE.LIMITS["max_files"] = 1
        try:
            with self.assertRaises(MODULE.IntakeRejected):
                MODULE.preflight(self.root)
        finally:
            MODULE.LIMITS["max_files"] = old

    def test_rejects_aggregate_page_count_over_limit(self):
        (self.root / "a.pdf").write_bytes(b"a")
        (self.root / "b.pdf").write_bytes(b"b")
        old = MODULE.LIMITS["max_total_pages"]
        MODULE.LIMITS["max_total_pages"] = 3
        try:
            with patch.object(MODULE, "pdf_pages", return_value=2):
                with self.assertRaises(MODULE.IntakeRejected):
                    MODULE.preflight(self.root)
        finally:
            MODULE.LIMITS["max_total_pages"] = old

    def test_malformed_pdf_preflight_fails_closed(self):
        (self.root / "broken.pdf").write_bytes(b"not a pdf")
        with patch.object(MODULE, "pdf_pages", side_effect=MODULE.IntakeRejected("invalid PDF")):
            with self.assertRaises(MODULE.IntakeRejected):
                MODULE.preflight(self.root)

    def test_existing_output_collection_is_counted(self):
        out = Path(self.tmp.name) / "out"
        out.mkdir()
        (out / "previous.json").write_bytes(b"x" * 11)
        old = MODULE.LIMITS["max_output_bytes"]
        MODULE.LIMITS["max_output_bytes"] = 10
        try:
            with self.assertRaises(MODULE.IntakeRejected):
                MODULE.measure_output_bytes(out)
        finally:
            MODULE.LIMITS["max_output_bytes"] = old

    def test_output_symlink_is_rejected(self):
        out = Path(self.tmp.name) / "out"
        out.mkdir()
        target = out / "target.json"
        target.write_text("{}", encoding="utf-8")
        (out / "alias.json").symlink_to(target)
        with self.assertRaises(MODULE.IntakeRejected):
            MODULE.measure_output_bytes(out)

    def test_budgeted_replacement_accounts_for_old_size(self):
        out = Path(self.tmp.name) / "out"
        out.mkdir()
        target = out / "record.json"
        target.write_text("x" * 8, encoding="utf-8")
        old = MODULE.LIMITS["max_output_bytes"]
        MODULE.LIMITS["max_output_bytes"] = 10
        try:
            used = MODULE.measure_output_bytes(out)
            used = MODULE.write_text_budgeted(target, "y" * 9, used)
            self.assertEqual(used, 9)
            self.assertEqual(target.read_text(encoding="utf-8"), "y" * 9)
        finally:
            MODULE.LIMITS["max_output_bytes"] = old

    def test_atomic_write_cleans_temp_file_after_replace_failure(self):
        out = Path(self.tmp.name) / "out"
        out.mkdir()
        target = out / "record.json"
        with patch.object(MODULE.os, "replace", side_effect=OSError("simulated interruption")):
            with self.assertRaises(OSError):
                MODULE.atomic_json(target, {"a": 1})
        self.assertFalse(target.exists())
        self.assertEqual(list(out.iterdir()), [])

    def test_output_quota_rejects_before_write(self):
        destination = Path(self.tmp.name) / "too-large.json"
        with self.assertRaises(MODULE.IntakeRejected):
            MODULE.atomic_json(destination, {"payload": "x" * 100}, max_bytes=10)
        self.assertFalse(destination.exists())

    def test_rejects_empty_collection(self):
        with self.assertRaisesRegex(MODULE.IntakeRejected, "no supported input files"):
            MODULE.preflight(self.root)

    def test_pdfinfo_missing_fails_closed(self):
        pdf = self.root / "sample.pdf"
        pdf.write_bytes(b"%PDF-synthetic")
        with patch("shutil.which", return_value=None):
            with self.assertRaisesRegex(MODULE.IntakeRejected, "pdfinfo unavailable"):
                MODULE.pdf_pages(pdf)

    def test_pdfinfo_timeout_fails_closed(self):
        pdf = self.root / "sample.pdf"
        pdf.write_bytes(b"%PDF-synthetic")
        with patch("shutil.which", return_value="/usr/bin/pdfinfo"), patch(
            "subprocess.run", side_effect=subprocess.TimeoutExpired("pdfinfo", 10)
        ):
            with self.assertRaisesRegex(MODULE.IntakeRejected, "PDF preflight failed"):
                MODULE.pdf_pages(pdf)

    def test_malformed_pdfinfo_output_corpus_fails_closed(self):
        pdf = self.root / "malformed.pdf"
        pdf.write_bytes(b"%PDF-synthetic")
        malformed_outputs = [
            "",
            "Pages: 0\\n",
            "Pages: -1\\n",
            "Pages: not-a-number\\n",
            "Page count: 3\\n",
        ]
        for stdout in malformed_outputs:
            with self.subTest(stdout=stdout), patch(
                "shutil.which", return_value="/synthetic/pdfinfo"
            ), patch(
                "subprocess.run",
                return_value=subprocess.CompletedProcess(
                    args=["pdfinfo", str(pdf)], returncode=0, stdout=stdout, stderr=""
                ),
            ):
                with self.assertRaisesRegex(MODULE.IntakeRejected, "page count missing or invalid"):
                    MODULE.pdf_pages(pdf)

    def test_malformed_raster_decoder_corpus_fails_closed(self):
        class BrokenImage:
            def __enter__(self):
                return self
            def __exit__(self, *_args):
                return False
            def verify(self):
                raise OSError("synthetic malformed raster")
        fake_image = types.SimpleNamespace(open=lambda _path: BrokenImage())
        fake_pil = types.ModuleType("PIL")
        fake_pil.Image = fake_image
        raster = self.root / "malformed.png"
        with patch.dict(sys.modules, {"PIL": fake_pil}):
            for payload in (b"", b"not-an-image", b"\\x89PNG\\r\\n", b"TIFF\\x00broken"):
                with self.subTest(payload=payload):
                    raster.write_bytes(payload)
                    with self.assertRaisesRegex(MODULE.IntakeRejected, "invalid or unsupported raster image"):
                        MODULE.image_metadata(raster)

    def test_corrupt_raster_image_fails_closed(self):
        (self.root / "broken.png").write_bytes(b"not an image")
        with patch.object(MODULE, "image_metadata", side_effect=MODULE.IntakeRejected("invalid image")):
            with self.assertRaisesRegex(MODULE.IntakeRejected, "invalid image"):
                MODULE.preflight(self.root)

    def test_rejects_symlinked_input_directory(self):
        external = Path(self.tmp.name) / "external"
        external.mkdir()
        (external / "hidden.pdf").write_bytes(b"%PDF-synthetic")
        (self.root / "linked-dir").symlink_to(external, target_is_directory=True)
        with self.assertRaisesRegex(MODULE.IntakeRejected, "symlink rejected"):
            MODULE.preflight(self.root)

    def test_atomic_replacement_preserves_old_file_after_failure(self):
        out = Path(self.tmp.name) / "out"
        out.mkdir()
        target = out / "record.json"
        target.write_text('{"old": true}', encoding="utf-8")
        with patch.object(MODULE.os, "replace", side_effect=OSError("simulated interruption")):
            with self.assertRaises(OSError):
                MODULE.atomic_json(target, {"new": True})
        self.assertEqual(target.read_text(encoding="utf-8"), '{"old": true}')
        self.assertEqual([p.name for p in out.iterdir()], ["record.json"])

    def test_budgeted_write_failure_preserves_existing_output(self):
        out = Path(self.tmp.name) / "out"
        out.mkdir()
        target = out / "record.md"
        target.write_text("old-data", encoding="utf-8")
        used = MODULE.measure_output_bytes(out)
        with patch.object(MODULE.os, "replace", side_effect=OSError("simulated interruption")):
            with self.assertRaises(OSError):
                MODULE.write_text_budgeted(target, "new-content", used)
        self.assertEqual(target.read_text(encoding="utf-8"), "old-data")
        self.assertEqual(MODULE.measure_output_bytes(out), used)
        self.assertEqual([p.name for p in out.iterdir()], ["record.md"])

if __name__ == "__main__":
    unittest.main(verbosity=2)
