#!/usr/bin/env python3
"""Focused regression tests for the Pillow-only geometric circle detector."""
from PIL import Image, ImageDraw
from detect_circle_candidates_pillow import detect_circle_candidates

def test_circle_near_image_edge_is_not_excluded():
    image = Image.new("RGB", (240, 240), "white")
    ImageDraw.Draw(image).ellipse((10, 70, 110, 170), outline="black", width=4)
    found = detect_circle_candidates(image, min_radius=50, max_radius=112,
        radius_step=62, center_step=2, min_ring_score=0.65, min_separation=30)
    assert found, "expected a circle candidate near the left image edge"
    assert min((c["center"][0]-60)**2 + (c["center"][1]-120)**2 for c in found) <= 8**2, found

def test_blank_image_has_no_circle_candidates():
    image = Image.new("RGB", (240, 240), "white")
    found = detect_circle_candidates(image, min_radius=50, max_radius=60,
        radius_step=10, center_step=4)
    assert found == [], found

if __name__ == "__main__":
    test_circle_near_image_edge_is_not_excluded()
    test_blank_image_has_no_circle_candidates()
    print("PASS: edge-boundary regression and blank-image negative")
