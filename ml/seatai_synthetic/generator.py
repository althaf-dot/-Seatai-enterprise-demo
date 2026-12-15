from __future__ import annotations

import hashlib
import io
import json
import math
import random
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

LAYOUTS = (
    "rectangular",
    "theatre_curved",
    "circular_arena",
    "football_stadium",
    "f1_grandstand",
    "multi_section",
    "irregular_arena",
)

PALETTES = [
    {
        "name": "light_multicolour",
        "background": (248, 250, 252),
        "ink": (15, 23, 42),
        "seats": [(220, 38, 38), (37, 99, 235), (5, 150, 105), (217, 119, 6), (124, 58, 237)],
        "stage": (15, 23, 42),
        "field": (22, 163, 74),
        "region": (226, 232, 240),
        "aisle": (255, 255, 255),
    },
    {
        "name": "dark",
        "background": (15, 23, 42),
        "ink": (241, 245, 249),
        "seats": [(248, 113, 113), (96, 165, 250), (52, 211, 153), (251, 191, 36)],
        "stage": (51, 65, 85),
        "field": (21, 128, 61),
        "region": (30, 41, 59),
        "aisle": (15, 23, 42),
    },
    {
        "name": "mono_blueprint",
        "background": (239, 246, 255),
        "ink": (30, 64, 175),
        "seats": [(59, 130, 246)],
        "stage": (191, 219, 254),
        "field": (187, 247, 208),
        "region": (219, 234, 254),
        "aisle": (255, 255, 255),
    },
    {
        "name": "black_white",
        "background": (255, 255, 255),
        "ink": (0, 0, 0),
        "seats": [(255, 255, 255), (209, 213, 219)],
        "stage": (229, 231, 235),
        "field": (243, 244, 246),
        "region": (249, 250, 251),
        "aisle": (255, 255, 255),
    },
]

FONT_CANDIDATES = [
    "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSerif.ttf",
]


def _font(size: int, bold: bool = False) -> ImageFont.ImageFont:
    candidates = list(FONT_CANDIDATES)
    if bold:
        candidates.reverse()
    for candidate in candidates:
        if Path(candidate).exists():
            return ImageFont.truetype(candidate, size=max(6, int(size)))
    return ImageFont.load_default()


def _rotate_point(point: tuple[float, float], centre: tuple[float, float], angle_deg: float) -> tuple[float, float]:
    angle = math.radians(angle_deg)
    x, y = point[0] - centre[0], point[1] - centre[1]
    return (
        centre[0] + x * math.cos(angle) - y * math.sin(angle),
        centre[1] + x * math.sin(angle) + y * math.cos(angle),
    )


def _seat_polygon(cx: float, cy: float, width: float, height: float, angle_deg: float) -> list[list[float]]:
    corners = [
        (cx - width / 2, cy - height / 2),
        (cx + width / 2, cy - height / 2),
        (cx + width / 2, cy + height / 2),
        (cx - width / 2, cy + height / 2),
    ]
    return [[round(x, 2), round(y, 2)] for x, y in (_rotate_point(p, (cx, cy), angle_deg) for p in corners)]


def _rect_polygon(x0: float, y0: float, x1: float, y1: float) -> list[list[float]]:
    return [[x0, y0], [x1, y0], [x1, y1], [x0, y1]]


@dataclass
class SeatSpec:
    cx: float
    cy: float
    angle: float
    row_id: str
    row_label: str
    section_id: str
    section_name: str
    label: str
    seat_class: str = "seat"


@dataclass
class RegionSpec:
    region_id: str
    region_class: str
    polygon: list[list[float]]
    name: str | None = None


@dataclass
class LayoutSpec:
    layout: str
    seats: list[SeatSpec] = field(default_factory=list)
    regions: list[RegionSpec] = field(default_factory=list)
    representation: str = "individual_seats"
    focal_label: str = "STAGE"


class SyntheticGenerator:
    def __init__(self, *, width: int = 1600, height: int = 1100):
        if width < 640 or height < 480:
            raise ValueError("Synthetic canvas must be at least 640×480")
        self.width = width
        self.height = height

    def generate(self, *, layout: str, seed: int) -> tuple[Image.Image, dict[str, Any]]:
        if layout not in LAYOUTS:
            raise ValueError(f"Unknown layout {layout!r}; expected one of {LAYOUTS}")
        rng = random.Random(seed)
        spec = getattr(self, f"_layout_{layout}")(rng)
        palette = rng.choice(PALETTES)
        style = {
            "palette": palette["name"],
            "symbol": rng.choice(["rounded_rect", "rect", "circle", "trapezoid", "outline"]),
            "label_mode": rng.choice(["inside", "inside", "beside", "none"]),
            "line_width": rng.choice([1, 1, 2]),
            "degradation": rng.choice(["clean", "clean", "blur", "noise", "jpeg", "low_contrast"]),
            "rotation_deg": rng.choice([0, 0, 0, -4, 3, 90, 180]),
        }
        image, annotation = self._render(spec, rng, palette, style, seed)
        if style["rotation_deg"]:
            image, annotation = self._rotate(image, annotation, style["rotation_deg"])
        image = self._degrade(image, rng, style["degradation"])
        annotation["synthetic"] = {
            "generator_version": "0.1.0",
            "seed": seed,
            "layout": layout,
            "style": style,
            "training_only": True,
            "not_for_validation_or_locked_test": True,
        }
        # Hash is filled by generate_dataset after encoding; keep a stable placeholder here.
        return image, annotation

    # ---------- layout builders ----------
    def _add_seat(
        self,
        spec: LayoutSpec,
        rng: random.Random,
        *,
        cx: float,
        cy: float,
        angle: float,
        row_label: str,
        seat_number: int,
        section_id: str,
        section_name: str,
    ) -> None:
        margin = 55
        if not (margin <= cx <= self.width - margin and margin <= cy <= self.height - 95):
            return
        roll = rng.random()
        seat_class = "accessible_seat" if roll < 0.012 else "restricted_seat" if roll < 0.025 else "seat"
        spec.seats.append(
            SeatSpec(
                cx=cx,
                cy=cy,
                angle=angle,
                row_id=f"row_{section_id}_{row_label}",
                row_label=row_label,
                section_id=section_id,
                section_name=section_name,
                label=f"{row_label}{seat_number}",
                seat_class=seat_class,
            )
        )

    def _layout_rectangular(self, rng: random.Random) -> LayoutSpec:
        spec = LayoutSpec("rectangular", focal_label="STAGE")
        w, h = self.width, self.height
        spec.regions.append(RegionSpec("region_stage", "stage", _rect_polygon(w * 0.32, 70, w * 0.68, 145), "Stage"))
        sections = [("section_left", "Left", 0.08, 0.43), ("section_right", "Right", 0.57, 0.92)]
        rows = rng.randint(9, 14)
        for section_id, name, x_start, x_end in sections:
            spec.regions.append(
                RegionSpec(section_id, "section_block", _rect_polygon(w * x_start, 190, w * x_end, h - 130), name)
            )
            cols = rng.randint(10, 15)
            for row in range(rows):
                row_label = chr(ord("A") + row) if row < 26 else f"R{row + 1}"
                y = 235 + row * ((h - 390) / max(1, rows - 1))
                for col in range(cols):
                    x = w * x_start + 45 + col * ((w * (x_end - x_start) - 90) / max(1, cols - 1))
                    self._add_seat(spec, rng, cx=x, cy=y, angle=0, row_label=row_label, seat_number=col + 1, section_id=section_id, section_name=name)
        spec.regions.append(RegionSpec("region_aisle_centre", "aisle_walkway", _rect_polygon(w * 0.465, 185, w * 0.535, h - 125), "Aisle"))
        return spec

    def _layout_theatre_curved(self, rng: random.Random) -> LayoutSpec:
        spec = LayoutSpec("theatre_curved", focal_label="STAGE")
        w, h = self.width, self.height
        focal = (w / 2, 80)
        spec.regions.append(RegionSpec("region_stage", "stage", _rect_polygon(w * 0.34, 55, w * 0.66, 140), "Stage"))
        rows = rng.randint(10, 15)
        for row in range(rows):
            radius = 300 + row * 52
            row_label = chr(ord("A") + row)
            count = int(14 + row * 1.55)
            for index in range(count):
                fraction = index / max(1, count - 1)
                angle_deg = 35 + fraction * 110  # measured from focal, opening downward
                angle = math.radians(angle_deg)
                x = focal[0] + radius * math.cos(angle)
                y = focal[1] + radius * math.sin(angle)
                if index % max(6, count // 3) == 0 and index not in {0, count - 1}:
                    continue  # aisle gaps
                section = "section_left" if fraction < 0.34 else "section_centre" if fraction < 0.67 else "section_right"
                name = {"section_left": "Left", "section_centre": "Centre", "section_right": "Right"}[section]
                self._add_seat(spec, rng, cx=x, cy=y, angle=angle_deg - 90, row_label=row_label, seat_number=index + 1, section_id=section, section_name=name)
        for section_id, name, x0, x1 in [
            ("section_left", "Left", 0.05, 0.34),
            ("section_centre", "Centre", 0.36, 0.64),
            ("section_right", "Right", 0.66, 0.95),
        ]:
            spec.regions.append(RegionSpec(section_id, "section_block", _rect_polygon(w * x0, 250, w * x1, h - 120), name))
        return spec

    def _layout_circular_arena(self, rng: random.Random) -> LayoutSpec:
        spec = LayoutSpec("circular_arena", focal_label="ARENA")
        w, h = self.width, self.height
        centre = (w / 2, h / 2 - 20)
        arena_rx, arena_ry = w * 0.16, h * 0.17
        arena_poly = [
            [centre[0] + arena_rx * math.cos(math.radians(a)), centre[1] + arena_ry * math.sin(math.radians(a))]
            for a in range(0, 360, 12)
        ]
        spec.regions.append(RegionSpec("region_arena", "arena_floor", arena_poly, "Arena"))
        rings = rng.randint(6, 9)
        for ring in range(rings):
            rx = arena_rx + 70 + ring * 52
            ry = arena_ry + 55 + ring * 42
            count = int(42 + ring * 9)
            row_label = chr(ord("A") + ring)
            for index in range(count):
                angle_deg = index * 360 / count
                if int(angle_deg) % 90 < 7:
                    continue  # radial aisles
                angle = math.radians(angle_deg)
                x = centre[0] + rx * math.cos(angle)
                y = centre[1] + ry * math.sin(angle)
                quadrant = int(angle_deg // 90) % 4
                section_id = f"section_{['east','south','west','north'][quadrant]}"
                name = ["East", "South", "West", "North"][quadrant]
                self._add_seat(spec, rng, cx=x, cy=y, angle=angle_deg + 90, row_label=row_label, seat_number=index + 1, section_id=section_id, section_name=name)
        return spec

    def _layout_football_stadium(self, rng: random.Random) -> LayoutSpec:
        spec = LayoutSpec("football_stadium", focal_label="PITCH")
        w, h = self.width, self.height
        pitch = (w * 0.30, h * 0.30, w * 0.70, h * 0.68)
        spec.regions.append(RegionSpec("region_pitch", "field_pitch_court", _rect_polygon(*pitch), "Pitch"))
        rows = rng.randint(5, 8)
        # North and south stands
        for side, section_id, name in [(0, "section_north", "North Stand"), (1, "section_south", "South Stand")]:
            for row in range(rows):
                y = pitch[1] - 55 - row * 42 if side == 0 else pitch[3] + 55 + row * 42
                cols = rng.randint(24, 34)
                for col in range(cols):
                    if col in {cols // 3, 2 * cols // 3}:
                        continue
                    x = w * 0.16 + col * ((w * 0.68) / max(1, cols - 1))
                    self._add_seat(spec, rng, cx=x, cy=y, angle=0, row_label=str(row + 1), seat_number=col + 1, section_id=section_id, section_name=name)
        # East and west stands
        for side, section_id, name in [(0, "section_west", "West Stand"), (1, "section_east", "East Stand")]:
            for row in range(rows):
                x = pitch[0] - 60 - row * 42 if side == 0 else pitch[2] + 60 + row * 42
                count = rng.randint(13, 18)
                for index in range(count):
                    y = h * 0.24 + index * ((h * 0.50) / max(1, count - 1))
                    self._add_seat(spec, rng, cx=x, cy=y, angle=90, row_label=str(row + 1), seat_number=index + 1, section_id=section_id, section_name=name)
        for section_id, name, box in [
            ("section_north", "North Stand", (w * 0.18, 55, w * 0.82, pitch[1] - 25)),
            ("section_south", "South Stand", (w * 0.18, pitch[3] + 25, w * 0.82, h - 115)),
            ("section_west", "West Stand", (55, h * 0.28, pitch[0] - 25, h * 0.72)),
            ("section_east", "East Stand", (pitch[2] + 25, h * 0.28, w - 55, h * 0.72)),
        ]:
            spec.regions.append(RegionSpec(section_id, "section_block", _rect_polygon(*box), name))
        return spec

    def _layout_f1_grandstand(self, rng: random.Random) -> LayoutSpec:
        spec = LayoutSpec("f1_grandstand", focal_label="TRACK")
        w, h = self.width, self.height
        # Curved track band.
        track_outer = []
        track_inner = []
        for index in range(41):
            fraction = index / 40
            x = w * (0.06 + fraction * 0.88)
            y = h * (0.62 - 0.28 * math.sin(fraction * math.pi))
            track_outer.append([x, y - 55])
            track_inner.append([x, y + 55])
        spec.regions.append(RegionSpec("region_track", "track_circuit", track_outer + list(reversed(track_inner)), "Track"))

        block_only = rng.random() < 0.45
        bands = rng.randint(4, 6)
        segments = [(0.05, 0.34, "Grandstand A"), (0.38, 0.66, "Grandstand B"), (0.70, 0.95, "Grandstand C")]
        for segment_index, (start, end, name) in enumerate(segments):
            section_id = f"section_grandstand_{segment_index + 1}"
            for band in range(bands):
                points = []
                steps = 24
                for step in range(steps + 1):
                    fraction = start + (end - start) * step / steps
                    x = w * fraction
                    track_y = h * (0.62 - 0.28 * math.sin(fraction * math.pi))
                    y = track_y - 115 - band * 44
                    points.append((x, y))
                if block_only:
                    polygon = [[x, y - 18] for x, y in points] + [[x, y + 18] for x, y in reversed(points)]
                    spec.regions.append(
                        RegionSpec(f"block_{segment_index + 1}_{band + 1}", "section_block", polygon, f"{name} Row {band + 1}")
                    )
                else:
                    count = rng.randint(12, 18)
                    for index in range(count):
                        fraction = start + (end - start) * index / max(1, count - 1)
                        x = w * fraction
                        track_y = h * (0.62 - 0.28 * math.sin(fraction * math.pi))
                        y = track_y - 115 - band * 44
                        slope = -0.28 * math.pi * math.cos(fraction * math.pi)
                        angle = math.degrees(math.atan2(slope * h / w, 1))
                        self._add_seat(spec, rng, cx=x, cy=y, angle=angle, row_label=chr(ord("A") + band), seat_number=index + 1, section_id=section_id, section_name=name)
            if not block_only:
                spec.regions.append(
                    RegionSpec(section_id, "section_block", _rect_polygon(w * start, 90, w * end, h * 0.52), name)
                )
        if block_only:
            spec.representation = "rows_or_blocks"
            spec.seats = []
        return spec

    def _layout_multi_section(self, rng: random.Random) -> LayoutSpec:
        spec = LayoutSpec("multi_section", focal_label="STAGE")
        w, h = self.width, self.height
        spec.regions.append(RegionSpec("region_stage", "stage", _rect_polygon(w * 0.38, 60, w * 0.62, 135), "Stage"))
        sections = [
            ("section_101", "101", 0.06, 0.30, 0.22, 0.52, -8),
            ("section_102", "102", 0.35, 0.65, 0.22, 0.52, 0),
            ("section_103", "103", 0.70, 0.94, 0.22, 0.52, 8),
            ("section_201", "201", 0.12, 0.42, 0.60, 0.86, -4),
            ("section_202", "202", 0.58, 0.88, 0.60, 0.86, 4),
        ]
        for section_id, name, x0, x1, y0, y1, angle in sections:
            spec.regions.append(RegionSpec(section_id, "section_block", _rect_polygon(w * x0, h * y0, w * x1, h * y1), name))
            rows = rng.randint(5, 8)
            cols = rng.randint(8, 13)
            centre = (w * (x0 + x1) / 2, h * (y0 + y1) / 2)
            for row in range(rows):
                for col in range(cols):
                    x = w * x0 + 42 + col * ((w * (x1 - x0) - 84) / max(1, cols - 1))
                    y = h * y0 + 45 + row * ((h * (y1 - y0) - 90) / max(1, rows - 1))
                    x, y = _rotate_point((x, y), centre, angle)
                    self._add_seat(spec, rng, cx=x, cy=y, angle=angle, row_label=chr(ord("A") + row), seat_number=col + 1, section_id=section_id, section_name=name)
        return spec

    def _layout_irregular_arena(self, rng: random.Random) -> LayoutSpec:
        spec = LayoutSpec("irregular_arena", focal_label="ARENA")
        w, h = self.width, self.height
        centre = (w * 0.52, h * 0.50)
        floor_poly = []
        for angle_deg in range(0, 360, 15):
            angle = math.radians(angle_deg)
            radius_scale = 1 + 0.16 * math.sin(angle * 3 + 0.7)
            floor_poly.append([
                centre[0] + w * 0.17 * radius_scale * math.cos(angle),
                centre[1] + h * 0.18 * radius_scale * math.sin(angle),
            ])
        spec.regions.append(RegionSpec("region_arena", "arena_floor", floor_poly, "Arena"))
        rows = rng.randint(7, 10)
        for row in range(rows):
            count = int(38 + row * 7)
            for index in range(count):
                angle_deg = index * 360 / count
                if 118 < angle_deg < 140 or 292 < angle_deg < 308:
                    continue  # entrances / aisles
                angle = math.radians(angle_deg)
                irregular = 1 + 0.10 * math.sin(angle * 2 + row * 0.35)
                rx = (w * 0.24 + row * 46) * irregular
                ry = (h * 0.26 + row * 38) * (2 - irregular)
                x = centre[0] + rx * math.cos(angle)
                y = centre[1] + ry * math.sin(angle)
                section = "section_vip" if row < 2 and 300 < angle_deg < 420 else f"section_{int(angle_deg // 60) + 1}"
                name = "VIP" if section == "section_vip" else str(100 + int(angle_deg // 60) + 1)
                self._add_seat(spec, rng, cx=x, cy=y, angle=angle_deg + 90, row_label=chr(ord("A") + row), seat_number=index + 1, section_id=section, section_name=name)
        spec.regions.append(RegionSpec("section_vip", "vip_area", _rect_polygon(w * 0.68, h * 0.18, w * 0.94, h * 0.38), "VIP"))
        return spec

    # ---------- rendering ----------
    def _render(
        self,
        spec: LayoutSpec,
        rng: random.Random,
        palette: dict[str, Any],
        style: dict[str, Any],
        seed: int,
    ) -> tuple[Image.Image, dict[str, Any]]:
        w, h = self.width, self.height
        image = Image.new("RGB", (w, h), palette["background"])
        draw = ImageDraw.Draw(image, "RGBA")
        ink = palette["ink"]

        # Title block and legend are hard negatives.
        title_box = (45, 28, w * 0.30, 78)
        draw.rounded_rectangle(title_box, radius=8, outline=ink, width=2)
        draw.text((62, 42), f"SYNTHETIC {spec.layout.replace('_', ' ').upper()}", font=_font(20, True), fill=ink)

        region_annotations = []
        for region in spec.regions:
            region.polygon = [
                [min(max(float(x), 0.0), float(w)), min(max(float(y), 0.0), float(h))]
                for x, y in region.polygon
            ]
            fill = palette["region"]
            if region.region_class in {"stage", "arena_floor"}:
                fill = palette["stage"]
            elif region.region_class in {"field_pitch_court", "track_circuit"}:
                fill = palette["field"] if region.region_class == "field_pitch_court" else (55, 65, 81)
            elif region.region_class == "aisle_walkway":
                fill = palette["aisle"]
            elif region.region_class == "vip_area":
                fill = (250, 204, 21)
            draw.polygon([tuple(point) for point in region.polygon], fill=fill + (105,), outline=ink, width=2)
            region_annotations.append(
                {
                    "region_id": region.region_id,
                    "class": region.region_class,
                    "polygon": [[round(float(x), 2), round(float(y), 2)] for x, y in region.polygon],
                    "name": region.name,
                    "name_status": "legible" if region.name else "absent",
                }
            )
            if region.name and region.region_class in {"stage", "field_pitch_court", "track_circuit", "arena_floor"}:
                xs = [p[0] for p in region.polygon]
                ys = [p[1] for p in region.polygon]
                draw.text(((min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2), region.name.upper(), font=_font(24, True), fill=(255, 255, 255), anchor="mm")

        seat_size = rng.uniform(20, 30) if spec.layout in {"theatre_curved", "f1_grandstand", "circular_arena", "irregular_arena"} else rng.uniform(24, 36)
        seat_w = seat_size
        seat_h = seat_size * rng.uniform(0.78, 0.95)
        section_colours: dict[str, tuple[int, int, int]] = {}
        seats = []
        texts = []
        label_font_size = max(8, int(seat_size * 0.34))

        for index, seat in enumerate(spec.seats, start=1):
            if seat.section_id not in section_colours:
                section_colours[seat.section_id] = palette["seats"][len(section_colours) % len(palette["seats"])]
            colour = section_colours[seat.section_id]
            if seat.seat_class == "accessible_seat":
                colour = (37, 99, 235)
            elif seat.seat_class == "restricted_seat":
                colour = (107, 114, 128)
            polygon = _seat_polygon(seat.cx, seat.cy, seat_w, seat_h, seat.angle)
            self._draw_seat(draw, seat, polygon, colour, ink, style)
            label_value = seat.label if style["label_mode"] != "none" else None
            label_status = "legible" if label_value else "absent"
            seats.append(
                {
                    "seat_id": f"seat_{index:06d}",
                    "class": seat.seat_class,
                    "polygon": polygon,
                    "orientation_deg": round(seat.angle, 2),
                    "label": {"value": label_value, "status": label_status},
                    "row_id": seat.row_id,
                    "row_label": seat.row_label,
                    "section_id": seat.section_id,
                    "section_name": seat.section_name,
                    "visibility": "clear",
                    "notes": "Synthetic ground truth; training only.",
                }
            )
            if label_value:
                if style["label_mode"] == "inside":
                    text_centre = (seat.cx, seat.cy)
                else:
                    offset = _rotate_point((seat.cx, seat.cy - seat_h * 0.78), (seat.cx, seat.cy), seat.angle)
                    text_centre = offset
                text_box = draw.textbbox((0, 0), label_value, font=_font(label_font_size, True))
                tw, th = text_box[2] - text_box[0], text_box[3] - text_box[1]
                text_polygon = _rect_polygon(
                    text_centre[0] - tw / 2, text_centre[1] - th / 2,
                    text_centre[0] + tw / 2, text_centre[1] + th / 2,
                )
                luminance = 0.2126 * colour[0] + 0.7152 * colour[1] + 0.0722 * colour[2]
                label_colour = (255, 255, 255) if style["label_mode"] == "inside" and luminance < 150 else ink
                draw.text(text_centre, label_value, font=_font(label_font_size, True), fill=label_colour, anchor="mm")
                texts.append(
                    {
                        "text_id": f"text_{len(texts) + 1:06d}",
                        "polygon": text_polygon,
                        "transcription": label_value,
                        "role": "seat_label",
                        "legibility": "legible",
                        "language": "en",
                        "linked_seat_id": f"seat_{index:06d}",
                        "linked_row_id": seat.row_id,
                        "linked_section_id": seat.section_id,
                    }
                )

        # Section labels and legend.
        seen_sections: set[str] = set()
        for seat in spec.seats:
            if seat.section_id in seen_sections:
                continue
            seen_sections.add(seat.section_id)
            section_seats = [item for item in spec.seats if item.section_id == seat.section_id]
            x = sorted(item.cx for item in section_seats)[len(section_seats) // 2]
            y = max(92, min(item.cy for item in section_seats) - 34)
            draw.text((x, y), seat.section_name.upper(), font=_font(17, True), fill=ink, anchor="mm")
            texts.append(
                {
                    "text_id": f"text_{len(texts) + 1:06d}",
                    "polygon": _rect_polygon(x - 55, y - 12, x + 55, y + 12),
                    "transcription": seat.section_name.upper(),
                    "role": "section_label",
                    "legibility": "legible",
                    "language": "en",
                    "linked_seat_id": None,
                    "linked_row_id": None,
                    "linked_section_id": seat.section_id,
                }
            )

        legend_box = (w - 285, h - 118, w - 45, h - 28)
        draw.rounded_rectangle(legend_box, radius=8, fill=palette["background"], outline=ink, width=2)
        draw.text((legend_box[0] + 16, legend_box[1] + 12), "LEGEND", font=_font(16, True), fill=ink)
        region_annotations.append(
            {
                "region_id": "region_legend",
                "class": "legend",
                "polygon": _rect_polygon(*legend_box),
                "name": "Legend",
                "name_status": "legible",
            }
        )
        region_annotations.append(
            {
                "region_id": "region_title",
                "class": "title_block",
                "polygon": _rect_polygon(*title_box),
                "name": "Title",
                "name_status": "legible",
            }
        )
        for legend_index, (label, colour) in enumerate(
            [("Seat", palette["seats"][0]), ("Accessible", (37, 99, 235)), ("Restricted", (107, 114, 128))]
        ):
            cx = legend_box[0] + 38 + legend_index * 78
            cy = legend_box[1] + 58
            polygon = _seat_polygon(cx, cy, 30, 26, 0)
            draw.polygon([tuple(p) for p in polygon], fill=colour, outline=ink, width=2)
            draw.text((cx, cy + 25), label, font=_font(11), fill=ink, anchor="mm")
            seats.append(
                {
                    "seat_id": f"legend_symbol_{legend_index + 1:03d}",
                    "class": "legend_symbol",
                    "polygon": polygon,
                    "orientation_deg": 0,
                    "label": {"value": None, "status": "absent"},
                    "row_id": None,
                    "row_label": None,
                    "section_id": None,
                    "section_name": None,
                    "visibility": "clear",
                    "notes": "Hard negative in legend; never export as a seat.",
                }
            )

        plan_id = f"synthetic_{spec.layout}_{seed:06d}"
        annotation = {
            "schema_version": "1.0",
            "plan_id": plan_id,
            "source": {
                "filename": f"{plan_id}.png",
                "sha256": "0" * 64,
                "kind": "png",
                "page_number": 1,
                "width": w,
                "height": h,
                "coordinate_space": "source_pixels_top_left",
                "rights_status": "owned",
                "provenance": "Generated by SeatAI synthetic generator; training/augmentation only.",
                "venue_group_id": f"synthetic_{spec.layout}",
                "template_group_id": f"synthetic_{spec.layout}_{style['palette']}",
            },
            "tags": {
                "layout_families": [spec.layout],
                "input_type": "png",
                "representation_level": spec.representation,
                "quality": ["synthetic", style["degradation"]],
                "languages": ["en"],
            },
            "split": "train",
            "annotation": {
                "guide_version": "1.0",
                "status": "reviewed",
                "annotator_id": "synthetic_generator",
                "reviewer_id": "synthetic_generator",
            },
            "seats": seats,
            "regions": region_annotations,
            "texts": texts,
        }
        return image, annotation

    def _draw_seat(self, draw: ImageDraw.ImageDraw, seat: SeatSpec, polygon, colour, ink, style) -> None:
        symbol = style["symbol"]
        points = [tuple(point) for point in polygon]
        if symbol == "circle":
            xs = [p[0] for p in points]
            ys = [p[1] for p in points]
            draw.ellipse([min(xs), min(ys), max(xs), max(ys)], fill=colour, outline=ink, width=style["line_width"])
        elif symbol == "trapezoid":
            # Narrow the top edge in seat-local coordinates.
            top_left, top_right, bottom_right, bottom_left = points
            top_left = (top_left[0] + (top_right[0] - top_left[0]) * 0.18, top_left[1] + (top_right[1] - top_left[1]) * 0.18)
            top_right = (top_right[0] - (top_right[0] - points[0][0]) * 0.18, top_right[1] - (top_right[1] - points[0][1]) * 0.18)
            draw.polygon([top_left, top_right, bottom_right, bottom_left], fill=colour, outline=ink, width=style["line_width"])
        elif symbol == "outline":
            draw.polygon(points, outline=colour, width=max(2, style["line_width"] + 1))
        else:
            draw.polygon(points, fill=colour, outline=ink, width=style["line_width"])
        if seat.seat_class == "restricted_seat":
            draw.line([points[0], points[2]], fill=(220, 38, 38), width=2)
            draw.line([points[1], points[3]], fill=(220, 38, 38), width=2)
        elif seat.seat_class == "accessible_seat":
            draw.ellipse([seat.cx - 5, seat.cy - 5, seat.cx + 5, seat.cy + 5], fill=(255, 255, 255))

    def _rotate(self, image: Image.Image, annotation: dict[str, Any], angle_deg: float) -> tuple[Image.Image, dict[str, Any]]:
        # PIL rotates counter-clockwise; annotation transform uses the same convention.
        rotated = image.rotate(angle_deg, expand=True, fillcolor=image.getpixel((0, 0)))
        old_w, old_h = image.size
        new_w, new_h = rotated.size
        old_centre = (old_w / 2, old_h / 2)
        new_centre = (new_w / 2, new_h / 2)

        def transform(point):
            # Convert to mathematical y-up, rotate CCW, convert back.
            x = point[0] - old_centre[0]
            y = old_centre[1] - point[1]
            angle = math.radians(angle_deg)
            rx = x * math.cos(angle) - y * math.sin(angle)
            ry = x * math.sin(angle) + y * math.cos(angle)
            return [round(new_centre[0] + rx, 2), round(new_centre[1] - ry, 2)]

        for collection in ("seats", "regions", "texts"):
            for item in annotation[collection]:
                item["polygon"] = [transform(point) for point in item["polygon"]]
        for seat in annotation["seats"]:
            if seat.get("orientation_deg") is not None:
                seat["orientation_deg"] = round(seat["orientation_deg"] - angle_deg, 2)
        annotation["source"]["width"] = new_w
        annotation["source"]["height"] = new_h
        return rotated, annotation

    def _degrade(self, image: Image.Image, rng: random.Random, degradation: str) -> Image.Image:
        if degradation == "blur":
            return image.filter(ImageFilter.GaussianBlur(radius=rng.uniform(0.7, 1.6)))
        if degradation == "noise":
            array = np.asarray(image).astype(np.int16)
            noise = np.random.default_rng(rng.randint(0, 2**31 - 1)).normal(0, 9, array.shape)
            return Image.fromarray(np.clip(array + noise, 0, 255).astype(np.uint8))
        if degradation == "jpeg":
            buffer = io.BytesIO()
            image.save(buffer, format="JPEG", quality=rng.randint(38, 68))
            buffer.seek(0)
            return Image.open(buffer).convert("RGB").copy()
        if degradation == "low_contrast":
            array = np.asarray(image).astype(np.float32)
            mean = array.mean(axis=(0, 1), keepdims=True)
            return Image.fromarray(np.clip(mean + (array - mean) * 0.55, 0, 255).astype(np.uint8))
        return image


def generate_dataset(
    output_dir: Path,
    *,
    count: int,
    seed: int = 42,
    layouts: list[str] | None = None,
    width: int = 1600,
    height: int = 1100,
) -> dict[str, Any]:
    if count <= 0:
        raise ValueError("count must be positive")
    layouts = layouts or list(LAYOUTS)
    unknown = set(layouts) - set(LAYOUTS)
    if unknown:
        raise ValueError(f"Unknown layouts: {sorted(unknown)}")
    output_dir = Path(output_dir)
    images_dir = output_dir / "images"
    annotations_dir = output_dir / "annotations"
    images_dir.mkdir(parents=True, exist_ok=True)
    annotations_dir.mkdir(parents=True, exist_ok=True)

    generator = SyntheticGenerator(width=width, height=height)
    manifest_rows = []
    total_seats = 0
    for index in range(count):
        layout = layouts[index % len(layouts)]
        item_seed = seed + index
        image, annotation = generator.generate(layout=layout, seed=item_seed)
        image_path = images_dir / f"{annotation['plan_id']}.png"
        image.save(image_path, format="PNG", optimize=True)
        digest = hashlib.sha256(image_path.read_bytes()).hexdigest()
        annotation["source"]["sha256"] = digest
        annotation_path = annotations_dir / f"{annotation['plan_id']}.json"
        annotation_path.write_text(json.dumps(annotation, indent=2) + "\n", encoding="utf-8")
        individual = sum(
            1 for seat in annotation["seats"] if seat["class"] in {"seat", "accessible_seat", "restricted_seat"}
        )
        total_seats += individual
        manifest_rows.append(
            {
                "plan_id": annotation["plan_id"],
                "layout": layout,
                "seed": item_seed,
                "split": "train",
                "synthetic": True,
                "image_path": str(image_path.relative_to(output_dir)),
                "annotation_path": str(annotation_path.relative_to(output_dir)),
                "sha256": digest,
                "individual_seats": individual,
                "regions": len(annotation["regions"]),
                "texts": len(annotation["texts"]),
                "representation_level": annotation["tags"]["representation_level"],
            }
        )

    manifest_path = output_dir / "manifest.jsonl"
    manifest_path.write_text(
        "".join(json.dumps(row, sort_keys=True) + "\n" for row in manifest_rows),
        encoding="utf-8",
    )
    summary = {
        "output_dir": str(output_dir),
        "count": count,
        "seed": seed,
        "layouts": layouts,
        "individual_seats": total_seats,
        "manifest": str(manifest_path),
        "training_only": True,
        "not_for_validation_or_locked_test": True,
    }
    (output_dir / "summary.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    return summary
