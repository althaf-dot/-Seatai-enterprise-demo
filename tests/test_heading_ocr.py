import numpy as np
import pytest
from PIL import Image, ImageDraw

from backend.app import heading_ocr
from backend.app.heading_ocr import extract_heading_ocr, select_heading_candidate, tesseract_path
from backend.app.recognition import build_recognised_layout


def test_candidate_selection_prefers_large_top_heading():
    lines = [
        {"text": "KOCHI GRAND STADIUM", "x": 200, "y": 30, "w": 600, "h": 54, "confidence": 88},
        {"text": "A1 A2 A3", "x": 100, "y": 300, "w": 120, "h": 14, "confidence": 95},
        {"text": "STAGE", "x": 450, "y": 120, "w": 100, "h": 30, "confidence": 97},
        {"text": "Contact us for tickets", "x": 300, "y": 920, "w": 400, "h": 22, "confidence": 90},
    ]
    best = select_heading_candidate(lines, 1000, 1000)
    assert best["heading"] == "KOCHI GRAND STADIUM"
    assert best["bbox"]["y"] == 30
    assert best["confidence"] == pytest.approx(0.88)


def test_candidate_selection_rejects_junk():
    lines = [{"text": "x9 | ~", "x": 0, "y": 10, "w": 40, "h": 10, "confidence": 40}]
    assert select_heading_candidate(lines, 1000, 1000) is None


def test_ocr_fallback_when_tesseract_missing(monkeypatch):
    monkeypatch.setattr(heading_ocr, "tesseract_path", lambda: None)
    result = extract_heading_ocr(np.full((200, 400, 3), 255, np.uint8))
    assert result["available"] is False
    assert result["heading"] is None


def _canva_like_image():
    img = Image.new("RGB", (1200, 800), (18, 24, 48))  # dark Canva-style bg
    draw = ImageDraw.Draw(img)
    draw.text((300, 40), "KOCHI GRAND STADIUM", fill=(255, 255, 255))
    for r in range(6):
        for c in range(14):
            x, y = 180 + c * 62, 220 + r * 70
            draw.rounded_rectangle([x, y, x + 38, y + 38], radius=8, fill=(56, 189, 248))
    return np.array(img)


def test_canva_like_image_heading_in_dynamic_layout():
    layout = build_recognised_layout(
        rgb=_canva_like_image(), extraction={}, render_scale=1.0,
        original_filename="canva-plan.png",
    )
    assert layout["seat_count"] > 40
    assert "heading_bbox" in layout and "heading_status" in layout
    if tesseract_path():
        assert "KOCHI" in layout["heading"].upper()
        assert layout["heading_status"] == "ocr_tesseract"
        assert layout["heading_bbox"] is not None
        assert layout["heading_bbox"]["y"] < 200
    else:
        # No OCR binary here: graceful filename fallback, still editable.
        assert layout["heading_status"] == "filename_fallback_editable"
        assert layout["heading"] == "Canva Plan"
