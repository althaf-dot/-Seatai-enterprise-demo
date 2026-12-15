# SeatAI Demo v7 — Simplified Staged Editor

Extract into a NEW isolated folder, for example `D:\SeatAI_Demo_v7`. Do not extract over your Antigravity project or other projects.

## Run on Windows
Double-click `RUN_DEMO_WINDOWS.bat`, keep the terminal open, then open:
http://127.0.0.1:18080/demo.html

The customer landing page opens first. This demo runs in its own folder, its own Python environment (`.venv`), its own data folder (`.seatai-demo-data`) and its own port (18080), so your other projects are unaffected.

## Developer flow (simple stages)
1. Click **Developer / Event Builder** and complete the event.
2. **Upload Plan** — drag & drop, choose a file, press **Ctrl+V** to paste a screenshot, or use the **Paste Screenshot / Image** button. PDF, JPG/JPEG, PNG, WebP and screenshots are decoded by the SeatAI backend.
3. **Recognised Output** — check the heading, seat/row-ring/section/review counts and the recognised seats over your original file. Use Rotate 90° / Flip 180° to re-recognise if needed, then continue.
4. **Seating Design** — arrange the clean layout customers will see: choose a seat shape (**Traditional Seat**, **Polygon** — recommended/default, or **Round**), pick a theme (Midnight, Classic Light, Royal Gold), select patterns (row, alternate rows, odd/even, gap patterns) and assign tier priority/prices. Seat correction and diagnostics are under **Advanced**.
5. **Ticket Builder** — create ticket types, set who each ticket is for, map each ticket to a seating tier, set quantity/status.
6. **Publish & Preview** — publish the event to the customer landing page.

Use the stage buttons at the top, or the Back/Continue buttons, to move between stages.

## Customer flow
Landing page → View Event & Register → select ticket type → select available seat(s) in the designed layout (same seat shape and theme) → enter details → Confirm Registration.

Seats always come from the uploaded plan. No dummy/predefined seating layout is used. Unknown original labels stay unknown and manually correctable; inferred position codes are not presented as original labels.

## Recognition notes
Circular/elliptical/oval stadium bowls are read as seating rings with radial-aisle sections and lower/upper bowl tiers. Sideways/upside-down screenshots are auto-corrected, with manual Rotate/Flip re-recognition. This demo uses uploaded-file geometry, repeated-symbol filtering and embedded PDF text; it is not yet a trained production detector/OCR model, and synthetic test results are not real-world accuracy.

## Stop / troubleshooting
- Stop: press **Ctrl+C** in the SeatAI terminal.
- "running scripts is disabled" in PowerShell: use `RUN_DEMO_WINDOWS.bat`, or `powershell -ExecutionPolicy Bypass -File .\run_demo_isolated.ps1` (applies only to that run).
- Paste button blocked: browser clipboard permission — press **Ctrl+V** in the builder instead.
- Health check: http://127.0.0.1:18080/api/v1/health
