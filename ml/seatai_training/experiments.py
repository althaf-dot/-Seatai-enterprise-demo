from __future__ import annotations

import hashlib
import json
import platform
import shutil
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import yaml

from seatai_dataset.common import read_json, sha256_file, write_json
from .adapters import training_plan
from .config import load_config


def create_experiment(config_path: Path, *, runs_dir: Path) -> dict[str, Any]:
    config = load_config(config_path)
    name = config["experiment"]["name"]
    timestamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    run_id = f"{timestamp}_{name}"
    run_dir = Path(runs_dir) / run_id
    run_dir.mkdir(parents=True, exist_ok=False)
    shutil.copy2(config_path, run_dir / "config.yaml")

    prepared_dir = Path(config["data"]["prepared_dir"])
    data_summary = None
    if (prepared_dir / "summary.json").exists():
        data_summary = read_json(prepared_dir / "summary.json")
        shutil.copy2(prepared_dir / "summary.json", run_dir / "data_summary.json")
    manifest_hash = None
    if (prepared_dir / "manifest.jsonl").exists():
        manifest_hash = sha256_file(prepared_dir / "manifest.jsonl")

    plan = training_plan(config, run_dir=run_dir)
    record = {
        "run_id": run_id,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "status": "planned",
        "config_path": str(config_path),
        "config_sha256": sha256_file(Path(config_path)),
        "experiment": config["experiment"],
        "task": config["task"],
        "model": config["model"],
        "data": {
            **config["data"],
            "manifest_sha256": manifest_hash,
            "summary": data_summary,
        },
        "training": config["training"],
        "environment": {
            "python": sys.version,
            "platform": platform.platform(),
        },
        "training_plan": plan,
        "metrics": None,
        "weights": None,
        "onnx_export": None,
    }
    write_json(run_dir / "run.json", record)
    (run_dir / "MODEL_CARD.md").write_text(
        f"# Model Card — {name}\n\n"
        f"- Run ID: `{run_id}`\n"
        f"- Task: {config['task']}\n"
        f"- Model: {config['model'].get('family')} {config['model'].get('size', '')}\n"
        f"- Licence: {config['model'].get('licence')}\n"
        "- Dataset version: TODO\n"
        "- Synthetic proportion: TODO\n"
        "- Validation metrics: TODO\n"
        "- Locked-test metrics: TODO\n"
        "- Known limitations: TODO\n"
        "- Weights SHA-256: TODO\n"
        "- ONNX SHA-256: TODO\n",
        encoding="utf-8",
    )
    return {"run_id": run_id, "run_dir": str(run_dir), "ready_to_train": plan["ready_to_train"], "plan": plan}
