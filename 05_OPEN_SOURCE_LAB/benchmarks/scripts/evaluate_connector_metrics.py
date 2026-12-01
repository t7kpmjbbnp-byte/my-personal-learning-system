#!/usr/bin/env python3
"""Evaluate connector candidates against synthetic edge geometry.

Predicted endpoint circles are mapped to ground-truth nodes only for scoring.
Connector detection itself receives only images and detector candidates.
Matching is undirected because this detector does not identify arrow direction.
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
    return {"tp": tp, "fp": fp, "fn": fn,
            "precision": round(precision, 6), "recall": round(recall, 6),
            "f1": round(f1, 6)}


def _hausdorff(first: list[list[float]], second: list[list[float]]) -> float:
    def directed(a, b):
        return max(min(math.dist(p, q) for q in b) for p in a)
    return max(directed(first, second), directed(second, first))


def _map_candidates_to_truth(predicted_circles: list[dict], truth_nodes: list[dict],
                             center_tolerance: float, radius_tolerance: float) -> dict[int, str]:
    pairs = []
    for pi, candidate in enumerate(predicted_circles):
        for ti, node in enumerate(truth_nodes):
            center_distance = math.dist(candidate["center"], node["center"])
            radius_distance = abs(float(candidate["radius"]) - float(node["radius"]))
            if center_distance <= center_tolerance and radius_distance <= radius_tolerance:
                pairs.append((center_distance + radius_distance * 0.25, pi, ti))
    mapping = {}
    used_truth = set()
    for _, pi, ti in sorted(pairs):
        if pi not in mapping and ti not in used_truth:
            mapping[pi] = truth_nodes[ti]["label"]
            used_truth.add(ti)
    return mapping


def evaluate(manifest: dict, circle_predictions: dict, edge_predictions: dict, *,
             center_tolerance: float = 24.0, radius_tolerance: float = 18.0,
             edge_tolerance: float = 24.0) -> dict:
    if edge_tolerance < 0 or center_tolerance < 0 or radius_tolerance < 0:
        raise ValueError("Tolerances must be non-negative")
    if (circle_predictions.get("syntheticOnly") is not True
            or circle_predictions.get("detectorExecuted") is not True
            or edge_predictions.get("syntheticOnly") is not True
            or edge_predictions.get("detectorExecuted") is not True
            or edge_predictions.get("edgeDetectionExecuted") is not True):
        raise ValueError("Expected actual synthetic-only detector outputs")
    circles_by_id = {case["id"]: case for case in circle_predictions.get("cases", [])}
    edges_by_id = {case["id"]: case for case in edge_predictions.get("cases", [])}
    truth_cases = manifest.get("cases", [])
    ids = {case["id"] for case in truth_cases}
    if set(circles_by_id) != ids or set(edges_by_id) != ids:
        raise ValueError("Detector outputs must cover exactly the manifest case IDs")

    totals = [0, 0, 0]
    per_case = []
    for truth in truth_cases:
        circle_case = circles_by_id[truth["id"]]
        edge_case = edges_by_id[truth["id"]]
        predicted_circles = circle_case.get("candidates", [])
        mapping = _map_candidates_to_truth(
            predicted_circles, truth.get("nodes", []), center_tolerance, radius_tolerance)
        expected_edges = truth.get("edges", [])
        predicted_edges = []
        for edge in edge_case.get("edges", []):
            source = mapping.get(edge["sourceCandidateIndex"])
            target = mapping.get(edge["targetCandidateIndex"])
            if source is None or target is None:
                predicted_edges.append({"labels": None, "polyline": edge["polyline"]})
            else:
                predicted_edges.append({
                    "labels": tuple(sorted((source, target))),
                    "polyline": edge["polyline"],
                })
        truth_edges = [{
            "labels": tuple(sorted((edge["source"], edge["target"]))),
            "polyline": edge["polyline"],
        } for edge in expected_edges]

        pairs = []
        for pi, predicted in enumerate(predicted_edges):
            for ti, expected in enumerate(truth_edges):
                if predicted["labels"] != expected["labels"]:
                    continue
                distance = _hausdorff(predicted["polyline"], expected["polyline"])
                if distance <= edge_tolerance:
                    pairs.append((distance, pi, ti))
        used_pred, used_truth = set(), set()
        matches = []
        for distance, pi, ti in sorted(pairs):
            if pi not in used_pred and ti not in used_truth:
                used_pred.add(pi)
                used_truth.add(ti)
                matches.append({"predictionIndex": pi, "truthIndex": ti,
                                "hausdorffDistancePx": round(distance, 3)})
        tp = len(matches)
        fp = len(predicted_edges) - tp
        fn = len(truth_edges) - tp
        metric = _prf(tp, fp, fn)
        totals[0] += tp
        totals[1] += fp
        totals[2] += fn
        per_case.append({
            "id": truth["id"], "kind": truth["kind"],
            "expectedEdges": len(truth_edges), "candidateCount": len(predicted_edges),
            **metric, "matches": matches,
        })

    return {
        "schemaVersion": 1,
        "syntheticOnly": True,
        "detectorExecuted": True,
        "evaluation": "undirected connector candidates; endpoint node association plus symmetric Hausdorff polyline matching",
        "arrowDirectionRecognized": False,
        "ocrExecuted": False,
        "centerTolerancePx": center_tolerance,
        "radiusTolerancePx": radius_tolerance,
        "edgeTolerancePx": edge_tolerance,
        "aggregate": _prf(*totals),
        "positiveCases": [case for case in per_case if case["kind"] == "positive"],
        "negativeCases": [case for case in per_case if case["kind"] == "negative"],
        "perCase": per_case,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--circle-predictions", type=Path, required=True)
    parser.add_argument("--edge-predictions", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--edge-tolerance", type=float, default=24.0)
    args = parser.parse_args()
    result = evaluate(
        json.loads(args.manifest.read_text(encoding="utf-8")),
        json.loads(args.circle_predictions.read_text(encoding="utf-8")),
        json.loads(args.edge_predictions.read_text(encoding="utf-8")),
        edge_tolerance=args.edge_tolerance,
    )
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps({"aggregate": result["aggregate"],
                      "positiveCases": len(result["positiveCases"]),
                      "negativeCases": len(result["negativeCases"]),
                      "scope": result["evaluation"]}, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
