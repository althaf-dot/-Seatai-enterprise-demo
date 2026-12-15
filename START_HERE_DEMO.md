# SeatAI Demo v10 — Backend Foundation + Simple UI

Extract into a NEW isolated folder, for example `D:\SeatAI_Demo_v10`. Do not extract over your Antigravity project or other projects.

## Run on Windows
Double-click `RUN_DEMO_WINDOWS.bat`, keep the terminal open, then open:
http://127.0.0.1:18080/demo.html

The customer landing page opens first. This demo runs in its own folder, its own Python environment (`.venv`), its own data folder (`.seatai-demo-data`) and its own port (18080), so your other projects are unaffected.

## Developer flow (simple stages)
1. Click **Developer / Event Builder** and complete the event.
2. **Upload Plan** — drag & drop, choose a file, press **Ctrl+V** to paste a screenshot, or use the **Paste Screenshot / Image** button. PDF, JPG/JPEG, PNG, WebP and screenshots are decoded by the SeatAI backend.
3. **Recognised Output** — check the heading, seat/row-ring/section/review counts and the recognised seats over your original file. Use Rotate 90° / Flip 180° to re-recognise if needed, then continue.
4. **Seating Design** — arrange the clean layout customers will see: choose a seat shape (**Traditional Seat**, **Polygon** — recommended/default, or **Round**), pick a theme (Midnight, Classic Light, Royal Gold), select patterns (row, alternate rows, odd/even, gap patterns) and assign tier priority/prices. Seat correction and diagnostics are under **Advanced**.
5. **Ticket Builder** — create ticket types, set who each ticket is for, map each ticket to a seating tier (including custom tiers), set quantity/status.
6. **Landing Page Builder** — simple traditional landing page: header, title, subtitle, short description, Register Now text, up to 3 pictures, font/accent colour and contact details (optional controls are grouped). Check the live preview or Preview Full Landing Page.
7. **Publish & Preview** — publish the event. The customer landing page stays simple: header, title, date/venue, pictures, short description, ticket prices, Register Now, contact at the bottom.

Tier help: in Seating Design, **Apply Suggested Tiers** adds a ready tier set for your event type (Racing/F1: Exclusive/Gold/Silver/Premium/Standard; Theatre: Platinum/Premium/Standard/Economy; Stadium: VIP/Gold/Silver/Standard) without deleting your tiers or seat assignments. Or type any custom tier name (e.g. Exclusive), price, colour and priority, then **Save Custom Tier**, select seats and Apply Tier.

Use the stage buttons at the top, or the Back/Continue buttons, to move between stages.

## Customer flow (simple)
Landing page → **Register Now** → 1. Choose your ticket → 2. Choose your seat (Available / Selected / Booked legend; booked seats are grey and cannot be selected; summary shows seats and total) → 3. Your details (name, phone, email only) → Confirm Registration.

Seats always come from the uploaded plan. No dummy/predefined seating layout is used. Unknown original labels stay unknown and manually correctable; inferred position codes are not presented as original labels.

## Recognition notes
Circular/elliptical/oval stadium bowls are read as seating rings with radial-aisle sections and lower/upper bowl tiers. Sideways/upside-down screenshots are auto-corrected, with manual Rotate/Flip re-recognition. This demo uses uploaded-file geometry, repeated-symbol filtering and embedded PDF text; it is not yet a trained production detector/OCR model, and synthetic test results are not real-world accuracy.

## Stop / troubleshooting
- Stop: press **Ctrl+C** in the SeatAI terminal.
- "running scripts is disabled" in PowerShell: use `RUN_DEMO_WINDOWS.bat`, or `powershell -ExecutionPolicy Bypass -File .\run_demo_isolated.ps1` (applies only to that run).
- Paste button blocked: browser clipboard permission — press **Ctrl+V** in the builder instead.
- Health check: http://127.0.0.1:18080/api/v1/health


## v9 simple UI

- Customer page: one header, event hero, Register Now, then Ticket → Seat → Details. No finder/categories/basket clutter once published.
- Builder: one stage at a time with plain labels (Event → Upload → Check seats → Design seats → Tickets → Event page → Publish), one clear Continue button, Back as a secondary link.
- Secondary controls (export, PDF page/DPI, rotate/flip, theme, custom tier, font/colour, ticket limit/status) are collapsed under **More options**. KPI cards are hidden; counts show in the Check seats summary.


## v10 backend foundation (optional)

The demo still works without an account. To save on the server, go to
**7. Publish → More options — Save to server**, create an organiser account
or log in, then **Save to server** (venue, confirmed layout version, event
and event-page draft are stored in `.seatai-demo-data/seatai.db`) or
**Publish on server** to get a public event slug/link
(`http://127.0.0.1:18080/demo.html?event=<slug>`). Customers choose a
ticket category, select available seats on the approved layout, enter
name/phone/email and confirm; the same seat cannot be booked twice.
Sessions, holds, QR tickets and payment are not part of this phase.
Details: `docs/BACKEND_FOUNDATION.md`.
