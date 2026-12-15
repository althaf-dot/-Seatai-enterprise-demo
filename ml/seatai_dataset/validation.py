from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from jsonschema import Draft202012Validator

from .common import polygon_area, polygon_bbox, read_json

PROJECT_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_SCHEMA_PATH = PROJECT_ROOT / "docs" / "schemas" / "annotation.schema.json"

INDIVIDUAL_SEAT_CLASSES = {"seat", "accessible_seat", "restricted_seat"}
TRAINING_RIGHTS = {"owned", "licensed_for_training", "customer_consented"}


@dataclass
class ValidationReport:
    plan_id: str | None
    errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)

    @property
    def valid(self) -> bool:
        return not self.errors

    def to_dict(self) -> dict[str, Any]:
        return {
            "plan_id": self.plan_id,
            "valid": self.valid,
            "errors": self.errors,
            "warnings": self.warnings,
        }


def _check_polygon(
    report: ValidationReport,
    *,
    owner: str,
    polygon: Any,
    width: float,
    height: float,
) -> None:
    if not isinstance(polygon, list) or len(polygon) < 3:
        report.errors.append(f"{owner}: polygon must contain at least 3 points")
        return
    try:
        x0, y0, x1, y1 = polygon_bbox(polygon)
        area = polygon_area(polygon)
    except Exception:
        report.errors.append(f"{owner}: polygon contains non-numeric points")
        return
    if area <= 0:
        report.errors.append(f"{owner}: polygon area must be positive")
    tolerance_x = max(2.0, width * 0.01)
    tolerance_y = max(2.0, height * 0.01)
    if x0 < -tolerance_x or y0 < -tolerance_y or x1 > width + tolerance_x or y1 > height + tolerance_y:
        report.errors.append(
            f"{owner}: polygon bbox ({x0:.1f},{y0:.1f})-({x1:.1f},{y1:.1f}) is outside source {width}×{height}"
        )
    elif x0 < 0 or y0 < 0 or x1 > width or y1 > height:
        report.warnings.append(f"{owner}: polygon extends slightly outside source bounds")


def validate_annotation(
    annotation: dict[str, Any],
    *,
    schema_path: Path = DEFAULT_SCHEMA_PATH,
    require_training_rights_for_train: bool = True,
) -> ValidationReport:
    report = ValidationReport(plan_id=annotation.get("plan_id"))

    if schema_path.exists():
        schema = read_json(schema_path)
        validator = Draft202012Validator(schema)
        for error in sorted(validator.iter_errors(annotation), key=lambda item: list(item.path)):
            location = ".".join(str(part) for part in error.path) or "<root>"
            report.errors.append(f"schema:{location}: {error.message}")

    source = annotation.get("source", {}) if isinstance(annotation.get("source"), dict) else {}
    tags = annotation.get("tags", {}) if isinstance(annotation.get("tags"), dict) else {}
    width = float(source.get("width") or 0)
    height = float(source.get("height") or 0)
    split = annotation.get("split")
    rights = source.get("rights_status")

    if rights == "unknown":
        report.warnings.append("source rights_status is unknown; do not use for training until resolved")
    if require_training_rights_for_train and split == "train" and rights not in TRAINING_RIGHTS:
        report.errors.append(
            f"train split requires owned/licensed/customer-consented rights, got {rights!r}"
        )
    if split == "locked_test" and rights == "unknown":
        report.errors.append("locked_test split requires documented evaluation rights")

    seats = annotation.get("seats", []) if isinstance(annotation.get("seats"), list) else []
    regions = annotation.get("regions", []) if isinstance(annotation.get("regions"), list) else []
    texts = annotation.get("texts", []) if isinstance(annotation.get("texts"), list) else []

    for collection_name, items, id_field in (
        ("seats", seats, "seat_id"),
        ("regions", regions, "region_id"),
        ("texts", texts, "text_id"),
    ):
        seen: set[str] = set()
        for item in items:
            item_id = item.get(id_field) if isinstance(item, dict) else None
            if item_id in seen:
                report.errors.append(f"{collection_name}: duplicate {id_field} {item_id!r}")
            if item_id:
                seen.add(item_id)

    seat_ids = {seat.get("seat_id") for seat in seats if isinstance(seat, dict)}
    section_ids = {
        region.get("region_id")
        for region in regions
        if isinstance(region, dict) and region.get("class") == "section_block"
    }
    row_ids = {seat.get("row_id") for seat in seats if isinstance(seat, dict) and seat.get("row_id")}

    representation = tags.get("representation_level")
    individual_count = sum(1 for seat in seats if seat.get("class") in INDIVIDUAL_SEAT_CLASSES)
    if representation in {"rows_or_blocks", "zones_only"} and individual_count:
        report.errors.append(
            f"representation_level={representation} must not contain invented individual seats ({individual_count} found)"
        )
    if representation == "individual_seats" and not individual_count:
        report.warnings.append("representation_level=individual_seats but no individual seats are annotated")

    for seat in seats:
        if not isinstance(seat, dict):
            continue
        owner = f"seat {seat.get('seat_id')}"
        _check_polygon(report, owner=owner, polygon=seat.get("polygon"), width=width, height=height)
        label = seat.get("label", {}) if isinstance(seat.get("label"), dict) else {}
        value = label.get("value")
        status = label.get("status")
        if status in {"legible", "partially_legible"} and not value:
            report.errors.append(f"{owner}: label status {status} requires a transcription value")
        if status in {"illegible", "unknown", "absent"} and value:
            report.errors.append(f"{owner}: label status {status} must have value=null; do not guess labels")
        if seat.get("section_id") and section_ids and seat["section_id"] not in section_ids:
            report.warnings.append(
                f"{owner}: section_id {seat['section_id']!r} has no matching section_block region"
            )

    for region in regions:
        if isinstance(region, dict):
            _check_polygon(
                report,
                owner=f"region {region.get('region_id')}",
                polygon=region.get("polygon"),
                width=width,
                height=height,
            )

    for text in texts:
        if not isinstance(text, dict):
            continue
        owner = f"text {text.get('text_id')}"
        _check_polygon(report, owner=owner, polygon=text.get("polygon"), width=width, height=height)
        if text.get("legibility") in {"legible", "partially_legible"} and not text.get("transcription"):
            report.errors.append(f"{owner}: legible text requires a transcription")
        if text.get("legibility") == "illegible" and text.get("transcription"):
            report.errors.append(f"{owner}: illegible text must have transcription=null")
        linked_seat = text.get("linked_seat_id")
        if linked_seat and linked_seat not in seat_ids:
            report.errors.append(f"{owner}: linked_seat_id {linked_seat!r} does not exist")
        linked_section = text.get("linked_section_id")
        if linked_section and section_ids and linked_section not in section_ids:
            report.warnings.append(f"{owner}: linked_section_id {linked_section!r} has no section_block region")
        linked_row = text.get("linked_row_id")
        if linked_row and row_ids and linked_row not in row_ids:
            report.warnings.append(f"{owner}: linked_row_id {linked_row!r} is not used by any seat")

    annotation_meta = annotation.get("annotation", {}) if isinstance(annotation.get("annotation"), dict) else {}
    if annotation_meta.get("status") == "draft":
        report.warnings.append("annotation status is draft; pre-annotations are not ground truth")
    if split in {"train", "validation", "locked_test"} and annotation_meta.get("status") == "draft":
        report.errors.append(f"{split} split cannot contain draft annotations")

    return report


def validate_annotation_file(path: Path, **kwargs: Any) -> ValidationReport:
    try:
        annotation = read_json(path)
    except Exception as exc:
        return ValidationReport(plan_id=None, errors=[f"could not read annotation JSON: {exc}"])
    return validate_annotation(annotation, **kwargs)
