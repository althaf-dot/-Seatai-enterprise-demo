# SeatAI Enterprise — User Manual

Version: v10 demo (branch `feature/phase1-backend-foundation`)
Date: 15 December 2026

SeatAI Enterprise recognises a seating layout from an uploaded venue plan (PDF, JPG/JPEG, PNG, WebP, Canva export or screenshot), lets the organiser assign ticket tiers and prices to the recognised seats, publishes a simple event page, and lets customers register and select seats. Seats always come from the uploaded plan; no dummy or predefined layout is used.

For installation see `docs/SETUP_GUIDE.md` (PDF: `SeatAI_Setup_Guide.pdf`). For a guided management demonstration see `docs/DEMONSTRATION_GUIDE.md` (PDF: `SeatAI_Demonstration_Guide.pdf`).

## 1. Running the demo

Docker (recommended), from the project folder:

```
docker compose -f docker-compose.demo.yml up --build
```

Keep the terminal open, then open `http://127.0.0.1:18080/`. The container `seatai-demo-isolated` runs isolated on port 18080 with its own data volume. Health check: `http://127.0.0.1:18080/api/v1/health`.

Windows without Docker: double-click `RUN_DEMO_WINDOWS.bat`, keep the terminal open, open `http://127.0.0.1:18080/demo.html`. If PowerShell blocks scripts, use the batch file or `powershell -ExecutionPolicy Bypass -File .\run_demo_isolated.ps1` for that one run only.

After updating the code (`git pull` on branch `feature/phase1-backend-foundation`, then rebuild), hard-refresh the browser with **Ctrl+Shift+R**. Do not delete the Docker volume unless you want to erase demo data.

## 2. Organiser flow

The builder has six steps: **Event → Tickets → Upload → Design seats → Event page → Publish**. One step is shown at a time; secondary controls are collapsed under **More options**.

### 2.1 Event

Enter event name, date/time, venue, city/location, description and contact. Only the event name and date are required; a blank venue is not an error. Clearing the event name shows "New Event". The heading updates live with the event name.

### 2.2 Tickets

Create ticket categories before uploading the plan, for example Premium and Standard, or custom tiers such as Exclusive, Gold, Silver, VIP, Platinum, Economy. Set each ticket's price and colour; the colour denotes that ticket's seats on every map. Suggested tier sets are available for racing/F1, theatre and stadium events, and applying them does not delete existing tiers or assignments.

### 2.3 Upload and recognition

Upload the seating plan by drag and drop, file picker, **Ctrl+V** paste, or the Paste Screenshot/Image button. Supported: PDF, JPG/JPEG, PNG, WebP and screenshots, including Canva exports.

Recognition reads, from the uploaded file itself:

- **Seats** — individual seat symbols, with a recognition score; uncertain detections go to a review queue instead of becoming confirmed seats.
- **Heading and letters** — from embedded PDF text first, then Tesseract OCR (included in Docker). Letters are distinguished from seats and never counted as seats. Gibberish or low-confidence headings are suppressed; the heading field is editable and falls back to the event name or "New Event".
- **Layout structure** — rings for circular/oval stadium bowls, rows for rectangular/curved layouts, sections from radial aisles or spatial grouping, and the background structure (race track, stage, pitch) matched to the plan.
- **Orientation** — sideways or upside-down screenshots are auto-corrected; Rotate 90° / Flip 180° re-recognises the same file without re-uploading.

Check the recognised output (heading, seat count, rings/rows, sections, review count) over the original file before continuing. Original seat labels are used when embedded in the PDF; unknown labels stay unknown and manually correctable.

### 2.4 Design seats

One simple view: clean layout on the left (fixed while the right panel scrolls), three steps on the right.

**Clean layout** (default on): seats are repositioned with even spacing and uniform size, preserving the overall shape — triangle stays triangle, oval stays oval, round stays round, square stays square — and keeping aisle/section gaps. Every seat gets an automatic serial number per ring/row, for example **R1-1, R1-2, R2-1**, ordered clockwise from the top for rings and left to right for rows. Serials appear on the seats, in hover titles, in selection summaries, in registration confirmations, and in CSV/JSON export and saved layout versions. Turn Clean layout off to see the original recognised positions.

**Assigning tickets — three steps:**

1. **Select ring / row / seats** — tap Ring 1, Ring 2, Ring 3 (counts shown) or Row 1, Row 2 for row layouts; Alternate rings/rows selects every second ring/row; or click individual seats (Shift-click for multiple). More options adds pattern selection: alternate seats, odd/even seats in a row, one/two-seat-gap and custom take/skip patterns, whole section, whole layout.
2. **Choose ticket** — tap the ticket/tier; its colour and price are shown.
3. **OK — Apply ticket** — applies the ticket to the selection. A live summary shows how many seats are selected and which ticket will be applied.

Quick presets under More options: front rows Premium / back rows Standard (adjustable), section-wise and whole-layout assignment, undo and reset.

**Seat shapes:** the visible Seat shape selector offers Traditional/Chair, Polygon (recommended, default), Round, Square, Diamond and Hexagon. Chair seats always stay upright in one direction, top up, wherever they are on the ring or row — never inverted and never rotating with seat location. Serial labels always stay upright and readable.

**Map behaviour:** the seat map has a fixed suggested size and does not resize when scrolling; use the visible zoom tune bar (−, slider, +, Fit) to change size intentionally, and drag to move.

### 2.5 Event page

The event page builder auto-fetches the event details from Step 1 (name, date/time, venue, city/location, description, contact). Fields remain editable and manual edits are preserved. Add a subtitle, up to three pictures, Register Now button text, font and accent colour, and check the live preview or full-page preview. Contact details appear at the bottom of the published page.

### 2.6 Publish and Save to server

Publish shows the customer page as customers will see it. The local demo works without an account.

Under **More options — Save to server** the organiser can register or log in and save to the server: venue record, confirmed seating layout version (immutable once confirmed), event with a unique public slug, landing-page draft and published snapshot, ticket categories, and seat inventory generated from the approved layout. Publishing on the server gives a public link of the form `demo.html?event=<slug>` (also reachable via `book.html?event=<slug>`). Draft edits never change the public page until re-published. Organiser data is isolated per account; other organisers cannot see or modify it.

## 3. Customer flow

1. **Landing page** — event title, date, venue, pictures, short description, ticket prices, **Register Now**, contact at the bottom.
2. **Choose your ticket** — every ticket quantity starts at **0**. Use **+ / −** to change the quantity; selecting a ticket never changes the number, and the customer cannot proceed with quantity 0.
3. **Choose your seat** — seats from the approved recognised layout, with clear states: **Available** in the ticket colour, **Selected** in green with a check mark, **Booked/Taken** in grey with an X, unselectable. The number of selected seats must match the chosen quantity.
4. **Your details** — name, phone and email only.
5. **Confirmation** — booking reference, ticket category, seat serial numbers and total.

## 4. Duplicate-booking prevention

Registrations made through the server/public flow are persisted in the database. Seat claiming is transactional with a uniqueness constraint on each booked seat, so the same seat cannot be registered by two customers — including simultaneous attempts; exactly one succeeds and the others receive an "already booked" response. Booked seats immediately show as Booked/Taken on the seat map. Local-only demo registrations (without Save to server) are a browser simulation and are not authoritative bookings.

## 5. Limitations

- Working demonstration build for evaluation before integration into the real project; not a finished production product.
- Recognition uses uploaded-file geometry, repeated-symbol filtering, embedded PDF text and heading OCR. A PP-YOLOE+ detector trained for one CPU epoch on synthetic F1 layouts (held-out synthetic AP@0.50 = 0.172) exists but is not yet wired into the demo.
- No real-world recognition accuracy has been established; synthetic/sample results prove the pipeline only. Tuning and validation need actual venue plans (Canva/F1/demo plans) and a locked real-plan test set. Synthetic data is training-only, never validation evidence.
- Background structures are approximate context; seats and heading letters are the accuracy priority. Dense plans may under-detect until the trained detector is integrated.
- Seat labels come from embedded PDF text when present; otherwise automatic serial numbers are used and are not presented as original labels.
- Not in this phase: payment/refunds, event sessions, temporary holds, QR tickets, customer accounts, email/SMS delivery.
- Demo storage is SQLite; production needs PostgreSQL, HTTPS, rate limiting, email verification and password reset.

## 6. Troubleshooting

- **Old page/layout after update:** hard-refresh **Ctrl+Shift+R**; clear the old layout and re-upload the plan.
- **Server not responding:** check `http://127.0.0.1:18080/api/v1/health`; ensure Docker Desktop is running; restart with `docker compose -f docker-compose.demo.yml down` then `up --build`; do not delete the volume.
- **Port already in use:** stop the other copy of the demo first.
- **"running scripts is disabled":** use `RUN_DEMO_WINDOWS.bat` or the one-run PowerShell bypass; do not change system policy.
- **Paste does nothing:** click in the builder and press **Ctrl+V**, or use the file picker.
- **Seats outside the seating area or heading counted as seats:** update to the latest branch version and re-upload; outside/legend/heading symbols are rejected automatically. If it persists, send the result screenshot, terminal error text and the uploaded file for tuning.
- **Cannot proceed as customer:** quantity is 0 by design — press **+**, then select the same number of seats.
- **Seat already booked message:** that seat was registered by another customer; choose another available seat.
