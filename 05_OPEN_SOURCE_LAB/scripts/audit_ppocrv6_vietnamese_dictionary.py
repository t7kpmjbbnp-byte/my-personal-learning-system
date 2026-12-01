#!/usr/bin/env python3
"""Audit the pinned PP-OCRv6 dictionary for Vietnamese precomposed letters.

This is a source-only compatibility check. It downloads no model weights,
persists no dictionary bytes, and performs no OCR.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import urllib.request
from pathlib import Path

SOURCE_URL = (
    "https://raw.githubusercontent.com/PaddlePaddle/PaddleOCR/"
    "dab3fe35379033fdcb2d0e9572fac0b36c9a9ebf/"
    "ppocr/utils/dict/ppocrv6_dict.txt"
)
EXPECTED_GIT_BLOB = "270082aa29aec1ff3ac74d0d575c90399216f74d"
EXPECTED_MISSING_COUNT = 88
MAX_BYTES = 1_000_000


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()

    request = urllib.request.Request(
        SOURCE_URL, headers={"User-Agent": "sach-troi-source-audit/1.0"}
    )
    with urllib.request.urlopen(request, timeout=20) as response:
        final_host = response.url.split("/", 3)[2].lower()
        if final_host != "raw.githubusercontent.com":
            raise SystemExit(f"Unexpected source host after redirect: {final_host}")
        raw = response.read(MAX_BYTES + 1)
    if not raw or len(raw) > MAX_BYTES:
        raise SystemExit("Dictionary source is empty or exceeds the 1 MB safety limit")

    git_blob = hashlib.sha1(
        b"blob " + str(len(raw)).encode("ascii") + b"\\0" + raw
    ).hexdigest()
    if git_blob != EXPECTED_GIT_BLOB:
        raise SystemExit(
            f"Pinned PaddleOCR source bytes changed: expected {EXPECTED_GIT_BLOB}, got {git_blob}"
        )

    dictionary = raw.decode("utf-8")
    required = [chr(codepoint) for codepoint in range(0x1EA0, 0x1EFA)]
    missing = [char for char in required if char not in dictionary]
    if len(missing) != EXPECTED_MISSING_COUNT:
        raise SystemExit(
            f"Unexpected Vietnamese vocabulary gap: expected {EXPECTED_MISSING_COUNT}, "
            f"observed {len(missing)}"
        )

    report = {
        "format": "SACH_TROI_PPOCRV6_VI_DICTIONARY_AUDIT_V1",
        "source_url": SOURCE_URL,
        "source_git_blob": git_blob,
        "source_bytes": len(raw),
        "source_sha256": hashlib.sha256(raw).hexdigest(),
        "required_precomposed_range": "U+1EA0-U+1EF9",
        "checked_codepoints": len(required),
        "missing_count": len(missing),
        "missing_characters": missing,
        "vietnamese_ocr_approved": False,
        "decision": "HOLD: PP-OCRv6 dictionary cannot emit 88 required precomposed Vietnamese letters",
        "model_weights_downloaded": False,
        "ocr_executed": False,
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\\n")
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
