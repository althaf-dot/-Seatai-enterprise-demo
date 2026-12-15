from __future__ import annotations

from pathlib import Path
from typing import Any

from .common import read_json, write_json


def _bbox_polygon(box: dict[str, Any]) -> list[list[float]]:
    x, y = float(box["x"]), float(box["y"])
    width, height = float(box["width"]), float(box["height"])
    return [[x, y], [x + width, y], [x + width, y + height], [x, y + height]]


def phase1_result_to_draft_annotation(
    result: dict[str, Any],
    *,
    plan_id: str,
    rights_status: str,
    provenance: str,
    layout_families: list[str] | None = None,
) -> dict[str, Any]:
    """Convert Phase 1 candidates into a draft annotation for human correction.

    The output is explicitly draft and ambiguous. It is not ground truth and
    cannot be assigned to train/validation/locked_test until reviewed.
    """
    source = result.get("source", {})
    coordinate_spaces = result.get("coordinate_spaces", {})
    source_space = coordinate_spaces.get("source", {})
    kind = source.get("detected_kind", "png")
    input_type = {
        "pdf": "vector_text_pdf" if result.get("classification", {}).get("kind") == "vector_text" else "scanned_pdf",
        "png": "png",
        "jpeg": "jpeg",
        "webp": "webp",
    }.get(kind, "png")
    if kind == "pdf" and result.get("classification", {}).get("kind") == "hybrid":
        input_type = "hybrid_pdf"

    seats = []
    for index, candidate in enumerate(result.get("classical_candidates", []), start=1):
        geometry = candidate.get("source_geometry", {})
        box = geometry.get("bbox") or candidate.get("bbox")
        if not box:
            continue
        polygon = candidate.get("polygon") if geometry.get("coordinate_space") == "source_pixels_top_left_after_exif_orientation" else None
        seats.append(
            {
                "seat_id": f"seat_{index:06d}",
                "class": "seat",
                "polygon": polygon or _bbox_polygon(box),
                "orientation_deg": None,
                "label": {"value": None, "status": "unknown"},
                "row_id": None,
                "row_label": None,
                "section_id": None,
                "section_name": None,
                "visibility": "ambiguous",
                "notes": (
                    "Phase 1 classical candidate pre-annotation; human must verify class, geometry and label. "
                    f"candidate_id={candidate.get('candidate_id')}; methods={candidate.get('supporting_methods')}"
                ),
                "preannotation": True,
            }
        )

    texts = []
    words = result.get("extraction", {}).get("words", [])
    for index, word in enumerate(words, start=1):
        if not word.get("text"):
            continue
        polygon = [
            [float(word["x0"]), float(word["top"])],
            [float(word["x1"]), float(word["top"])],
            [float(word["x1"]), float(word["bottom"])],
            [float(word["x0"]), float(word["bottom"])],
        ]
        texts.append(
            {
                "text_id": f"text_{index:06d}",
                "polygon": polygon,
                "transcription": word["text"],
                "role": "unknown",
                "legibility": "legible",
                "language": None,
                "linked_seat_id": None,
                "linked_row_id": None,
                "linked_section_id": None,
                "preannotation": True,
            }
        )

    representation = result.get("classification", {}).get("representation_level", "unknown")
    if representation == "individual_symbol_candidate":
        representation = "individual_seats"
    elif representation == "block_or_zone_candidate":
        representation = "rows_or_blocks"
        # Do not carry invented individual seats into a block-only draft.
        seats = []
    else:
        representation = "unknown"

    return {
        "schema_version": "1.0",
        "plan_id": plan_id,
        "source": {
            "filename": source.get("original_filename", "unknown"),
            "sha256": source.get("sha256", "0" * 64),
            "kind": kind,
            "page_number": source.get("page_number", 1),
            "width": source_space.get("width") or source.get("page", {}).get("width_pt") or source.get("image", {}).get("width"),
            "height": source_space.get("height") or source.get("page", {}).get("height_pt") or source.get("image", {}).get("height"),
            "coordinate_space": source_space.get("name", "source_pixels_top_left").replace(
                "source_pixels_top_left_after_exif_orientation", "source_pixels_top_left"
            ),
            "rights_status": rights_status,
            "provenance": provenance,
            "venue_group_id": None,
            "template_group_id": None,
        },
        "tags": {
            "layout_families": layout_families or [],
            "input_type": input_type,
            "representation_level": representation,
            "quality": [],
            "languages": [],
        },
        "split": "unassigned",
        "annotation": {
            "guide_version": "1.0",
            "status": "draft",
            "annotator_id": None,
            "reviewer_id": None,
        },
        "seats": seats,
        "regions": [],
        "texts": texts,
        "preannotation_source": {
            "pipeline_version": result.get("pipeline_version"),
            "job_id": result.get("job_id"),
            "classification": result.get("classification"),
            "warnings": result.get("warnings", []),
        },
    }


def import_phase1_result(
    result_path: Path,
    output_path: Path,
    **kwargs: Any,
) -> dict[str, Any]:
    annotation = phase1_result_to_draft_annotation(read_json(result_path), **kwargs)
    write_json(output_path, annotation)
    return {
        "output": str(output_path),
        "plan_id": annotation["plan_id"],
        "draft_seats": len(annotation["seats"]),
        "draft_texts": len(annotation["texts"]),
        "status": "draft",
    }
