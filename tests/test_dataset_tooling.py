from __future__ import annotations

import copy
import json
import sys
from pathlib import Path

import pytest
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "ml"))

from seatai_dataset.agreement import annotation_agreement  # noqa: E402
from seatai_dataset.common import read_json, write_json  # noqa: E402
from seatai_dataset.exports import export_coco, export_ocr, export_yolo  # noqa: E402
from seatai_dataset.preannotate import phase1_result_to_draft_annotation  # noqa: E402
from seatai_dataset.registry import (  # noqa: E402
    assign_splits,
    dataset_stats,
    freeze_dataset,
    init_dataset,
    register_plan,
)
from seatai_dataset.validation import validate_annotation  # noqa: E402


def make_image(path: Path, colour=(37, 99, 235)) -> Path:
    image = Image.new("RGB", (800, 600), "white")
    draw = ImageDraw.Draw(image)
    for row in range(3):
        for col in range(5):
            x = 100 + col * 90
            y = 150 + row * 90
            draw.rounded_rectangle([x, y, x + 52, y + 44], radius=8, fill=colour)
    image.save(path)
    return path


def reviewed_annotation(root: Path, plan_id: str) -> dict:
    path = root / "annotations" / f"{plan_id}.json"
    annotation = read_json(path)
    annotation["annotation"]["status"] = "reviewed"
    annotation["annotation"]["annotator_id"] = "annotator_1"
    annotation["annotation"]["reviewer_id"] = "reviewer_1"
    annotation["seats"] = [
        {
            "seat_id": "seat_000001",
            "class": "seat",
            "polygon": [[100, 150], [152, 150], [152, 194], [100, 194]],
            "orientation_deg": 0,
            "label": {"value": "A1", "status": "legible"},
            "row_id": "row_A",
            "row_label": "A",
            "section_id": "section_main",
            "section_name": "Main",
            "visibility": "clear",
            "notes": None,
        },
        {
            "seat_id": "seat_000002",
            "class": "seat",
            "polygon": [[190, 150], [242, 150], [242, 194], [190, 194]],
            "orientation_deg": 0,
            "label": {"value": None, "status": "illegible"},
            "row_id": "row_A",
            "row_label": "A",
            "section_id": "section_main",
            "section_name": "Main",
            "visibility": "clear",
            "notes": None,
        },
    ]
    annotation["regions"] = [
        {
            "region_id": "section_main",
            "class": "section_block",
            "polygon": [[80, 120], [700, 120], [700, 500], [80, 500]],
            "name": "Main",
            "name_status": "legible",
        }
    ]
    annotation["texts"] = [
        {
            "text_id": "text_000001",
            "polygon": [[116, 164], [136, 164], [136, 180], [116, 180]],
            "transcription": "A1",
            "role": "seat_label",
            "legibility": "legible",
            "language": "en",
            "linked_seat_id": "seat_000001",
            "linked_row_id": "row_A",
            "linked_section_id": "section_main",
        }
    ]
    write_json(path, annotation)
    return annotation


def register(root: Path, source: Path, plan_id: str, group: str, rights="licensed_for_training"):
    return register_plan(
        root,
        source,
        rights_status=rights,
        provenance="Test fixture with documented rights",
        layout_families=["theatre", "curved"],
        input_type="png",
        representation_level="individual_seats",
        quality=["clean"],
        languages=["en"],
        venue_group_id=group,
        template_group_id=group,
        plan_id=plan_id,
    )


def test_register_validate_stats_and_exports(tmp_path):
    root = tmp_path / "dataset"
    init_dataset(root)
    source = make_image(tmp_path / "theatre.png")
    row = register(root, source, "plan_theatre_001", "venue_a")
    assert row["kind"] == "png"
    assert (root / row["source_path"]).exists()

    with pytest.raises(ValueError, match="Duplicate"):
        register(root, source, "plan_duplicate", "venue_a")

    annotation = reviewed_annotation(root, "plan_theatre_001")
    annotation["split"] = "train"
    write_json(root / "annotations" / "plan_theatre_001.json", annotation)
    report = validate_annotation(annotation)
    assert report.valid, report.errors

    stats = dataset_stats(root)
    assert stats["plans"] == 1
    assert stats["individual_seats"] == 2
    assert stats["layout_families"]["theatre"] == 1
    assert stats["v0_progress"]["plans_min_met"] is False

    coco = export_coco(root, root / "exports" / "coco.json", split="train")
    assert coco["images"] == 1
    assert coco["annotations"] == 3  # 2 seats + 1 section region

    yolo = export_yolo(root, root / "exports" / "yolo", split="train")
    assert yolo["labels"] == 2
    assert (root / "exports" / "yolo" / "classes.txt").exists()

    ocr = export_ocr(
        root,
        root / "exports" / "ocr.jsonl",
        split="train",
        crop_dir=root / "exports" / "ocr-crops",
    )
    assert ocr["texts"] == 1
    assert ocr["crops_written"] == 1

    manifest = freeze_dataset(root, root / "manifests" / "dataset-v0-test.json", dataset_version="dataset-v0-test")
    assert manifest["entries"][0]["plan_id"] == "plan_theatre_001"
    assert manifest["manifest_sha256"]


def test_semantic_validation_rejects_guessed_labels_and_block_seats(tmp_path):
    root = tmp_path / "dataset"
    init_dataset(root)
    register(root, make_image(tmp_path / "plan.png"), "plan_001", "venue_a")
    annotation = reviewed_annotation(root, "plan_001")
    annotation["seats"][1]["label"] = {"value": "A2", "status": "illegible"}
    report = validate_annotation(annotation)
    assert not report.valid
    assert any("do not guess" in error for error in report.errors)

    annotation = reviewed_annotation(root, "plan_001")
    annotation["tags"]["representation_level"] = "rows_or_blocks"
    report = validate_annotation(annotation)
    assert not report.valid
    assert any("invented individual seats" in error for error in report.errors)


def test_group_aware_splits_do_not_leak(tmp_path):
    root = tmp_path / "dataset"
    init_dataset(root)
    for index in range(10):
        source = make_image(tmp_path / f"plan_{index}.png", colour=(20 + index * 10, 80, 160))
        group = f"venue_{index // 2}"  # pairs share a template/venue group
        register(root, source, f"plan_{index:03d}", group)
        reviewed_annotation(root, f"plan_{index:03d}")

    result = assign_splits(root, seed=7, validation_ratio=0.2, locked_test_ratio=0.2, write=True)
    assert result["leakage_groups"] == {}
    assert sum(result["counts"].values()) == 10
    for pair in range(5):
        assert result["assignments"][f"plan_{pair * 2:03d}"] == result["assignments"][f"plan_{pair * 2 + 1:03d}"]


def test_phase1_preannotation_is_draft_and_block_safe():
    result = {
        "pipeline_version": "phase1-1.0.0",
        "job_id": "job-1",
        "source": {
            "original_filename": "stadium.pdf",
            "sha256": "a" * 64,
            "detected_kind": "pdf",
            "page_number": 1,
        },
        "classification": {"kind": "vector_text", "representation_level": "block_or_zone_candidate"},
        "coordinate_spaces": {"source": {"name": "pdf_points_top_left", "width": 1000, "height": 700}},
        "classical_candidates": [
            {
                "candidate_id": "cand_000001",
                "bbox": {"x": 10, "y": 10, "width": 20, "height": 20},
                "source_geometry": {"bbox": {"x": 10, "y": 10, "width": 20, "height": 20}},
                "supporting_methods": ["adaptive_threshold"],
            }
        ],
        "extraction": {"words": [{"text": "101", "x0": 100, "top": 100, "x1": 130, "bottom": 115}]},
        "warnings": [],
    }
    annotation = phase1_result_to_draft_annotation(
        result,
        plan_id="plan_stadium",
        rights_status="licensed_for_training",
        provenance="Licensed test plan",
        layout_families=["football_stadium"],
    )
    assert annotation["annotation"]["status"] == "draft"
    assert annotation["split"] == "unassigned"
    assert annotation["seats"] == []  # block candidate: no invented individual seats
    assert annotation["texts"][0]["role"] == "unknown"
    assert validate_annotation(annotation).valid


def test_annotation_agreement(tmp_path):
    root = tmp_path / "dataset"
    init_dataset(root)
    register(root, make_image(tmp_path / "plan.png"), "plan_001", "venue_a")
    left = reviewed_annotation(root, "plan_001")
    right = copy.deepcopy(left)
    right["seats"][0]["polygon"] = [[101, 150], [153, 150], [153, 194], [101, 194]]
    agreement = annotation_agreement(left, right)
    assert agreement["seats"]["matched"] == 2
    assert agreement["seats"]["label_agreement"] == 1.0
    assert agreement["texts"]["transcription_agreement"] == 1.0
