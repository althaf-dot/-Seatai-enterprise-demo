from __future__ import annotations

import math
import re
from collections import Counter, defaultdict
from typing import Any

import cv2
import numpy as np

from .heading_ocr import extract_heading_ocr


def _round(value: float, digits: int = 3) -> float:
    return round(float(value), digits)


def _iou(a: dict[str, Any], b: dict[str, Any]) -> float:
    ax, ay, aw, ah = a["x"], a["y"], a["w"], a["h"]
    bx, by, bw, bh = b["x"], b["y"], b["w"], b["h"]
    ix = max(0.0, min(ax + aw, bx + bw) - max(ax, bx))
    iy = max(0.0, min(ay + ah, by + bh) - max(ay, by))
    inter = ix * iy
    union = aw * ah + bw * bh - inter
    return inter / union if union else 0.0


def _raw_candidates(rgb: np.ndarray, *, screenshot_enhancement: bool = False) -> list[dict[str, Any]]:
    height, width = rgb.shape[:2]
    gray = cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY)
    hsv = cv2.cvtColor(rgb, cv2.COLOR_RGB2HSV)
    border = np.concatenate([rgb[0], rgb[-1], rgb[:, 0], rgb[:, -1]]).astype(float)
    background = np.median(border, axis=0)
    distance = np.sqrt(((rgb.astype(float) - background) ** 2).sum(axis=2)).astype(np.float32)

    masks: dict[str, np.ndarray] = {}
    for threshold in (24, 42, 68):
        masks[f"background_distance_{threshold}"] = (distance > threshold).astype(np.uint8) * 255
    masks["saturation"] = cv2.inRange(hsv, np.array([0, 52, 32]), np.array([179, 255, 255]))
    blurred = cv2.GaussianBlur(gray, (3, 3), 0)
    border_gray = np.concatenate([gray[0], gray[-1], gray[:, 0], gray[:, -1]])
    dark_background = float(np.median(border_gray)) < 128
    masks["adaptive"] = cv2.adaptiveThreshold(
        blurred,
        255,
        cv2.ADAPTIVE_THRESH_GAUSSIAN_C,
        cv2.THRESH_BINARY if dark_background else cv2.THRESH_BINARY_INV,
        31,
        9,
    )
    masks["edges_closed"] = cv2.morphologyEx(
        cv2.Canny(gray, 48, 145), cv2.MORPH_CLOSE, np.ones((3, 3), np.uint8)
    )
    if screenshot_enhancement:
        # Screenshot/JPEG enhancement: CLAHE + unsharp masking helps pale
        # seat outlines.  It is a fallback only: on clean/dark plans these
        # masks explode into thousands of texture fragments, so they must
        # never run when the standard masks already found the seats.
        clahe = cv2.createCLAHE(clipLimit=2.4, tileGridSize=(8, 8)).apply(gray)
        unsharp = cv2.addWeighted(clahe, 1.65, cv2.GaussianBlur(clahe, (0, 0), 2.2), -0.65, 0)
        masks["screenshot_adaptive"] = cv2.adaptiveThreshold(
            cv2.GaussianBlur(unsharp, (3, 3), 0), 255,
            cv2.ADAPTIVE_THRESH_GAUSSIAN_C,
            cv2.THRESH_BINARY if dark_background else cv2.THRESH_BINARY_INV, 25, 7,
        )
        _, otsu = cv2.threshold(unsharp, 0, 255, (cv2.THRESH_BINARY if dark_background else cv2.THRESH_BINARY_INV) + cv2.THRESH_OTSU)
        masks["screenshot_otsu"] = otsu

    # Seat symbols are normally repeated and much smaller than the page.  The
    # bounds are relative so the same code works for a phone photo and a
    # high-resolution PDF render.
    min_dim = max(6, int(min(width, height) * 0.006))
    max_dim = max(34, int(min(width, height) * 0.075))
    candidates: list[dict[str, Any]] = []
    for method, mask in masks.items():
        contours, _ = cv2.findContours(mask, cv2.RETR_TREE, cv2.CHAIN_APPROX_SIMPLE)
        for contour in contours:
            x, y, w, h = cv2.boundingRect(contour)
            if not (min_dim <= w <= max_dim and min_dim <= h <= max_dim):
                continue
            aspect = w / max(1, h)
            if not (0.38 <= aspect <= 2.65):
                continue
            area = float(cv2.contourArea(contour))
            fill = area / max(1, w * h)
            if fill < 0.16:
                continue
            approx = cv2.approxPolyDP(contour, 0.018 * cv2.arcLength(contour, True), True)
            polygon = [[int(p[0][0]), int(p[0][1])] for p in approx[:40]]
            if len(polygon) < 3:
                polygon = [[x, y], [x + w, y], [x + w, y + h], [x, y + h]]
            candidates.append(
                {
                    "x": float(x),
                    "y": float(y),
                    "w": float(w),
                    "h": float(h),
                    "cx": x + w / 2,
                    "cy": y + h / 2,
                    "area": area,
                    "fill": fill,
                    "aspect": aspect,
                    "method": method,
                    "polygon": polygon,
                }
            )
    return candidates


def _dedupe_and_filter(candidates: list[dict[str, Any]]) -> list[dict[str, Any]]:
    # Prefer larger outer seat symbols over letters/fragments inside them.
    ordered = sorted(candidates, key=lambda c: (c["w"] * c["h"], c["fill"]), reverse=True)
    kept: list[dict[str, Any]] = []
    for candidate in ordered:
        duplicate = False
        for other in kept:
            centre_distance = math.hypot(candidate["cx"] - other["cx"], candidate["cy"] - other["cy"])
            if centre_distance < max(4.0, min(candidate["w"], other["w"]) * 0.42) and _iou(candidate, other) > 0.18:
                duplicate = True
                break
            # A label or inner detail whose centre lies inside a larger seat.
            if (
                other["x"] <= candidate["cx"] <= other["x"] + other["w"]
                and other["y"] <= candidate["cy"] <= other["y"] + other["h"]
                and candidate["w"] * candidate["h"] < other["w"] * other["h"] * 0.72
            ):
                duplicate = True
                break
        if not duplicate:
            kept.append(candidate)
        if len(kept) >= 30000:
            break
    return kept


def _score_candidates(candidates: list[dict[str, Any]]) -> list[dict[str, Any]]:
    if not candidates:
        return []
    # Repeated-size support.
    clusters: Counter[tuple[int, int]] = Counter()
    for c in candidates:
        clusters[(round(math.log2(max(1, c["w"])) * 2), round(math.log2(max(1, c["h"])) * 2))] += 1
    max_cluster = max(clusters.values())

    median_w = float(np.median([c["w"] for c in candidates]))
    median_h = float(np.median([c["h"] for c in candidates]))
    cell = max(24.0, max(median_w, median_h) * 3.2)
    buckets: dict[tuple[int, int], list[dict[str, Any]]] = defaultdict(list)
    for c in candidates:
        buckets[(int(c["cx"] // cell), int(c["cy"] // cell))].append(c)

    for c in candidates:
        key = (round(math.log2(max(1, c["w"])) * 2), round(math.log2(max(1, c["h"])) * 2))
        cluster_support = clusters[key] / max_cluster
        neighbours = 0
        bx, by = int(c["cx"] // cell), int(c["cy"] // cell)
        radius = max(c["w"], c["h"]) * 3.4
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                for other in buckets.get((bx + dx, by + dy), []):
                    if other is c:
                        continue
                    if math.hypot(c["cx"] - other["cx"], c["cy"] - other["cy"]) <= radius:
                        neighbours += 1
        neighbour_support = min(1.0, neighbours / 8)
        aspect_score = max(0.0, 1.0 - abs(math.log(max(c["aspect"], 0.01))) / math.log(2.8))
        fill_score = min(1.0, c["fill"] / 0.72)
        c["neighbours"] = neighbours
        c["cluster_support"] = cluster_support
        c["score"] = (
            0.34 * cluster_support
            + 0.34 * neighbour_support
            + 0.17 * aspect_score
            + 0.15 * fill_score
        )

    # Dominant outer-symbol size.  This removes most text fragments while
    # retaining accessible/VIP symbols that may differ somewhat.
    strong = [c for c in candidates if c["score"] >= 0.48 and c["neighbours"] >= 2]
    pool = strong or candidates
    dominant_w = float(np.median([c["w"] for c in pool]))
    dominant_h = float(np.median([c["h"] for c in pool]))
    filtered = []
    for c in candidates:
        size_ratio = math.sqrt((c["w"] * c["h"]) / max(1.0, dominant_w * dominant_h))
        if c["score"] < 0.42:
            continue
        if not (0.52 <= size_ratio <= 1.95) and c["score"] < 0.72:
            continue
        if c["neighbours"] == 0 and len(candidates) > 12:
            continue
        # Letters/digits are usually smaller than the repeated seat symbol,
        # narrower or wider, and less filled than a seat glyph.  Reject
        # that combination so heading/label letters are not counted as
        # seats, while keeping genuine smaller accessible/VIP symbols
        # that still look like filled seat shapes.
        letter_like = (
            size_ratio < 0.82
            and c["cluster_support"] < 0.40
            and c["fill"] < 0.86
            and (c["fill"] < 0.72 or c["aspect"] < 0.9 or c["aspect"] > 1.25)
        )
        if letter_like:
            c["rejected_reason"] = "letter_like"
            continue
        # Bold heading letters (O/C/D/Q) are almost seat-shaped but much
        # smaller than the dominant seat symbol and lack its repeated-size
        # cluster; merged letter pairs are wide, sparse and unclustered.
        if (
            (size_ratio < 0.68 and c["cluster_support"] < 0.40 and c["fill"] < 0.90)
            or (c["cluster_support"] < 0.10 and c["fill"] < 0.70 and size_ratio < 1.05)
        ):
            c["rejected_reason"] = "heading_letter_like"
            continue
        if size_ratio < 0.5 and c["score"] < 0.8:
            c["rejected_reason"] = "much_smaller_than_seat_symbol"
            continue
        filtered.append(c)
    return sorted(filtered, key=lambda c: (c["cy"], c["cx"]))


def detect_raster_seats(rgb: np.ndarray) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    scale = 1.0
    working = rgb
    if min(rgb.shape[:2]) < 900:
        scale = min(2.4, 1100 / max(1, min(rgb.shape[:2])))
        working = cv2.resize(rgb, None, fx=scale, fy=scale, interpolation=cv2.INTER_CUBIC)
    raw = _raw_candidates(working)
    deduped = _dedupe_and_filter(raw)
    scored = _score_candidates(deduped)
    screenshot_enhancement_used = False
    if len(scored) < 40:
        # Pale/compressed screenshot fallback: only when standard masks
        # found almost nothing, retry with CLAHE/unsharp masks.
        raw2 = _raw_candidates(working, screenshot_enhancement=True)
        deduped2 = _dedupe_and_filter(raw2)
        scored2 = _score_candidates(deduped2)
        if len(scored2) > len(scored):
            raw, deduped, scored = raw2, deduped2, scored2
            screenshot_enhancement_used = True
    if scale != 1.0:
        for candidate in scored:
            for key in ("x", "y", "w", "h", "cx", "cy"):
                candidate[key] /= scale
            candidate["polygon"] = [[x / scale, y / scale] for x, y in candidate["polygon"]]
    diagnostics = {
        "raw_contour_candidates": len(raw),
        "after_dedupe_and_containment": len(deduped),
        "recognised_seat_candidates": len(scored),
        "method": "multi_mask_contours_repeated_symbol_and_neighbour_filtering",
        "screenshot_upscale_factor": round(scale, 3),
        "screenshot_enhancement_used": screenshot_enhancement_used,
    }
    return scored, diagnostics


def _text_orientation_score(rgb: np.ndarray) -> float:
    """Score whether title/labels look horizontally oriented.

    Seat symbols alone are rotationally symmetric, so orientation is judged
    from elongated text-like components and horizontal projection structure.
    """
    gray = cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY)
    border = np.concatenate([gray[0], gray[-1], gray[:, 0], gray[:, -1]])
    dark = float(np.median(border)) < 128
    mask = cv2.adaptiveThreshold(
        cv2.GaussianBlur(gray, (3, 3), 0), 255,
        cv2.ADAPTIVE_THRESH_GAUSSIAN_C,
        cv2.THRESH_BINARY if dark else cv2.THRESH_BINARY_INV, 31, 9,
    )
    count, _, stats, _ = cv2.connectedComponentsWithStats(mask, connectivity=8)
    horizontal = vertical = 0.0
    for x, y, w, h, area in stats[1:]:
        if not (4 <= w <= 110 and 3 <= h <= 42 and area >= 8):
            continue
        aspect = w / max(1, h)
        weight = min(3.0, area / 80)
        if aspect >= 1.75:
            horizontal += weight
        elif aspect <= 0.57:
            vertical += weight
    # Horizontal text produces stronger row-projection variation.
    row_projection = (mask > 0).mean(axis=1)
    col_projection = (mask > 0).mean(axis=0)
    projection_score = float(row_projection.std() - col_projection.std()) * 18
    # Titles are usually in the top band in the correct orientation.
    h = mask.shape[0]
    top_density = float((mask[: max(1, int(h * 0.16))] > 0).mean())
    bottom_density = float((mask[int(h * 0.84):] > 0).mean())
    return horizontal - vertical + projection_score + (top_density - bottom_density) * 8


def _title_box_score(rgb: np.ndarray) -> float:
    """Score long thin title/stage/legend boxes in this orientation.

    Titles and stages normally sit in a horizontal box near the top of a
    plan; legends near the bottom.  That breaks the 0-vs-180 and
    90-vs-270 symmetry that seat symbols and label strokes cannot.
    """
    gray = cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY)
    height, width = gray.shape
    contours, _ = cv2.findContours(cv2.Canny(gray, 48, 145), cv2.RETR_TREE, cv2.CHAIN_APPROX_SIMPLE)
    boxes: list[tuple[int, int, int, int]] = []
    for contour in contours:
        x, y, w, h = cv2.boundingRect(contour)
        long_side, short_side = max(w, h), min(w, h)
        if long_side < 0.16 * max(width, height):
            continue
        if not (16 <= short_side <= 0.10 * min(width, height)) or long_side / short_side < 3.2:
            continue
        if any(abs(x - bx) < 8 and abs(y - by) < 8 and abs(w - bw) < 12 and abs(h - bh) < 12
               for bx, by, bw, bh in boxes):
            continue
        boxes.append((x, y, w, h))
    score = 0.0
    for x, y, w, h in boxes:
        if w >= h:
            cy = y + h / 2
            if cy < 0.22 * height:
                score += (w / width) * 10
            elif cy > 0.78 * height:
                score += (w / width) * 3
            else:
                score += (w / width) * 1
        else:
            score -= (h / height) * 6
    return score


def _choose_orientation(rgb: np.ndarray) -> tuple[np.ndarray, int, dict[str, float]]:
    """Return oriented image, clockwise degrees applied, and scores.

    Seat symbols are rotationally symmetric, so running full seat detection
    in all four orientations is slow and does not distinguish direction.
    Instead score a downscaled copy by (a) horizontal title/label text
    structure and (b) long title/stage boxes near the top.  Together they
    correct sideways and upside-down screenshots quickly.  The demo's
    Rotate buttons remain as a forced-orientation fallback.
    """
    max_dim = max(rgb.shape[:2])
    scale = min(1.0, 1300 / max_dim)
    small = cv2.resize(rgb, None, fx=scale, fy=scale) if scale < 1 else rgb
    scores: dict[str, float] = {}
    for degrees in (0, 90, 180, 270):
        rotated = np.rot90(small, k=-(degrees // 90)) if degrees else small
        scores[str(degrees)] = round(
            float(_text_orientation_score(rotated)) + 4.0 * _title_box_score(rotated), 3
        )
    best = int(max(scores, key=lambda key: scores[key]))
    # Rotate only on clear evidence; portrait plans and circular arenas
    # (labels at every angle) must not be spun on noise.
    opposite = (best + 180) % 360
    if best != 0 and (
        scores[str(best)] <= scores["0"] + 7.5
        or scores[str(best)] <= scores[str(opposite)] + 2.0
    ):
        # Ambiguous opposite rotations (common on circular bowls, where
        # seat symbols score alike at 90 and 270) must not spin a correct
        # plan sideways and turn its heading into a vertical letter column.
        best = 0
    oriented = np.rot90(rgb, k=-(best // 90)) if best else rgb
    return np.ascontiguousarray(oriented), best, scores


def _vector_seats(extraction: dict[str, Any], scale: float, width: int, height: int) -> list[dict[str, Any]]:
    objects = []
    for kind in ("rectangles", "curves"):
        for obj in extraction.get(kind, []):
            try:
                x0, x1 = float(obj["x0"]), float(obj["x1"])
                y0, y1 = float(obj["top"]), float(obj["bottom"])
            except (KeyError, TypeError, ValueError):
                continue
            w, h = abs(x1 - x0) * scale, abs(y1 - y0) * scale
            if not (6 <= w <= min(width, height) * 0.075 and 6 <= h <= min(width, height) * 0.075):
                continue
            if not (0.38 <= w / max(1, h) <= 2.65):
                continue
            x, y = min(x0, x1) * scale, min(y0, y1) * scale
            objects.append(
                {
                    "x": x,
                    "y": y,
                    "w": w,
                    "h": h,
                    "cx": x + w / 2,
                    "cy": y + h / 2,
                    "area": w * h,
                    "fill": 0.85,
                    "aspect": w / max(1, h),
                    "method": f"pdf_vector_{kind}",
                    "polygon": [[x, y], [x + w, y], [x + w, y + h], [x, y + h]],
                    "score": 0.9,
                    "neighbours": 4,
                    "cluster_support": 1.0,
                }
            )
    deduped = _dedupe_and_filter(objects)
    return _score_candidates(deduped) if len(deduped) >= 12 else []


def _assign_rows(seats: list[dict[str, Any]]) -> None:
    if not seats:
        return
    median_h = float(np.median([s["bbox"]["height"] for s in seats]))
    tolerance = max(7.0, median_h * 0.72)
    rows: list[dict[str, Any]] = []
    for seat in sorted(seats, key=lambda s: (s["centre"][1], s["centre"][0])):
        cy = seat["centre"][1]
        best = None
        best_distance = 1e18
        for row in rows:
            distance = abs(cy - row["mean_y"])
            if distance < best_distance:
                best, best_distance = row, distance
        if best is None or best_distance > tolerance:
            best = {"mean_y": cy, "seats": []}
            rows.append(best)
        best["seats"].append(seat)
        best["mean_y"] = float(np.mean([s["centre"][1] for s in best["seats"]]))
    rows.sort(key=lambda r: r["mean_y"])
    for row_index, row in enumerate(rows, start=1):
        ordered = sorted(row["seats"], key=lambda s: s["centre"][0])
        for seat_index, seat in enumerate(ordered, start=1):
            seat["row_index"] = row_index
            seat["row_label"] = None
            seat["row_label_status"] = "unknown"
            seat["position_in_row"] = seat_index
            seat["position_parity"] = "odd" if seat_index % 2 else "even"
            seat["row_parity"] = "odd" if row_index % 2 else "even"


def _circular_geometry(seats: list[dict[str, Any]], width: int, height: int) -> dict[str, Any] | None:
    """Detect circular/elliptical stadium-bowl geometry.

    A stadium bowl is rarely a geometric circle in page pixels: the pitch
    makes it elliptical or oval, so grouping by raw Euclidean radius splits
    one seating ring into several false rows.  Normalising each axis by the
    bowl extent turns every ring into a near-constant normalised radius,
    whether the plan is circular, elliptical or a wide oval.  Seats are
    then grouped into rings and ordered by parametric angle.
    """
    if len(seats) < 40:
        return None
    xs = np.array([s["centre"][0] for s in seats], dtype=float)
    ys = np.array([s["centre"][1] for s in seats], dtype=float)
    # Robust bowl extent: percentile bounds ignore title/legend false
    # detections while giving the true centre and semi-axes of a full bowl.
    # Median centre is biased on elliptical bowls, and raw min/max is
    # stretched by a single stray symbol.
    def _main_extent(values: np.ndarray) -> tuple[float, float]:
        # Title/legend false detections sit in a sparse projection segment
        # separated from the bowl by an empty gap; keep the largest segment.
        lo, hi = float(values.min()), float(values.max())
        bin_width = max(12.0, (hi - lo) / 90)
        bins = np.arange(lo, hi + bin_width, bin_width)
        counts, _ = np.histogram(values, bins=bins)
        segments: list[tuple[int, int, int]] = []
        start = None
        empty_run = 0
        for i, count in enumerate(counts):
            if count:
                if start is None:
                    start = i
                empty_run = 0
                last = i
            elif start is not None:
                empty_run += 1
                if empty_run > 3:
                    segments.append((int(counts[start:last + 1].sum()), start, last))
                    start = None
                    empty_run = 0
        if start is not None:
            segments.append((int(counts[start:last + 1].sum()), start, last))
        if not segments:
            return lo, hi
        seg_count, seg_lo, seg_hi = max(segments)
        if seg_count < len(values) * 0.7:
            # Sparse bowl (few dozen seats): seat columns/rows are separated
            # by empty projection gaps, so the "largest segment" is only part
            # of the bowl and its centre would be badly offset. Title/legend
            # false detections are a small minority, so a segment holding
            # under 70% of seats is the bowl itself splitting, not a title.
            return tuple(float(v) for v in np.percentile(values, [0.2, 99.8]))
        members = values[(values >= bins[seg_lo]) & (values <= bins[min(seg_hi + 1, len(bins) - 1)])]
        return tuple(float(v) for v in np.percentile(members, [0.2, 99.8]))

    x_lo, x_hi = _main_extent(xs)
    y_lo, y_hi = _main_extent(ys)
    cx, cy = float((x_lo + x_hi) / 2), float((y_lo + y_hi) / 2)
    axis_x = max(1.0, float((x_hi - x_lo) / 2))
    axis_y = max(1.0, float((y_hi - y_lo) / 2))
    dx, dy = xs - cx, ys - cy
    axis_ratio = max(axis_x, axis_y) / min(axis_x, axis_y)
    if axis_ratio > 3.2:
        return None
    pixel_radii = np.hypot(dx, dy)
    pixel_angles = np.arctan2(dy, dx)
    # Ring coordinate between the inner and outer bowl ellipses.  Stadium
    # rings are neither circles nor scaled copies of the outer ellipse
    # (row spacing differs on the long and short sides), so neither raw
    # radius nor axis-normalised radius is constant around one ring.
    # Interpolating between fitted inner/outer ellipses is: t=0 on the
    # innermost ring, t=1 on the outermost, for circular, elliptical and
    # oval bowls alike.
    def _fit_ellipse_axes(bin_radii: list[float], bin_angles: list[float]) -> tuple[float, float]:
        if len(bin_radii) < 12:
            return axis_x, axis_y
        observed = np.array(bin_radii, dtype=float)
        angles_arr = np.array(bin_angles, dtype=float)
        best: tuple[float, float, float] | None = None
        # Robust log-radius fit over axis ratio; least squares on 1/r^2
        # overweights the short side and shrinks the fitted bowl.
        for ratio in np.arange(0.45, 2.201, 0.01):
            shape = ratio / np.sqrt((np.cos(angles_arr)) ** 2 + (ratio * np.sin(angles_arr)) ** 2)
            scale = float(np.median(observed / shape))
            error = float(np.median(np.abs(np.log(observed / (scale * shape)))))
            if best is None or error < best[0]:
                best = (error, scale * ratio, scale)
        assert best is not None
        return best[1], best[2]

    bin_inner: list[float] = []
    bin_outer: list[float] = []
    bin_angles: list[float] = []
    for bin_index in range(72):
        lo, hi = -math.pi + bin_index * math.pi / 36, -math.pi + (bin_index + 1) * math.pi / 36
        members = pixel_radii[(pixel_angles >= lo) & (pixel_angles < hi)]
        if len(members) >= 3:
            bin_inner.append(float(np.percentile(members, 4)))
            bin_outer.append(float(np.percentile(members, 96)))
            bin_angles.append((lo + hi) / 2)
    if len(bin_angles) < 12:
        # Sparse bowls (e.g. a simple ~50-seat round grandstand) rarely put
        # 3 seats in one 5-degree bin, so the dense fit above has nothing to
        # fit and the bowl fell back to horizontal rows. Use wider sectors
        # and each sector's innermost/outermost seat instead; the robust
        # log-radius fit tolerates sectors missing an inner-ring seat.
        bin_inner, bin_outer, bin_angles = [], [], []
        for bin_index in range(24):
            lo, hi = -math.pi + bin_index * math.pi / 12, -math.pi + (bin_index + 1) * math.pi / 12
            members = pixel_radii[(pixel_angles >= lo) & (pixel_angles < hi)]
            if len(members) >= 2:
                bin_inner.append(float(members.min()))
                bin_outer.append(float(members.max()))
                bin_angles.append((lo + hi) / 2)
    inner_a, inner_b = _fit_ellipse_axes(bin_inner, bin_angles)
    outer_a, outer_b = _fit_ellipse_axes(bin_outer, bin_angles)
    # Keep fitted ellipses sane relative to the robust seat-cloud extent.
    inner_a = min(max(inner_a, axis_x * 0.12), axis_x * 0.92)
    inner_b = min(max(inner_b, axis_y * 0.12), axis_y * 0.92)
    outer_a = min(max(outer_a, axis_x * 0.72), axis_x * 1.12)
    outer_b = min(max(outer_b, axis_y * 0.72), axis_y * 1.12)
    axis_ratio = max(outer_a, outer_b) / min(outer_a, outer_b)
    if axis_ratio > 3.2:
        return None

    def _ellipse_radius(a: float, b: float) -> np.ndarray:
        return a * b / np.sqrt((b * np.cos(pixel_angles)) ** 2 + (a * np.sin(pixel_angles)) ** 2)

    r_inner = _ellipse_radius(inner_a, inner_b)
    r_outer = _ellipse_radius(outer_a, outer_b)
    radii = np.clip((pixel_radii - r_inner) / np.maximum(20.0, r_outer - r_inner), -0.25, 1.25)
    angles = (np.degrees(np.arctan2(dy / outer_b, dx / outer_a)) + 360) % 360
    occupied_bins = len({int(a // 15) for a in angles})
    angular_coverage = occupied_bins / 24
    inner_hole = float(np.median(r_inner / np.maximum(1.0, r_outer)))
    normalised = np.hypot(dx / axis_x, dy / axis_y)
    seat_hole = float(np.percentile(normalised, 5)) / max(0.01, float(np.percentile(normalised, 95)))
    # A filled rectangular grid puts many seats in the corners (normalised
    # radius well past the fitted ellipse); a bowl's seats stay on/inside it.
    corner_fraction = float(np.mean(normalised > 1.15))
    if angular_coverage < 0.58 or inner_hole < 0.22 or seat_hole < 0.30 or corner_fraction > 0.12:
        return None
    median_size = float(np.median([max(s["bbox"]["width"], s["bbox"]["height"]) for s in seats]))
    for idx in range(len(seats)):
        seats[idx]["_radius"] = float(radii[idx])
        seats[idx]["_angle"] = float(angles[idx])
        seats[idx]["_pixel_radius"] = float(pixel_radii[idx])
    # Ring bands from density peaks in ring coordinate.  Greedy mean-chasing
    # splits one ring whenever its coordinate drifts with angle; peaks in
    # the smoothed distribution are the actual seating rings.
    grid = np.arange(-0.20, 1.2501, 0.002)
    clipped = np.clip(radii, -0.20, 1.25)
    bandwidth = max(0.012, median_size * 0.45 / math.sqrt(axis_x * axis_y))
    density = np.exp(-0.5 * ((grid[:, None] - clipped[None, :]) / bandwidth) ** 2).sum(axis=1)
    peak_candidates = [
        i for i in range(1, len(grid) - 1)
        if density[i] >= density[i - 1] and density[i] >= density[i + 1]
        and density[i] >= density.max() * 0.16
    ]
    peaks: list[float] = []
    for i in sorted(peak_candidates, key=lambda j: -density[j]):
        if all(abs(grid[i] - peak) >= max(0.038, bandwidth * 2.2) for peak in peaks):
            peaks.append(float(grid[i]))
    peaks.sort()
    if not (3 <= len(peaks) <= 45):
        return None
    bands = [{"mean_radius": peak, "seats": []} for peak in peaks]
    for seat in seats:
        nearest = min(bands, key=lambda b: abs(seat["_radius"] - b["mean_radius"]))
        nearest["seats"].append(seat)
    real_bands = [b for b in bands if len(b["seats"]) >= 4]
    if len(real_bands) < 3:
        return None
    for band in bands:
        if band in real_bands:
            continue
        for seat in band["seats"]:
            nearest = min(real_bands, key=lambda b: abs(seat["_radius"] - b["mean_radius"]))
            nearest["seats"].append(seat)
    bands = sorted(real_bands, key=lambda b: b["mean_radius"])
    for band in bands:
        band["mean_radius"] = float(np.mean([x["_radius"] for x in band["seats"]]))
    # Bowl tiers: a walkway/concourse gap between lower and upper bowls is
    # much wider than ordinary row spacing.  Record it as structure; do not
    # invent a tier name the plan did not state.
    gaps = [bands[i + 1]["mean_radius"] - bands[i]["mean_radius"] for i in range(len(bands) - 1)]
    typical_gap = float(np.median([g for g in gaps if g > 0])) if gaps else 0.0
    tier = 1
    for i, band in enumerate(bands):
        if i and typical_gap and gaps[i - 1] > max(0.055, typical_gap * 1.45):
            tier += 1
        band["bowl_tier"] = tier
    return {
        "centre": [round(cx, 2), round(cy, 2)],
        "inner_ellipse": {"centre": [round(cx, 2), round(cy, 2)],
                          "rx": round(float(inner_a), 2), "ry": round(float(inner_b), 2)},
        "outer_ellipse": {"centre": [round(cx, 2), round(cy, 2)],
                          "rx": round(float(outer_a), 2), "ry": round(float(outer_b), 2)},
        "angular_coverage": round(angular_coverage, 3),
        "inner_hole_ratio": round(inner_hole, 3),
        "axis_ratio": round(axis_ratio, 3),
        "bowl_tier_count": tier,
        "bands": bands,
    }


def _cardinal_section_name(angle_degrees: float) -> str:
    """Screen coordinates (y down): 0=East, 90=South, 180=West, 270=North."""
    angle = float(angle_degrees) % 360
    if angle < 45 or angle >= 315:
        return "East"
    if angle < 135:
        return "South"
    if angle < 225:
        return "West"
    return "North"


def _assign_circular_rows_and_sections(seats: list[dict[str, Any]], geometry: dict[str, Any]) -> None:
    for row_index, band in enumerate(geometry["bands"], start=1):
        ordered = sorted(band["seats"], key=lambda s: s["_angle"])
        for position, seat in enumerate(ordered, start=1):
            seat["row_index"] = row_index
            seat["ring_index"] = row_index
            seat["row_label"] = None
            seat["row_label_status"] = "unknown"
            seat["position_in_row"] = position
            seat["position_parity"] = "odd" if position % 2 else "even"
            seat["row_parity"] = "odd" if row_index % 2 else "even"
            seat["ring_radius"] = round(seat["_pixel_radius"], 2)
            seat["normalised_ring_radius"] = round(seat["_radius"], 4)
            seat["angle_degrees"] = round(seat["_angle"], 2)
            # Chair front faces the centre/track: opposite its radial angle.
            seat["facing_angle"] = round((seat["_angle"] + 180) % 360, 2)
            seat["bowl_tier"] = band.get("bowl_tier", 1)
    # Sections from radial aisles.  Pooled angles hide aisles because inner
    # rings are angularly sparse; the outer rings show every aisle as a gap
    # much wider than ordinary seat spacing, including 8/12/16-section bowls.
    outer = geometry["bands"][-2:] if len(geometry["bands"]) >= 2 else geometry["bands"]
    outer_angles = sorted({round(s["_angle"], 2) for band in outer for s in band["seats"]})
    boundaries: list[float] = []
    if len(outer_angles) >= 24:
        gaps = []
        for i, angle in enumerate(outer_angles):
            nxt = outer_angles[(i + 1) % len(outer_angles)]
            gaps.append(((nxt - angle) % 360, nxt))
        median_gap = float(np.median([g for g, _ in gaps if g > 0]))
        threshold = max(4.5, median_gap * 2.4)
        boundaries = sorted(nxt for gap, nxt in gaps if gap >= threshold)
    geometry["aisle_angles_degrees"] = [round(float(b), 2) for b in boundaries] if 3 <= len(boundaries) <= 24 else []
    if 3 <= len(boundaries) <= 24:
        import bisect

        for seat in seats:
            section_number = bisect.bisect_right(boundaries, seat["_angle"]) % len(boundaries) + 1
            seat["section_id"] = f"section_{section_number}"
            seat["section_name"] = f"Section {section_number}"
            seat["section_status"] = "inferred_radial_aisle_sector"
    else:
        for seat in seats:
            name = _cardinal_section_name(seat["_angle"])
            seat["section_id"] = f"section_{name.lower()}"
            seat["section_name"] = name
            seat["section_status"] = "inferred_angular_quadrant"
    for seat in seats:
        seat.pop("_radius", None)
        seat.pop("_angle", None)
        seat.pop("_pixel_radius", None)


def _assign_sections(seats: list[dict[str, Any]], width: int, height: int) -> None:
    if not seats:
        return
    median_size = float(np.median([max(s["bbox"]["width"], s["bbox"]["height"]) for s in seats]))
    gap = max(70.0, median_size * 4.2)
    parent = list(range(len(seats)))

    def find(i: int) -> int:
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    def union(i: int, j: int) -> None:
        ri, rj = find(i), find(j)
        if ri != rj:
            parent[rj] = ri

    cell = gap
    buckets: dict[tuple[int, int], list[int]] = defaultdict(list)
    for i, seat in enumerate(seats):
        buckets[(int(seat["centre"][0] // cell), int(seat["centre"][1] // cell))].append(i)
    for i, seat in enumerate(seats):
        bx, by = int(seat["centre"][0] // cell), int(seat["centre"][1] // cell)
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                for j in buckets.get((bx + dx, by + dy), []):
                    if j <= i:
                        continue
                    other = seats[j]
                    if math.hypot(seat["centre"][0] - other["centre"][0], seat["centre"][1] - other["centre"][1]) <= gap:
                        union(i, j)
    groups: dict[int, list[dict[str, Any]]] = defaultdict(list)
    for i, seat in enumerate(seats):
        groups[find(i)].append(seat)
    ordered_groups = sorted(groups.values(), key=lambda g: (-len(g), min(s["centre"][1] for s in g)))
    # Tiny isolated groups are usually legend symbols; keep them visible for
    # review but do not call them a section.
    section_number = 0
    for group in ordered_groups:
        if len(group) >= max(4, len(seats) * 0.015):
            section_number += 1
            section_id = f"section_{section_number}"
            section_name = f"Section {section_number}"
            status = "inferred_spatial_group"
        else:
            section_id = "unassigned"
            section_name = "Unassigned / review"
            status = "needs_review"
        for seat in group:
            seat["section_id"] = section_id
            seat["section_name"] = section_name
            seat["section_status"] = status


def _words_in_render_space(extraction: dict[str, Any], scale: float) -> list[dict[str, Any]]:
    words = []
    for word in extraction.get("words", []):
        try:
            words.append(
                {
                    "text": str(word.get("text", "")).strip(),
                    "x": float(word["x0"]) * scale,
                    "y": float(word["top"]) * scale,
                    "w": abs(float(word["x1"]) - float(word["x0"])) * scale,
                    "h": abs(float(word["bottom"]) - float(word["top"])) * scale,
                }
            )
        except (KeyError, TypeError, ValueError):
            continue
    return [w for w in words if w["text"]]


def _assign_text(seats: list[dict[str, Any]], extraction: dict[str, Any], scale: float, width: int, height: int) -> dict[str, Any]:
    words = _words_in_render_space(extraction, scale)
    for seat in seats:
        cx, cy = seat["centre"]
        best = None
        best_distance = 1e18
        for word in words:
            wx, wy = word["x"] + word["w"] / 2, word["y"] + word["h"] / 2
            distance = math.hypot(cx - wx, cy - wy)
            inside = seat["bbox"]["x"] - 3 <= wx <= seat["bbox"]["x"] + seat["bbox"]["width"] + 3 and seat["bbox"]["y"] - 3 <= wy <= seat["bbox"]["y"] + seat["bbox"]["height"] + 3
            if inside and distance < best_distance:
                best, best_distance = word, distance
        if best and re.fullmatch(r"[A-Za-z]{0,3}\d{1,4}[A-Za-z]?", best["text"]):
            seat["label"] = best["text"]
            seat["label_status"] = "embedded_pdf_text"
        else:
            seat["label"] = None
            seat["label_status"] = "unknown"
        seat["display_code"] = seat["label"] or f"R{seat['row_index']}-{seat['position_in_row']}"
        seat["display_code_status"] = "original_label" if seat["label"] else "inferred_position_only"

    # Heading: prominent text near the top, excluding obvious seat labels.
    top_words = [w for w in words if w["y"] < height * 0.18 and len(w["text"]) > 2]
    heading = None
    heading_bbox = None
    if top_words:
        lines: dict[int, list[dict[str, Any]]] = defaultdict(list)
        for word in top_words:
            lines[round(word["y"] / max(10, word["h"]))].append(word)
        scored_lines = []
        for line in lines.values():
            text = " ".join(w["text"] for w in sorted(line, key=lambda w: w["x"]))
            score = max(w["h"] for w in line) * 3 + len(text)
            if not re.search(r"\b(stage|screen|pitch|track|legend|exit|entrance)\b", text, re.I):
                bbox = {"x": _round(min(w["x"] for w in line), 2), "y": _round(min(w["y"] for w in line), 2),
                        "width": _round(max(w["x"] + w["w"] for w in line) - min(w["x"] for w in line), 2),
                        "height": _round(max(w["y"] + w["h"] for w in line) - min(w["y"] for w in line), 2)}
                scored_lines.append((score, text, bbox))
        if scored_lines:
            _, heading, heading_bbox = max(scored_lines, key=lambda item: item[0])
            heading = heading[:100]
    venue_keywords = {
        "theatre": r"theatre|theater|auditorium|stage",
        "stadium": r"stadium|pitch|football|stand",
        "racing_grandstand": r"grandstand|circuit|race|track",
        "conference": r"conference|convention|seminar|hall",
        "arena": r"arena|court|ring",
        "banquet": r"banquet|wedding|marriage|function",
    }
    all_text = " ".join(w["text"] for w in words).lower()
    centre_label = None
    for pattern, label in ((r"race\s*track|circuit", "RACE TRACK"), (r"\btrack\b", "TRACK"),
                           (r"\bpitch\b", "PITCH"), (r"\bstage\b", "STAGE"),
                           (r"\bscreen\b", "SCREEN"), (r"\bcourt\b", "COURT"),
                           (r"\bfield\b", "FIELD")):
        if re.search(pattern, all_text):
            centre_label = label
            break
    venue_type = next((name for name, pattern in venue_keywords.items() if re.search(pattern, all_text)), "fixed_seating_venue")
    return {"heading": heading, "heading_bbox": heading_bbox, "venue_type": venue_type,
            "embedded_words": len(words), "centre_label": centre_label}


def _detect_structures(rgb: np.ndarray, seats: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Approximate background structures (track/stage/screen/aisle blocks).

    Basic by design: large filled regions that are not seats.  Seats stay
    the priority; structures are context only (~60% is acceptable).
    """
    height, width = rgb.shape[:2]
    gray = cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY)
    border = np.concatenate([gray[0], gray[-1], gray[:, 0], gray[:, -1]])
    dark_bg = float(np.median(border)) < 128
    _, mask = cv2.threshold(gray, 0, 255, (cv2.THRESH_BINARY if dark_bg else cv2.THRESH_BINARY_INV) + cv2.THRESH_OTSU)
    mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, np.ones((9, 9), np.uint8))
    contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    contours = list(contours)
    # Second pass: light-filled centre/stage regions (pale track/pitch fill
    # on white) vanish under Otsu when dark heading text dominates. Detect
    # anything whose colour differs from the page border colour.
    border_rgb = np.concatenate([rgb[0], rgb[-1], rgb[:, 0], rgb[:, -1]]).astype(float)
    bg_colour = np.median(border_rgb, axis=0)
    dist = np.sqrt(((rgb.astype(float) - bg_colour) ** 2).sum(axis=2))
    fill_mask = np.where(dist > 16, 255, 0).astype(np.uint8)
    fill_mask = cv2.morphologyEx(fill_mask, cv2.MORPH_CLOSE, np.ones((9, 9), np.uint8))
    fill_contours, _ = cv2.findContours(fill_mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    contours.extend(fill_contours)
    seat_area = float(np.median([s["bbox"]["width"] * s["bbox"]["height"] for s in seats])) if seats else 900.0
    structures = []
    for contour in contours:
        x, y, w, h = cv2.boundingRect(contour)
        area = float(cv2.contourArea(contour))
        if area < max(seat_area * 18, width * height * 0.004):
            continue
        if w > width * 0.96 and h > height * 0.96:
            continue
        # Skip regions that are mostly a cluster of seats.
        inside = sum(1 for s in seats if x <= s["centre"][0] <= x + w and y <= s["centre"][1] <= y + h)
        if inside > max(12, area / max(seat_area, 1) * 0.35):
            continue
        kind = "track_or_stage" if w > h * 1.6 or h > w * 1.6 else "structure_block"
        bbox = {"x": float(x), "y": float(y), "width": float(w), "height": float(h)}
        if any(abs(bbox["x"] - st["bbox"]["x"]) < 6 and abs(bbox["y"] - st["bbox"]["y"]) < 6
               and abs(bbox["width"] - st["bbox"]["width"]) < 12
               and abs(bbox["height"] - st["bbox"]["height"]) < 12 for st in structures):
            continue
        structures.append({"kind": kind, "bbox": bbox,
                           "confidence": 0.6, "source": "large_region_approximation"})
    return sorted(structures, key=lambda s: -(s["bbox"]["width"] * s["bbox"]["height"]))[:12]


def _background_label(centre_label, heading, venue_type, filename, circular):
    if centre_label:
        return centre_label
    hay = f"{heading or ''} {venue_type or ''} {filename or ''}".lower()
    if re.search(r"race|track|circuit|grandstand|formula|f1", hay):
        return "RACE TRACK"
    if re.search(r"football|pitch", hay):
        return "PITCH"
    if re.search(r"theatre|theater|auditorium|stage", hay):
        return "STAGE"
    if re.search(r"screen|cinema", hay):
        return "SCREEN"
    if re.search(r"stadium", hay):
        return "PITCH"
    if re.search(r"court|arena", hay):
        return "COURT"
    return "TRACK / STAGE" if circular else None


def _background_structure(seats, circular, structures, heading, venue_type, filename, centre_label=None):
    """Primary background (track/pitch/stage) fitted to the input, not generic.

    Ring layouts: prefer a detected large region sitting inside the inner
    seat ring (its bbox is the drawn track/pitch in the plan); otherwise fit
    an ellipse to the fitted inner-ring boundary, inset by seat size.
    Row layouts: prefer a detected structure outside the seat rows (stage /
    screen / track as drawn, above or below as in the input); otherwise, for
    theatre/stage plans only, fit a stage rectangle to the seat extent.
    """
    if not seats:
        return None
    label = _background_label(centre_label, heading, venue_type, filename, bool(circular))
    median_size = float(np.median([max(s["bbox"]["width"], s["bbox"]["height"]) for s in seats]))
    xs = [s["centre"][0] for s in seats]; ys = [s["centre"][1] for s in seats]
    if circular:
        cx, cy = circular["centre"]
        inner = circular.get("inner_ellipse") or {}
        inner_rx = float(inner.get("rx") or max(xs) - cx)
        inner_ry = float(inner.get("ry") or max(ys) - cy)
        gap = median_size * 0.85
        best = None
        for st in structures or []:
            b = st.get("bbox") or {}
            if not b.get("width") or not b.get("height"):
                continue
            bcx, bcy = b["x"] + b["width"] / 2, b["y"] + b["height"] / 2
            # Drawn centre structure: centred on the bowl and inside the
            # inner ring. Anything else is heading/legend/section art.
            if abs(bcx - cx) > inner_rx * 0.45 or abs(bcy - cy) > inner_ry * 0.45:
                continue
            if b["width"] > inner_rx * 2.15 or b["height"] > inner_ry * 2.15:
                continue
            if b["width"] < inner_rx * 0.5 or b["height"] < inner_ry * 0.5:
                continue
            area = b["width"] * b["height"]
            if best is None or area > best[0]:
                best = (area, b, bcx, bcy)
        if best:
            _, b, bcx, bcy = best
            rx = min(b["width"] / 2, max(median_size, inner_rx - gap * 0.4))
            ry = min(b["height"] / 2, max(median_size, inner_ry - gap * 0.4))
            # Keep the drawn centre only when it agrees with the bowl centre;
            # otherwise the bowl centre wins so the background is not shifted.
            ccx = bcx if abs(bcx - cx) <= inner_rx * 0.18 else cx
            ccy = bcy if abs(bcy - cy) <= inner_ry * 0.18 else cy
            source, confidence = "detected_structure_inner_fit", 0.78
        else:
            ccx, ccy = cx, cy
            rx = max(median_size * 1.2, inner_rx - gap)
            ry = max(median_size * 1.2, inner_ry - gap)
            source, confidence = "inner_ring_ellipse_fit", 0.72
        return {"kind": "centre_background", "shape": "ellipse", "label": label,
                "centre": [round(float(ccx), 2), round(float(ccy), 2)],
                "rx": round(float(rx), 2), "ry": round(float(ry), 2),
                "bbox": {"x": round(float(ccx - rx), 2), "y": round(float(ccy - ry), 2),
                         "width": round(float(rx * 2), 2), "height": round(float(ry * 2), 2)},
                "aisle_angles_degrees": circular.get("aisle_angles_degrees", []),
                "confidence": confidence, "source": source}
    # Row layouts.
    seat_w = max(xs) - min(xs); seat_cx = (min(xs) + max(xs)) / 2
    best = None
    for st in structures or []:
        b = st.get("bbox") or {}
        if not b.get("width") or not b.get("height"):
            continue
        above = b["y"] + b["height"] <= min(ys) + median_size * 0.6
        below = b["y"] >= max(ys) - median_size * 0.6
        if not (above or below):
            continue
        if b["width"] < seat_w * 0.3 or b["height"] > max(ys) - min(ys):
            continue
        bcx = b["x"] + b["width"] / 2
        score = b["width"] * b["height"] / (1 + abs(bcx - seat_cx))
        if best is None or score > best[0]:
            best = (score, b)
    if best:
        b = best[1]
        return {"kind": "centre_background", "shape": "rect",
                "label": label or "STAGE",
                "centre": [round(b["x"] + b["width"] / 2, 2), round(b["y"] + b["height"] / 2, 2)],
                "bbox": {k: round(float(b[k]), 2) for k in ("x", "y", "width", "height")},
                "aisle_angles_degrees": [], "confidence": 0.72,
                "source": "detected_structure_fit"}
    if label in ("STAGE", "SCREEN"):
        w = seat_w * 0.72
        h = max(median_size * 1.35, (max(ys) - min(ys)) * 0.09)
        x = seat_cx - w / 2
        y = min(ys) - h - median_size * 0.9
        return {"kind": "centre_background", "shape": "rect", "label": label,
                "centre": [round(seat_cx, 2), round(y + h / 2, 2)],
                "bbox": {"x": round(x, 2), "y": round(y, 2),
                         "width": round(w, 2), "height": round(h, 2)},
                "aisle_angles_degrees": [], "confidence": 0.62,
                "source": "seat_extent_stage_fit"}
    return None


def _exclude_text_region_seats(seats, heading_bbox, words):
    """Drop seat candidates that sit on heading/embedded text."""
    boxes = []
    if heading_bbox:
        boxes.append(heading_bbox)
    for w in words or []:
        if len(str(w.get("text", ""))) > 2:
            boxes.append({"x": w["x"], "y": w["y"], "width": w["w"], "height": w["h"]})
    if not boxes:
        return seats, 0
    kept, rejected = [], 0
    for seat in seats:
        cx, cy = seat["centre"]
        hit = False
        for b in boxes:
            bx, by = float(b.get("x", 0)), float(b.get("y", 0))
            bw, bh = float(b.get("width", b.get("w", 0))), float(b.get("height", b.get("h", 0)))
            if bx - 4 <= cx <= bx + bw + 4 and by - 4 <= cy <= by + bh + 4:
                # A real seat containing a small label is much larger than
                # the word; a letter candidate is about word-sized.
                if seat["bbox"]["width"] * seat["bbox"]["height"] < max(bw * bh, 1) * 2.2:
                    hit = True
                    break
        if hit:
            rejected += 1
        else:
            kept.append(seat)
    return kept, rejected


def _reject_outside_seating_area(seats, width, height, heading_bbox=None):
    """Reject false seats outside the main seating extent.

    Heading/legend/footer symbols form tiny groups separated from the main
    seat cloud by a large empty gap. Real sections are large groups or sit
    inside the main extent, so they are kept.
    """
    if len(seats) < 20:
        return seats, 0, None
    # Seats sitting on the heading box are letters, not seats.
    kept=[]
    rejected=0
    if heading_bbox:
        for seat in seats:
            cx,cy=seat["centre"]; b=heading_bbox
            if b["x"]-4<=cx<=b["x"]+b["width"]+4 and b["y"]-4<=cy<=b["y"]+b["height"]+4 and seat["bbox"]["width"]*seat["bbox"]["height"] < max(b["width"]*b["height"],1)*0.5:
                rejected+=1
            else: kept.append(seat)
        seats=kept
    if len(seats)<20: return seats,rejected,None
    centres=np.array([s["centre"] for s in seats],dtype=float)
    median_size=float(np.median([max(s["bbox"]["width"],s["bbox"]["height"]) for s in seats]))
    # nearest-neighbour distances (sample for speed on huge plans)
    idx=np.arange(len(seats))
    if len(seats)>2500: idx=np.linspace(0,len(seats)-1,2500).astype(int)
    nn=[]
    for i in idx:
        d=np.hypot(centres[:,0]-centres[i,0],centres[:,1]-centres[i,1]); d[i]=1e18
        nn.append(float(d.min()))
    gap=float(np.clip(np.median(nn)*2.2, median_size*2.5, median_size*4.5))
    parent=list(range(len(seats)))
    def find(i):
        while parent[i]!=i:
            parent[i]=parent[parent[i]]; i=parent[i]
        return i
    cell=max(gap,1.0); buckets=defaultdict(list)
    for i,s in enumerate(seats): buckets[(int(s["centre"][0]//cell),int(s["centre"][1]//cell))].append(i)
    for i,s in enumerate(seats):
        bx,by=int(s["centre"][0]//cell),int(s["centre"][1]//cell)
        for dx in (-1,0,1):
            for dy in (-1,0,1):
                for j in buckets.get((bx+dx,by+dy),[]):
                    if j>i and math.hypot(s["centre"][0]-seats[j]["centre"][0],s["centre"][1]-seats[j]["centre"][1])<=gap:
                        ri,rj=find(i),find(j)
                        if ri!=rj: parent[rj]=ri
    groups=defaultdict(list)
    for i,s in enumerate(seats): groups[find(i)].append(s)
    ordered=sorted(groups.values(),key=len,reverse=True)
    main=[s for g in ordered if len(g)>=max(5,len(seats)*0.03) for s in g] or ordered[0]
    xs=[s["centre"][0] for s in main]; ys=[s["centre"][1] for s in main]
    pad=median_size*2.5
    extent={"x":round(min(xs)-pad,2),"y":round(min(ys)-pad,2),"width":round(max(xs)-min(xs)+2*pad,2),"height":round(max(ys)-min(ys)+2*pad,2)}
    out=[]
    for g in ordered:
        tiny=len(g)<max(4,len(seats)*0.02)
        for s in g:
            cx,cy=s["centre"]
            outside=not(extent["x"]<=cx<=extent["x"]+extent["width"] and extent["y"]<=cy<=extent["y"]+extent["height"])
            margin_zone=cy<height*0.10 or cy>height*0.92 or cx<width*0.04 or cx>width*0.96
            if tiny and (outside or margin_zone):
                rejected+=1
            else: out.append(s)
    return (out if len(out)>=12 else seats), (rejected if len(out)>=12 else 0), extent


def _assign_serials(seats, circular):
    """Automatic serial for every seat: global number + R<ring/row>-<pos>."""
    def key(s):
        ring=s.get("ring_index") or s.get("row_index") or 1
        if circular and s.get("angle_degrees") is not None:
            return (ring, (float(s["angle_degrees"])+90)%360)
        return (ring, s.get("position_in_row") or 0, s["centre"][0])
    ordered=sorted(seats,key=key)
    per_ring=defaultdict(int)
    for n,seat in enumerate(ordered,start=1):
        ring=seat.get("ring_index") or seat.get("row_index") or 1
        per_ring[ring]+=1
        seat["position_in_row"]=per_ring[ring]
        seat["position_parity"]="odd" if per_ring[ring]%2 else "even"
        seat["serial_number"]=n
        seat["serial_code"]=f"R{ring}-{per_ring[ring]}"
        seat["seat_id"]=f"seat_{n:06d}"
        if not seat.get("label"):
            seat["display_code"]=seat["serial_code"]
            seat["display_code_status"]="inferred_position_only"
    return ordered


def build_recognised_layout(
    *,
    rgb: np.ndarray,
    extraction: dict[str, Any],
    render_scale: float,
    original_filename: str,
    forced_orientation_degrees: int | None = None,
) -> dict[str, Any]:
    height, width = rgb.shape[:2]
    vector_seats = _vector_seats(extraction, render_scale, width, height)
    orientation_degrees = 0
    orientation_scores: dict[str, float] = {}
    # Exact vector geometry already has the PDF page orientation.  Raster and
    # screenshot inputs get fast sideways-text orientation correction, or the
    # exact rotation the user forced with the demo Rotate buttons.
    if forced_orientation_degrees in (0, 90, 180, 270):
        orientation_degrees = int(forced_orientation_degrees)
        if orientation_degrees:
            rgb = np.ascontiguousarray(np.rot90(rgb, k=-(orientation_degrees // 90)))
            height, width = rgb.shape[:2]
            # Vector/text coordinates belong to the unrotated page; after a
            # forced rotation recognition must come from the rotated render.
            vector_seats = []
            extraction = {}
    elif len(vector_seats) < 20:
        rgb, orientation_degrees, orientation_scores = _choose_orientation(rgb)
        height, width = rgb.shape[:2]
        if orientation_degrees:
            vector_seats = []
    raster_seats, diagnostics = detect_raster_seats(rgb)
    # Prefer exact PDF vectors when they form a substantial repeated set;
    # otherwise use the rendered-page recognition.
    use_vector = len(vector_seats) >= max(20, len(raster_seats) * 0.55)
    chosen = vector_seats if use_vector else raster_seats
    source = "pdf_vector_geometry" if use_vector else "uploaded_image_recognition"

    seats: list[dict[str, Any]] = []
    for index, candidate in enumerate(chosen, start=1):
        seats.append(
            {
                "seat_id": f"seat_{index:06d}",
                "bbox": {
                    "x": _round(candidate["x"], 2),
                    "y": _round(candidate["y"], 2),
                    "width": _round(candidate["w"], 2),
                    "height": _round(candidate["h"], 2),
                },
                "centre": [_round(candidate["cx"], 2), _round(candidate["cy"], 2)],
                "polygon": [[_round(x, 2), _round(y, 2)] for x, y in candidate["polygon"]],
                "recognition_score": _round(candidate.get("score", 0), 4),
                "recognition_method": candidate.get("method", source),
                "review_status": "needs_review" if candidate.get("score", 0) < 0.62 else "recognised_candidate",
                "status": "available",
                "tier": "Standard",
                "price": 999,
            }
        )
    circular = _circular_geometry(seats, width, height)
    layout_geometry = "circular_rings" if circular else "rows"
    if circular:
        _assign_circular_rows_and_sections(seats, circular)
    else:
        _assign_rows(seats)
        _assign_sections(seats, width, height)
    text_info = _assign_text(seats, extraction, render_scale, width, height)
    seats, text_rejected = _exclude_text_region_seats(
        seats, text_info.get("heading_bbox"), _words_in_render_space(extraction, render_scale)
    )
    if text_rejected:
        for i, seat in enumerate(seats, start=1):
            seat["seat_id"] = f"seat_{i:06d}"
        circular = _circular_geometry(seats, width, height)
        layout_geometry = "circular_rings" if circular else "rows"
        if circular:
            _assign_circular_rows_and_sections(seats, circular)
        else:
            _assign_rows(seats)
            _assign_sections(seats, width, height)
    # Heading: embedded PDF text first; OCR the rendered page/image next
    # (Canva PDFs/images often have no embedded text); filename last.
    ocr_info = {"available": False, "heading": None, "bbox": None, "confidence": None, "attempts": 0}
    if not text_info["heading"]:
        try:
            ocr_info = extract_heading_ocr(rgb)
        except Exception:
            ocr_info = {"available": False, "heading": None, "bbox": None, "confidence": None, "attempts": 0}
    heading = text_info["heading"] or ocr_info.get("heading") or re.sub(r"[_-]+", " ", re.sub(r"\.[^.]+$", "", original_filename)).strip().title() or "Uploaded Seating Plan"
    heading_bbox = text_info.get("heading_bbox") or ocr_info.get("bbox")
    heading_status = ("embedded_pdf_text" if text_info["heading"]
                      else "ocr_tesseract" if ocr_info.get("heading")
                      else "filename_fallback_editable")
    seats, outside_rejected, seating_extent = _reject_outside_seating_area(seats, width, height, heading_bbox)
    if outside_rejected:
        circular = _circular_geometry(seats, width, height)
        layout_geometry = "circular_rings" if circular else "rows"
        if circular:
            _assign_circular_rows_and_sections(seats, circular)
        else:
            _assign_rows(seats)
            _assign_sections(seats, width, height)
        _assign_text(seats, extraction, render_scale, width, height)
    seats = _assign_serials(seats, bool(circular))
    structures = _detect_structures(rgb, seats)
    background = _background_structure(
        seats, circular, structures, heading, text_info["venue_type"],
        original_filename, text_info.get("centre_label"))
    if background:
        structures = [background] + [st for st in structures
                                     if st.get("bbox") != background.get("bbox")]
    is_stadium = bool(circular) and (
        text_info["venue_type"] == "stadium"
        or "stadium" in original_filename.lower()
        or "stadium" in heading.lower()
        or len(seats) >= 700
    )
    if is_stadium:
        layout_geometry = "circular_stadium_rings"
    rows = len({s["row_index"] for s in seats}) if seats else 0
    sections = len({s["section_id"] for s in seats if s["section_id"] != "unassigned"}) if seats else 0
    return {
        "source": source,
        "heading": heading,
        "heading_status": heading_status,
        "heading_source": heading_status,
        "heading_bbox": heading_bbox,
        "heading_location": heading_bbox,
        "heading_confidence": ocr_info.get("confidence"),
        "venue_type": ("circular_stadium" if is_stadium else "circular_arena") if circular else text_info["venue_type"],
        "layout_geometry": layout_geometry,
        "circular_centre": circular["centre"] if circular else None,
        "orientation_degrees_applied": orientation_degrees,
        "coordinate_space": {"width": int(width), "height": int(height), "unit": "rendered_pixels"},
        "seat_count": len(seats),
        "row_count": rows,
        "section_count": sections,
        "review_count": sum(1 for s in seats if s["review_status"] == "needs_review"),
        "seats": seats,
        "structures": structures,
        "background": background,
        "seating_extent": seating_extent,
        "diagnostics": {
            **diagnostics,
            "pdf_vector_seat_candidates": len(vector_seats),
            "embedded_words": text_info["embedded_words"],
            "heading_ocr_available": bool(ocr_info.get("available")),
            "heading_ocr_attempts": ocr_info.get("attempts", 0),
            "heading_confidence": ocr_info.get("confidence"),
            "chosen_source": source,
            "text_region_seats_rejected": text_rejected,
            "outside_seating_area_rejected": outside_rejected,
            "seating_extent": seating_extent,
            "letter_vs_seat_filter": "repeated_shape_size_cluster_plus_text_region_exclusion",
            "layout_geometry": layout_geometry,
            "angular_coverage": circular["angular_coverage"] if circular else None,
            "inner_hole_ratio": circular["inner_hole_ratio"] if circular else None,
            "bowl_axis_ratio": circular["axis_ratio"] if circular else None,
            "bowl_tier_count": circular["bowl_tier_count"] if circular else None,
            "background_source": background["source"] if background else None,
            "background_label": background["label"] if background else None,
            "aisle_angles_degrees": background["aisle_angles_degrees"] if background else [],
            "orientation_degrees_applied": orientation_degrees,
            "orientation_scores": orientation_scores,
        },
        "limitations": [
            "Seats are recognised from the uploaded file geometry; low-score seats remain in the review queue.",
            "Labels without embedded PDF text are marked unknown. Display codes are inferred positions, not original labels.",
            "Heading is read from embedded PDF text or OCR of the uploaded page/image when possible; it remains editable for correction.",
            "Tier and price are user-configured after recognition; they are not read from the plan unless separately confirmed.",
        ],
    }
