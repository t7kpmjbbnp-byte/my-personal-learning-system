#!/usr/bin/env python3
"""Synthetic entrypoint lifecycle tests; Docling is replaced by a deterministic stub."""
from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import textwrap
import unittest
import struct
import zlib
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "ingest_collection.py"


class IntakeEntrypointTests(unittest.TestCase):
    @staticmethod
    def png_pixel(rgb):
        def chunk(kind, data):
            return (struct.pack(">I", len(data)) + kind + data
                    + struct.pack(">I", zlib.crc32(kind + data) & 0xffffffff))
        header = struct.pack(">IIBBBBB", 1, 1, 8, 2, 0, 0, 0)
        return (b"\\x89PNG\\r\\n\\x1a\\n"
                + chunk(b"IHDR", header)
                + chunk(b"IDAT", zlib.compress(b"\\x00" + bytes(rgb)))
                + chunk(b"IEND", b""))

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.input_dir = self.root / "input"
        self.output_dir = self.root / "output"
        self.fake_root = self.root / "fake"
        self.input_dir.mkdir()
        (self.fake_root / "docling").mkdir(parents=True)
        (self.fake_root / "docling" / "__init__.py").write_text("", encoding="utf-8")
        (self.fake_root / "docling" / "document_converter.py").write_text(textwrap.dedent("""
            import json, os, time
            from pathlib import Path

            class Document:
                pages = {1: {"page_no": 1}}
                def export_to_dict(self):
                    return {"texts": [{"text": "synthetic Vietnamese fixture"}]}
                def export_to_markdown(self):
                    return "Synthetic fixture - Nội dung giả lập."
            class DocumentConverter:
                def convert(self, source):
                    if os.environ.get("FAKE_CONVERT_SLEEP"):
                        time.sleep(float(os.environ["FAKE_CONVERT_SLEEP"]))
                    if os.environ.get("FAKE_CONVERT_FAIL"):
                        raise RuntimeError("synthetic converter failure")
                    counter = Path(os.environ["FAKE_CONVERT_COUNTER"])
                    count = int(counter.read_text() or "0") if counter.exists() else 0
                    counter.write_text(str(count + 1))
                    return type("Result", (), {"document": Document()})()
        """), encoding="utf-8")
        # Use a valid one-pixel raster fixture so lifecycle tests do not depend
        # on Poppler/pdfinfo inside the container. PDF preflight is covered by
        # the dedicated quota tests.
        self.source = self.input_dir / "synthetic.png"
        self.source.write_bytes(self.png_pixel((1, 2, 3)))
        self.counter = self.root / "convert-count.txt"
        self.wrapper = self.root / "run_entrypoint.py"
        self.wrapper.write_text(textwrap.dedent("""
            import importlib.metadata, os, runpy, sys, shutil, subprocess
            from pathlib import Path
            # Simulate pdfinfo in-process; /tmp intentionally remains noexec.
            original_which = shutil.which
            shutil.which = lambda command: "/synthetic/pdfinfo" if command == "pdfinfo" else original_which(command)
            original_run = subprocess.run
            def synthetic_pdfinfo(args, *positional, **kwargs):
                if args and args[0] == "/synthetic/pdfinfo":
                    return subprocess.CompletedProcess(args, 0, stdout="Pages:          1\\n", stderr="")
                return original_run(args, *positional, **kwargs)
            subprocess.run = synthetic_pdfinfo
            original_version = importlib.metadata.version
            importlib.metadata.version = lambda name: "0.0.synthetic" if name == "docling" else original_version(name)
            if os.environ.get("FAKE_WALL_ALARM"):
                import signal
                original_alarm = signal.alarm
                signal.alarm = lambda _seconds: original_alarm(1)
            if os.environ.get("FAKE_FAIL_CHECKPOINT_WRITE"):
                original_replace = os.replace
                marker = Path(os.environ["FAKE_CHECKPOINT_FAILURE_MARKER"])
                def fail_checkpoint_once(source, destination):
                    if Path(destination).name == "checkpoint.json" and not marker.exists():
                        marker.write_text("injected once", encoding="utf-8")
                        raise OSError("synthetic interrupted checkpoint commit")
                    return original_replace(source, destination)
                os.replace = fail_checkpoint_once
            sys.path.insert(0, os.environ["FAKE_DOCLING_ROOT"])
            script, input_dir, output_dir = sys.argv[1:4]
            sys.argv = [script, input_dir, "--out", output_dir]
            runpy.run_path(script, run_name="__main__")
        """), encoding="utf-8")

    def tearDown(self):
        self.tmp.cleanup()

    def run_entrypoint(self, **extra_env):
        env = os.environ.copy()
        env.update({
            "FAKE_DOCLING_ROOT": str(self.fake_root),
            "FAKE_CONVERT_COUNTER": str(self.counter),
            "PYTHONPATH": str(self.fake_root) + os.pathsep + env.get("PYTHONPATH", ""),
        })
        env.update(extra_env)
        return subprocess.run(
            [sys.executable, str(self.wrapper), str(SCRIPT), str(self.input_dir), str(self.output_dir)],
            capture_output=True, text=True, env=env, timeout=15,
        )

    def test_exact_entrypoint_processes_then_resumes_from_checkpoint(self):
        first = self.run_entrypoint()
        self.assertEqual(first.returncode, 0, first.stderr)
        first_summary = json.loads((self.output_dir / "summary.json").read_text())
        self.assertEqual(first_summary["counts"]["processed"], 1)
        self.assertEqual((self.output_dir / "checkpoint.json").exists(), True)
        self.assertEqual((self.output_dir / "records").exists(), True)

        second = self.run_entrypoint()
        self.assertEqual(second.returncode, 0, second.stderr)
        second_summary = json.loads((self.output_dir / "summary.json").read_text())
        self.assertEqual(second_summary["counts"]["cached"], 1)
        self.assertEqual(int(self.counter.read_text()), 1)

    def test_changed_source_invalidates_checkpoint_cache(self):
        first = self.run_entrypoint()
        self.assertEqual(first.returncode, 0, first.stderr)
        self.source.write_bytes(self.png_pixel((4, 5, 6)))
        second = self.run_entrypoint()
        self.assertEqual(second.returncode, 0, second.stderr)
        summary = json.loads((self.output_dir / "summary.json").read_text())
        self.assertEqual(summary["counts"]["processed"], 1)
        self.assertEqual(int(self.counter.read_text()), 2)

    def test_interrupted_checkpoint_commit_recovers_without_duplicate_records(self):
        marker = self.root / "checkpoint-failure-once.marker"
        first = self.run_entrypoint(
            FAKE_FAIL_CHECKPOINT_WRITE="1",
            FAKE_CHECKPOINT_FAILURE_MARKER=str(marker),
        )
        self.assertEqual(first.returncode, 1, first.stderr)
        self.assertTrue((self.output_dir / "records").exists())
        self.assertFalse((self.output_dir / "checkpoint.json").exists())
        self.assertTrue((self.output_dir / "failures.json").exists())

        second = self.run_entrypoint()
        self.assertEqual(second.returncode, 0, second.stderr)
        summary = json.loads((self.output_dir / "summary.json").read_text())
        checkpoint = json.loads((self.output_dir / "checkpoint.json").read_text())
        self.assertEqual(summary["counts"]["processed"], 1)
        self.assertEqual(len(checkpoint["items"]), 1)
        self.assertEqual(len(list((self.output_dir / "records").glob("*.json"))), 1)
        self.assertEqual(int(self.counter.read_text()), 2)
        self.assertFalse((self.output_dir / "failures.json").exists())

    def test_converter_timeout_is_recorded_and_returns_nonzero(self):
        result = self.run_entrypoint(FAKE_CONVERT_SLEEP="2", FAKE_WALL_ALARM="1")
        self.assertEqual(result.returncode, 1, result.stderr)
        failures = json.loads((self.output_dir / "failures.json").read_text())
        self.assertEqual(failures[0]["error_type"], "TimeoutError")
        summary = json.loads((self.output_dir / "summary.json").read_text())
        self.assertEqual(summary["counts"]["failed"], 1)

    def test_converter_failure_is_recorded_and_returns_nonzero(self):
        result = self.run_entrypoint(FAKE_CONVERT_FAIL="1")
        self.assertEqual(result.returncode, 1, result.stderr)
        failures = json.loads((self.output_dir / "failures.json").read_text())
        self.assertEqual(failures[0]["error_type"], "RuntimeError")
        summary = json.loads((self.output_dir / "summary.json").read_text())
        self.assertEqual(summary["counts"]["failed"], 1)
        self.assertTrue(summary["review_required"])
        self.assertFalse(summary["automatic_indexing"])
        self.assertFalse(summary["automatic_publication"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
