from __future__ import annotations

import math
from pathlib import Path
from typing import Any

import numpy as np
import pdfplumber
import pypdfium2 as pdfium
from PIL import Image

from .image_pipeline import analyse_rgb_image
from .validation import UploadValidationError

MAX_EXTRACTED_ITEMS = 20_000


def _json_safe(value: Any) -> Any:
    if value is None or isinstance(value, (str, bool, int)):
        return value
    if isinstance(value, float):
        return round(value, 4) if math.isfinite(value) else None
    if isinstance(value, (list, tuple)):
        return [_json_safe(item) for item in value]
    if isinstance(value, dict):
        return {str(key): _json_safe(item) for key, item in value.items()}
    return str(value)


def _cap(items: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], bool]:
    return items[:MAX_EXTRACTED_ITEMS], len(items) > MAX_EXTRACTED_ITEMS


def _object_summary(objects: list[dict[str, Any]], fields: tuple[str, ...]) -> list[dict[str, Any]]:
    summary = []
    for obj in objects:
        summary.append({field: _json_safe(obj.get(field)) for field in fields if field in obj})
    return summary


def classify_pdf_page(
    *,
    text_chars: int,
    vector_objects: int,
    image_coverage: float,
    small_vector_objects: int,
    large_vector_objects: int,
) -> dict[str, Any]:
    substantial_text_or_vector = text_chars >= 20 or vector_objects >= 20
    reasons: list[str] = []
    if image_coverage >= 0.5 and not substantial_text_or_vector:
        kind = "raster_image"
        reasons.append("A raster image covers at least half the page and embedded text/vector evidence is limited.")
    elif image_coverage >= 0.2 and substantial_text_or_vector:
        kind = "hybrid"
        reasons.append("The page contains both substantial embedded text/vector evidence and a large raster image.")
    elif substantial_text_or_vector:
        kind = "vector_text"
        reasons.append("The page contains substantial embedded text and/or vector objects.")
    elif image_coverage > 0:
        kind = "raster_image"
        reasons.append("The page contains raster imagery with limited embedded text/vector evidence.")
    else:
        kind = "unknown"
        reasons.append("Insufficient embedded evidence to classify the page confidently.")

    if small_vector_objects >= 20:
        representation = "individual_symbol_candidate"
        reasons.append("Many small vector objects may represent individual seat symbols; Phase 2 must verify this.")
    elif large_vector_objects >= 3 and small_vector_objects < 20:
        representation = "block_or_zone_candidate"
        reasons.append("Large vector regions dominate; the plan may not draw individual seats.")
    else:
        representation = "unknown"
        reasons.append("Representation level cannot be established in Phase 1.")

    return {
        "kind": kind,
        "representation_level": representation,
        "reasons": reasons,
        "evidence": {
            "text_characters": text_chars,
            "vector_objects": vector_objects,
            "small_vector_objects": small_vector_objects,
            "large_vector_objects": large_vector_objects,
            "raster_image_page_coverage": round(image_coverage, 4),
        },
    }


def analyse_pdf(
    source_path: Path,
    *,
    page_number: int,
    requested_dpi: int,
    max_pages: int,
    max_render_pixels: int,
    artifact_dir: Path,
) -> dict[str, Any]:
    if page_number < 1:
        raise UploadValidationError("page_number must be at least 1.", status_code=422)
    if requested_dpi < 72 or requested_dpi > 400:
        raise UploadValidationError("dpi must be between 72 and 400.", status_code=422)

    try:
        with pdfplumber.open(source_path) as pdf:
            page_count = len(pdf.pages)
            if page_count == 0:
                raise UploadValidationError("PDF contains no pages.", status_code=422)
            if page_count > max_pages:
                raise UploadValidationError(
                    f"PDF exceeds the {max_pages}-page safety limit.", status_code=413
                )
            if page_number > page_count:
                raise UploadValidationError(
                    f"page_number {page_number} exceeds the PDF page count ({page_count}).",
                    status_code=422,
                )
            page = pdf.pages[page_number - 1]
            page_width = float(page.width)
            page_height = float(page.height)
            rotation = int(getattr(page, "rotation", 0) or 0)
            mediabox = _json_safe(getattr(page, "mediabox", None))
            cropbox = _json_safe(getattr(page, "cropbox", None))

            chars_raw = list(page.chars or [])
            words_raw = page.extract_words() or []
            rects_raw = list(page.rects or [])
            lines_raw = list(page.lines or [])
            curves_raw = list(page.curves or [])
            images_raw = list(page.images or [])

            chars = _object_summary(
                chars_raw,
                ("text", "x0", "top", "x1", "bottom", "fontname", "size", "upright", "matrix"),
            )
            words = _object_summary(words_raw, ("text", "x0", "top", "x1", "bottom", "upright", "direction"))
            vector_fields = (
                "x0", "top", "x1", "bottom", "width", "height", "linewidth",
                "stroke", "fill", "stroking_color", "non_stroking_color", "pts",
            )
            rects = _object_summary(rects_raw, vector_fields)
            lines = _object_summary(lines_raw, vector_fields)
            curves = _object_summary(curves_raw, vector_fields)
            images = _object_summary(
                images_raw,
                ("x0", "top", "x1", "bottom", "width", "height", "srcsize", "colorspace", "bits"),
            )
    except UploadValidationError:
        raise
    except Exception as exc:
        raise UploadValidationError(f"Could not parse PDF: {exc}", status_code=422) from exc

    page_area = max(1.0, page_width * page_height)
    image_coverage = 0.0
    for image in images_raw:
        width = max(0.0, float(image.get("x1", 0)) - float(image.get("x0", 0)))
        height = max(0.0, float(image.get("bottom", 0)) - float(image.get("top", 0)))
        image_coverage += min(page_area, width * height) / page_area
    image_coverage = min(1.0, image_coverage)

    vector_objects = rects_raw + lines_raw + curves_raw
    small_vector_objects = 0
    large_vector_objects = 0
    for obj in vector_objects:
        width = abs(float(obj.get("x1", 0)) - float(obj.get("x0", 0)))
        height = abs(float(obj.get("bottom", 0)) - float(obj.get("top", 0)))
        if 2 <= width <= page_width * 0.08 and 2 <= height <= page_height * 0.08:
            small_vector_objects += 1
        if width >= page_width * 0.12 or height >= page_height * 0.12:
            large_vector_objects += 1

    classification = classify_pdf_page(
        text_chars=len(chars_raw),
        vector_objects=len(vector_objects),
        image_coverage=image_coverage,
        small_vector_objects=small_vector_objects,
        large_vector_objects=large_vector_objects,
    )

    # Render with PDFium at a controlled DPI and pixel budget.
    scale = requested_dpi / 72.0
    estimated_pixels = page_width * scale * page_height * scale
    if estimated_pixels > max_render_pixels:
        scale *= math.sqrt(max_render_pixels / estimated_pixels)
    effective_dpi = scale * 72.0

    try:
        pdf_doc = pdfium.PdfDocument(str(source_path))
        try:
            pdf_page = pdf_doc[page_number - 1]
            bitmap = pdf_page.render(scale=scale)
            pil_image: Image.Image = bitmap.to_pil().convert("RGB")
            rgb = np.asarray(pil_image).copy()
        finally:
            pdf_doc.close()
    except Exception as exc:
        raise UploadValidationError(f"Could not render PDF page: {exc}", status_code=422) from exc

    image_result = analyse_rgb_image(rgb, artifact_dir, prefix="pdf_page")
    # Map classical candidates back to PDF points (top-left origin, as pdfplumber reports).
    for candidate in image_result["classical_candidates"]:
        box = candidate["bbox"]
        candidate["source_geometry"] = {
            "coordinate_space": "pdf_points_top_left",
            "bbox": {
                "x": round(box["x"] / scale, 3),
                "y": round(box["y"] / scale, 3),
                "width": round(box["width"] / scale, 3),
                "height": round(box["height"] / scale, 3),
            },
            "centre": [round(candidate["centre"][0] / scale, 3), round(candidate["centre"][1] / scale, 3)],
        }

    capped: dict[str, Any] = {}
    truncated: dict[str, bool] = {}
    for name, items in {
        "characters": chars,
        "words": words,
        "rectangles": rects,
        "lines": lines,
        "curves": curves,
        "images": images,
    }.items():
        capped[name], truncated[name] = _cap(items)

    return {
        "page_count": page_count,
        "page_number": page_number,
        "page": {
            "width_pt": round(page_width, 3),
            "height_pt": round(page_height, 3),
            "rotation_deg": rotation,
            "mediabox": mediabox,
            "cropbox": cropbox,
            "coordinate_space": "pdf_points_top_left",
        },
        "classification": classification,
        "extraction": {
            "counts": {
                "characters": len(chars_raw),
                "words": len(words_raw),
                "rectangles": len(rects_raw),
                "lines": len(lines_raw),
                "curves": len(curves_raw),
                "images": len(images_raw),
            },
            "truncated": truncated,
            **capped,
        },
        "render": {
            "requested_dpi": requested_dpi,
            "effective_dpi": round(effective_dpi, 2),
            "scale_px_per_pt": round(scale, 6),
            "width_px": int(rgb.shape[1]),
            "height_px": int(rgb.shape[0]),
            "transform": "rendered_px = pdf_points_top_left * scale_px_per_pt",
        },
        "image_analysis": image_result,
        "_rgb": rgb,
    }
