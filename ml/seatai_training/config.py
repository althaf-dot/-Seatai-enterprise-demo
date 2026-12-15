from __future__ import annotations

from pathlib import Path
from typing import Any

import yaml

ALLOWED_DETECTORS = {"pp-yoloe-plus", "rf-detr", "yolox", "rt-detr"}
ALLOWED_OCR = {"pp-ocrv6"}
APACHE_DETECTOR_SIZES = {
    "pp-yoloe-plus": {"s", "m", "l", "x"},
    "rf-detr": {"nano", "small", "medium", "large"},
    "yolox": {"tiny", "s", "m", "l", "x"},
    "rt-detr": {"r18", "r34", "r50", "r50m", "r101", "s", "m", "l", "x"},
}


def load_config(path: Path) -> dict[str, Any]:
    config = yaml.safe_load(Path(path).read_text(encoding="utf-8"))
    if not isinstance(config, dict):
        raise ValueError("Training config must be a YAML mapping")
    validate_config(config)
    return config


def validate_config(config: dict[str, Any]) -> None:
    experiment = config.get("experiment", {})
    if not experiment.get("name"):
        raise ValueError("config.experiment.name is required")
    task = config.get("task")
    if task not in {"detector", "ocr"}:
        raise ValueError("config.task must be detector or ocr")
    model = config.get("model", {})
    family = str(model.get("family", "")).lower()
    size = str(model.get("size", "")).lower()
    if "ultralytics" in family or family.startswith("yolov") or family in {"yolo11", "yolo26"}:
        raise ValueError(
            "Ultralytics YOLO is blocked by the approved Apache-2.0-first policy. "
            "Record an explicit AGPL/Enterprise licence decision before changing this."
        )
    if task == "detector":
        if family not in ALLOWED_DETECTORS:
            raise ValueError(f"Unsupported detector family {family!r}; allowed: {sorted(ALLOWED_DETECTORS)}")
        if size and size not in APACHE_DETECTOR_SIZES[family]:
            raise ValueError(
                f"Detector size {size!r} is not in the approved Apache-2.0 set for {family}: "
                f"{sorted(APACHE_DETECTOR_SIZES[family])}"
            )
    if task == "ocr" and family not in ALLOWED_OCR:
        raise ValueError(f"Unsupported OCR family {family!r}; allowed: {sorted(ALLOWED_OCR)}")
    licence = str(model.get("licence", "")).lower()
    if licence not in {"apache-2.0", "apache 2.0"}:
        raise ValueError("config.model.licence must record Apache-2.0 for the approved Phase 2 defaults")
    data = config.get("data", {})
    if not data.get("prepared_dir"):
        raise ValueError("config.data.prepared_dir is required")
    training = config.get("training", {})
    if int(training.get("epochs", 0)) <= 0:
        raise ValueError("config.training.epochs must be positive")
