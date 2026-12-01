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

def test_small_low_contrast_circle_is_detected():
    image = Image.new("RGB", (320, 240), "white")
    ImageDraw.Draw(image).ellipse((113, 73, 207, 167), outline=(105, 105, 105), width=3)
    found = detect_circle_candidates(image)
    assert found, "expected the small low-contrast circle to be proposed"
    best = min(found, key=lambda c: (c["center"][0]-160)**2 + (c["center"][1]-120)**2)
    assert (best["center"][0]-160)**2 + (best["center"][1]-120)**2 <= 12**2, found
    assert abs(best["radius"]-47) <= 8, found

def test_interior_ink_heuristic_rejects_unlabelled_circle():
    image = Image.new("RGB", (320, 240), "white")
    ImageDraw.Draw(image).ellipse((113, 73, 207, 167), outline="black", width=4)
    found = detect_circle_candidates(image, min_interior_ink_ratio=0.05)
    assert found == [], found

def test_interior_ink_heuristic_keeps_labelled_circle():
    image = Image.new("RGB", (320, 240), "white")
    draw = ImageDraw.Draw(image)
    draw.ellipse((113, 73, 207, 167), outline="black", width=4)
    draw.text((136, 110), "NODE A", fill="black")
    found = detect_circle_candidates(image, min_interior_ink_ratio=0.05)
    assert found, "expected text-bearing circle to remain a proposal"

if __name__ == "__main__":
    test_circle_near_image_edge_is_not_excluded()
    test_blank_image_has_no_circle_candidates()
    test_small_low_contrast_circle_is_detected()
    test_interior_ink_heuristic_rejects_unlabelled_circle()
    test_interior_ink_heuristic_keeps_labelled_circle()
    print("PASS: edge, blank, small/low-contrast, labelled and unlabelled circle regressions")
