#!/usr/bin/env python3
"""Pillow-only circle candidate detector for synthetic diagrams.

This emits unlabeled geometric candidates, NOT semantic diagram nodes. It does
not use manifest annotations to locate candidates and does not run OCR.
"""
from __future__ import annotations

import argparse
import json
import math
from pathlib import Path
from PIL import Image

ANGLES = tuple(2 * math.pi * i / 48 for i in range(48))


def detect_circle_candidates(image: Image.Image, *, threshold: int = 110,
                             min_radius: int = 38, max_radius: int = 112,
                             center_step: int = 6, radius_step: int = 3,
                             min_ring_score: float = 0.66,
                             min_separation: float = 55.0) -> list[dict]:
    gray = image.convert("L")
    width, height = gray.size
    pixels = gray.load()
    candidates = []
    # Sample the circumference rather than inspecting labels or fixture metadata.
    for radius in range(min_radius, max_radius + 1, radius_step):
        offsets = [(round(radius * math.cos(a)), round(radius * math.sin(a)))
                   for a in ANGLES]
        # Bound each radius independently. Using max_radius for every pass
        # discards valid circles near the image border (notably scale-140%).
        for cy in range(radius, height - radius, center_step):
            for cx in range(radius, width - radius, center_step):
                dark = sum(pixels[cx + dx, cy + dy] < threshold for dx, dy in offsets)
                score = dark / len(offsets)
                if score >= min_ring_score:
                    candidates.append({"center": [cx, cy], "radius": radius,
                                        "ringScore": round(score, 4)})
    # Greedy non-maximum suppression: strongest rings first.
    candidates.sort(key=lambda c: (c["ringScore"], -abs(c["radius"] - 72)), reverse=True)
    kept = []
    for candidate in candidates:
        x, y = candidate["center"]
        if all(math.hypot(x - k["center"][0], y - k["center"][1]) >= min_separation
               for k in kept):
            kept.append(candidate)
    return sorted(kept, key=lambda c: (c["center"][0], c["center"][1]))


def run(manifest: dict, image_dir: Path) -> dict:
    cases = []
    for case in manifest["cases"]:
        with Image.open(image_dir / case["file"]) as im:
            found = detect_circle_candidates(im)
        cases.append({
            "id": case["id"], "kind": case["kind"],
            "candidateCount": len(found),
            "expectedGeometricCircles": len(case["nodes"]) if case["kind"] == "positive" else 0,
            "candidates": found,
        })
    return {
        "syntheticOnly": True,
        "detectorExecuted": True,
        "semanticNodeRecognition": False,
        "ocrExecuted": False,
        "edgeDetectionExecuted": False,
        "cases": cases,
        "summary": {
            "positiveCases": sum(c["kind"] == "positive" for c in cases),
            "negativeCases": sum(c["kind"] == "negative" for c in cases),
            "candidateCountPositive": sum(c["candidateCount"] for c in cases if c["kind"] == "positive"),
            "candidateCountNegative": sum(c["candidateCount"] for c in cases if c["kind"] == "negative"),
        },
    }


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--manifest", type=Path, required=True)
    ap.add_argument("--images", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    args = ap.parse_args()
    manifest = json.loads(args.manifest.read_text(encoding="utf-8"))
    result = run(manifest, args.images)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps(result["summary"], indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
