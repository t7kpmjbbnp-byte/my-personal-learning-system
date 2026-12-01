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

ANGLES = tuple(2 * math.pi * i / 96 for i in range(96))


def detect_circle_candidates(image: Image.Image, *, threshold: int = 150,
                             min_radius: int = 25, max_radius: int = 112,
                             center_step: int = 6, radius_step: int = 2,
                             min_ring_score: float = 0.45,
                             min_separation: float = 55.0,
                             min_interior_ink_ratio: float = 0.0,
                             interior_ink_threshold: int = 220) -> list[dict]:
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
                    # Optional text-like interior evidence. This is a pixel-density
                    # heuristic only: it does not read characters or infer meaning.
                    half_w = max(2, round(radius * 0.62))
                    half_h = max(2, round(radius * 0.20))
                    x0, x1 = max(0, cx - half_w), min(width, cx + half_w + 1)
                    y0, y1 = max(0, cy - half_h), min(height, cy + half_h + 1)
                    interior = [pixels[x, y] for y in range(y0, y1) for x in range(x0, x1)]
                    ink_ratio = sum(value < interior_ink_threshold for value in interior) / len(interior)
                    if ink_ratio >= min_interior_ink_ratio:
                        candidates.append({"center": [cx, cy], "radius": radius,
                                            "ringScore": round(score, 4),
                                            "interiorInkRatio": round(ink_ratio, 4)})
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
            found = detect_circle_candidates(im, min_ring_score=0.55, min_interior_ink_ratio=0.10)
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
        "interiorInkHeuristicEnabled": True,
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
