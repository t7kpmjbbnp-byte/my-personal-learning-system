#!/usr/bin/env python3
"""Generate deterministic, synthetic-only robustness fixtures for diagram geometry."""
from __future__ import annotations

import argparse
import hashlib
import io
import json
import math
import random
from pathlib import Path

from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont

W, H, SEED = 960, 640, 20261201
FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
RADIUS = 42
NODES = (
    {"label": "NODE A", "center": [180, 175]},
    {"label": "NODE B", "center": [480, 175]},
    {"label": "NODE C", "center": [780, 175]},
    {"label": "NODE D", "center": [180, 465]},
)
# The graph intentionally has more than the old 3-node/2-edge chain.
EDGE_PAIRS = (("NODE A", "NODE B"), ("NODE B", "NODE C"),
              ("NODE A", "NODE D"), ("NODE B", "NODE D"),
              ("NODE C", "NODE D"))


def sha(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def _boundary(a: list[int], b: list[int]) -> tuple[list[int], list[int]]:
    dx, dy = b[0] - a[0], b[1] - a[1]
    length = math.hypot(dx, dy)
    ux, uy = dx / length, dy / length
    return ([round(a[0] + ux * (RADIUS + 3)), round(a[1] + uy * (RADIUS + 3))],
            [round(b[0] - ux * (RADIUS + 3)), round(b[1] - uy * (RADIUS + 3))])


def base_diagram(kind: str = "positive"):
    background = (255, 255, 255)
    image = Image.new("RGB", (W, H), background)
    draw = ImageDraw.Draw(image)
    font = ImageFont.truetype(FONT, 22)
    nodes: list[dict] = []
    edges: list[dict] = []

    if kind == "blank":
        draw.text((40, 40), "NO DIAGRAM", fill="black", font=font)
        return image, nodes, edges
    if kind == "distractor-circles":
        for x, y in ((180, 175), (480, 175), (780, 175), (180, 465)):
            draw.ellipse((x-RADIUS, y-RADIUS, x+RADIUS, y+RADIUS), outline="black", width=5)
        draw.text((40, 40), "UNLABELLED CIRCLES", fill="black", font=font)
        return image, nodes, edges
    if kind == "stray-lines":
        draw.line((90, 80, 850, 560), fill="black", width=4)
        draw.line((100, 560, 860, 90), fill="black", width=4)
        draw.text((40, 40), "LINES WITHOUT NODES", fill="black", font=font)
        return image, nodes, edges
    if kind == "crossing-without-junction":
        draw.line((110, 100, 850, 540), fill="black", width=5)
        draw.line((110, 540, 850, 100), fill="black", width=5)
        draw.text((40, 40), "CROSSING WITHOUT JUNCTION", fill="black", font=font)
        return image, nodes, edges
    if kind == "decorative-loops":
        draw.arc((120, 100, 390, 370), 10, 330, fill="black", width=5)
        draw.arc((560, 250, 850, 560), 20, 340, fill="black", width=5)
        draw.text((40, 40), "DECORATIVE LOOPS", fill="black", font=font)
        return image, nodes, edges

    diagram_nodes = NODES
    edge_pairs = EDGE_PAIRS
    if kind == "six-node-crossing-topology":
        diagram_nodes = (
            {"label": "NODE A", "center": [150, 140]},
            {"label": "NODE B", "center": [480, 140]},
            {"label": "NODE C", "center": [810, 140]},
            {"label": "NODE D", "center": [150, 500]},
            {"label": "NODE E", "center": [480, 500]},
            {"label": "NODE F", "center": [810, 500]},
        )
        edge_pairs = (("NODE A", "NODE B"), ("NODE B", "NODE C"),
                      ("NODE D", "NODE E"), ("NODE E", "NODE F"),
                      ("NODE A", "NODE D"), ("NODE B", "NODE E"),
                      ("NODE C", "NODE F"), ("NODE A", "NODE F"))
    elif kind == "eight-node-dense-topology":
        diagram_nodes = (
            {"label": "NODE A", "center": [120, 150]},
            {"label": "NODE B", "center": [360, 150]},
            {"label": "NODE C", "center": [600, 150]},
            {"label": "NODE D", "center": [840, 150]},
            {"label": "NODE E", "center": [120, 490]},
            {"label": "NODE F", "center": [360, 490]},
            {"label": "NODE G", "center": [600, 490]},
            {"label": "NODE H", "center": [840, 490]},
        )
        edge_pairs = (("NODE A", "NODE B"), ("NODE B", "NODE C"),
                      ("NODE C", "NODE D"), ("NODE E", "NODE F"),
                      ("NODE F", "NODE G"), ("NODE G", "NODE H"),
                      ("NODE A", "NODE E"), ("NODE B", "NODE F"),
                      ("NODE C", "NODE G"), ("NODE D", "NODE H"),
                      ("NODE A", "NODE H"), ("NODE D", "NODE E"))
    centers = {node["label"]: node["center"] for node in diagram_nodes}
    for source, target in edge_pairs:
        start, end = _boundary(centers[source], centers[target])
        if kind == "curved-edge" and (source, target) == ("NODE B", "NODE D"):
            # A deterministic quadratic curve with its control point displaced
            # perpendicular to the endpoint chord.
            dx, dy = end[0] - start[0], end[1] - start[1]
            length = math.hypot(dx, dy)
            nx, ny = -dy / length, dx / length
            control = ((start[0] + end[0]) / 2 - nx * 100,
                       (start[1] + end[1]) / 2 - ny * 100)
            polyline = []
            for index in range(11):
                t = index / 10
                one_minus = 1 - t
                x = round(one_minus * one_minus * start[0]
                          + 2 * one_minus * t * control[0] + t * t * end[0])
                y = round(one_minus * one_minus * start[1]
                          + 2 * one_minus * t * control[1] + t * t * end[1])
                polyline.append([x, y])
            draw.line(polyline, fill="black", width=5, joint="curve")
        else:
            draw.line((*start, *end), fill="black", width=5)
            polyline = [start, end]
        edges.append({"source": source, "target": target, "polyline": polyline})

    for node in diagram_nodes:
        x, y = node["center"]
        draw.ellipse((x-RADIUS, y-RADIUS, x+RADIUS, y+RADIUS), outline="black", width=5)
        label = node["label"]
        bounds = draw.textbbox((0, 0), label, font=font)
        draw.text((x-(bounds[2]-bounds[0])/2, y-(bounds[3]-bounds[1])/2),
                  label, fill="black", font=font)
        nodes.append({"label": label, "center": node["center"][:], "radius": RADIUS})
    return image, nodes, edges


def transform(image, nodes, edges, variant: str):
    ns = [{"label": n["label"], "center": n["center"][:], "radius": n["radius"]} for n in nodes]
    es = [{"source": e["source"], "target": e["target"],
           "polyline": [p[:] for p in e["polyline"]]} for e in edges]

    if variant == "thick-lines":
        # Re-render thicker strokes around existing ground-truth geometry.
        image = Image.new("RGB", (W, H), "white")
        draw = ImageDraw.Draw(image)
        for edge in es:
            draw.line(edge["polyline"], fill="black", width=11, joint="curve")
        font = ImageFont.truetype(FONT, 22)
        for node in ns:
            x, y = node["center"]
            r = node["radius"]
            draw.ellipse((x-r, y-r, x+r, y+r), outline="black", width=7)
            box = draw.textbbox((0, 0), node["label"], font=font)
            draw.text((x-(box[2]-box[0])/2, y-(box[3]-box[1])/2),
                      node["label"], fill="black", font=font)
    elif variant == "warm-background":
        image = Image.new("RGB", (W, H), (238, 232, 216))
        draw = ImageDraw.Draw(image)
        font = ImageFont.truetype(FONT, 22)
        for edge in es:
            draw.line(edge["polyline"], fill=(45, 43, 40), width=5)
        for node in ns:
            x, y = node["center"]
            r = node["radius"]
            draw.ellipse((x-r, y-r, x+r, y+r), outline=(45, 43, 40), width=5)
            box = draw.textbbox((0, 0), node["label"], font=font)
            draw.text((x-(box[2]-box[0])/2, y-(box[3]-box[1])/2),
                      node["label"], fill=(45, 43, 40), font=font)
    elif variant == "gaussian-noise":
        rng = random.Random(SEED)
        pixels = image.load()
        for y in range(H):
            for x in range(W):
                noise = round(rng.gauss(0, 10))
                pixels[x, y] = tuple(max(0, min(255, channel + noise))
                                     for channel in pixels[x, y])
    elif variant == "low-contrast":
        image = ImageEnhance.Contrast(image).enhance(0.48)
    elif variant == "blur":
        image = image.filter(ImageFilter.GaussianBlur(radius=1.25))
    elif variant == "jpeg-artifacts":
        buffer = io.BytesIO()
        image.save(buffer, format="JPEG", quality=38, optimize=False)
        buffer.seek(0)
        image = Image.open(buffer).convert("RGB")
    elif variant == "tilt-3deg":
        image = image.rotate(3, resample=Image.Resampling.BICUBIC,
                             expand=False, fillcolor="white")
        angle = math.radians(3)
        def rotate(point):
            x, y = point
            dx, dy = x-W/2, y-H/2
            return [round(W/2 + dx*math.cos(angle) + dy*math.sin(angle)),
                    round(H/2 - dx*math.sin(angle) + dy*math.cos(angle))]
        for node in ns:
            node["center"] = rotate(node["center"])
        for edge in es:
            edge["polyline"] = [rotate(point) for point in edge["polyline"]]
    elif variant == "curved-edge":
        pass
    return image, ns, es


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    cases = []

    positives = ("clean-four-node", "thick-lines", "warm-background",
                 "gaussian-noise", "low-contrast", "blur", "jpeg-artifacts",
                 "tilt-3deg", "curved-edge", "six-node-crossing-topology",
                 "eight-node-dense-topology")
    for variant in positives:
        source_kind = "positive"
        image, nodes, edges = base_diagram(variant)
        image, nodes, edges = transform(image, nodes, edges, variant)
        filename = variant + ".png"
        path = args.out / filename
        image.save(path, format="PNG", optimize=False)
        cases.append({
            "id": variant, "file": filename, "kind": "positive",
            "expectedNodeCount": len(nodes), "expectedEdgeCount": len(edges),
            "nodes": nodes, "edges": edges, "sha256": sha(path),
        })

    for variant in ("blank", "distractor-circles", "stray-lines", "decorative-loops",
                    "crossing-without-junction"):
        image, nodes, edges = base_diagram(variant)
        filename = "negative-" + variant + ".png"
        path = args.out / filename
        image.save(path, format="PNG", optimize=False)
        cases.append({
            "id": "negative-" + variant, "file": filename, "kind": "negative",
            "expectedNodeCount": 0, "expectedEdgeCount": 0,
            "nodes": nodes, "edges": edges, "sha256": sha(path),
        })

    manifest = {
        "schemaVersion": 3, "syntheticOnly": True, "seed": SEED,
        "imageSize": [W, H],
        "labelLanguage": "ASCII English; geometry fixture only",
        "edgeGeometry": "pixel-coordinate polylines; undirected endpoint labels",
        "scopeNote": "Includes curved-edge and adversarial negatives; scores are not real-document accuracy.",
        "cases": cases,
    }
    manifest_path = args.out / "manifest.json"
    manifest_path.write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n",
                             encoding="utf-8")

    assert len([case for case in cases if case["kind"] == "positive"]) == len(positives)
    assert len([case for case in cases if case["kind"] == "negative"]) == 5
    assert all(len(case["nodes"]) == case["expectedNodeCount"]
               and len(case["edges"]) == case["expectedEdgeCount"] for case in cases)
    assert all(edge["source"] in {node["label"] for node in case["nodes"]}
               and edge["target"] in {node["label"] for node in case["nodes"]}
               for case in cases for edge in case["edges"])
    assert all(len(edge["polyline"]) >= 2 and all(len(point) == 2 for point in edge["polyline"])
               for case in cases for edge in case["edges"])
    assert all(0 <= x < W and 0 <= y < H
               for case in cases for edge in case["edges"]
               for x, y in edge["polyline"])
    assert all(sha(args.out / case["file"]) == case["sha256"] for case in cases)
    print(json.dumps({
        "status": "PASS", "syntheticOnly": True, "schemaVersion": 3,
        "cases": len(cases), "positive": len(positives), "negative": 4,
        "expectedNodes": sum(case["expectedNodeCount"] for case in cases),
        "expectedEdges": sum(case["expectedEdgeCount"] for case in cases),
        "fixtureHashesVerified": True, "manifestSha256": sha(manifest_path),
    }, indent=2))


if __name__ == "__main__":
    main()
