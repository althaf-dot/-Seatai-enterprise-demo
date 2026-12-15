"""Heading OCR for uploaded seating plans (Canva PDF/image/screenshot).

Uses the Tesseract binary via subprocess when available (installed in the
Docker image). No heavy Python OCR dependency. When Tesseract is missing the
caller falls back gracefully to the filename heading.

Strategy (maximum effort for title text):
- Try several regions: top band, wider top band, and the full page
  (Canva titles are usually top, but can be centred/large anywhere).
- Try several preprocessings per region: raw, grayscale+CLAHE+Otsu,
  inverted Otsu (light text on dark Canva backgrounds), each upscaled.
- Parse Tesseract TSV word boxes/confidences, group into lines, and pick the
  best heading candidate by text height (font size), position (top bonus),
  OCR confidence, length and word count, rejecting seat labels/legends.
"""
from __future__ import annotations

import csv
import io
import os
import re
import shutil
import subprocess
from typing import Any

import cv2
import numpy as np

_EXCLUDE = re.compile(
    r"\b(stage|screen|pitch|track|legend|exit|entrance|available|booked|selected|"
    r"vip|premium|standard|economy|platinum|gold|silver|row|seat|seats|section|"
    r"gate|entry|toilet|parking|food|court)\b",
    re.I,
)
_LABEL_LIKE = re.compile(r"^[A-Za-z]{0,3}\d{1,4}[A-Za-z]?$")


def tesseract_path() -> str | None:
    env = os.getenv("SEATAI_TESSERACT_PATH")
    if env and os.path.isfile(env):
        return env
    return shutil.which("tesseract")


def _clean_text(text: str) -> str:
    text = re.sub(r"[|_=~`^<>\\/@#*+]+", " ", text)
    text = re.sub(r"\s+", " ", text).strip(" -–—:;,.!'\"")
    return text


def select_heading_candidate(
    lines: list[dict[str, Any]], width: int, height: int
) -> dict[str, Any] | None:
    """Pick best heading line. Pure function (unit-testable without OCR).

    Each line: {text, x, y, w, h, confidence} in page pixel coordinates.
    """
    best: dict[str, Any] | None = None
    best_score = 0.0
    for line in lines:
        text = _clean_text(str(line.get("text", "")))
        if len(text) < 3 or len(text) > 110:
            continue
        letters = sum(c.isalpha() for c in text)
        if letters < 3 or letters / max(1, len(text)) < 0.55:
            continue
        words = text.split()
        if all(_LABEL_LIKE.match(w) for w in words):
            continue
        if _EXCLUDE.search(text) and len(words) <= 3:
            continue
        h = float(line.get("h", 0) or 0)
        y = float(line.get("y", 0) or 0)
        w = float(line.get("w", 0) or 0)
        conf = float(line.get("confidence", 0) or 0)
        if h <= 0:
            continue
        # Font size is the strongest heading signal; position next.
        score = (h / max(1, height)) * 900.0
        score += max(0.0, 1.0 - (y / max(1, height)) / 0.45) * 55.0  # top bonus
        score += conf * 0.45
        score += min(len(text), 60) * 0.55
        score += min(len(words), 8) * 4.0
        score += (w / max(1, width)) * 18.0
        if text.upper() == text and letters >= 4:
            score += 8.0
        if y > height * 0.82:  # footer/contact lines are not headings
            score -= 45.0
        if re.search(r"\b(19|20)\d{2}\b", text) and len(words) <= 4:
            score -= 6.0
        if score > best_score:
            best_score = score
            best = {
                "heading": text[:100],
                "bbox": {
                    "x": round(float(line.get("x", 0)), 2),
                    "y": round(y, 2),
                    "width": round(w, 2),
                    "height": round(h, 2),
                },
                "confidence": round(conf / 100.0, 4) if conf > 1 else round(conf, 4),
                "score": round(score, 2),
            }
    # Require a minimum plausibility so junk OCR never replaces filename.
    if best and best_score >= 42.0:
        return best
    return None


def _parse_tsv(tsv: str, offset_x: float, offset_y: float, scale: float) -> list[dict[str, Any]]:
    lines: dict[tuple, list[dict[str, Any]]] = {}
    try:
        reader = csv.DictReader(io.StringIO(tsv), delimiter="\t", quoting=csv.QUOTE_NONE)
        for row in reader:
            try:
                conf = float(row.get("conf") or -1)
                text = (row.get("text") or "").strip()
                if conf < 28 or not text:
                    continue
                word = {
                    "text": text,
                    "x": offset_x + float(row["left"]) / scale,
                    "y": offset_y + float(row["top"]) / scale,
                    "w": float(row["width"]) / scale,
                    "h": float(row["height"]) / scale,
                    "confidence": conf,
                }
            except (KeyError, TypeError, ValueError):
                continue
            key = (row.get("block_num"), row.get("par_num"), row.get("line_num"))
            lines.setdefault(key, []).append(word)
    except Exception:
        return []
    out = []
    for words in lines.values():
        words.sort(key=lambda w: w["x"])
        x0 = min(w["x"] for w in words); y0 = min(w["y"] for w in words)
        x1 = max(w["x"] + w["w"] for w in words); y1 = max(w["y"] + w["h"] for w in words)
        out.append({
            "text": " ".join(w["text"] for w in words),
            "x": x0, "y": y0, "w": x1 - x0, "h": y1 - y0,
            "confidence": sum(w["confidence"] for w in words) / len(words),
        })
    return out


def _run_tesseract(binary: str, image: np.ndarray, psm: int) -> str:
    ok, buf = cv2.imencode(".png", image)
    if not ok:
        return ""
    try:
        proc = subprocess.run(
            [binary, "stdin", "stdout", "--psm", str(psm), "-l", "eng", "tsv"],
            input=buf.tobytes(), capture_output=True, timeout=25,
        )
        return proc.stdout.decode("utf-8", "replace")
    except Exception:
        return ""


def _variants(crop_rgb: np.ndarray) -> list[tuple[np.ndarray, float]]:
    """(image, scale) preprocessings; scale maps OCR coords back to crop."""
    h, w = crop_rgb.shape[:2]
    scale = 2.0 if max(h, w) < 1800 else 1.0
    big = cv2.resize(crop_rgb, None, fx=scale, fy=scale, interpolation=cv2.INTER_CUBIC) if scale != 1 else crop_rgb
    gray = cv2.cvtColor(big, cv2.COLOR_RGB2GRAY)
    clahe = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8)).apply(gray)
    _, otsu = cv2.threshold(clahe, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
    # Ensure dark text on light background for Otsu variant; also try inverse.
    if float(np.median(otsu)) < 128:
        otsu, otsu_inv = 255 - otsu, otsu
    else:
        otsu_inv = 255 - otsu
    return [(big, scale), (otsu, scale), (otsu_inv, scale)]


def extract_heading_ocr(rgb: np.ndarray) -> dict[str, Any]:
    """Return {available, heading, bbox, confidence, attempts}."""
    binary = tesseract_path()
    if not binary:
        return {"available": False, "heading": None, "bbox": None, "confidence": None, "attempts": 0}
    height, width = rgb.shape[:2]
    regions = [
        (0, 0, width, max(40, int(height * 0.25))),
        (0, 0, width, max(60, int(height * 0.42))),
        (0, 0, width, height),
    ]
    all_lines: list[dict[str, Any]] = []
    attempts = 0
    for (x0, y0, x1, y1) in regions:
        crop = rgb[y0:y1, x0:x1]
        if crop.size == 0:
            continue
        # Full-page pass: only raw variant, sparse text mode, to bound time.
        variants = _variants(crop)[:1] if y1 == height else _variants(crop)
        for image, scale in variants:
            for psm in ((11,) if y1 == height else (6, 11)):
                attempts += 1
                tsv = _run_tesseract(binary, image, psm)
                if tsv:
                    all_lines.extend(_parse_tsv(tsv, x0, y0, scale))
        # Early exit: strong top-band heading found, skip wider passes.
        early = select_heading_candidate(all_lines, width, height)
        if early and early["bbox"]["y"] < height * 0.3 and early["confidence"] >= 0.55:
            break
    best = select_heading_candidate(all_lines, width, height)
    if not best:
        return {"available": True, "heading": None, "bbox": None, "confidence": None, "attempts": attempts}
    return {"available": True, "heading": best["heading"], "bbox": best["bbox"],
            "confidence": best["confidence"], "attempts": attempts}
