#!/usr/bin/env python3
"""Evaluate unlabeled circle candidates against synthetic circle geometry only.

Ground truth is read only after candidate generation. Matching is one-to-one by
center distance and radius difference. This is a geometric proposal benchmark,
not semantic node recognition, edge detection, or OCR.
"""
from __future__ import annotations

import argparse
import json
import math
from pathlib import Path


def _prf(tp: int, fp: int, fn: int) -> dict:
    precision = tp / (tp + fp) if tp + fp else 0.0
    recall = tp / (tp + fn) if tp + fn else 0.0
    f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
    return {
        "tp": tp, "fp": fp, "fn": fn,
        "precision": round(precision, 6),
        "recall": round(recall, 6),
        "f1": round(f1, 6),
    }


def evaluate(manifest: dict, predictions: dict, center_tolerance: float = 24.0,
             radius_tolerance: float = 18.0) -> dict:
    if center_tolerance < 0 or radius_tolerance < 0:
        raise ValueError("Tolerances must be non-negative")
    if predictions.get("syntheticOnly") is not True or predictions.get("detectorExecuted") is not True:
        raise ValueError("Input must be actual synthetic-only detector output")
    pred_cases = predictions.get("cases", [])
    by_id = {case["id"]: case for case in pred_cases}
    if len(by_id) != len(pred_cases):
        raise ValueError("Duplicate detector case IDs")
    truth_cases = manifest.get("cases", [])
    truth_ids = {case["id"] for case in truth_cases}
    if set(by_id) != truth_ids:
        raise ValueError("Detector output must contain exactly the manifest case IDs")

    totals = [0, 0, 0]
    per_case = []
    for truth in truth_cases:
        predicted = by_id[truth["id"]].get("candidates", [])
        expected = truth.get("nodes", [])
        pairs = []
        for pi, candidate in enumerate(predicted):
            for ti, node in enumerate(expected):
                center_distance = math.dist(candidate["center"], node["center"])
                radius_distance = abs(float(candidate["radius"]) - float(node["radius"]))
                if center_distance <= center_tolerance and radius_distance <= radius_tolerance:
                    pairs.append((center_distance + radius_distance * 0.25, pi, ti,
                                  center_distance, radius_distance))
        used_pred, used_truth = set(), set()
        matches = []
        for _, pi, ti, center_distance, radius_distance in sorted(pairs):
            if pi not in used_pred and ti not in used_truth:
                used_pred.add(pi)
                used_truth.add(ti)
                matches.append({
                    "candidateIndex": pi, "truthIndex": ti,
                    "centerDistancePx": round(center_distance, 3),
                    "radiusDifferencePx": round(radius_distance, 3),
                })
        tp = len(matches)
        fp = len(predicted) - tp
        fn = len(expected) - tp
        metric = _prf(tp, fp, fn)
        totals[0] += tp
        totals[1] += fp
        totals[2] += fn
        per_case.append({
            "id": truth["id"], "kind": truth["kind"],
            "expectedCircles": len(expected), "candidateCount": len(predicted),
            **metric, "matches": matches,
        })

    return {
        "schemaVersion": 1,
        "syntheticOnly": True,
        "detectorExecuted": True,
        "evaluation": "unlabeled geometric circle candidates; one-to-one center+radius matching",
        "semanticNodeRecognition": False,
        "edgeDetectionExecuted": False,
        "ocrExecuted": False,
        "centerTolerancePx": center_tolerance,
        "radiusTolerancePx": radius_tolerance,
        "aggregate": _prf(*totals),
        "positiveCases": [case for case in per_case if case["kind"] == "positive"],
        "negativeCases": [case for case in per_case if case["kind"] == "negative"],
        "perCase": per_case,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--predictions", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--center-tolerance", type=float, default=24.0)
    parser.add_argument("--radius-tolerance", type=float, default=18.0)
    args = parser.parse_args()
    result = evaluate(
        json.loads(args.manifest.read_text(encoding="utf-8")),
        json.loads(args.predictions.read_text(encoding="utf-8")),
        args.center_tolerance, args.radius_tolerance,
    )
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps({"aggregate": result["aggregate"],
                      "positiveCases": len(result["positiveCases"]),
                      "negativeCases": len(result["negativeCases"]),
                      "scope": result["evaluation"]}, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
