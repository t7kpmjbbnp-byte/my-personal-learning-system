#!/usr/bin/env python3
"""Regression tests for false shortcut edges through intermediate nodes."""
from PIL import Image, ImageDraw

from detect_connector_candidates_pillow import detect_connectors


def test_chain_does_not_create_shortcut_edge():
    image = Image.new("RGB", (360, 200), "white")
    draw = ImageDraw.Draw(image)
    centers = [(70, 100), (180, 100), (290, 100)]
    radius = 20
    for x, y in centers:
        draw.ellipse((x-radius, y-radius, x+radius, y+radius),
                     outline="black", width=3)
    draw.line((90, 100, 160, 100), fill="black", width=3)
    draw.line((200, 100, 270, 100), fill="black", width=3)
    circles = [{"center": [x, y], "radius": radius} for x, y in centers]

    found = detect_connectors(image, circles, min_support=0.55)
    pairs = {(edge["sourceCandidateIndex"], edge["targetCandidateIndex"])
             for edge in found}
    assert (0, 1) in pairs, found
    assert (1, 2) in pairs, found
    assert (0, 2) not in pairs, found


def test_curved_connector_is_proposed():
    image = Image.new("RGB", (560, 520), "white")
    draw = ImageDraw.Draw(image)
    first = (480, 175)
    second = (180, 465)
    radius = 42
    start = (448, 206)
    end = (212, 434)
    dx, dy = end[0] - start[0], end[1] - start[1]
    length = (dx * dx + dy * dy) ** 0.5
    nx, ny = -dy / length, dx / length
    control = ((start[0] + end[0]) / 2 - nx * 100,
               (start[1] + end[1]) / 2 - ny * 100)
    curve = []
    for index in range(11):
        t = index / 10
        one_minus = 1 - t
        x = round(one_minus * one_minus * start[0]
                  + 2 * one_minus * t * control[0] + t * t * end[0])
        y = round(one_minus * one_minus * start[1]
                  + 2 * one_minus * t * control[1] + t * t * end[1])
        curve.append((x, y))
    for x, y in (first, second):
        draw.ellipse((x-radius, y-radius, x+radius, y+radius),
                     outline="black", width=5)
    draw.line(curve, fill="black", width=5, joint="curve")
    circles = [
        {"center": [first[0], first[1]], "radius": radius},
        {"center": [second[0], second[1]], "radius": radius},
    ]

    found = detect_connectors(image, circles, min_support=0.55)
    assert len(found) == 1, found
    assert found[0]["sourceCandidateIndex"] == 0
    assert found[0]["targetCandidateIndex"] == 1
    # The returned geometry must follow the bend, not the direct chord.
    polyline = found[0]["polyline"]
    assert max(point[0] for point in polyline) > 350, polyline


if __name__ == "__main__":
    test_chain_does_not_create_shortcut_edge()
    test_curved_connector_is_proposed()
    print("PASS: intermediate-node suppression and curved connector proposal")
