from __future__ import annotations

import importlib.util
import shutil
from pathlib import Path
from typing import Any

from .config import validate_config


def _module_available(name: str) -> bool:
    return importlib.util.find_spec(name) is not None


def training_plan(config: dict[str, Any], *, run_dir: Path) -> dict[str, Any]:
    """Return an explicit external training command without running it.

    Heavy frameworks are optional and version-sensitive. The scaffold refuses
    to pretend training happened: dry-run reports missing dependencies, data
    paths and the exact command an operator should review.
    """
    validate_config(config)
    task = config["task"]
    model = config["model"]
    family = model["family"]
    size = model.get("size", "")
    data = config["data"]
    prepared_dir = Path(data["prepared_dir"])
    tile_dir = Path(data.get("tile_dir") or prepared_dir)
    epochs = int(config["training"]["epochs"])
    batch_size = int(config["training"].get("batch_size", 8))
    image_size = int(config["training"].get("image_size", 1024))

    split_counts = {}
    summary_path = prepared_dir / "summary.json"
    if summary_path.exists():
        try:
            import json
            split_counts = json.loads(summary_path.read_text(encoding="utf-8")).get("split_counts", {})
        except Exception:
            split_counts = {}
    checks = {
        "prepared_dir_exists": prepared_dir.exists(),
        "tile_dir_exists": tile_dir.exists(),
        "train_coco_exists": (tile_dir / "coco_tiles_train.json").exists() or (prepared_dir / "coco_train.json").exists(),
        "train_plans_present": int(split_counts.get("train", 0)) > 0,
        "validation_plans_present": int(split_counts.get("validation", 0)) > 0,
        "benchmarkable_real_data": bool(
            json.loads(summary_path.read_text(encoding="utf-8")).get("benchmarkable")
        ) if summary_path.exists() else False,
    }
    dependencies: dict[str, bool] = {}
    command: list[str]
    notes: list[str] = []

    if task == "detector" and family == "pp-yoloe-plus":
        dependencies = {
            "paddle": _module_available("paddle") or Path(".venv-training/bin/python").exists(),
            "paddledetection_checkout": bool(config.get("training", {}).get("framework_dir")) and Path(config["training"]["framework_dir"]).exists(),
        }
        framework_dir = config.get("training", {}).get("framework_dir", "/path/to/PaddleDetection")
        config_file = config.get("training", {}).get(
            "framework_config", f"configs/ppyoloe/ppyoloe_plus_crn_{size}_80e_coco.yml"
        )
        command = [
            ".venv-training/bin/python",
            f"{framework_dir}/tools/train.py",
            "-c",
            f"{framework_dir}/{config_file}",
            "--eval",
            "-o",
            f"epoch={epochs}",
            f"TrainReader.batch_size={batch_size}",
            f"TrainDataset.dataset_dir={tile_dir}",
            f"TrainDataset.anno_path=coco_tiles_train.json",
            f"EvalDataset.dataset_dir={tile_dir}",
            f"EvalDataset.anno_path=coco_tiles_validation.json",
            f"save_dir={run_dir}/checkpoints",
        ]
        notes.append("Pin PaddlePaddle/PaddleDetection versions and record the exact framework commit in the run record.")
    elif task == "detector" and family == "rf-detr":
        dependencies = {"rfdetr": _module_available("rfdetr"), "torch": _module_available("torch")}
        command = [
            "python",
            "-m",
            "seatai_training.rfdetr_train",
            "--dataset-dir",
            str(tile_dir),
            "--model-size",
            str(size),
            "--epochs",
            str(epochs),
            "--batch-size",
            str(batch_size),
            "--image-size",
            str(image_size),
            "--output-dir",
            str(run_dir / "checkpoints"),
        ]
        notes.append("RF-DETR adapter entry point is reserved; implement against the pinned rfdetr API after Dataset v0 exists.")
    elif task == "detector" and family == "yolox":
        dependencies = {
            "torch": _module_available("torch"),
            "yolox_checkout": bool(config.get("training", {}).get("framework_dir")) and Path(config["training"]["framework_dir"]).exists(),
        }
        framework_dir = config.get("training", {}).get("framework_dir", "/path/to/YOLOX")
        command = [
            "python",
            f"{framework_dir}/tools/train.py",
            "-n",
            f"yolox-{size}",
            "-d",
            "1",
            "-b",
            str(batch_size),
            "--fp16",
            "-o",
            "-c",
            str(model.get("pretrained_weights", "/path/to/yolox_pretrained.pth")),
        ]
        notes.append("YOLOX experiment file must point at the prepared COCO tile dataset; record it in the run directory.")
    elif task == "detector" and family == "rt-detr":
        dependencies = {"torch": _module_available("torch")}
        command = [
            "python",
            "-m",
            "seatai_training.rtdetr_train",
            "--dataset-dir",
            str(tile_dir),
            "--model-size",
            str(size),
            "--epochs",
            str(epochs),
            "--output-dir",
            str(run_dir / "checkpoints"),
        ]
        notes.append("RT-DETR is an optional challenger; pin the exact upstream repository and checkpoint licence.")
    elif task == "ocr":
        dependencies = {
            "paddleocr": _module_available("paddleocr"),
            "onnxruntime": _module_available("onnxruntime"),
        }
        command = [
            "python",
            "-m",
            "seatai_training.ocr_benchmark",
            "--model",
            f"pp-ocrv6-{size}",
            "--dataset-dir",
            str(prepared_dir),
            "--output-dir",
            str(run_dir / "ocr"),
        ]
        notes.append("Start with pretrained PP-OCRv6 benchmarking; fine-tune only if crop-level errors justify it.")
    else:  # pragma: no cover - validate_config prevents this
        raise ValueError(f"No adapter for {task}/{family}")

    ready = all(checks.values()) and all(dependencies.values())
    return {
        "task": task,
        "model_family": family,
        "model_size": size,
        "licence": model.get("licence"),
        "run_dir": str(run_dir),
        "checks": checks,
        "dependencies": dependencies,
        "ready_to_train": ready,
        "command": command,
        "command_shell": " ".join(command),
        "notes": notes,
        "dry_run_only": True,
    }
