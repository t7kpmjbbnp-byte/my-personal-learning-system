#!/usr/bin/env python3
"""Fail closed when synthetic diagram detector metrics regress below review gates."""
from __future__ import annotations

import argparse
import json
from pathlib import Path


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--circle-metrics", type=Path, required=True)
    parser.add_argument("--edge-metrics", type=Path, required=True)
    args = parser.parse_args()

    circle = json.loads(args.circle_metrics.read_text(encoding="utf-8"))
    edge = json.loads(args.edge_metrics.read_text(encoding="utf-8"))
    for name, report in (("circle", circle), ("edge", edge)):
        if report.get("syntheticOnly") is not True or report.get("detectorExecuted") is not True:
            raise SystemExit(f"FAIL {name}: expected synthetic-only executed detector report")
        if not isinstance(report.get("aggregate"), dict):
            raise SystemExit(f"FAIL {name}: aggregate metrics missing")

    gates = {
        "circle_precision": (circle["aggregate"]["precision"], 0.95),
        "circle_recall": (circle["aggregate"]["recall"], 0.98),
        "edge_precision": (edge["aggregate"]["precision"], 0.95),
        "edge_recall": (edge["aggregate"]["recall"], 0.95),
    }
    failures = [f"{name}={actual:.4f} below {minimum:.2f}"
                for name, (actual, minimum) in gates.items() if actual < minimum]
    if failures:
        raise SystemExit("FAIL synthetic diagram gates: " + "; ".join(failures))
    print(json.dumps({
        "status": "PASS",
        "scope": "small deterministic synthetic fixtures only; not real-document accuracy",
        "gates": {name: {"actual": actual, "minimum": minimum}
                  for name, (actual, minimum) in gates.items()},
        "circleCounts": {key: circle["aggregate"][key] for key in ("tp", "fp", "fn")},
        "edgeCounts": {key: edge["aggregate"][key] for key in ("tp", "fp", "fn")},
    }, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
