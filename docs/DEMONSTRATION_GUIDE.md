# SeatAI Enterprise — Demonstration Guide

Version: v10 demo (branch `feature/phase1-backend-foundation`)
Date: 15 December 2026
Audience: management demonstration of the working SeatAI demo.

## 1. What SeatAI does (30-second summary)

SeatAI turns an uploaded seating plan — PDF, JPG, PNG, WebP, a Canva export or a screenshot — into a working event with selectable seats. The organiser uploads the venue plan, SeatAI recognises the seats, rings/rows and sections from that file, the organiser assigns ticket tiers and prices, publishes a simple event page, and customers register, choose a ticket, pick their seats on the recognised layout, and confirm. No dummy or predefined layout is used: the seats on screen come from the uploaded plan.

Talking point: "The layout you see is recognised from the file we just uploaded — not a template. The same flow works for a theatre, a conference, a marriage hall, a football stadium bowl, or an F1 grandstand."

## 2. Before the demo (5 minutes)

1. Start the demo (see Setup Guide) and open `http://127.0.0.1:18080/`.
2. Hard-refresh with **Ctrl+Shift+R**.
3. Keep ready: one clean plan file (the round race-stadium sample, 50 seats, PDF or PNG) and, if available, one real venue plan.
4. Decide the example event in advance, for example: "F1 Race", a date, venue and city, tickets Premium and Standard with prices.
5. Optional: mark two or three seats as occupied/booked beforehand so the customer map shows Booked/Taken seats.

## 3. Demonstration script — organiser flow

The builder has six simple steps, one thing at a time: **Event → Tickets → Upload → Design seats → Event page → Publish**.

### Step 1 — Event

- Enter the event name, date/time, venue, city/location, description and contact.
- Talking point: "Only the event name and date are required. Clearing the name falls back to 'New Event' — there is no dummy data anywhere."

### Step 2 — Tickets

- Create ticket categories before upload, for example Premium and Standard.
- Set the price and pick the colour that will denote each ticket on the seat map.
- Custom tiers are supported (for example Exclusive, Gold, Silver, VIP, Platinum, Economy), and suggested tier sets exist for racing/F1, theatre and stadium events.
- Talking point: "Ticket colour is the seat colour, so customers can read the map instantly."

### Step 3 — Upload and recognition

- Upload the plan: drag and drop, file picker, or **Ctrl+V** to paste a screenshot.
- Show the recognised output: heading read from the plan, seat count, rings/rows, sections, and seats that need review.
- Point out:
  - Heading and letters are read separately and are **not** counted as seats.
  - The background structure (race track / stage / pitch) is detected and shown in the centre, matching the uploaded plan's shape.
  - Round and oval layouts are read as rings; rectangular and curved layouts as rows.
  - Sideways or upside-down screenshots are auto-corrected, with manual Rotate/Flip available.
- Talking point: "For the round sample: 50 seats recognised, 3 rings, 4 sections, heading read from the file. Uncertain detections stay in a review queue instead of silently becoming seats."

### Step 4 — Design seats

This is a single, simple view: clean layout on the left, three steps on the right.

- **Clean layout** is on by default: seats are evenly spaced with uniform size, the overall shape is preserved (oval stays oval, triangle stays triangle, square stays square), aisle gaps are kept, and every seat has an automatic serial number such as **R1-1, R1-2, R2-1** (ring/row, then position, clockwise from the top for rings).
- **1. Select ring / row / seats** — tap Ring 1, Ring 2, Ring 3 (or Row 1, Row 2 for row layouts), Alternate rings/rows, or click individual seats. Pattern selection also supports alternate rows, odd/even seats and gap patterns under More options.
- **2. Choose ticket** — tap Premium or Standard; the colour preview matches the map.
- **3. OK — Apply ticket** — one prominent button applies the ticket to the selection, with a live summary ("14 seats selected, Ticket: Premium, tap OK").
- Quick presets under More options: front rows Premium / back rows Standard, whole section, whole layout, undo and reset.
- **Seat shape** selector is visible: Traditional/Chair, Polygon (recommended, default), Round, Square, Diamond, Hexagon. Chairs always stay upright in one direction, top up, wherever they sit on the ring — never inverted, never rotating. Serial labels always stay upright and readable.
- The map has a fixed suggested size with a visible zoom tune bar; scrolling the page does not resize it. The left layout stays fixed while the right panel scrolls.
- Talking point: "Ring 1 becomes Premium in three taps. That is the whole design task for the organiser."

### Step 5 — Event page

- The event page auto-fetches the details entered in Step 1 (name, date/time, venue, city, description, contact). Every field stays editable; manual edits are preserved.
- Add up to three pictures, adjust the Register Now button text and contact details, and check the live preview.
- Talking point: "A simple, traditional landing page — header, pictures, description, Register Now, contact at the bottom. Nothing confusing for clients."

### Step 6 — Publish and Save to server

- Publish shows the customer page exactly as customers will see it.
- Under **More options — Save to server**, the organiser can register/log in and save the venue, the confirmed (immutable) layout version, the event and the event-page draft to the server, then publish on the server to get a public event link of the form `demo.html?event=<slug>`.
- Talking point: "The confirmed layout version is immutable, organiser data is isolated per account, and the public link serves the approved layout — the same seats the organiser designed."

## 4. Demonstration script — customer flow

Open the published event page (or the public link) and walk through it as a customer:

1. Landing page: event title, date, venue, pictures, short description, ticket prices, **Register Now**, contact at the bottom.
2. **Choose your ticket:** every ticket quantity starts at **0**. The customer uses **+ / −** to set the quantity; selecting a ticket never changes the number, and nobody can proceed with quantity 0.
3. **Choose your seat:** the map shows the recognised layout with clear states — Available in the ticket colour, Selected in green with a check mark, Booked/Taken in grey with an X and not selectable. The number of selected seats must match the chosen quantity.
4. **Your details:** name, phone and email only.
5. **Confirmation:** ticket category, seat serial numbers and total are shown, with a booking reference.

Then demonstrate duplicate-booking protection: try to register the same seat again (for example in a second browser window). The seat now shows as Booked/Taken, and the server rejects a duplicate booking of the same seat — registrations and seat availability are persisted in the database, with a transactional seat claim and a uniqueness constraint, so two customers cannot book the same seat.

Talking point: "No payment in this phase by design — registration, seat selection and duplicate protection are fully working and persistent."

## 5. What to emphasise

- Recognition from the actual uploaded file across venue types: theatres, conventions, conferences, marriage/function halls, football and circular stadiums, arenas, and F1/racing grandstands (the current training focus).
- Simple for clients: one step at a time, secondary controls collapsed, professional taskbar and analytics bar for the organiser.
- Correct, readable output: clean serialized layout, automatic serial numbers, upright chairs and labels, background track/stage matched to the plan, no overlapping section panels.
- Real backend foundation: organiser accounts, tenant isolation, venues, immutable layout versions, events with public slugs, landing draft/publish, ticket categories, seat inventory from the approved layout, persistent registrations, duplicate-booking prevention.

## 6. Limitations — state these plainly

- This is a **working demo for evaluation before integration into the real project**, not a finished production product.
- Recognition currently uses uploaded-file geometry, repeated-symbol filtering, embedded PDF text and Tesseract heading OCR. A PP-YOLOE+ detector has completed one CPU training epoch on synthetic F1 layouts (held-out synthetic AP@0.50 = 0.172); it is **not yet wired into the demo**.
- **No real-world recognition accuracy has been established.** Synthetic and sample-plan results prove the pipeline, not accuracy on real venue plans. The next step is tuning and validation on actual demo/Canva/F1 plans, with a locked real-plan test set.
- Seat labels are read when embedded in the PDF; otherwise seats carry automatic serial numbers (R1-1 style), clearly distinguished from original labels. Unknown labels stay unknown and are manually correctable.
- Background structures (track/stage/sections) are approximate context; seats and heading letters are the accuracy priority.
- Not in this phase: payment/refunds, event sessions, temporary seat holds, QR tickets, customer accounts, email/SMS delivery.
- Storage is SQLite for the demo phase; production needs PostgreSQL, HTTPS, rate limiting and account-recovery flows.

## 7. Suggested closing and next steps

1. Confirm the demo flow on a real venue plan supplied by the team, and tune recognition on that file.
2. Collect 40–60 real plans with usage rights for Dataset v0 annotation and a locked test set.
3. Train the detector on GPU with real annotated F1/venue plans and wire it into the recognition pipeline with measured accuracy.
4. Integrate the proven flow into the real project (CochinEvents venue/stage/seating), keeping the simple organiser and customer experience shown here.

## 8. Quick troubleshooting during the demo

- Old page showing: **Ctrl+Shift+R**.
- Server not responding: check `http://127.0.0.1:18080/api/v1/health`; restart with the compose commands in the Setup Guide; do not delete the Docker volume.
- Recognition count looks off: re-upload the PDF version, check the review queue, and note the file for tuning rather than adjusting numbers live.
- Quantity will not proceed: it is 0 by design — press **+** first, then select the same number of seats.
