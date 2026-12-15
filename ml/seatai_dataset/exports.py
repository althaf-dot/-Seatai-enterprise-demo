from __future__ import annotations

from pathlib import Path
from typing import Any

from PIL import Image

from .common import polygon_area, polygon_bbox, write_json, write_jsonl
from .registry import load_annotations, load_registry
from .validation import validate_annotation

DETECTOR_CLASSES = [
    "seat",
    "accessible_seat",
    "restricted_seat",
    "seat_block",
    "legend_symbol",
]
REGION_CLASSES = [
    "section_block",
    "aisle_walkway",
    "stage",
    "field_pitch_court",
    "track_circuit",
    "arena_floor",
    "vip_area",
    "restricted_area",
    "entrance_exit",
    "obstruction",
    "legend",
    "title_block",
    "ignore_region",
]


def _selected_annotations(root: Path, split: str | None, *, allow_draft: bool = False) -> list[dict[str, Any]]:
    selected = []
    for annotation in load_annotations(root):
        if split and annotation.get("split") != split:
            continue
        clean = {key: value for key, value in annotation.items() if not key.startswith("_")}
        report = validate_annotation(clean)
        if report.errors:
            raise ValueError(f"{clean.get('plan_id')} has validation errors: {report.errors}")
        if not allow_draft and clean.get("annotation", {}).get("status") == "draft":
            raise ValueError(f"{clean.get('plan_id')} is still draft; exports require reviewed annotations")
        selected.append(clean)
    return selected


def export_coco(root: Path, output: Path, *, split: str | None = None, include_regions: bool = True) -> dict[str, Any]:
    annotations = _selected_annotations(root, split)
    categories = []
    category_ids: dict[str, int] = {}
    class_names = DETECTOR_CLASSES + (REGION_CLASSES if include_regions else [])
    for index, name in enumerate(class_names, start=1):
        categories.append({"id": index, "name": name, "supercategory": "seating"})
        category_ids[name] = index

    images = []
    coco_annotations = []
    annotation_id = 1
    for image_id, annotation in enumerate(annotations, start=1):
        source = annotation["source"]
        images.append(
            {
                "id": image_id,
                "file_name": source["filename"],
                "plan_id": annotation["plan_id"],
                "page_number": source["page_number"],
                "width": source["width"],
                "height": source["height"],
                "coordinate_space": source["coordinate_space"],
                "split": annotation["split"],
            }
        )
        items = [(seat["class"], seat["polygon"], seat["seat_id"]) for seat in annotation.get("seats", [])]
        if include_regions:
            items.extend(
                (region["class"], region["polygon"], region["region_id"])
                for region in annotation.get("regions", [])
            )
        for class_name, polygon, source_id in items:
            x0, y0, x1, y1 = polygon_bbox(polygon)
            coco_annotations.append(
                {
                    "id": annotation_id,
                    "image_id": image_id,
                    "category_id": category_ids[class_name],
                    "bbox": [x0, y0, x1 - x0, y1 - y0],
                    "area": polygon_area(polygon),
                    "segmentation": [[coordinate for point in polygon for coordinate in point]],
                    "iscrowd": 0,
                    "source_annotation_id": source_id,
                }
            )
            annotation_id += 1

    payload = {
        "info": {"description": "SeatAI derived COCO export", "version": "1.0", "split": split},
        "licenses": [],
        "categories": categories,
        "images": images,
        "annotations": coco_annotations,
    }
    write_json(output, payload)
    return {"output": str(output), "images": len(images), "annotations": len(coco_annotations), "split": split}


def export_yolo(root: Path, output_dir: Path, *, split: str | None = None) -> dict[str, Any]:
    """Derived axis-aligned YOLO labels. Canonical polygons remain the source of truth."""
    annotations = _selected_annotations(root, split)
    output_dir.mkdir(parents=True, exist_ok=True)
    (output_dir / "classes.txt").write_text("\n".join(DETECTOR_CLASSES) + "\n", encoding="utf-8")
    class_ids = {name: index for index, name in enumerate(DETECTOR_CLASSES)}
    total = 0
    for annotation in annotations:
        width = float(annotation["source"]["width"])
        height = float(annotation["source"]["height"])
        lines = []
        for seat in annotation.get("seats", []):
            x0, y0, x1, y1 = polygon_bbox(seat["polygon"])
            cx = ((x0 + x1) / 2.0) / width
            cy = ((y0 + y1) / 2.0) / height
            bw = (x1 - x0) / width
            bh = (y1 - y0) / height
            lines.append(f"{class_ids[seat['class']]} {cx:.6f} {cy:.6f} {bw:.6f} {bh:.6f}")
            total += 1
        (output_dir / f"{annotation['plan_id']}.txt").write_text(
            "\n".join(lines) + ("\n" if lines else ""), encoding="utf-8"
        )
    return {"output_dir": str(output_dir), "plans": len(annotations), "labels": total, "split": split}


def export_ocr(
    root: Path,
    output: Path,
    *,
    split: str | None = None,
    crop_dir: Path | None = None,
) -> dict[str, Any]:
    annotations = _selected_annotations(root, split)
    registry = {row["plan_id"]: row for row in load_registry(root)}
    rows: list[dict[str, Any]] = []
    crops_written = 0
    if crop_dir:
        crop_dir.mkdir(parents=True, exist_ok=True)

    for annotation in annotations:
        plan_id = annotation["plan_id"]
        source_image = None
        if crop_dir and annotation["source"]["kind"] != "pdf":
            row = registry.get(plan_id, {})
            source_path = root / row.get("source_path", "")
            if source_path.exists():
                source_image = Image.open(source_path).convert("RGB")
        for text in annotation.get("texts", []):
            if text.get("legibility") == "illegible" or not text.get("transcription"):
                continue
            x0, y0, x1, y1 = polygon_bbox(text["polygon"])
            crop_path = None
            if source_image is not None and crop_dir is not None:
                crop = source_image.crop(
                    (
                        max(0, int(x0)),
                        max(0, int(y0)),
                        min(source_image.width, int(x1 + 0.999)),
                        min(source_image.height, int(y1 + 0.999)),
                    )
                )
                crop_file = crop_dir / f"{plan_id}_{text['text_id']}.png"
                crop.save(crop_file)
                crop_path = str(crop_file)
                crops_written += 1
            rows.append(
                {
                    "plan_id": plan_id,
                    "split": annotation["split"],
                    "text_id": text["text_id"],
                    "transcription": text["transcription"],
                    "role": text["role"],
                    "legibility": text["legibility"],
                    "language": text.get("language"),
                    "polygon": text["polygon"],
                    "bbox": [x0, y0, x1 - x0, y1 - y0],
                    "coordinate_space": annotation["source"]["coordinate_space"],
                    "linked_seat_id": text.get("linked_seat_id"),
                    "linked_row_id": text.get("linked_row_id"),
                    "linked_section_id": text.get("linked_section_id"),
                    "crop_path": crop_path,
                }
            )
        if source_image is not None:
            source_image.close()

    write_jsonl(output, rows)
    return {"output": str(output), "texts": len(rows), "crops_written": crops_written, "split": split}
