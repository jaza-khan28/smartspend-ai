#!/usr/bin/env bash
# Build the React app and copy it to backend/static (where FastAPI serves it).
set -euo pipefail
cd "$(dirname "$0")/frontend"
[ -d node_modules ] || npm install
npm run build
rm -rf ../backend/static
mkdir -p ../backend/static
cp -r dist/. ../backend/static/
echo "▸ Frontend built → backend/static"
