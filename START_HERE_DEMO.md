# SeatAI Demo v6 — Event / Ticket / Seating Flow

Extract into a NEW isolated folder, for example `D:\SeatAI_Demo_v6`. Do not extract over your Antigravity project or other projects.

## Run on Windows
Double-click `RUN_DEMO_WINDOWS.bat`, keep the terminal open, then open:
http://127.0.0.1:18080/demo.html

The customer landing page opens first.

## Developer flow
1. Click **Developer / Event Builder**.
2. Complete and save the event.
3. In **Seating Setup & Selector**, upload the actual PDF/image plan, analyse it, correct/review seats, select patterns, assign tier priority (Platinum/Premium/Standard/etc.) and finalise ticket prices.
4. Click **Finalise Seating & Continue to Ticket Builder**.
5. In **Ticket Builder**, create ticket types, set who each ticket is for, map each ticket to a seating tier, set quantity/status.
6. Click **Publish Event**.

## Customer flow
Landing page → View Event & Register → select ticket type → select available seat(s) → enter details → Confirm Registration.

Seats always come from the uploaded plan. No dummy/predefined seating layout is used.

## v6 public-page refinement
The customer side now follows a familiar event-booking structure: header navigation with basket count, featured-event hero with from-price and availability, event finder filters, category tiles, upcoming-events card, footer, and an event detail ticket table with quantity steppers before seat selection. This is an original implementation using structural patterns only; no third-party text, images, branding or exact design is copied.
