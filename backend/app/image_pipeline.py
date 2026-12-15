from __future__ import annotations

import math
from io import BytesIO
from pathlib import Path
from typing import Any

import cv2
import numpy as np
from PIL import Image, ImageOps, UnidentifiedImageError

from .validation import UploadValidationError

MAX_CANDIDATES = 50_000


def _round(value: float, digits: int = 3) -> float:
    return round(float(value), digits)


def decode_image(data: bytes, expected_kind: str, max_pixels: int) -> tuple[np.ndarray, dict[str, Any]]:
    """Decode an image safely, apply EXIF orientation and composite alpha."""
    try:
        with Image.open(BytesIO(data)) as probe:
            probe.verify()
        with Image.open(BytesIO(data)) as image:
            pillow_format = (image.format or "").lower()
            expected_pillow = {"png": "png", "jpeg": "jpeg", "webp": "webp"}.get(expected_kind)
            if expected_pillow and pillow_format != expected_pillow:
                raise UploadValidationError(
                    f"File signature indicates {expected_kind}, but image decoder reports {pillow_format or 'unknown'}.",
                    status_code=415,
                )
            original_size = image.size
            original_mode = image.mode
            exif = image.getexif()
            orientation = exif.get(274) if exif else None
            if original_size[0] * original_size[1] > max_pixels:
                raise UploadValidationError(
                    f"Image exceeds the {max_pixels:,}-pixel safety limit.",
                    status_code=413,
                )
            oriented = ImageOps.exif_transpose(image)
            has_alpha = oriented.mode in {"RGBA", "LA"} or (oriented.mode == "P" and "transparency" in oriented.info)
            alpha_coverage = None
            if has_alpha:
                rgba = oriented.convert("RGBA")
                alpha = np.asarray(rgba.getchannel("A"))
                alpha_coverage = _round(float(np.mean(alpha < 250)), 6)
                background = Image.new("RGBA", rgba.size, (255, 255, 255, 255))
                rgb_image = Image.alpha_composite(background, rgba).convert("RGB")
            else:
                rgb_image = oriented.convert("RGB")
            rgb = np.asarray(rgb_image).copy()
            metadata = {
                "decoder_format": pillow_format,
                "original_mode": original_mode,
                "original_width": original_size[0],
                "original_height": original_size[1],
                "exif_orientation": orientation,
                "orientation_applied": bool(orientation and orientation != 1),
                "has_alpha": bool(has_alpha),
                "transparent_pixel_fraction": alpha_coverage,
                "alpha_composited_on": "white" if has_alpha else None,
                "width": int(rgb.shape[1]),
                "height": int(rgb.shape[0]),
            }
            return rgb, metadata
    except UploadValidationError:
        raise
    except (UnidentifiedImageError, OSError, ValueError) as exc:
        raise UploadValidationError(f"Could not decode image: {exc}", status_code=422) from exc


def _candidate_score(width: int, height: int, fill_ratio: float) -> float:
    aspect = width / max(1, height)
    aspect_score = max(0.0, 1.0 - abs(math.log(max(aspect, 1e-6))) / math.log(3.5))
    fill_score = min(1.0, fill_ratio / 0.75)
    return _round(0.55 * aspect_score + 0.45 * fill_score, 4)


def _contour_candidates(mask: np.ndarray, method: str) -> list[dict[str, Any]]:
    height, width = mask.shape
    image_area = width * height
    min_area = max(12.0, image_area * 0.000005)
    max_area = image_area * 0.02
    min_dim = 4
    max_w = max(24, int(width * 0.12))
    max_h = max(24, int(height * 0.12))

    contours, hierarchy = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    candidates: list[dict[str, Any]] = []
    rejected = {"too_small": 0, "too_large": 0, "aspect": 0, "low_fill": 0}
    for contour in contours:
        x, y, w, h = cv2.boundingRect(contour)
        area = float(cv2.contourArea(contour))
        bbox_area = max(1, w * h)
        fill_ratio = area / bbox_area
        aspect = w / max(1, h)
        if area < min_area or w < min_dim or h < min_dim:
            rejected["too_small"] += 1
            continue
        if area > max_area or w > max_w or h > max_h:
            rejected["too_large"] += 1
            continue
        if aspect < 0.3 or aspect > 3.5:
            rejected["aspect"] += 1
            continue
        if fill_ratio < 0.12:
            rejected["low_fill"] += 1
            continue
        approx = cv2.approxPolyDP(contour, 0.02 * cv2.arcLength(contour, True), True)
        polygon = [[int(point[0][0]), int(point[0][1])] for point in approx[:32]]
        candidates.append(
            {
                "candidate_type": "unknown_symbol",
                "method": method,
                "bbox": {"x": int(x), "y": int(y), "width": int(w), "height": int(h)},
                "centre": [_round(x + w / 2, 2), _round(y + h / 2, 2)],
                "polygon": polygon,
                "area_px": _round(area, 2),
                "aspect_ratio": _round(aspect, 4),
                "fill_ratio": _round(fill_ratio, 4),
                # A ranking score for review, explicitly not a calibrated confidence.
                "candidate_score": _candidate_score(w, h, fill_ratio),
                "label": None,
                "label_status": "unknown",
                "review_status": "needs_review",
            }
        )
    return candidates, {"raw_contours": len(contours), "rejected": rejected}


def _iou(a: dict[str, Any], b: dict[str, Any]) -> float:
    ax, ay, aw, ah = a["bbox"]["x"], a["bbox"]["y"], a["bbox"]["width"], a["bbox"]["height"]
    bx, by, bw, bh = b["bbox"]["x"], b["bbox"]["y"], b["bbox"]["width"], b["bbox"]["height"]
    ix = max(0, min(ax + aw, bx + bw) - max(ax, bx))
    iy = max(0, min(ay + ah, by + bh) - max(ay, by))
    intersection = ix * iy
    union = aw * ah + bw * bh - intersection
    return intersection / union if union else 0.0


def _dedupe(candidates: list[dict[str, Any]]) -> list[dict[str, Any]]:
    # Spatial bucketing avoids an O(n^2) pass on dense plans.
    cell = 64
    buckets: dict[tuple[int, int], list[dict[str, Any]]] = {}
    kept: list[dict[str, Any]] = []
    for candidate in sorted(candidates, key=lambda item: item["candidate_score"], reverse=True):
        cx, cy = candidate["centre"]
        key = (int(cx // cell), int(cy // cell))
        neighbours: list[dict[str, Any]] = []
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                neighbours.extend(buckets.get((key[0] + dx, key[1] + dy), []))
        duplicate = next((item for item in neighbours if _iou(candidate, item) >= 0.7), None)
        if duplicate is not None:
            methods = duplicate.setdefault("supporting_methods", [duplicate["method"]])
            if candidate["method"] not in methods:
                methods.append(candidate["method"])
            continue
        kept.append(candidate)
        buckets.setdefault(key, []).append(candidate)
        if len(kept) >= MAX_CANDIDATES:
            break
    kept.sort(key=lambda item: (item["centre"][1], item["centre"][0]))
    for index, candidate in enumerate(kept, start=1):
        candidate["candidate_id"] = f"cand_{index:06d}"
        candidate.setdefault("supporting_methods", [candidate["method"]])
    return kept


def analyse_rgb_image(rgb: np.ndarray, artifact_dir: Path, prefix: str = "image") -> dict[str, Any]:
    """Preprocess an RGB image and generate classical symbol candidates.

    Phase 1 candidates are evidence for Phase 2, not confirmed seats.
    """
    if rgb.ndim != 3 or rgb.shape[2] != 3:
        raise ValueError("Expected an RGB image array")
    height, width = rgb.shape[:2]
    bgr = cv2.cvtColor(rgb, cv2.COLOR_RGB2BGR)
    gray = cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY)
    clahe = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8))
    enhanced = clahe.apply(gray)
    blurred = cv2.GaussianBlur(enhanced, (3, 3), 0)

    border = np.concatenate([gray[0, :], gray[-1, :], gray[:, 0], gray[:, -1]])
    background_median = float(np.median(border))
    dark_background = background_median < 128
    threshold_type = cv2.THRESH_BINARY if dark_background else cv2.THRESH_BINARY_INV
    adaptive = cv2.adaptiveThreshold(
        blurred, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C, threshold_type, 31, 9
    )
    _, otsu = cv2.threshold(blurred, 0, 255, threshold_type + cv2.THRESH_OTSU)

    hsv = cv2.cvtColor(rgb, cv2.COLOR_RGB2HSV)
    # Any sufficiently saturated colour, not a magenta-only path.
    chromatic = cv2.inRange(hsv, np.array([0, 70, 40]), np.array([179, 255, 255]))

    kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (3, 3))
    adaptive_clean = cv2.morphologyEx(adaptive, cv2.MORPH_OPEN, kernel, iterations=1)
    chromatic_clean = cv2.morphologyEx(chromatic, cv2.MORPH_OPEN, kernel, iterations=1)
    combined_mask = cv2.bitwise_or(adaptive_clean, chromatic_clean)

    adaptive_candidates, adaptive_diag = _contour_candidates(adaptive_clean, "adaptive_threshold")
    chromatic_candidates, chromatic_diag = _contour_candidates(chromatic_clean, "chromatic_saturation")
    otsu_candidates, otsu_diag = _contour_candidates(otsu, "otsu_threshold")
    candidates = _dedupe(adaptive_candidates + chromatic_candidates + otsu_candidates)

    laplacian_variance = float(cv2.Laplacian(gray, cv2.CV_64F).var())
    edges = cv2.Canny(gray, 50, 150)
    quality = {
        "width": int(width),
        "height": int(height),
        "megapixels": _round(width * height / 1_000_000, 3),
        "background_median_luminance": _round(background_median, 2),
        "dark_background": bool(dark_background),
        "contrast_stddev": _round(float(gray.std()), 3),
        "blur_laplacian_variance": _round(laplacian_variance, 3),
        "edge_density": _round(float(np.mean(edges > 0)), 6),
        "mean_saturation": _round(float(hsv[:, :, 1].mean()), 3),
        "low_resolution_warning": bool(width < 800 or height < 600),
        "possible_blur_warning": bool(laplacian_variance < 35),
    }

    widths = [item["bbox"]["width"] for item in candidates]
    heights = [item["bbox"]["height"] for item in candidates]
    repeated = {
        "candidate_count": len(candidates),
        "median_width_px": _round(float(np.median(widths)), 2) if widths else None,
        "median_height_px": _round(float(np.median(heights)), 2) if heights else None,
    }

    artifact_dir.mkdir(parents=True, exist_ok=True)
    artifacts: dict[str, str] = {}
    outputs = {
        f"{prefix}_normalised.png": bgr,
        f"{prefix}_enhanced_gray.png": enhanced,
        f"{prefix}_mask.png": combined_mask,
    }
    overlay = bgr.copy()
    for candidate in candidates[:10000]:
        box = candidate["bbox"]
        cv2.rectangle(
            overlay,
            (box["x"], box["y"]),
            (box["x"] + box["width"], box["y"] + box["height"]),
            (0, 165, 255),
            1,
        )
    outputs[f"{prefix}_candidate_overlay.png"] = overlay
    for name, image in outputs.items():
        path = artifact_dir / name
        if cv2.imwrite(str(path), image):
            artifacts[name] = name

    return {
        "quality": quality,
        "preprocessing": {
            "operations": [
                "exif_orientation_if_present",
                "alpha_composite_on_white_if_present",
                "grayscale",
                "clahe",
                "gaussian_blur_3x3",
                "adaptive_gaussian_threshold",
                "otsu_threshold",
                "hsv_saturation_mask_any_colour",
                "morphological_open_3x3",
            ],
            "background_median_luminance": quality["background_median_luminance"],
            "dark_background": quality["dark_background"],
        },
        "classical_candidates": candidates,
        "candidate_diagnostics": {
            "adaptive_threshold": adaptive_diag,
            "chromatic_saturation": chromatic_diag,
            "otsu_threshold": otsu_diag,
            "after_deduplication": len(candidates),
            "repeated_symbol_estimate": repeated,
            "candidate_score_is_calibrated_confidence": False,
        },
        "artifacts": artifacts,
    }
