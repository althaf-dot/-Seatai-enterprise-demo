# SeatAI Working Demo

This demo does not use a dummy or predefined seating layout. Upload a PDF, PNG, JPG/JPEG or WebP seating plan and SeatAI recognises seats from that file.

## Run

```bash
python3 -m venv .venv
.venv/bin/pip install -r backend/requirements.txt
./scripts/run_backend.sh
```

Open:

```text
http://127.0.0.1:8000/demo.html
```

## Demo flow

1. Upload the seating plan.
2. Wait for recognition progress to complete.
3. Verify seats overlaid on the original source plan.
4. Switch to Clean Layout.
5. Select a seat, then use Pattern Selection:
   - entire row
   - alternate odd/even rows
   - odd/even seats in each row
   - every 2nd or 3rd seat
   - custom take/skip gap pattern
   - entire section
6. Apply Platinum, Premium, Standard, Economy, VIP or a custom tier/price.
7. Correct low-score seats in the review queue.
8. Export JSON or CSV.

## Recognition method

- Vector PDF: repeated vector seat geometry plus embedded PDF text for heading/labels.
- Raster PDF/image: multi-mask contour detection, repeated-symbol clustering, neighbour support, containment filtering, row/section reconstruction.
- Unknown labels remain unknown. R1-1 codes are inferred positions only.
- Low-score seats require review; add/delete/correct tools are included.

This is a working demo, not yet a trained production detector/OCR system. Real venue plans should be tested and corrected through the review queue before booking use.

## V3 adaptive recognition

- Circular/arena plans: seats grouped into radial rings (rows) ordered by angle, with angular sections; ring radius and angle are included in the export.
- Orientation: sideways and upside-down raster/screenshot plans are auto-corrected using title-box and text structure. Rotate 90° / Flip 180° buttons re-run recognition on the same uploaded file as a manual fallback.
- Screenshots: small images are upscaled; CLAHE/unsharp enhancement runs only as a fallback when standard masks find almost nothing.
- Heading: embedded PDF text is read directly. For image/screenshot plans without OCR, the heading falls back to the filename and stays editable in the demo; unknown seat labels remain unknown.
