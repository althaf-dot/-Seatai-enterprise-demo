# SeatAI Enterprise — Setup Guide

Version: v10 demo (branch `feature/phase1-backend-foundation`)
Date: 15 December 2026

This guide explains how to install and run the SeatAI Enterprise demo on Windows, in isolation from any other project. SeatAI recognises a seating layout from an uploaded PDF or image, lets the organiser design ticket tiers on the recognised seats, publish an event page, and lets customers register and select seats.

## 1. What you need

- A Windows computer with Docker Desktop installed and running (recommended), **or** Python 3.12 for the batch-file launcher.
- The SeatAI project folder, obtained from the GitHub repository `althaf-dot/-Seatai-enterprise-demo`, branch `feature/phase1-backend-foundation`.
- A modern browser (Chrome or Edge recommended).
- A seating-plan file to test with: PDF, JPG/JPEG, PNG or WebP. A sample round-stadium plan is included in the demo materials.

SeatAI runs fully isolated: its own folder, its own Docker container (`seatai-demo-isolated`), its own data volume, and its own port (18080). It does not touch other projects, their environments, or their data.

## 2. Get the code

Option A — Git (recommended):

```
git clone https://github.com/althaf-dot/-Seatai-enterprise-demo.git
cd -Seatai-enterprise-demo
git fetch origin
git checkout feature/phase1-backend-foundation
git pull origin feature/phase1-backend-foundation
```

Option B — ZIP: download the branch ZIP from GitHub and extract it into a **new, separate folder**, for example `D:\SeatAI_Demo_v10`. Do not extract it over an existing project folder.

## 3. Run with Docker (recommended)

From the project folder, in a terminal:

```
docker compose -f docker-compose.demo.yml up --build
```

- The first build takes a few minutes. Later starts are fast.
- Keep the terminal open while using the demo; it shows the server log.
- The container is named `seatai-demo-isolated` and listens only on your own machine at `127.0.0.1:18080`.
- Demo data (uploads, database, registrations) is stored in the Docker volume `seatai_demo_data`, so it survives restarts.

Then open in the browser:

```
http://127.0.0.1:18080/
```

The root address redirects to the current demo (`demo.html`). Only the new version is shown.

Useful addresses:

- Organiser builder: `http://127.0.0.1:18080/organiser.html`
- Customer page: `http://127.0.0.1:18080/book.html`
- Health check: `http://127.0.0.1:18080/api/v1/health` — should return `{"status":"ok"}` or similar OK response.

### Updating to a newer version

```
git fetch origin
git checkout feature/phase1-backend-foundation
git pull origin feature/phase1-backend-foundation
docker compose -f docker-compose.demo.yml down
docker compose -f docker-compose.demo.yml up --build
```

Do **not** delete the Docker volume (`docker compose down -v`) unless you intentionally want to erase all demo data. After updating, hard-refresh the browser with **Ctrl+Shift+R** so the newest page loads.

### Stopping

Press **Ctrl+C** in the terminal, or run:

```
docker compose -f docker-compose.demo.yml down
```

## 4. Run without Docker (Windows batch file)

1. Extract or clone SeatAI into its own folder.
2. Double-click `RUN_DEMO_WINDOWS.bat`.
3. The launcher creates a local Python environment (`.venv`) inside the SeatAI folder only, installs packages there, and starts the server.
4. Keep the terminal window open while using the demo.
5. Open `http://127.0.0.1:18080/demo.html`.
6. Stop with **Ctrl+C** in that terminal.

If PowerShell shows "running scripts is disabled on this system", do not change the system policy. Use the batch file, or run the launcher for that one run only:

```
powershell -ExecutionPolicy Bypass -File .\run_demo_isolated.ps1
```

This bypass applies only to that single run and does not affect other projects.

## 5. Verify the installation

1. Health check: open `http://127.0.0.1:18080/api/v1/health` — it must respond OK.
2. Open `http://127.0.0.1:18080/` — the SeatAI customer/builder page must load with the SeatAI taskbar at the top.
3. Go to the organiser builder and confirm the six steps are visible: **Event, Tickets, Upload, Design seats, Event page, Publish**.
4. Upload the sample round-stadium plan (PDF or PNG). Recognition should report the seat count, rings/rows and sections, with serial numbers such as R1-1 on the seats.

## 6. Troubleshooting

- **Page does not load / connection refused:** the server is not running. Start Docker Desktop first, then run the compose command again and wait for the "healthy" / startup log lines.
- **Old page or old layout still showing:** hard-refresh with **Ctrl+Shift+R**. If an old recognised layout is restored from the browser, clear it and re-upload the plan.
- **Port 18080 already in use:** another copy of the demo is already running. Stop it with `docker compose -f docker-compose.demo.yml down`, or close the old terminal, then start again.
- **Docker build seems stuck:** the first build downloads base images and packages and can take several minutes. If the container shows "Up (healthy)", the build finished and the log tail is just the live server log.
- **"running scripts is disabled":** use `RUN_DEMO_WINDOWS.bat` or the one-run bypass command in Section 4. Do not change the machine-wide execution policy.
- **Paste screenshot does nothing:** the browser blocked clipboard access. Click inside the builder and press **Ctrl+V**, or use the file picker instead.
- **Recognition looks wrong on a plan:** try the PDF version of the plan if you uploaded a photo/screenshot; use Rotate/Flip in the check step if the plan is sideways; send the result screenshot, the terminal error text (if any) and the uploaded file for tuning. Do not guess — real plans are exactly what the recogniser is tuned on.
- **Heading text is wrong or empty:** the heading is read from embedded PDF text first, then OCR (Tesseract, included in the Docker image). The heading field is editable; gibberish headings are suppressed and fall back to the event name or "New Event".

## 7. Data and safety notes

- Everything runs on `127.0.0.1` (your own machine). Nothing is exposed to the network by default.
- Demo data lives in the Docker volume `seatai_demo_data` (Docker) or the local demo data folder (batch launcher). Back it up before deleting volumes or folders.
- Do not commit `.env` files, credentials, or runtime data to GitHub.
- This is a working demonstration build, not a production deployment. Production use needs PostgreSQL, HTTPS, rate limiting, email verification/password reset, and a trained detector validated on real venue plans (see the Demonstration Guide, Limitations).
