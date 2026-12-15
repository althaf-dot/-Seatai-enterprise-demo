from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "ml"))

from seatai_dataset.validation import validate_annotation  # noqa: E402
from seatai_synthetic.generator import LAYOUTS, SyntheticGenerator, generate_dataset  # noqa: E402
from seatai_training.adapters import training_plan  # noqa: E402
from seatai_training.config import load_config, validate_config  # noqa: E402
from seatai_training.evaluate import evaluate_predictions  # noqa: E402
from seatai_training.prepare import prepare_training_data, tile_prepared_data  # noqa: E402


def test_synthetic_layouts_are_valid_and_train_only():
    generator = SyntheticGenerator(width=1000, height=720)
    for index, layout in enumerate(LAYOUTS):
        image, annotation = generator.generate(layout=layout, seed=100 + index)
        assert image.size[0] >= 640
        assert annotation["split"] == "train"
        assert annotation["synthetic"]["training_only"] is True
        assert annotation["synthetic"]["not_for_validation_or_locked_test"] is True
        report = validate_annotation(annotation)
        assert report.valid, (layout, report.errors)
        if annotation["tags"]["representation_level"] in {"rows_or_blocks", "zones_only"}:
            individual = [
                seat for seat in annotation["seats"]
                if seat["class"] in {"seat", "accessible_seat", "restricted_seat"}
            ]
            assert individual == []


def test_synthetic_generation_is_deterministic(tmp_path):
    first = generate_dataset(tmp_path / "a", count=3, seed=7, width=900, height=650)
    second = generate_dataset(tmp_path / "b", count=3, seed=7, width=900, height=650)
    assert first["individual_seats"] == second["individual_seats"]
    rows_a = [json.loads(line) for line in (tmp_path / "a" / "manifest.jsonl").read_text().splitlines()]
    rows_b = [json.loads(line) for line in (tmp_path / "b" / "manifest.jsonl").read_text().splitlines()]
    assert [row["sha256"] for row in rows_a] == [row["sha256"] for row in rows_b]


def test_prepare_tile_and_evaluate_synthetic_smoke(tmp_path):
    synthetic_root = tmp_path / "synthetic"
    generate_dataset(synthetic_root, count=7, seed=42, width=1000, height=720)
    prepared = tmp_path / "prepared"
    summary = prepare_training_data(
        prepared,
        synthetic_root=synthetic_root,
        synthetic_cap_ratio=0.5,
    )
    assert summary["plans"] == 7
    assert summary["split_counts"] == {"train": 7}
    assert summary["benchmarkable"] is False
    assert any("synthetic-only" in warning for warning in summary["warnings"])

    tiles = tmp_path / "tiles"
    tile_summary = tile_prepared_data(prepared, tiles, tile_size=640, overlap=0.25)
    assert tile_summary["counts"]["train_tiles"] >= 7
    assert tile_summary["counts"]["train_annotations"] > 0
    assert (tiles / "coco_tiles_train.json").exists()

    # Perfect predictions from one annotation should score perfectly for that plan.
    annotation_path = next((prepared / "annotations" / "train").glob("*.json"))
    annotation = json.loads(annotation_path.read_text())
    predictions = []
    for seat in annotation["seats"]:
        if seat["class"] not in {"seat", "accessible_seat", "restricted_seat"}:
            continue
        xs = [point[0] for point in seat["polygon"]]
        ys = [point[1] for point in seat["polygon"]]
        predictions.append(
            {
                "plan_id": annotation["plan_id"],
                "class": seat["class"],
                "bbox": [min(xs), min(ys), max(xs) - min(xs), max(ys) - min(ys)],
                "score": 0.99,
            }
        )
    predictions_path = tmp_path / "predictions.json"
    predictions_path.write_text(json.dumps(predictions))
    single_dir = tmp_path / "single-annotation"
    single_dir.mkdir()
    (single_dir / annotation_path.name).write_text(annotation_path.read_text())
    metrics = evaluate_predictions(single_dir, predictions_path)
    assert metrics["overall"]["precision"] == 1.0
    assert metrics["overall"]["recall"] == 1.0
    assert metrics["overall"]["legend_fp"] == 0


def test_training_configs_and_licence_policy(tmp_path):
    for config_path in sorted((ROOT / "ml" / "configs").glob("*.yaml")):
        config = load_config(config_path)
        plan = training_plan(config, run_dir=tmp_path / "run")
        assert plan["dry_run_only"] is True
        assert plan["licence"] == "Apache-2.0"
        assert plan["ready_to_train"] is False  # placeholder data/framework paths

    blocked = yaml.safe_load((ROOT / "ml" / "configs" / "detector_pp_yoloe_plus_m.yaml").read_text())
    blocked["model"]["family"] = "ultralytics-yolo11"
    with pytest.raises(ValueError, match="Ultralytics"):
        validate_config(blocked)

    rfdetr_xl = yaml.safe_load((ROOT / "ml" / "configs" / "detector_rf_detr_small.yaml").read_text())
    rfdetr_xl["model"]["size"] = "xlarge"
    with pytest.raises(ValueError, match="Apache-2.0 set"):
        validate_config(rfdetr_xl)
