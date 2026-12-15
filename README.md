# SeatAI Enterprise Demo

SeatAI Enterprise demo: event builder, seating layout recognition and selector, customisable tier pricing, ticket builder, simple landing page builder, and customer registration/booking flow.

This is a working demo for review before integrating the technology into a real project. Seats are recognised from the uploaded PDF/image plan — no dummy or predefined seating layout is used.

## Flows

**Developer (v10 backend foundation + v9 simple staged builder — plain labels, one stage at a time, secondary controls under More options, KPIs hidden):** Event → Upload (drag/drop, choose file, Ctrl+V paste or Paste button) → Check seats (source + recognised polygon overlay, counts, rotate/flip re-recognise) → Design seats (clean layout, Traditional/Polygon/Round seat shape — Polygon default, themes, pattern selection, tier customisation with suggested presets by event type — Racing/F1: Exclusive/Gold/Silver/Premium/Standard; Theatre: Platinum/Premium/Standard/Economy; Stadium: VIP/Gold/Silver/Standard — plus manual custom tier name/price/colour/priority) → Tickets (ticket types, who each ticket is for, tier mapping incl. custom tiers) → Landing/event page builder (header/title/subtitle/short description/Register Now text, up to 3 pictures, font/accent, contact details, live + full preview) → Publish

**Customer (kept very simple):** Published landing page shows only header, hero title, date/venue, pictures, short description, ticket prices, Register Now and contact details at the bottom (finder/category clutter is hidden). Register Now → choose ticket → choose seat(s) on the booking map (Available / Selected / Booked legend, tier price chips, summary with total) → name, phone, email only → Confirm Registration. Booked seats are grey and cannot be selected.

## Recognition

- Uploads: PDF, JPG/JPEG, PNG, WebP and screenshots (drag/drop, file picker, Ctrl+V paste, clipboard Paste button where the browser allows it)
- Vector PDF geometry and embedded PDF text where available; raster multi-mask contour detection for images/screenshots
- Rectangular, theatre, multi-section, circular arena and circular/elliptical/oval stadium-bowl layouts (rings, radial-aisle sections, lower/upper bowl tiers)
- Screenshot orientation auto-correction, with manual Rotate 90° / Flip 180° re-recognition
- Pattern selection: single, row/ring, alternate rows, odd/even, gap patterns, section, review queue
- Tier assignment with suggested presets, custom tier name/price/colour/priority and seat counts; landing page and tiers persist in localStorage and JSON export; JSON/CSV export
- Seat shape (Traditional / Polygon / Round) and theme apply to the clean editor layout and the customer seat selector, and persist in localStorage and JSON export; the Check seats overlay keeps the original recognised polygon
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

## Backend foundation (v10, Phase 1)

Optional organiser accounts (PBKDF2 passwords, hashed bearer sessions) with
persistent venues, immutable confirmed layout versions, events and landing
pages via SQLAlchemy + Alembic (SQLite default at `<data_dir>/seatai.db`,
`DATABASE_URL` for PostgreSQL). Publish
stage → **More options — Save to server** saves the event, confirmed layout
and event page and can publish a public slug
(`GET /api/v1/public/events/{slug}`). The demo still works without an
account. Single-event inventory + persistent registration with duplicate-booking
prevention are included; sessions/holds/QR/payment remain later phases.
See `docs/BACKEND_FOUNDATION.md` for schema, APIs and the PostgreSQL
production path.

Large generated data (synthetic plans, training tiles, checkpoints, vendor checkouts) is intentionally not included.
