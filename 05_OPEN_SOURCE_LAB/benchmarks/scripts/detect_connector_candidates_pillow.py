#!/usr/bin/env python3
"""Pillow-only connector proposal detector for synthetic diagrams.

It searches image evidence between detected circle proposals. It does not read
manifest edge annotations, infer arrow direction, or run OCR.
"""
from __future__ import annotations

import argparse
import json
import math
from pathlib import Path
from PIL import Image

ANGLES = tuple(math.radians(deg) for deg in range(0, 360, 6))


def _line_support(pixels, width: int, height: int, start: tuple[int, int],
                  end: tuple[int, int], threshold: int) -> float:
    x1, y1 = start
    x2, y2 = end
    distance = math.hypot(x2 - x1, y2 - y1)
    steps = max(5, int(distance / 2))
    hits = total = 0
    for index in range(1, steps):
        t = index / steps
        x = round(x1 + (x2 - x1) * t)
        y = round(y1 + (y2 - y1) * t)
        if 0 <= x < width and 0 <= y < height:
            total += 1
            hits += pixels[x, y] < threshold
    return hits / total if total else 0.0


def _curve_support(pixels, width: int, height: int, start: tuple[int, int],
                   end: tuple[int, int], control_offset: float,
                   threshold: int) -> tuple[float, list[list[int]]]:
    """Score a quadratic connector curve and return a compact sampled polyline."""
    dx, dy = end[0] - start[0], end[1] - start[1]
    length = math.hypot(dx, dy)
    if length == 0:
        return 0.0, []
    # A signed normal offset lets the control point bend to either side.
    nx, ny = -dy / length, dx / length
    midpoint = ((start[0] + end[0]) / 2, (start[1] + end[1]) / 2)
    control = (midpoint[0] + nx * control_offset,
               midpoint[1] + ny * control_offset)
    steps = max(12, int((length + abs(control_offset) * 2) / 2))
    hits = total = 0
    for index in range(1, steps):
        t = index / steps
        one_minus = 1 - t
        x = round(one_minus * one_minus * start[0]
                  + 2 * one_minus * t * control[0] + t * t * end[0])
        y = round(one_minus * one_minus * start[1]
                  + 2 * one_minus * t * control[1] + t * t * end[1])
        if 0 <= x < width and 0 <= y < height:
            total += 1
            hits += pixels[x, y] < threshold
    polyline = []
    for index in range(11):
        t = index / 10
        one_minus = 1 - t
        x = round(one_minus * one_minus * start[0]
                  + 2 * one_minus * t * control[0] + t * t * end[0])
        y = round(one_minus * one_minus * start[1]
                  + 2 * one_minus * t * control[1] + t * t * end[1])
        polyline.append([x, y])
    return (hits / total if total else 0.0), polyline


def detect_connectors(image: Image.Image, circles: list[dict], *,
                      threshold: int = 150, min_support: float = 0.55,
                      radial_factor: float = 1.04) -> list[dict]:
    gray = image.convert("L")
    width, height = gray.size
    pixels = gray.load()
    endpoints = []
    for circle in circles:
        cx, cy = circle["center"]
        radius = circle["radius"] * radial_factor
        endpoints.append([
            (round(cx + math.cos(angle) * radius),
             round(cy + math.sin(angle) * radius), angle)
            for angle in ANGLES
        ])

    found = []
    for first in range(len(circles)):
        for second in range(first + 1, len(circles)):
            # Do not infer a direct edge that jumps across a third node. This
            # prevents a straight chain A—B—C from also becoming A—C.
            first_center = circles[first]["center"]
            second_center = circles[second]["center"]
            dx = second_center[0] - first_center[0]
            dy = second_center[1] - first_center[1]
            length_sq = dx * dx + dy * dy
            blocked = False
            for middle_index, middle in enumerate(circles):
                if middle_index in (first, second) or length_sq == 0:
                    continue
                mx, my = middle["center"]
                projection = ((mx - first_center[0]) * dx + (my - first_center[1]) * dy) / length_sq
                if 0.05 < projection < 0.95:
                    closest = (first_center[0] + projection * dx,
                               first_center[1] + projection * dy)
                    if math.dist((mx, my), closest) <= middle["radius"] * 1.15:
                        blocked = True
                        break
            if blocked:
                continue
            # Restrict endpoint proposals to the facing arcs. This reduces
            # search cost while retaining plausible curved and straight joins.
            first_angle = math.atan2(dy, dx)
            second_angle = math.atan2(-dy, -dx)
            facing_first = [
                (point, angle) for point, angle in
                [((x, y), angle) for x, y, angle in endpoints[first]]
                if math.cos(angle - first_angle) >= 0.5
            ]
            facing_second = [
                (point, angle) for point, angle in
                [((x, y), angle) for x, y, angle in endpoints[second]]
                if math.cos(angle - second_angle) >= 0.5
            ]
            best_score = 0.0
            best_polyline = None
            for start, _ in facing_first:
                for end, _ in facing_second:
                    score = _line_support(pixels, width, height, start, end, threshold)
                    if score > best_score:
                        best_score = score
                        best_polyline = [list(start), list(end)]
            if best_score < min_support:
                # Curvature search is only invoked when a straight connector
                # has insufficient image support. The bounded normal offsets
                # cover modest hand-drawn bends without reading ground truth.
                for start, _ in facing_first:
                    for end, _ in facing_second:
                        for offset in (-120, -100, -80, -40, 40, 80, 100, 120):
                            score, polyline = _curve_support(
                                pixels, width, height, start, end, offset, threshold)
                            if score > best_score:
                                best_score = score
                                best_polyline = polyline
            if best_score >= min_support and best_polyline is not None:
                found.append({
                    "sourceCandidateIndex": first,
                    "targetCandidateIndex": second,
                    "polyline": best_polyline,
                    "lineSupport": round(best_score, 4),
                })
    return found


def run(predictions: dict, image_dir: Path) -> dict:
    if predictions.get("syntheticOnly") is not True or predictions.get("detectorExecuted") is not True:
        raise ValueError("Expected actual synthetic-only circle detector output")
    cases = []
    for case in predictions["cases"]:
        with Image.open(image_dir / (case["id"] + ".png")) as image:
            edges = detect_connectors(image, case["candidates"])
        cases.append({
            "id": case["id"],
            "kind": case["kind"],
            "candidateCount": len(edges),
            "edges": edges,
        })
    return {
        "schemaVersion": 1,
        "syntheticOnly": True,
        "detectorExecuted": True,
        "edgeDetectionExecuted": True,
        "arrowDirectionRecognized": False,
        "ocrExecuted": False,
        "cases": cases,
        "summary": {
            "positiveCases": sum(c["kind"] == "positive" for c in cases),
            "negativeCases": sum(c["kind"] == "negative" for c in cases),
            "candidateEdgeCountPositive": sum(c["candidateCount"] for c in cases if c["kind"] == "positive"),
            "candidateEdgeCountNegative": sum(c["candidateCount"] for c in cases if c["kind"] == "negative"),
        },
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--predictions", type=Path, required=True)
    parser.add_argument("--images", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    predictions = json.loads(args.predictions.read_text(encoding="utf-8"))
    result = run(predictions, args.images)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps(result["summary"], indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
