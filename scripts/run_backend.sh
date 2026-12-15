#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT/backend"
export SEATAI_DATA_DIR="${SEATAI_DATA_DIR:-$ROOT/data}"
export SEATAI_FRONTEND_DIR="${SEATAI_FRONTEND_DIR:-$ROOT/frontend}"
exec "$ROOT/.venv/bin/uvicorn" app.main:app --host "${SEATAI_HOST:-127.0.0.1}" --port "${SEATAI_PORT:-8000}"
