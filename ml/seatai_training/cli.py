from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

from .adapters import training_plan
from .config import load_config
from .evaluate import evaluate_predictions
from .experiments import create_experiment
from .prepare import prepare_training_data, tile_prepared_data


def _print(payload: Any) -> None:
    print(json.dumps(payload, indent=2, ensure_ascii=False))


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="seatai-training", description="SeatAI detector/OCR training scaffold")
    subparsers = parser.add_subparsers(dest="command", required=True)

    prepare = subparsers.add_parser("prepare", help="Merge reviewed real + capped synthetic data into COCO")
    prepare.add_argument("--output", type=Path, required=True)
    prepare.add_argument("--real-root", type=Path)
    prepare.add_argument("--synthetic-root", type=Path)
    prepare.add_argument("--synthetic-cap-ratio", type=float, default=0.5)
    prepare.add_argument("--no-regions", action="store_true")

    tile = subparsers.add_parser("tile", help="Create tiled COCO data for dense seat detection")
    tile.add_argument("--prepared-dir", type=Path, required=True)
    tile.add_argument("--output", type=Path, required=True)
    tile.add_argument("--tile-size", type=int, default=1024)
    tile.add_argument("--overlap", type=float, default=0.22)
    tile.add_argument("--min-visibility", type=float, default=0.55)

    plan = subparsers.add_parser("plan", help="Validate config and print external training command (dry run)")
    plan.add_argument("--config", type=Path, required=True)
    plan.add_argument("--run-dir", type=Path, default=Path("runs/dry-run"))

    experiment = subparsers.add_parser("create-experiment", help="Create a versioned experiment run record")
    experiment.add_argument("--config", type=Path, required=True)
    experiment.add_argument("--runs-dir", type=Path, default=Path("runs"))

    evaluate = subparsers.add_parser("evaluate", help="Evaluate seat predictions against canonical annotations")
    evaluate.add_argument("--annotations-dir", type=Path, required=True)
    evaluate.add_argument("--predictions", type=Path, required=True)
    evaluate.add_argument("--score-threshold", type=float, default=0.25)
    evaluate.add_argument("--iou-threshold", type=float, default=0.5)

    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        if args.command == "prepare":
            _print(
                prepare_training_data(
                    args.output,
                    real_root=args.real_root,
                    synthetic_root=args.synthetic_root,
                    synthetic_cap_ratio=args.synthetic_cap_ratio,
                    include_regions=not args.no_regions,
                )
            )
        elif args.command == "tile":
            _print(
                tile_prepared_data(
                    args.prepared_dir,
                    args.output,
                    tile_size=args.tile_size,
                    overlap=args.overlap,
                    min_visibility=args.min_visibility,
                )
            )
        elif args.command == "plan":
            _print(training_plan(load_config(args.config), run_dir=args.run_dir))
        elif args.command == "create-experiment":
            _print(create_experiment(args.config, runs_dir=args.runs_dir))
        elif args.command == "evaluate":
            _print(
                evaluate_predictions(
                    args.annotations_dir,
                    args.predictions,
                    score_threshold=args.score_threshold,
                    iou_threshold=args.iou_threshold,
                )
            )
        return 0
    except Exception as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
