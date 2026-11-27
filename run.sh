#!/usr/bin/env bash
# ---------------------------------------------------------------------------
# SmartSpend AI — one command to run the whole app (API + built frontend)
#   ./run.sh            -> http://localhost:8000
#   PORT=9000 ./run.sh  -> custom port
# ---------------------------------------------------------------------------
set -euo pipefail
cd "$(dirname "$0")"

PORT="${PORT:-8000}"

echo "▸ Checking Python dependencies…"
python3 -m pip install -q -r backend/requirements.txt

if [ ! -f backend/static/index.html ]; then
  echo "▸ Building the React frontend (first run)…"
  ./build_frontend.sh
fi

echo "▸ Starting SmartSpend AI on http://localhost:${PORT}"
echo "  API docs: http://localhost:${PORT}/docs"
cd backend
exec python3 -m uvicorn app.main:app --host 0.0.0.0 --port "${PORT}"
