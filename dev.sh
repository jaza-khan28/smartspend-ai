#!/usr/bin/env bash
# ---------------------------------------------------------------------------
# Development mode: FastAPI with auto-reload on :8000 + Vite dev server on :5173
# (Vite proxies /api -> the backend, so open http://localhost:5173)
# ---------------------------------------------------------------------------
set -euo pipefail
cd "$(dirname "$0")"

python3 -m pip install -q -r backend/requirements.txt
[ -d frontend/node_modules ] || (cd frontend && npm install)

cleanup() { kill 0; }
trap cleanup EXIT INT TERM

(cd backend && python3 -m uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload) &
(cd frontend && npm run dev) &
wait
