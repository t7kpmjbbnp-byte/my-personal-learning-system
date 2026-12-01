#!/usr/bin/env python3
"""Verify a pinned public Tesseract Vietnamese model without storing the model."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
from urllib.request import Request, urlopen

URL = (
    "https://raw.githubusercontent.com/tesseract-ocr/tessdata_fast/"
    "87416418657359cb625c412a48b6e1d6d41c29bd/vie.traineddata"
)
EXPECTED_BYTES = 531_275
EXPECTED_SHA256 = "79df64caf7bcfb2a27df5042ecb6121e196eada34da774956995747636d5bfa1"
REVISION = "87416418657359cb625c412a48b6e1d6d41c29bd"


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()

    request = Request(URL, headers={"User-Agent": "sach-troi-docling-security-review/1"})
    with urlopen(request, timeout=60) as response:
        if response.status != 200:
            raise RuntimeError(f"Unexpected HTTP status: {response.status}")
        payload = response.read(EXPECTED_BYTES + 1)

    actual_bytes = len(payload)
    actual_sha256 = hashlib.sha256(payload).hexdigest()
    if actual_bytes != EXPECTED_BYTES:
        raise RuntimeError(
            f"Model byte length mismatch: expected {EXPECTED_BYTES}, got {actual_bytes}"
        )
    if actual_sha256 != EXPECTED_SHA256:
        raise RuntimeError(
            f"Model SHA-256 mismatch: expected {EXPECTED_SHA256}, got {actual_sha256}"
        )

    result = {
        "format": "SACH_TROI_MODEL_ARTIFACT_VERIFICATION_V1",
        "component": "Tesseract Vietnamese LSTM traineddata",
        "repository": "tesseract-ocr/tessdata_fast",
        "revision": REVISION,
        "path": "vie.traineddata",
        "source_url": URL,
        "bytes": actual_bytes,
        "sha256": actual_sha256,
        "license": "Apache-2.0",
        "license_source": (
            "https://github.com/tesseract-ocr/tessdata_fast/blob/"
            f"{REVISION}/LICENSE"
        ),
        "verification": "SHA-256 computed over bytes fetched from immutable raw GitHub URL",
        "model_persisted": False,
        "ocr_executed": False,
        "approval": "candidate-only; synthetic OCR accuracy and offline runtime checks remain required",
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
