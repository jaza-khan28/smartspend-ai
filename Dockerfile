# ---------------------------------------------------------------------------
# SmartSpend AI — portable image for Railway / Fly.io / any Docker host.
# Build context is the repo root. The built React bundle (backend/static) is
# committed, so this image needs no Node.js and builds in ~30 s.
#
#   docker build -t smartspend-ai .
#   docker run -p 8000:8000 -e DATABASE_URL="postgresql://…supabase…" smartspend-ai
#
# The database is remote (Supabase PostgreSQL) — this image keeps NO user data,
# so containers are disposable and can be rebuilt/rescheduled freely.
# ---------------------------------------------------------------------------
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    SMARTSPEND_SESSION_HOURS=720 \
    PORT=8000

WORKDIR /app

COPY backend/requirements.txt ./backend/requirements.txt
RUN pip install --no-cache-dir -r backend/requirements.txt

# application code + the pre-built frontend it serves
COPY backend/app ./backend/app
COPY backend/static ./backend/static

RUN useradd -m -u 10001 appuser && chown -R appuser:appuser /app
USER appuser

EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 \
  CMD python -c "import urllib.request,sys; sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:8000/api/health', timeout=4).status==200 else 1)"

CMD ["sh", "-c", "uvicorn app.main:app --host 0.0.0.0 --port ${PORT} --app-dir backend"]
