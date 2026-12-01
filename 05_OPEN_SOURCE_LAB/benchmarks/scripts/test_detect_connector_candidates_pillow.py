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


if __name__ == "__main__":
    test_chain_does_not_create_shortcut_edge()
    print("PASS: intermediate node blocks a false shortcut connector")
