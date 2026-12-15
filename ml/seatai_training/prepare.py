from __future__ import annotations

import hashlib
import json
import math
import shutil
from collections import Counter
from pathlib import Path
from typing import Any

from PIL import Image

from seatai_dataset.common import polygon_area, polygon_bbox, read_json, read_jsonl, write_json, write_jsonl
from seatai_dataset.exports import DETECTOR_CLASSES, REGION_CLASSES
from seatai_dataset.registry import load_annotations, load_registry
from seatai_dataset.validation import validate_annotation


def _copy_image(source: Path, destination: Path) -> None:
    destination.parent.mkdir(parents=True, exist_ok=True)
    if source.suffix.lower() in {".png", ".jpg", ".jpeg", ".webp"}:
        shutil.copy2(source, destination)
    else:
        raise ValueError(f"Training preparation needs a rendered raster image, got {source}. Render PDFs first.")


def _load_real_items(root: Path | None) -> list[dict[str, Any]]:
    if root is None or not Path(root).exists():
        return []
    root = Path(root)
    registry = {row["plan_id"]: row for row in load_registry(root)}
    items = []
    for annotation in load_annotations(root):
        annotation.pop("_annotation_path", None)
        if annotation.get("split") not in {"train", "validation", "locked_test"}:
            continue
        if annotation.get("annotation", {}).get("status") == "draft":
            continue
        report = validate_annotation(annotation)
        if report.errors:
            raise ValueError(f"Real annotation {annotation.get('plan_id')} invalid: {report.errors}")
        row = registry.get(annotation["plan_id"], {})
        source_path = root / row.get("source_path", "")
        items.append(
            {
                "plan_id": annotation["plan_id"],
                "split": annotation["split"],
                "synthetic": False,
                "annotation": annotation,
                "image_path": source_path,
            }
        )
    return items


def _load_synthetic_items(root: Path | None) -> list[dict[str, Any]]:
    if root is None or not Path(root).exists():
        return []
    root = Path(root)
    items = []
    for row in read_jsonl(root / "manifest.jsonl"):
        if row.get("split") != "train" or not row.get("synthetic"):
            raise ValueError("Synthetic manifest contains non-training or non-synthetic rows")
        annotation = read_json(root / row["annotation_path"])
        if annotation.get("split") != "train":
            raise ValueError(f"Synthetic annotation {annotation.get('plan_id')} is not train-only")
        report = validate_annotation(annotation)
        if report.errors:
            raise ValueError(f"Synthetic annotation {annotation.get('plan_id')} invalid: {report.errors}")
        items.append(
            {
                "plan_id": annotation["plan_id"],
                "split": "train",
                "synthetic": True,
                "annotation": annotation,
                "image_path": root / row["image_path"],
            }
        )
    return items


def prepare_training_data(
    output_dir: Path,
    *,
    real_root: Path | None = None,
    synthetic_root: Path | None = None,
    synthetic_cap_ratio: float = 0.5,
    include_regions: bool = True,
) -> dict[str, Any]:
    """Prepare canonical + COCO training data.

    Synthetic plans are train-only and capped as a fraction of train plans.
    If there are no real train plans, synthetic-only preparation is allowed
    for smoke tests but is explicitly marked not benchmarkable.
    """
    if not 0 <= synthetic_cap_ratio <= 1:
        raise ValueError("synthetic_cap_ratio must be between 0 and 1")
    output_dir = Path(output_dir)
    real_items = _load_real_items(real_root)
    synthetic_items = _load_synthetic_items(synthetic_root)

    real_train = [item for item in real_items if item["split"] == "train"]
    if real_train and synthetic_cap_ratio < 1:
        max_synthetic = int(math.floor((synthetic_cap_ratio / (1 - synthetic_cap_ratio)) * len(real_train))) if synthetic_cap_ratio else 0
        synthetic_items = synthetic_items[:max_synthetic]
    elif not real_train:
        # Smoke-test mode only; summary carries a loud warning.
        pass
    elif synthetic_cap_ratio == 1:
        pass

    items = real_items + synthetic_items
    if not items:
        raise ValueError("No reviewed real annotations or synthetic plans found")

    categories = []
    category_ids: dict[str, int] = {}
    for index, name in enumerate(DETECTOR_CLASSES + (REGION_CLASSES if include_regions else []), start=1):
        categories.append({"id": index, "name": name, "supercategory": "seating"})
        category_ids[name] = index

    split_counts: Counter[str] = Counter()
    source_counts: Counter[str] = Counter()
    manifest_rows = []
    coco_by_split: dict[str, dict[str, Any]] = {
        split: {"info": {"description": "SeatAI prepared COCO", "split": split}, "licenses": [], "categories": categories, "images": [], "annotations": []}
        for split in ("train", "validation", "locked_test")
    }
    image_ids: Counter[str] = Counter()
    annotation_ids: Counter[str] = Counter()

    for item in items:
        annotation = item["annotation"]
        split = item["split"]
        if item["synthetic"] and split != "train":
            raise ValueError("Synthetic data must never enter validation or locked_test")
        source_image = Path(item["image_path"])
        if not source_image.exists():
            raise ValueError(f"Image for {item['plan_id']} not found: {source_image}")
        suffix = source_image.suffix.lower() or ".png"
        relative_image = Path("images") / split / f"{item['plan_id']}{suffix}"
        _copy_image(source_image, output_dir / relative_image)
        relative_annotation = Path("annotations") / split / f"{item['plan_id']}.json"
        write_json(output_dir / relative_annotation, annotation)

        image_ids[split] += 1
        image_id = image_ids[split]
        coco = coco_by_split[split]
        coco["images"].append(
            {
                "id": image_id,
                "file_name": str(relative_image),
                "plan_id": item["plan_id"],
                "width": annotation["source"]["width"],
                "height": annotation["source"]["height"],
                "synthetic": item["synthetic"],
                "layout_families": annotation.get("tags", {}).get("layout_families", []),
            }
        )
        objects = [(seat["class"], seat["polygon"], seat["seat_id"]) for seat in annotation.get("seats", [])]
        if include_regions:
            objects.extend((region["class"], region["polygon"], region["region_id"]) for region in annotation.get("regions", []))
        for class_name, polygon, source_id in objects:
            annotation_ids[split] += 1
            x0, y0, x1, y1 = polygon_bbox(polygon)
            coco["annotations"].append(
                {
                    "id": annotation_ids[split],
                    "image_id": image_id,
                    "category_id": category_ids[class_name],
                    "bbox": [x0, y0, x1 - x0, y1 - y0],
                    "area": polygon_area(polygon),
                    "segmentation": [[coordinate for point in polygon for coordinate in point]],
                    "iscrowd": 0,
                    "source_annotation_id": source_id,
                }
            )
        split_counts[split] += 1
        source_counts["synthetic" if item["synthetic"] else "real"] += 1
        manifest_rows.append(
            {
                "plan_id": item["plan_id"],
                "split": split,
                "synthetic": item["synthetic"],
                "image_path": str(relative_image),
                "annotation_path": str(relative_annotation),
                "layout_families": annotation.get("tags", {}).get("layout_families", []),
                "individual_seats": sum(
                    1 for seat in annotation.get("seats", []) if seat["class"] in {"seat", "accessible_seat", "restricted_seat"}
                ),
            }
        )

    for split, coco in coco_by_split.items():
        write_json(output_dir / f"coco_{split}.json", coco)
    write_jsonl(output_dir / "manifest.jsonl", manifest_rows)

    warnings = []
    if not real_train:
        warnings.append("No real train plans: synthetic-only smoke data. Do not report recognition accuracy.")
    if split_counts["validation"] == 0:
        warnings.append("No validation plans: model selection/calibration cannot be performed.")
    if split_counts["locked_test"] == 0:
        warnings.append("No locked-test plans: acceptance benchmark cannot be performed.")
    train_total = split_counts["train"]
    synthetic_train = sum(1 for row in manifest_rows if row["split"] == "train" and row["synthetic"])
    summary = {
        "output_dir": str(output_dir),
        "plans": len(items),
        "split_counts": dict(split_counts),
        "source_counts": dict(source_counts),
        "synthetic_cap_ratio": synthetic_cap_ratio,
        "synthetic_train_fraction": synthetic_train / train_total if train_total else 0,
        "categories": [category["name"] for category in categories],
        "warnings": warnings,
        "benchmarkable": bool(real_train and split_counts["validation"] and split_counts["locked_test"]),
    }
    write_json(output_dir / "summary.json", summary)
    return summary


def tile_prepared_data(
    prepared_dir: Path,
    output_dir: Path,
    *,
    tile_size: int = 1024,
    overlap: float = 0.22,
    min_visibility: float = 0.55,
) -> dict[str, Any]:
    """Create tiled COCO data from prepared canonical annotations.

    Seat annotations are clipped to tile bounds and kept only when enough of
    the original bbox remains visible. Region polygons are not tiled in v1;
    whole-page region training remains a Phase 3 concern.
    """
    if tile_size < 256:
        raise ValueError("tile_size must be at least 256")
    if not 0 <= overlap < 0.8:
        raise ValueError("overlap must be between 0 and 0.8")
    prepared_dir = Path(prepared_dir)
    output_dir = Path(output_dir)
    rows = read_jsonl(prepared_dir / "manifest.jsonl")
    categories = [
        {"id": index, "name": name, "supercategory": "seating"}
        for index, name in enumerate(DETECTOR_CLASSES, start=1)
    ]
    category_ids = {category["name"]: category["id"] for category in categories}
    step = max(1, int(tile_size * (1 - overlap)))
    summary_counts: Counter[str] = Counter()
    tile_manifest = []

    for split in ("train", "validation", "locked_test"):
        coco: dict[str, Any] = {
            "info": {"description": "SeatAI tiled COCO", "split": split, "tile_size": tile_size, "overlap": overlap},
            "licenses": [],
            "categories": categories,
            "images": [],
            "annotations": [],
        }
        image_id = 0
        annotation_id = 0
        for row in [item for item in rows if item["split"] == split]:
            annotation = read_json(prepared_dir / row["annotation_path"])
            image_path = prepared_dir / row["image_path"]
            with Image.open(image_path) as source_image:
                image = source_image.convert("RGB")
                width, height = image.size
                x_starts = list(range(0, max(1, width - tile_size + 1), step)) or [0]
                y_starts = list(range(0, max(1, height - tile_size + 1), step)) or [0]
                if x_starts[-1] != max(0, width - tile_size):
                    x_starts.append(max(0, width - tile_size))
                if y_starts[-1] != max(0, height - tile_size):
                    y_starts.append(max(0, height - tile_size))
                for tile_y in sorted(set(y_starts)):
                    for tile_x in sorted(set(x_starts)):
                        tile_w = min(tile_size, width - tile_x)
                        tile_h = min(tile_size, height - tile_y)
                        tile_annotations = []
                        for seat in annotation.get("seats", []):
                            x0, y0, x1, y1 = polygon_bbox(seat["polygon"])
                            original_area = max(1.0, (x1 - x0) * (y1 - y0))
                            cx0, cy0 = max(x0, tile_x), max(y0, tile_y)
                            cx1, cy1 = min(x1, tile_x + tile_w), min(y1, tile_y + tile_h)
                            visible_area = max(0.0, cx1 - cx0) * max(0.0, cy1 - cy0)
                            if visible_area / original_area < min_visibility:
                                continue
                            clipped_polygon = [
                                [min(max(point[0], tile_x), tile_x + tile_w) - tile_x,
                                 min(max(point[1], tile_y), tile_y + tile_h) - tile_y]
                                for point in seat["polygon"]
                            ]
                            tile_annotations.append((seat, clipped_polygon, (cx0 - tile_x, cy0 - tile_y, cx1 - tile_x, cy1 - tile_y)))
                        # Keep empty tiles in train as hard negatives, but cap by keeping all for now.
                        image_id += 1
                        tile_name = f"{row['plan_id']}_x{tile_x}_y{tile_y}.png"
                        relative_tile = Path("images") / split / tile_name
                        destination = output_dir / relative_tile
                        destination.parent.mkdir(parents=True, exist_ok=True)
                        image.crop((tile_x, tile_y, tile_x + tile_w, tile_y + tile_h)).save(destination)
                        coco["images"].append(
                            {
                                "id": image_id,
                                "file_name": str(relative_tile),
                                "plan_id": row["plan_id"],
                                "tile_x": tile_x,
                                "tile_y": tile_y,
                                "width": tile_w,
                                "height": tile_h,
                                "synthetic": row["synthetic"],
                            }
                        )
                        for seat, polygon, box in tile_annotations:
                            annotation_id += 1
                            coco["annotations"].append(
                                {
                                    "id": annotation_id,
                                    "image_id": image_id,
                                    "category_id": category_ids[seat["class"]],
                                    "bbox": [box[0], box[1], box[2] - box[0], box[3] - box[1]],
                                    "area": polygon_area(polygon),
                                    "segmentation": [[coordinate for point in polygon for coordinate in point]],
                                    "iscrowd": 0,
                                    "source_annotation_id": seat["seat_id"],
                                }
                            )
                        summary_counts[f"{split}_tiles"] += 1
                        summary_counts[f"{split}_annotations"] += len(tile_annotations)
                        tile_manifest.append(
                            {
                                "split": split,
                                "plan_id": row["plan_id"],
                                "tile_path": str(relative_tile),
                                "tile_x": tile_x,
                                "tile_y": tile_y,
                                "annotations": len(tile_annotations),
                                "synthetic": row["synthetic"],
                            }
                        )
        write_json(output_dir / f"coco_tiles_{split}.json", coco)

    write_jsonl(output_dir / "tile_manifest.jsonl", tile_manifest)
    summary = {
        "prepared_dir": str(prepared_dir),
        "output_dir": str(output_dir),
        "tile_size": tile_size,
        "overlap": overlap,
        "min_visibility": min_visibility,
        "counts": dict(summary_counts),
    }
    write_json(output_dir / "summary.json", summary)
    return summary
