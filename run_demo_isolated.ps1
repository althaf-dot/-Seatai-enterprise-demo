$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $Root

# Isolated from other projects: local venv, local data, uncommon port.
$env:SEATAI_HOST = "127.0.0.1"
$env:SEATAI_PORT = "18080"
$env:SEATAI_DATA_DIR = Join-Path $Root ".seatai-demo-data"
$env:PIP_CACHE_DIR = Join-Path $Root ".pip-cache"

if (-not (Test-Path ".venv\Scripts\python.exe")) {
    if (Get-Command py -ErrorAction SilentlyContinue) {
        py -3 -m venv .venv
    } elseif (Get-Command python -ErrorAction SilentlyContinue) {
        python -m venv .venv
    } else {
        Write-Host "Python 3.11+ was not found. Install it from python.org (tick 'Add python.exe to PATH'), then run this again."
        exit 1
    }
}

& ".venv\Scripts\python.exe" -m pip install --upgrade pip
& ".venv\Scripts\python.exe" -m pip install -r backend\requirements.txt

Write-Host "SeatAI demo: http://127.0.0.1:18080/demo.html"
Write-Host "Data folder: $env:SEATAI_DATA_DIR"
Set-Location backend
& "..\.venv\Scripts\uvicorn.exe" app.main:app --host 127.0.0.1 --port 18080
