#!/usr/bin/env python3
"""Regression tests for actual geometric-candidate evaluation."""
from evaluate_circle_candidate_metrics import evaluate


def main():
    manifest = {"cases": [
        {"id": "positive", "kind": "positive", "nodes": [
            {"center": [100, 100], "radius": 40},
            {"center": [300, 100], "radius": 40},
        ]},
        {"id": "negative", "kind": "negative", "nodes": []},
    ]}
    predictions = {"syntheticOnly": True, "detectorExecuted": True, "cases": [
        {"id": "positive", "candidates": [
            {"center": [103, 99], "radius": 41},
            {"center": [500, 400], "radius": 45},
        ]},
        {"id": "negative", "candidates": [
            {"center": [200, 200], "radius": 40},
        ]},
    ]}
    result = evaluate(manifest, predictions)
    assert result["aggregate"] == {
        "tp": 1, "fp": 2, "fn": 1,
        "precision": 0.333333, "recall": 0.5, "f1": 0.4,
    }
    assert result["positiveCases"][0]["tp"] == 1
    assert result["negativeCases"][0]["fp"] == 1
    try:
        evaluate(manifest, {"syntheticOnly": True, "detectorExecuted": False, "cases": []})
    except ValueError:
        pass
    else:
        raise AssertionError("Must reject scorer/oracle output that is not detector output")
    print("PASS: one-to-one matching, false positives, missed circles, negative fixture, provenance gate")


if __name__ == "__main__":
    main()
