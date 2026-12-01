#!/usr/bin/env python3
"""Tests for undirected connector metric matching."""
from evaluate_connector_metrics import evaluate


def main():
    manifest = {"cases": [
        {"id": "positive", "kind": "positive",
         "nodes": [{"label": "A", "center": [100, 100], "radius": 30},
                   {"label": "B", "center": [300, 100], "radius": 30}],
         "edges": [{"source": "A", "target": "B", "polyline": [[130, 100], [270, 100]]}]},
        {"id": "negative", "kind": "negative", "nodes": [], "edges": []},
    ]}
    circles = {"syntheticOnly": True, "detectorExecuted": True, "cases": [
        {"id": "positive", "candidates": [
            {"center": [101, 100], "radius": 30},
            {"center": [299, 100], "radius": 30}]},
        {"id": "negative", "candidates": []},
    ]}
    edges = {"syntheticOnly": True, "detectorExecuted": True,
             "edgeDetectionExecuted": True, "cases": [
        {"id": "positive", "edges": [
            {"sourceCandidateIndex": 0, "targetCandidateIndex": 1,
             "polyline": [[270, 100], [130, 100]]}]},
        {"id": "negative", "edges": []},
    ]}
    result = evaluate(manifest, circles, edges)
    assert result["aggregate"]["tp"] == 1
    assert result["aggregate"]["fp"] == 0
    assert result["aggregate"]["fn"] == 0
    assert result["aggregate"]["f1"] == 1.0
    bad = dict(edges)
    bad["edgeDetectionExecuted"] = False
    try:
        evaluate(manifest, circles, bad)
    except ValueError:
        pass
    else:
        raise AssertionError("Must reject non-detector edge predictions")
    print("PASS: undirected edge match, endpoint association, empty negative, provenance gate")


if __name__ == "__main__":
    main()
