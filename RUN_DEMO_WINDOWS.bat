@echo off
REM SeatAI Working Demo - isolated launcher for Windows.
REM Runs only the SeatAI script in this folder; does not change system settings.
cd /d "%~dp0"
echo Starting SeatAI demo (isolated folder, port 18080)...
echo First run installs packages into this folder's .venv and can take a few minutes.
echo Then open: http://127.0.0.1:18080/demo.html
echo Press Ctrl+C in this window to stop.
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0run_demo_isolated.ps1"
pause
