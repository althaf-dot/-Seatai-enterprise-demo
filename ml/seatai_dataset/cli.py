from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

from .agreement import annotation_agreement
from .common import read_json
from .exports import export_coco, export_ocr, export_yolo
from .preannotate import import_phase1_result
from .registry import assign_splits, dataset_stats, freeze_dataset, init_dataset, load_annotations, register_plan
from .validation import validate_annotation, validate_annotation_file


def _print(payload: Any) -> None:
    print(json.dumps(payload, indent=2, ensure_ascii=False))


def _csv(value: str | None) -> list[str]:
    if not value:
        return []
    return [item.strip() for item in value.split(",") if item.strip()]


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="seatai-dataset", description="SeatAI Dataset v0 tooling")
    subparsers = parser.add_subparsers(dest="command", required=True)

    init = subparsers.add_parser("init", help="Initialise a dataset directory")
    init.add_argument("--root", type=Path, default=Path("dataset"))

    register = subparsers.add_parser("register", help="Register a real seating plan and create a draft annotation")
    register.add_argument("--root", type=Path, default=Path("dataset"))
    register.add_argument("--file", type=Path, required=True)
    register.add_argument("--rights", required=True, choices=["owned", "licensed_for_training", "customer_consented", "evaluation_only", "unknown"])
    register.add_argument("--provenance", required=True)
    register.add_argument("--layout", required=True, help="Comma-separated layout families")
    register.add_argument("--input-type", required=True)
    register.add_argument("--representation", required=True)
    register.add_argument("--quality", default="")
    register.add_argument("--languages", default="")
    register.add_argument("--venue-group")
    register.add_argument("--template-group")
    register.add_argument("--page", type=int, default=1)
    register.add_argument("--plan-id")

    validate = subparsers.add_parser("validate", help="Validate one annotation or all annotations in a dataset")
    validate.add_argument("--root", type=Path)
    validate.add_argument("--annotation", type=Path)

    stats = subparsers.add_parser("stats", help="Report dataset coverage and Dataset v0 progress")
    stats.add_argument("--root", type=Path, default=Path("dataset"))

    split = subparsers.add_parser("split", help="Assign group-aware train/validation/locked-test splits")
    split.add_argument("--root", type=Path, default=Path("dataset"))
    split.add_argument("--seed", type=int, default=42)
    split.add_argument("--validation-ratio", type=float, default=0.15)
    split.add_argument("--locked-test-ratio", type=float, default=0.2)
    split.add_argument("--write", action="store_true")
    split.add_argument("--force-locked-test", action="store_true")

    freeze = subparsers.add_parser("freeze", help="Freeze a validated dataset manifest with hashes")
    freeze.add_argument("--root", type=Path, default=Path("dataset"))
    freeze.add_argument("--version", required=True)
    freeze.add_argument("--output", type=Path)

    coco = subparsers.add_parser("export-coco", help="Export derived COCO detection/segmentation JSON")
    coco.add_argument("--root", type=Path, default=Path("dataset"))
    coco.add_argument("--output", type=Path, required=True)
    coco.add_argument("--split", choices=["train", "validation", "locked_test"])
    coco.add_argument("--no-regions", action="store_true")

    yolo = subparsers.add_parser("export-yolo", help="Export derived axis-aligned YOLO labels")
    yolo.add_argument("--root", type=Path, default=Path("dataset"))
    yolo.add_argument("--output-dir", type=Path, required=True)
    yolo.add_argument("--split", choices=["train", "validation", "locked_test"])

    ocr = subparsers.add_parser("export-ocr", help="Export OCR manifest JSONL and optional raster crops")
    ocr.add_argument("--root", type=Path, default=Path("dataset"))
    ocr.add_argument("--output", type=Path, required=True)
    ocr.add_argument("--split", choices=["train", "validation", "locked_test"])
    ocr.add_argument("--crop-dir", type=Path)

    preannotate = subparsers.add_parser("preannotate-phase1", help="Convert a Phase 1 result into a draft annotation")
    preannotate.add_argument("--result", type=Path, required=True)
    preannotate.add_argument("--output", type=Path, required=True)
    preannotate.add_argument("--plan-id", required=True)
    preannotate.add_argument("--rights", required=True)
    preannotate.add_argument("--provenance", required=True)
    preannotate.add_argument("--layout", default="")

    agreement = subparsers.add_parser("agreement", help="Compare two annotations of the same plan")
    agreement.add_argument("--left", type=Path, required=True)
    agreement.add_argument("--right", type=Path, required=True)

    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        if args.command == "init":
            _print(init_dataset(args.root))
        elif args.command == "register":
            _print(
                register_plan(
                    args.root,
                    args.file,
                    rights_status=args.rights,
                    provenance=args.provenance,
                    layout_families=_csv(args.layout),
                    input_type=args.input_type,
                    representation_level=args.representation,
                    quality=_csv(args.quality),
                    languages=_csv(args.languages),
                    venue_group_id=args.venue_group,
                    template_group_id=args.template_group,
                    page_number=args.page,
                    plan_id=args.plan_id,
                )
            )
        elif args.command == "validate":
            if args.annotation:
                report = validate_annotation_file(args.annotation)
                _print(report.to_dict())
                return 0 if report.valid else 1
            root = args.root or Path("dataset")
            reports = []
            for annotation in load_annotations(root):
                clean = {key: value for key, value in annotation.items() if not key.startswith("_")}
                reports.append(validate_annotation(clean).to_dict())
            _print({"valid": all(report["valid"] for report in reports), "reports": reports})
            return 0 if all(report["valid"] for report in reports) else 1
        elif args.command == "stats":
            _print(dataset_stats(args.root))
        elif args.command == "split":
            _print(
                assign_splits(
                    args.root,
                    seed=args.seed,
                    validation_ratio=args.validation_ratio,
                    locked_test_ratio=args.locked_test_ratio,
                    write=args.write,
                    force_locked_test=args.force_locked_test,
                )
            )
        elif args.command == "freeze":
            output = args.output or args.root / "manifests" / f"{args.version}.json"
            _print(freeze_dataset(args.root, output, dataset_version=args.version))
        elif args.command == "export-coco":
            _print(export_coco(args.root, args.output, split=args.split, include_regions=not args.no_regions))
        elif args.command == "export-yolo":
            _print(export_yolo(args.root, args.output_dir, split=args.split))
        elif args.command == "export-ocr":
            _print(export_ocr(args.root, args.output, split=args.split, crop_dir=args.crop_dir))
        elif args.command == "preannotate-phase1":
            _print(
                import_phase1_result(
                    args.result,
                    args.output,
                    plan_id=args.plan_id,
                    rights_status=args.rights,
                    provenance=args.provenance,
                    layout_families=_csv(args.layout),
                )
            )
        elif args.command == "agreement":
            _print(annotation_agreement(read_json(args.left), read_json(args.right)))
        return 0
    except Exception as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
