#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$ROOT"

# Isolated from other projects: local venv, local data, uncommon port.
export SEATAI_HOST="${SEATAI_HOST:-127.0.0.1}"
export SEATAI_PORT="${SEATAI_PORT:-18080}"
export SEATAI_DATA_DIR="${SEATAI_DATA_DIR:-$ROOT/.seatai-demo-data}"
export PIP_CACHE_DIR="${PIP_CACHE_DIR:-$ROOT/.pip-cache}"

if [ ! -x ".venv/bin/python" ]; then
  python3 -m venv .venv
fi

.venv/bin/python -m pip install --upgrade pip
.venv/bin/python -m pip install -r backend/requirements.txt

echo "SeatAI demo: http://127.0.0.1:${SEATAI_PORT}/demo.html"
echo "Data folder: $SEATAI_DATA_DIR"
exec ./scripts/run_backend.sh
