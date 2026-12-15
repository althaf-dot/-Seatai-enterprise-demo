from __future__ import annotations

import hashlib
import re
import shutil
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from PIL import Image, ImageOps

from .common import read_json, read_jsonl, sha256_file, write_json, write_jsonl
from .validation import validate_annotation

REGISTRY_NAME = "registry.jsonl"


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def detect_kind(data: bytes) -> tuple[str, str]:
    if data[:5] == b"%PDF-":
        return "pdf", ".pdf"
    if data[:8] == b"\x89PNG\r\n\x1a\n":
        return "png", ".png"
    if data[:3] == b"\xff\xd8\xff":
        return "jpeg", ".jpg"
    if len(data) >= 12 and data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "webp", ".webp"
    raise ValueError("Unsupported file: expected PDF, PNG, JPG/JPEG or WebP magic bytes")


def slugify(value: str) -> str:
    slug = re.sub(r"[^a-zA-Z0-9]+", "-", value.strip().lower()).strip("-")
    return slug[:64] or "plan"


def init_dataset(root: Path) -> dict[str, Any]:
    root = Path(root)
    for relative in ("sources", "annotations", "exports", "manifests"):
        (root / relative).mkdir(parents=True, exist_ok=True)
    registry = root / REGISTRY_NAME
    if not registry.exists():
        registry.write_text("", encoding="utf-8")
    readme = root / "README.md"
    if not readme.exists():
        readme.write_text(
            "# SeatAI Dataset v0\n\n"
            "Real seating-plan sources and annotations live here locally. "
            "Do not commit customer plans or annotations without documented rights.\n\n"
            "- `sources/<plan_id>/original.*`: registered source file\n"
            "- `annotations/<plan_id>.json`: canonical annotation\n"
            "- `registry.jsonl`: intake registry\n"
            "- `exports/`: derived COCO/OCR/YOLO exports\n"
            "- `manifests/`: frozen dataset manifests\n",
            encoding="utf-8",
        )
    return {"root": str(root), "registry": str(registry)}


def load_registry(root: Path) -> list[dict[str, Any]]:
    return read_jsonl(Path(root) / REGISTRY_NAME)


def save_registry(root: Path, rows: list[dict[str, Any]]) -> None:
    write_jsonl(Path(root) / REGISTRY_NAME, rows)


def annotation_path(root: Path, plan_id: str) -> Path:
    return Path(root) / "annotations" / f"{plan_id}.json"


def load_annotations(root: Path) -> list[dict[str, Any]]:
    annotations = []
    for path in sorted((Path(root) / "annotations").glob("*.json")):
        annotation = read_json(path)
        annotation["_annotation_path"] = str(path)
        annotations.append(annotation)
    return annotations


def inspect_source(path: Path, kind: str, page_number: int) -> dict[str, Any]:
    if kind == "pdf":
        try:
            import pdfplumber
        except ImportError as exc:
            raise ValueError("pdfplumber is required to register PDF plans") from exc
        with pdfplumber.open(path) as pdf:
            if page_number < 1 or page_number > len(pdf.pages):
                raise ValueError(f"page_number {page_number} outside PDF page count {len(pdf.pages)}")
            page = pdf.pages[page_number - 1]
            return {
                "width": float(page.width),
                "height": float(page.height),
                "coordinate_space": "pdf_points_top_left",
                "page_count": len(pdf.pages),
            }
    with Image.open(path) as image:
        oriented = ImageOps.exif_transpose(image)
        return {
            "width": float(oriented.width),
            "height": float(oriented.height),
            "coordinate_space": "source_pixels_top_left",
            "page_count": 1,
        }


def register_plan(
    root: Path,
    source_file: Path,
    *,
    rights_status: str,
    provenance: str,
    layout_families: list[str],
    input_type: str,
    representation_level: str,
    quality: list[str] | None = None,
    languages: list[str] | None = None,
    venue_group_id: str | None = None,
    template_group_id: str | None = None,
    page_number: int = 1,
    plan_id: str | None = None,
) -> dict[str, Any]:
    root = Path(root)
    init_dataset(root)
    source_file = Path(source_file)
    data = source_file.read_bytes()
    if not data:
        raise ValueError("Source file is empty")
    kind, extension = detect_kind(data)
    digest = sha256_file(source_file)

    registry = load_registry(root)
    duplicate = next((row for row in registry if row.get("sha256") == digest and row.get("page_number") == page_number), None)
    if duplicate:
        raise ValueError(f"Duplicate source/page already registered as {duplicate['plan_id']}")

    if not plan_id:
        plan_id = f"plan_{slugify(source_file.stem)}_{digest[:8]}_p{page_number}"
    if any(row.get("plan_id") == plan_id for row in registry):
        raise ValueError(f"plan_id already exists: {plan_id}")

    inspected = inspect_source(source_file, kind, page_number)
    destination_dir = root / "sources" / plan_id
    destination_dir.mkdir(parents=True, exist_ok=False)
    destination = destination_dir / f"original{extension}"
    shutil.copy2(source_file, destination)

    annotation = {
        "schema_version": "1.0",
        "plan_id": plan_id,
        "source": {
            "filename": source_file.name,
            "sha256": digest,
            "kind": kind,
            "page_number": page_number,
            "width": inspected["width"],
            "height": inspected["height"],
            "coordinate_space": inspected["coordinate_space"],
            "rights_status": rights_status,
            "provenance": provenance,
            "venue_group_id": venue_group_id,
            "template_group_id": template_group_id,
        },
        "tags": {
            "layout_families": layout_families,
            "input_type": input_type,
            "representation_level": representation_level,
            "quality": quality or [],
            "languages": languages or [],
        },
        "split": "unassigned",
        "annotation": {
            "guide_version": "1.0",
            "status": "draft",
            "annotator_id": None,
            "reviewer_id": None,
        },
        "seats": [],
        "regions": [],
        "texts": [],
    }
    ann_path = annotation_path(root, plan_id)
    write_json(ann_path, annotation)

    row = {
        "plan_id": plan_id,
        "registered_at": utc_now(),
        "source_path": str(destination.relative_to(root)),
        "annotation_path": str(ann_path.relative_to(root)),
        "original_filename": source_file.name,
        "sha256": digest,
        "kind": kind,
        "page_number": page_number,
        "page_count": inspected["page_count"],
        "width": inspected["width"],
        "height": inspected["height"],
        "rights_status": rights_status,
        "provenance": provenance,
        "layout_families": layout_families,
        "input_type": input_type,
        "representation_level": representation_level,
        "quality": quality or [],
        "languages": languages or [],
        "venue_group_id": venue_group_id,
        "template_group_id": template_group_id,
        "split": "unassigned",
        "annotation_status": "draft",
    }
    registry.append(row)
    save_registry(root, registry)
    return row


def group_key(annotation: dict[str, Any]) -> str:
    source = annotation.get("source", {})
    return (
        source.get("template_group_id")
        or source.get("venue_group_id")
        or annotation.get("plan_id")
        or "unknown"
    )


def assign_splits(
    root: Path,
    *,
    seed: int = 42,
    validation_ratio: float = 0.15,
    locked_test_ratio: float = 0.2,
    write: bool = False,
    force_locked_test: bool = False,
) -> dict[str, Any]:
    if validation_ratio < 0 or locked_test_ratio < 0 or validation_ratio + locked_test_ratio >= 1:
        raise ValueError("validation_ratio + locked_test_ratio must be between 0 and 1")

    annotations = load_annotations(root)
    groups: dict[str, list[dict[str, Any]]] = defaultdict(list)
    protected: list[dict[str, Any]] = []
    for annotation in annotations:
        if annotation.get("split") == "locked_test" and not force_locked_test:
            protected.append(annotation)
        else:
            groups[group_key(annotation)].append(annotation)

    ordered_groups = sorted(
        groups.items(),
        key=lambda item: hashlib.sha256(f"{seed}:{item[0]}".encode()).hexdigest(),
    )
    total_assignable = sum(len(items) for _, items in ordered_groups)
    targets = {
        "locked_test": round(total_assignable * locked_test_ratio),
        "validation": round(total_assignable * validation_ratio),
    }
    counts = {"train": 0, "validation": 0, "locked_test": len(protected)}
    assignments: dict[str, str] = {item["plan_id"]: "locked_test" for item in protected}

    # Assign whole groups to the split with the largest remaining deficit.
    for _, items in ordered_groups:
        deficits = {
            "locked_test": targets["locked_test"] - (counts["locked_test"] - len(protected)),
            "validation": targets["validation"] - counts["validation"],
        }
        if deficits["locked_test"] > 0 and deficits["locked_test"] >= deficits["validation"]:
            split = "locked_test"
        elif deficits["validation"] > 0:
            split = "validation"
        else:
            split = "train"
        for annotation in items:
            assignments[annotation["plan_id"]] = split
        counts[split] += len(items)

    # Leakage check: one group must map to one split.
    group_splits: dict[str, set[str]] = defaultdict(set)
    for annotation in annotations:
        group_splits[group_key(annotation)].add(assignments[annotation["plan_id"]])
    leaked = {group: sorted(splits) for group, splits in group_splits.items() if len(splits) > 1}
    if leaked:
        raise ValueError(f"Split leakage detected: {leaked}")

    if write:
        registry = {row["plan_id"]: row for row in load_registry(root)}
        for annotation in annotations:
            split = assignments[annotation["plan_id"]]
            annotation["split"] = split
            path = Path(annotation.pop("_annotation_path"))
            write_json(path, annotation)
            if annotation["plan_id"] in registry:
                registry[annotation["plan_id"]]["split"] = split
        save_registry(root, list(registry.values()))

    return {
        "seed": seed,
        "write": write,
        "counts": counts,
        "assignments": assignments,
        "protected_locked_test": [item["plan_id"] for item in protected],
        "leakage_groups": leaked,
    }


V0_TARGETS = {
    "plans_min": 40,
    "plans_max": 60,
    "individual_seats_min": 10_000,
    "layout_families": [
        "rectangular",
        "theatre",
        "tournament",
        "football_stadium",
        "f1_grandstand",
        "curved",
        "circular",
        "irregular_arena",
        "multi_section",
    ],
}


def dataset_stats(root: Path) -> dict[str, Any]:
    annotations = load_annotations(root)
    layout_counts: Counter[str] = Counter()
    input_counts: Counter[str] = Counter()
    representation_counts: Counter[str] = Counter()
    split_counts: Counter[str] = Counter()
    rights_counts: Counter[str] = Counter()
    seat_class_counts: Counter[str] = Counter()
    region_class_counts: Counter[str] = Counter()
    text_role_counts: Counter[str] = Counter()
    label_status_counts: Counter[str] = Counter()
    validation_errors = 0
    validation_warnings = 0

    for annotation in annotations:
        tags = annotation.get("tags", {})
        layout_counts.update(tags.get("layout_families", []))
        input_counts[tags.get("input_type", "unknown")] += 1
        representation_counts[tags.get("representation_level", "unknown")] += 1
        split_counts[annotation.get("split", "unassigned")] += 1
        rights_counts[annotation.get("source", {}).get("rights_status", "unknown")] += 1
        for seat in annotation.get("seats", []):
            seat_class_counts[seat.get("class", "unknown")] += 1
            label_status_counts[seat.get("label", {}).get("status", "unknown")] += 1
        for region in annotation.get("regions", []):
            region_class_counts[region.get("class", "unknown")] += 1
        for text in annotation.get("texts", []):
            text_role_counts[text.get("role", "unknown")] += 1
        clean = {key: value for key, value in annotation.items() if not key.startswith("_")}
        report = validate_annotation(clean)
        validation_errors += len(report.errors)
        validation_warnings += len(report.warnings)

    individual_seats = sum(
        seat_class_counts[name] for name in ("seat", "accessible_seat", "restricted_seat")
    )
    missing_layouts = [name for name in V0_TARGETS["layout_families"] if layout_counts[name] == 0]
    return {
        "plans": len(annotations),
        "individual_seats": individual_seats,
        "seat_blocks": seat_class_counts["seat_block"],
        "texts": sum(text_role_counts.values()),
        "layout_families": dict(sorted(layout_counts.items())),
        "input_types": dict(sorted(input_counts.items())),
        "representation_levels": dict(sorted(representation_counts.items())),
        "splits": dict(sorted(split_counts.items())),
        "rights": dict(sorted(rights_counts.items())),
        "seat_classes": dict(sorted(seat_class_counts.items())),
        "region_classes": dict(sorted(region_class_counts.items())),
        "text_roles": dict(sorted(text_role_counts.items())),
        "label_status": dict(sorted(label_status_counts.items())),
        "validation": {"errors": validation_errors, "warnings": validation_warnings},
        "v0_targets": V0_TARGETS,
        "v0_progress": {
            "plans_min_met": len(annotations) >= V0_TARGETS["plans_min"],
            "individual_seats_min_met": individual_seats >= V0_TARGETS["individual_seats_min"],
            "missing_layout_families": missing_layouts,
        },
    }


def freeze_dataset(root: Path, output: Path, *, dataset_version: str) -> dict[str, Any]:
    root = Path(root)
    annotations = load_annotations(root)
    registry = {row["plan_id"]: row for row in load_registry(root)}
    entries = []
    errors: list[str] = []
    for annotation in annotations:
        ann_path = Path(annotation.pop("_annotation_path"))
        report = validate_annotation(annotation)
        if report.errors:
            errors.append(f"{annotation.get('plan_id')}: {'; '.join(report.errors)}")
        row = registry.get(annotation["plan_id"], {})
        source_rel = row.get("source_path")
        source_path = root / source_rel if source_rel else None
        entries.append(
            {
                "plan_id": annotation["plan_id"],
                "split": annotation.get("split"),
                "group_key": group_key(annotation),
                "source_sha256": annotation.get("source", {}).get("sha256"),
                "source_file_sha256": sha256_file(source_path) if source_path and source_path.exists() else None,
                "annotation_path": str(ann_path.relative_to(root)),
                "annotation_sha256": sha256_file(ann_path),
                "seats": len(annotation.get("seats", [])),
                "regions": len(annotation.get("regions", [])),
                "texts": len(annotation.get("texts", [])),
                "rights_status": annotation.get("source", {}).get("rights_status"),
            }
        )
    if errors:
        raise ValueError("Cannot freeze dataset with validation errors:\n" + "\n".join(errors))

    manifest = {
        "dataset_version": dataset_version,
        "frozen_at": utc_now(),
        "annotation_schema_version": "1.0",
        "stats": dataset_stats(root),
        "entries": sorted(entries, key=lambda item: item["plan_id"]),
    }
    manifest["manifest_sha256"] = hashlib.sha256(
        str(sorted((entry["plan_id"], entry["annotation_sha256"]) for entry in entries)).encode()
    ).hexdigest()
    write_json(output, manifest)
    return manifest
