"""V3 adaptive recognition: circular rings, orientation, screenshots.

Uses the synthetic demo-pack plans (train/demo only, never accuracy proof).
Counts are asserted with tolerance; structure and orientation are exact.
"""
from pathlib import Path

import cv2
import numpy as np
import pytest

from backend.app.recognition import _assign_serials, _cardinal_section_name, build_recognised_layout

SAMPLES = Path(__file__).resolve().parents[1] / "demo-pack" / "sample-plans"


def load(name: str) -> np.ndarray:
    return cv2.cvtColor(cv2.imread(str(SAMPLES / name)), cv2.COLOR_BGR2RGB)


def recognise(rgb: np.ndarray, name: str = "plan.png", **kwargs) -> dict:
    return build_recognised_layout(
        rgb=rgb, extraction={}, render_scale=1.0, original_filename=name, **kwargs
    )


@pytest.mark.skipif(not SAMPLES.exists(), reason="demo-pack samples not present")
def test_circular_arena_uses_rings_and_auto_flips_upside_down_plan():
    # This sample is stored upside down; title-box evidence must flip it.
    layout = recognise(load("synthetic_circular_arena_000044.png"))
    assert layout["orientation_degrees_applied"] == 180
    assert layout["layout_geometry"] == "circular_rings"
    assert 520 <= layout["seat_count"] <= 620
    assert layout["section_count"] >= 3
    for seat in layout["seats"]:
        assert seat["row_index"] >= 1
        assert seat["position_in_row"] >= 1
        assert seat["section_id"]
        assert seat["display_code"]


@pytest.mark.skipif(not SAMPLES.exists(), reason="demo-pack samples not present")
def test_rectangular_screenshot_sideways_is_corrected_not_circular():
    rgb = load("synthetic_rectangular_000042.png")
    shot = np.rot90(rgb, k=-1)  # sideways screenshot
    shot = cv2.resize(shot, None, fx=0.55, fy=0.55)
    ok, encoded = cv2.imencode(
        ".jpg", cv2.cvtColor(shot, cv2.COLOR_RGB2BGR), [cv2.IMWRITE_JPEG_QUALITY, 72]
    )
    assert ok
    shot = cv2.cvtColor(cv2.imdecode(encoded, cv2.IMREAD_COLOR), cv2.COLOR_BGR2RGB)
    layout = recognise(shot, "screenshot.jpg")
    assert layout["orientation_degrees_applied"] == 270
    assert layout["layout_geometry"] == "rows"
    assert 280 <= layout["seat_count"] <= 380


@pytest.mark.skipif(not SAMPLES.exists(), reason="demo-pack samples not present")
def test_forced_orientation_overrides_auto():
    layout = recognise(
        load("synthetic_rectangular_000042.png"), forced_orientation_degrees=180
    )
    assert layout["orientation_degrees_applied"] == 180
    assert layout["seat_count"] >= 280


def _stadium_plan(rx0: int, ry0: int, sections: int = 8) -> tuple[np.ndarray, int]:
    """Circular/elliptical stadium bowl: 12 rings, 2 bowl tiers, radial aisles."""
    import math

    img = np.full((1750, 2200, 3), 248, np.uint8)
    cx, cy = 1100, 930
    cv2.putText(img, "CIRCULAR STADIUM", (760, 80), cv2.FONT_HERSHEY_SIMPLEX, 1.6, (20, 20, 20), 3)
    cv2.ellipse(img, (cx, cy), (rx0 - 80, ry0 - 65), 0, 0, 360, (190, 220, 190), -1)
    cv2.putText(img, "PITCH", (1030, 940), cv2.FONT_HERSHEY_SIMPLEX, 1.1, (40, 90, 40), 2)
    total = 0
    for ring in range(12):
        rx = rx0 + ring * 42 + (55 if ring >= 6 else 0)
        ry = ry0 + ring * 34 + (44 if ring >= 6 else 0)
        # Place seats by arc length, as real stadium rings do; uniform
        # parametric angle would crush seats together at the oval ends.
        samples = np.linspace(0, 2 * math.pi, 4000, endpoint=False)
        points = np.column_stack([rx * np.cos(samples), ry * np.sin(samples)])
        steps = np.hypot(*np.diff(np.vstack([points, points[:1]]), axis=0).T)
        cumulative = np.concatenate([[0], np.cumsum(steps)])
        count = int(cumulative[-1] / 36)
        for index in range(count):
            target = cumulative[-1] * index / count
            sample = int(np.searchsorted(cumulative, target)) % len(samples)
            angle = float(samples[sample])
            pos = math.degrees(angle) % (360 / sections)
            if pos < 3.0 or pos > 360 / sections - 3.0:
                continue
            x, y = int(cx + rx * math.cos(angle)), int(cy + ry * math.sin(angle))
            cv2.circle(img, (x, y), 11, (35, 95, 180), -1)
            cv2.circle(img, (x, y), 11, (20, 50, 100), 1)
            total += 1
    return img, total


@pytest.mark.parametrize(
    "rx0,ry0,sections",
    [(330, 330, 8), (500, 300, 8), (560, 260, 12)],
)
def test_circular_stadium_bowl_rings_sections_and_tiers(rx0, ry0, sections):
    img, total = _stadium_plan(rx0, ry0, sections)
    layout = recognise(img, "circular_stadium.png")
    assert layout["layout_geometry"] == "circular_stadium_rings"
    assert layout["venue_type"] == "circular_stadium"
    assert abs(layout["seat_count"] - total) <= total * 0.03
    assert layout["row_count"] == 12
    assert layout["section_count"] >= sections - 1
    assert layout["diagnostics"]["bowl_tier_count"] == 2
    assert {seat["bowl_tier"] for seat in layout["seats"]} == {1, 2}


def test_sparse_round_grandstand_uses_rings_not_rows():
    """A simple ~50-seat round grandstand must read as rings, not rows."""
    import math

    img = np.full((1200, 1600, 3), 255, dtype=np.uint8)
    cv2.ellipse(img, (800, 650), (210, 210), 0, 0, 360, (235, 242, 248), -1)
    total = 0
    for ring, count in enumerate([12, 16, 22]):
        radius = 300 + ring * 95
        for j in range(count):
            angle = 2 * math.pi * j / count - math.pi / 2 + (0.12 if ring % 2 else 0)
            x, y = int(800 + radius * math.cos(angle)), int(650 + radius * math.sin(angle))
            cv2.rectangle(img, (x - 27, y - 20), (x + 27, y + 20), (20, 100, 190), -1)
            cv2.rectangle(img, (x - 27, y - 20), (x + 27, y + 20), (20, 20, 20), 2)
            total += 1
    layout = recognise(img, "round_grandstand.png")
    assert layout["layout_geometry"] in {"circular_rings", "circular_stadium_rings"}
    assert layout["row_count"] == 3
    assert abs(layout["seat_count"] - total) <= 2


def test_heading_letters_and_structure_not_counted_as_seats():
    img = np.full((1000, 1600, 3), 255, dtype=np.uint8)
    cv2.putText(img, "F1 FORMULA RACING", (260, 110), cv2.FONT_HERSHEY_SIMPLEX, 2.2, (10, 30, 70), 6)
    cv2.putText(img, "MAIN GRANDSTAND", (430, 180), cv2.FONT_HERSHEY_SIMPLEX, 1.2, (90, 90, 90), 3)
    cv2.rectangle(img, (250, 240), (1350, 330), (225, 238, 250), -1)  # track structure
    total = 0
    for r in range(5):
        for c in range(10):
            x, y = 320 + c * 100, 430 + r * 100
            cv2.rectangle(img, (x, y), (x + 64, y + 54), (0, 115, 200), -1)
            cv2.rectangle(img, (x, y), (x + 64, y + 54), (0, 60, 110), 2)
            total += 1
    layout = recognise(img, "f1_heading_letters.png")
    assert abs(layout["seat_count"] - total) <= 3
    assert layout["diagnostics"]["letter_vs_seat_filter"]
    assert isinstance(layout["structures"], list)


def test_round_ring_parametrics_large_heading_and_rotations():
    """Large heading letters must not become a fourth ring; ring counts sum."""
    import math
    from collections import Counter

    img = np.full((1200, 1600, 3), 255, dtype=np.uint8)
    cv2.putText(img, "KOCHI ROUND RACE STADIUM", (300, 90),
                cv2.FONT_HERSHEY_SIMPLEX, 1.9, (10, 30, 70), 6)
    cv2.ellipse(img, (800, 650), (260, 190), 0, 0, 360, (235, 240, 245), -1)
    expected = [14, 16, 20]
    for ring, count in enumerate(expected):
        rx, ry = 350 + ring * 105, 265 + ring * 82
        for j in range(count):
            angle = 2 * math.pi * j / count - math.pi / 2
            x = int(800 + rx * math.cos(angle)); y = int(650 + ry * math.sin(angle))
            cv2.rectangle(img, (x - 36, y - 28), (x + 36, y + 28), (0, 120, 200), -1)
            cv2.rectangle(img, (x - 36, y - 28), (x + 36, y + 28), (40, 40, 40), 2)
    for k in (0, 1, -1, 2):
        rotated = np.ascontiguousarray(np.rot90(img, k)) if k else img
        layout = recognise(rotated, "round_race_stadium.png")
        counts = [Counter(s["ring_index"] for s in layout["seats"])[i] for i in (1, 2, 3)]
        assert layout["seat_count"] == 50
        assert layout["row_count"] == 3
        assert counts == expected
        assert sum(counts) == layout["seat_count"]


def test_serial_numbers_and_outside_seating_area_rejection():
    img = np.full((1100, 1600, 3), 255, dtype=np.uint8)
    cv2.putText(img, "KOCHI RACE STADIUM", (430, 80), cv2.FONT_HERSHEY_SIMPLEX, 1.6, (10, 30, 70), 5)
    for r in range(5):
        for c in range(10):
            x, y = 320 + c * 100, 300 + r * 100
            cv2.rectangle(img, (x, y), (x + 64, y + 54), (0, 115, 200), -1)
    # Legend symbols far below the seating area must not become seats.
    for c in range(3):
        x = 200 + c * 100
        cv2.rectangle(img, (x, 1010), (x + 64, 1064), (0, 115, 200), -1)
    layout = recognise(img, "race_stadium.png")
    assert layout["seat_count"] == 50
    assert [s["serial_number"] for s in layout["seats"]] == list(range(1, 51))
    codes = [s["serial_code"] for s in layout["seats"]]
    assert len(set(codes)) == 50 and codes[0] == "R1-1" and codes[-1] == "R5-10"
    assert all(s["display_code"] == s["serial_code"] for s in layout["seats"])
    assert layout["seating_extent"]
    assert all(s["centre"][1] < 900 for s in layout["seats"])


def test_cardinal_quadrants_and_serial_clockwise_from_north():
    # Screen coordinates, y down: top=North, right=East, bottom=South, left=West.
    assert _cardinal_section_name(270) == "North"
    assert _cardinal_section_name(0) == "East"
    assert _cardinal_section_name(90) == "South"
    assert _cardinal_section_name(180) == "West"
    assert _cardinal_section_name(315) == "East"
    assert _cardinal_section_name(224) == "West"
    assert _cardinal_section_name(226) == "North"
    seats = [
        {"ring_index": 1, "angle_degrees": a, "centre": [x, y], "label": None}
        for a, x, y in [(180, 0, 50), (90, 50, 100), (270, 50, 0), (0, 100, 50)]
    ]
    ordered = _assign_serials(seats, circular=True)
    # R1-1 at the top (North), then clockwise East, South, West.
    assert [s["serial_code"] for s in ordered] == ["R1-1", "R1-2", "R1-3", "R1-4"]
    assert [s["angle_degrees"] for s in ordered] == [270, 0, 90, 180]


def test_background_fitted_to_input_centre_and_stage():
    import math
    # Oval bowl with a tall drawn centre: background must match the input
    # ellipse (tall), not a generic wide oval.
    img = np.full((1200, 1600, 3), 255, dtype=np.uint8)
    cv2.putText(img, "KOCHI ROUND STADIUM", (430, 80),
                cv2.FONT_HERSHEY_SIMPLEX, 1.6, (10, 30, 70), 5)
    cv2.ellipse(img, (800, 650), (210, 230), 0, 0, 360, (235, 242, 248), -1)
    cv2.ellipse(img, (800, 650), (210, 230), 0, 0, 360, (150, 170, 190), 3)
    for ring, count in enumerate([12, 16, 22]):
        r = 300 + ring * 95
        for j in range(count):
            a = 2 * math.pi * j / count - math.pi / 2 + (0.12 if ring % 2 else 0)
            x, y = int(800 + r * math.cos(a)), int(650 + r * math.sin(a))
            cv2.rectangle(img, (x - 27, y - 20), (x + 27, y + 20), (0, 115, 200), -1)
            cv2.rectangle(img, (x - 27, y - 20), (x + 27, y + 20), (20, 20, 20), 2)
    layout = recognise(img, "round_race_stadium.png")
    bg = layout["background"]
    assert layout["seat_count"] == 50
    assert bg["shape"] == "ellipse" and bg["label"] == "RACE TRACK"
    assert bg["source"] == "detected_structure_inner_fit"
    assert abs(bg["centre"][0] - 800) < 25 and abs(bg["centre"][1] - 650) < 25
    assert bg["ry"] > bg["rx"]  # tall centre as drawn, not inverted/generic
    assert abs(bg["rx"] - 210) < 35 and abs(bg["ry"] - 230) < 35
    assert layout["structures"][0] is bg or layout["structures"][0]["kind"] == "centre_background"

    # Rectangular theatre: stage rectangle fitted as drawn, above the rows.
    img = np.full((1000, 1600, 3), 255, dtype=np.uint8)
    cv2.putText(img, "GRAND THEATRE", (520, 80), cv2.FONT_HERSHEY_SIMPLEX, 1.8, (10, 30, 70), 5)
    cv2.rectangle(img, (400, 140), (1200, 240), (225, 232, 240), -1)
    cv2.rectangle(img, (400, 140), (1200, 240), (120, 140, 160), 3)
    for r in range(6):
        for c in range(12):
            if c == 6:
                continue
            x, y = 300 + c * 85, 360 + r * 95
            cv2.rectangle(img, (x, y), (x + 58, y + 50), (0, 115, 200), -1)
    layout = recognise(img, "grand_theatre.png")
    bg = layout["background"]
    assert layout["layout_geometry"] == "rows"
    assert bg["shape"] == "rect" and bg["label"] == "STAGE"
    assert bg["source"] == "detected_structure_fit"
    assert abs(bg["bbox"]["x"] - 400) < 30 and abs(bg["bbox"]["width"] - 800) < 60
    assert bg["bbox"]["y"] + bg["bbox"]["height"] < min(s["centre"][1] for s in layout["seats"])
