#!/usr/bin/env python3
"""Score externally supplied diagram predictions against synthetic fixture ground truth.

Prediction JSON schema:
{"cases":[{"id":"clean","nodes":[{"center":[x,y]}],
 "edges":[{"source":"DIEM A","target":"DIEM B","polyline":[[x,y],...]}]}]}
Node matching is one-to-one by center distance. Edge matching is one-to-one by
(source,target) and symmetric Hausdorff distance between sampled polyline points.
This tool does not perform detection or OCR.
"""
from __future__ import annotations
import argparse, json, math
from pathlib import Path


def distance(a, b):
    return math.hypot(a[0] - b[0], a[1] - b[1])


def hausdorff(a, b):
    if not a or not b:
        return math.inf
    directed = lambda x, y: max(min(distance(p, q) for q in y) for p in x)
    return max(directed(a, b), directed(b, a))


def prf(tp, fp, fn):
    precision = tp / (tp + fp) if tp + fp else 0.0
    recall = tp / (tp + fn) if tp + fn else 0.0
    f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
    return {"tp": tp, "fp": fp, "fn": fn,
            "precision": round(precision, 6), "recall": round(recall, 6),
            "f1": round(f1, 6)}


def score_nodes(expected, predicted, tolerance):
    unmatched = set(range(len(expected)))
    tp = 0
    for pred in predicted:
        candidates = [(distance(pred["center"], expected[i]["center"]), i) for i in unmatched]
        if candidates:
            d, idx = min(candidates)
            if d <= tolerance:
                unmatched.remove(idx)
                tp += 1
    return prf(tp, len(predicted) - tp, len(expected) - tp)


def score_edges(expected, predicted, tolerance):
    unmatched = set(range(len(expected)))
    tp = 0
    for pred in predicted:
        candidates = []
        for i in unmatched:
            truth = expected[i]
            if pred.get("source") == truth["source"] and pred.get("target") == truth["target"]:
                candidates.append((hausdorff(pred.get("polyline", []), truth["polyline"]), i))
        if candidates:
            d, idx = min(candidates)
            if d <= tolerance:
                unmatched.remove(idx)
                tp += 1
    return prf(tp, len(predicted) - tp, len(expected) - tp)


def evaluate(manifest, predictions, node_tolerance, edge_tolerance):
    pred_by_id = {c["id"]: c for c in predictions.get("cases", [])}
    if len(pred_by_id) != len(predictions.get("cases", [])):
        raise ValueError("Duplicate prediction case IDs")
    truth_ids = {c["id"] for c in manifest["cases"]}
    if set(pred_by_id) - truth_ids:
        raise ValueError("Predictions contain unknown case IDs")
    totals = {"nodes": [0, 0, 0], "edges": [0, 0, 0]}
    per_case = []
    for case in manifest["cases"]:
        pred = pred_by_id.get(case["id"], {})
        n = score_nodes(case["nodes"], pred.get("nodes", []), node_tolerance)
        e = score_edges(case["edges"], pred.get("edges", []), edge_tolerance)
        for key, metric in (("nodes", n), ("edges", e)):
            for j, field in enumerate(("tp", "fp", "fn")):
                totals[key][j] += metric[field]
        per_case.append({"id": case["id"], "nodes": n, "edges": e})
    return {"syntheticOnly": True, "detectorExecuted": False,
            "nodeTolerancePx": node_tolerance, "edgeHausdorffTolerancePx": edge_tolerance,
            "nodes": prf(*totals["nodes"]), "edges": prf(*totals["edges"]),
            "perCase": per_case}


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--manifest", type=Path, required=True)
    ap.add_argument("--predictions", type=Path, required=True)
    ap.add_argument("--out", type=Path)
    ap.add_argument("--node-tolerance", type=float, default=20.0)
    ap.add_argument("--edge-tolerance", type=float, default=12.0)
    args = ap.parse_args()
    if args.node_tolerance < 0 or args.edge_tolerance < 0:
        raise SystemExit("Tolerances must be non-negative")
    result = evaluate(json.loads(args.manifest.read_text(encoding="utf-8")),
                      json.loads(args.predictions.read_text(encoding="utf-8")),
                      args.node_tolerance, args.edge_tolerance)
    encoded = json.dumps(result, indent=2, sort_keys=True) + "\\n"
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(encoded, encoding="utf-8")
    print(encoded, end="")


if __name__ == "__main__":
    main()
