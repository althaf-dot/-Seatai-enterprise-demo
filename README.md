# SeatAI Enterprise Demo

SeatAI Enterprise demo: event builder, seating layout recognition and selector, tier pricing, ticket builder, and customer landing/registration flow.

This is a working demo for review before integrating the technology into a real project. Seats are recognised from the uploaded PDF/image plan — no dummy or predefined seating layout is used.

## Flows

**Developer (v7 simplified staged editor):** Event Builder → Upload Plan (drag/drop, choose file, Ctrl+V paste or Paste button) → Recognised Output (source + recognised polygon overlay, counts, rotate/flip re-recognise) → Seating Design (clean layout, Traditional/Polygon/Round seat shape — Polygon default, Midnight/Classic Light/Royal Gold themes, pattern selection, tier priority and ticket-price finalisation, advanced correction collapsed) → Ticket Builder (ticket types, who each ticket is for, tier mapping) → Publish Event

**Customer:** Landing page → find/upcoming event → ticket type and quantity → seat selection → registration → confirmation

## Recognition

- Uploads: PDF, JPG/JPEG, PNG, WebP and screenshots (drag/drop, file picker, Ctrl+V paste, clipboard Paste button where the browser allows it)
- Vector PDF geometry and embedded PDF text where available; raster multi-mask contour detection for images/screenshots
- Rectangular, theatre, multi-section, circular arena and circular/elliptical/oval stadium-bowl layouts (rings, radial-aisle sections, lower/upper bowl tiers)
- Screenshot orientation auto-correction, with manual Rotate 90° / Flip 180° re-recognition
- Pattern selection: single, row/ring, alternate rows, odd/even, gap patterns, section, review queue
- Tier assignment (Platinum/Premium/Standard/Economy/VIP or custom) with prices, JSON/CSV export
- Seat shape (Traditional / Polygon / Round) and theme apply to the clean editor layout and the customer seat selector, and persist in localStorage and JSON export; the Recognised Output overlay keeps the original recognised polygon
- Unknown original labels stay unknown and manually correctable; inferred position codes are not presented as original labels

Honest limit: this demo uses uploaded-file geometry, repeated-symbol filtering and embedded PDF text. It is not yet a trained production detector/OCR model, and synthetic test results are not real-world accuracy. Screenshot/image headings fall back to an editable filename; embedded PDF headings/labels work.

## Run (isolated)

Extract/clone into a new folder outside other projects.

- Windows: double-click `RUN_DEMO_WINDOWS.bat`, keep the terminal open
- Or: `powershell -ExecutionPolicy Bypass -File .\run_demo_isolated.ps1`
- Mac/Linux: `./run_demo_isolated.sh`

Then open http://127.0.0.1:18080/demo.html

Packages install only into the local `.venv`; upload data stays in `.seatai-demo-data`. See `START_HERE_DEMO.md`.

## Repository contents

```text
frontend/demo.html   Event/ticket/seating demo UI (landing, builders, seat selector)
backend/app/         FastAPI recognition backend
ml/                  Dataset tooling, synthetic generator, training scaffold and configs
tests/               Automated tests
docs/                Phase plans, dataset/training notes, demo notes
```

Large generated data (synthetic plans, training tiles, checkpoints, vendor checkouts) is intentionally not included.
