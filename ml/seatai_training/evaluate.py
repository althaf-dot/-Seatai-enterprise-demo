from __future__ import annotations

import json
import math
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

from seatai_dataset.common import bbox_iou, polygon_bbox, polygon_centre, read_json

INDIVIDUAL_CLASSES = {"seat", "accessible_seat", "restricted_seat"}


def _prediction_bbox(prediction: dict[str, Any]) -> tuple[float, float, float, float]:
    box = prediction["bbox"]
    if isinstance(box, dict):
        return float(box["x"]), float(box["y"]), float(box["x"]) + float(box["width"]), float(box["y"]) + float(box["height"])
    # COCO-style [x, y, width, height]
    return float(box[0]), float(box[1]), float(box[0]) + float(box[2]), float(box[1]) + float(box[3])


def evaluate_predictions(
    annotations_dir: Path,
    predictions_path: Path,
    *,
    score_threshold: float = 0.25,
    iou_threshold: float = 0.5,
) -> dict[str, Any]:
    """Evaluate seat predictions against canonical annotations.

    Predictions JSON format:
    [{"plan_id": "...", "class": "seat", "bbox": [x,y,w,h], "score": 0.9}]
    """
    predictions = json.loads(Path(predictions_path).read_text(encoding="utf-8"))
    if isinstance(predictions, dict):
        predictions = predictions.get("predictions", [])
    by_plan: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for prediction in predictions:
        if float(prediction.get("score", 1.0)) >= score_threshold:
            by_plan[prediction["plan_id"]].append(prediction)

    totals = Counter()
    slice_totals: dict[str, Counter[str]] = defaultdict(Counter)
    centre_errors: list[float] = []
    count_errors: list[float] = []
    per_plan = []

    for annotation_path in sorted(Path(annotations_dir).glob("*.json")):
        annotation = read_json(annotation_path)
        plan_id = annotation["plan_id"]
        ground_truth = [seat for seat in annotation.get("seats", []) if seat["class"] in INDIVIDUAL_CLASSES]
        legend_symbols = [seat for seat in annotation.get("seats", []) if seat["class"] == "legend_symbol"]
        predicted = [item for item in by_plan.get(plan_id, []) if item.get("class", "seat") in INDIVIDUAL_CLASSES]

        pairs: list[tuple[float, int, int]] = []
        for gt_index, seat in enumerate(ground_truth):
            gt_box = polygon_bbox(seat["polygon"])
            for pred_index, prediction in enumerate(predicted):
                if prediction.get("class", "seat") != seat["class"]:
                    continue
                iou = bbox_iou(gt_box, _prediction_bbox(prediction))
                if iou >= iou_threshold:
                    pairs.append((iou, gt_index, pred_index))
        pairs.sort(reverse=True)
        used_gt: set[int] = set()
        used_pred: set[int] = set()
        matches = []
        for iou, gt_index, pred_index in pairs:
            if gt_index in used_gt or pred_index in used_pred:
                continue
            used_gt.add(gt_index)
            used_pred.add(pred_index)
            matches.append((gt_index, pred_index, iou))
            gt_centre = polygon_centre(ground_truth[gt_index]["polygon"])
            pred_box = _prediction_bbox(predicted[pred_index])
            pred_centre = ((pred_box[0] + pred_box[2]) / 2, (pred_box[1] + pred_box[3]) / 2)
            centre_errors.append(math.dist(gt_centre, pred_centre))

        tp = len(matches)
        fp = len(predicted) - tp
        fn = len(ground_truth) - tp
        legend_fp = 0
        for pred_index, prediction in enumerate(predicted):
            if pred_index in used_pred:
                continue
            pred_box = _prediction_bbox(prediction)
            if any(bbox_iou(pred_box, polygon_bbox(symbol["polygon"])) >= 0.3 for symbol in legend_symbols):
                legend_fp += 1

        totals.update({"tp": tp, "fp": fp, "fn": fn, "legend_fp": legend_fp, "predicted": len(predicted), "actual": len(ground_truth)})
        layouts = annotation.get("tags", {}).get("layout_families", ["unknown"])
        for layout in layouts:
            slice_totals[layout].update({"tp": tp, "fp": fp, "fn": fn, "legend_fp": legend_fp})
        if ground_truth:
            count_errors.append(abs(len(predicted) - len(ground_truth)) / len(ground_truth))
        per_plan.append(
            {
                "plan_id": plan_id,
                "layout_families": layouts,
                "actual": len(ground_truth),
                "predicted": len(predicted),
                "tp": tp,
                "fp": fp,
                "fn": fn,
                "legend_fp": legend_fp,
            }
        )

    def metrics(counter: Counter[str]) -> dict[str, Any]:
        tp, fp, fn = counter["tp"], counter["fp"], counter["fn"]
        precision = tp / (tp + fp) if tp + fp else None
        recall = tp / (tp + fn) if tp + fn else None
        f1 = 2 * precision * recall / (precision + recall) if precision and recall else None
        return {
            "tp": tp,
            "fp": fp,
            "fn": fn,
            "legend_fp": counter["legend_fp"],
            "precision": precision,
            "recall": recall,
            "f1": f1,
        }

    return {
        "score_threshold": score_threshold,
        "iou_threshold": iou_threshold,
        "overall": {
            **metrics(totals),
            "predicted": totals["predicted"],
            "actual": totals["actual"],
            "mean_centre_error_px": sum(centre_errors) / len(centre_errors) if centre_errors else None,
            "median_count_error": sorted(count_errors)[len(count_errors) // 2] if count_errors else None,
        },
        "by_layout": {layout: metrics(counter) for layout, counter in sorted(slice_totals.items())},
        "per_plan": per_plan,
    }
