from __future__ import annotations

from typing import Any

from .common import bbox_iou, polygon_bbox, polygon_centre


def _match_items(
    left: list[dict[str, Any]],
    right: list[dict[str, Any]],
    *,
    class_field: str = "class",
    iou_threshold: float = 0.5,
) -> list[tuple[dict[str, Any], dict[str, Any], float]]:
    pairs: list[tuple[float, int, int]] = []
    for left_index, left_item in enumerate(left):
        left_box = polygon_bbox(left_item["polygon"])
        for right_index, right_item in enumerate(right):
            if left_item.get(class_field) != right_item.get(class_field):
                continue
            iou = bbox_iou(left_box, polygon_bbox(right_item["polygon"]))
            if iou >= iou_threshold:
                pairs.append((iou, left_index, right_index))
    pairs.sort(reverse=True)
    used_left: set[int] = set()
    used_right: set[int] = set()
    matches = []
    for iou, left_index, right_index in pairs:
        if left_index in used_left or right_index in used_right:
            continue
        used_left.add(left_index)
        used_right.add(right_index)
        matches.append((left[left_index], right[right_index], iou))
    return matches


def annotation_agreement(left: dict[str, Any], right: dict[str, Any]) -> dict[str, Any]:
    seat_matches = _match_items(left.get("seats", []), right.get("seats", []))
    region_matches = _match_items(left.get("regions", []), right.get("regions", []))
    text_matches = _match_items(left.get("texts", []), right.get("texts", []), class_field="role")

    centre_errors = []
    label_compared = 0
    label_agreed = 0
    for left_seat, right_seat, _ in seat_matches:
        lx, ly = polygon_centre(left_seat["polygon"])
        rx, ry = polygon_centre(right_seat["polygon"])
        centre_errors.append(((lx - rx) ** 2 + (ly - ry) ** 2) ** 0.5)
        left_label = left_seat.get("label", {})
        right_label = right_seat.get("label", {})
        if left_label.get("status") == "legible" and right_label.get("status") == "legible":
            label_compared += 1
            if left_label.get("value") == right_label.get("value"):
                label_agreed += 1

    transcription_compared = 0
    transcription_agreed = 0
    for left_text, right_text, _ in text_matches:
        if left_text.get("transcription") and right_text.get("transcription"):
            transcription_compared += 1
            if left_text["transcription"] == right_text["transcription"]:
                transcription_agreed += 1

    def summary(left_count: int, right_count: int, matched: int) -> dict[str, Any]:
        precision = matched / right_count if right_count else None
        recall = matched / left_count if left_count else None
        f1 = (
            2 * precision * recall / (precision + recall)
            if precision is not None and recall is not None and precision + recall
            else None
        )
        return {
            "left": left_count,
            "right": right_count,
            "matched": matched,
            "precision_vs_right": precision,
            "recall_vs_left": recall,
            "f1": f1,
        }

    return {
        "plan_id_left": left.get("plan_id"),
        "plan_id_right": right.get("plan_id"),
        "seats": {
            **summary(len(left.get("seats", [])), len(right.get("seats", [])), len(seat_matches)),
            "mean_iou": sum(item[2] for item in seat_matches) / len(seat_matches) if seat_matches else None,
            "mean_centre_error": sum(centre_errors) / len(centre_errors) if centre_errors else None,
            "label_compared": label_compared,
            "label_agreement": label_agreed / label_compared if label_compared else None,
        },
        "regions": {
            **summary(len(left.get("regions", [])), len(right.get("regions", [])), len(region_matches)),
            "mean_iou": sum(item[2] for item in region_matches) / len(region_matches) if region_matches else None,
        },
        "texts": {
            **summary(len(left.get("texts", [])), len(right.get("texts", [])), len(text_matches)),
            "transcription_compared": transcription_compared,
            "transcription_agreement": (
                transcription_agreed / transcription_compared if transcription_compared else None
            ),
        },
    }
