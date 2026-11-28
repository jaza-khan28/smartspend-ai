# Deploy — free architecture: Vercel (frontend) + Render free (API) + Supabase free (PostgreSQL)

Total cost: **₹0**. No Render disk, no paid plan, no paid database, no paid subscription, and no month
trial that expires. The AI assistant keeps working without any API key (rule-based engine, labelled as
such in the UI); `OPENAI_API_KEY` is optional.

```
┌──────────────────────────┐   HTTPS + Bearer token    ┌─────────────────────────┐   TCP/TLS   ┌──────────────────┐
│ Vercel · React SPA       │ ────────────────────────► │ Render · FastAPI (free) │ ──────────► │ Supabase Postgres│
│ smartspend-ai-orcin…     │ ◄──────────────────────── │ uvicorn, /api/…         │ ◄────────── │ free, 500 MB     │
└──────────────────────────┘   JSON + CORS headers     └─────────────────────────┘             └──────────────────┘
        unchanged URL / design                            no disk, disposable                            durable data
```

Your Vercel URL and UI do not change. Only the backend's data layer changes (SQLite → Postgres).

---

## 1. Supabase (database first)

Follow **`SUPABASE-SETUP.md`** → you end up with one string:

```
postgresql://postgres.<ref>:<password>@aws-0-<region>.pooler.supabase.com:6543/postgres
```

## 2. Render (free web service)

### Blueprint route (uses `render.yaml`)

1. Push this repo to GitHub.
2. Render → **New +** → **Blueprint** → select the repo → **Apply**.
3. When prompted, paste the values marked `sync: false`:
   - `DATABASE_URL` → the Supabase pooler URI
   - `OPENAI_API_KEY` → leave empty (optional)
4. `SMARTSPEND_ALLOWED_ORIGINS` is already set in `render.yaml` to
   `https://smartspend-ai-orcin.vercel.app`.
5. Wait for the build (~2 min) — it only runs `pip install -r backend/requirements.txt`.

Blueprint facts (verify in the file): `plan: free`, **no `disk:` block**, `healthCheckPath: /api/health`,
`SMARTSPEND_REQUIRE_POSTGRES=1`.

### Manual route (no blueprint)

| Setting | Value |
|---|---|
| Environment | Python 3 |
| Build command | `pip install -r backend/requirements.txt` |
| Start command | `uvicorn app.main:app --host 0.0.0.0 --port $PORT --app-dir backend` |
| Health check path | `/api/health` |
| Instance type | **Free** |
| Disk | **none** |
| Environment variables | see §4 |

### Verify

```bash
curl -s https://<your-service>.onrender.com/api/health
```
Expect:

```json
{"status":"ok","service":"SmartSpend AI","version":"2.0.0",
 "database":{"engine":"postgres","durable":true,"version":"PostgreSQL 15…",
             "migrations":["001_init"]}}
```

`"engine":"postgres"` = Supabase is wired up. If it says `sqlite`, `DATABASE_URL` is missing and the app
will have refused to boot (guard), so this should be impossible on Render.

Free-tier behaviour to expect (not a bug):
- **Spins down after 15 min idle**; the next request takes ~30–50 s (cold start). Hit
  `https://<service>.onrender.com/api/health` once before showing the project to anyone.
- 512 MB RAM, shared CPU — plenty for this app.
- 750 instance-hours/month — one always-on service is ~730 h, so keep it to a single service.

## 3. Vercel (frontend)

Your project already deploys the React app; only the API URL matters.

1. Vercel → project → **Settings → General → Root Directory** = `frontend`.
2. **Settings → Environment Variables** → add for **Production** and **Preview**:
   ```
   VITE_API_BASE_URL = https://<your-service>.onrender.com
   ```
3. **Deployments → ⋯ → Redeploy** (Vite bakes env vars at build time; a plain "Redeploy" of an old
   build is not enough — use *Redeploy* with cache cleared or push a commit).
4. Confirm the bundle contains the new API host:
   ```bash
   curl -s https://smartspend-ai-orcin.vercel.app/ | grep -o '/assets/index-[^"]*\.js'
   curl -s https://smartspend-ai-orcin.vercel.app/assets/<that-file> | grep -c "onrender.com"
   ```
5. The site URL stays `https://smartspend-ai-orcin.vercel.app` — no change.

## 4. Environment variables — exact names and where

| Variable | Where to set | Value | Required |
|---|---|---|---|
| `DATABASE_URL` | Render → Environment (secret) | Supabase pooler URI (port 6543) | **yes** |
| `SMARTSPEND_ALLOWED_ORIGINS` | Render → Environment | `https://smartspend-ai-orcin.vercel.app` | **yes** |
| `SMARTSPEND_SESSION_HOURS` | Render → Environment | `720` | recommended |
| `SMARTSPEND_REQUIRE_POSTGRES` | Render → Environment | `1` (already in `render.yaml`) | recommended |
| `OPENAI_API_KEY` | Render → Environment | `sk-…` | optional |
| `PYTHON_VERSION` | Render → Environment | `3.12.4` | recommended |
| `VITE_API_BASE_URL` | **Vercel** → Environment Variables (build-time) | `https://<service>.onrender.com` | **yes** for split hosting |
| `SMARTSPEND_DB` | — | not used in production (SQLite dev fallback only) | no |
| `SMARTSPEND_PG_POOL_MAX` | Render → Environment | `4` (default) | optional |

Never commit `DATABASE_URL` or `OPENAI_API_KEY`. Neither is ever read by the browser — the frontend only
knows `VITE_API_BASE_URL`.

## 5. Verify the whole system

```bash
python3 scripts/smoke_prod.py https://<service>.onrender.com \
        --origin https://smartspend-ai-orcin.vercel.app \
        --expect-db postgres
```

It checks health + engine, that `/` serves the SPA, SPA deep links, 401s without a token, a brand-new
account being 0/0/0 with no expenses, profile + expense persistence, logout/replay, a second account's
isolation (404 on the first account's expense id), re-login persistence, CORS preflight from your Vercel
origin, and finally deletes its own two test accounts.

## 6. Restart / redeploy proof

Data now lives in Supabase, so:

- Render → **Manual Deploy → Restart** → accounts and expenses are still there (verified in this build:
  restart, old session token still valid, dashboard identical).
- Redeploying a new commit does not touch the database (migrations are idempotent).
- Free-tier spin-down does not lose anything.

## 7. Troubleshooting

| Symptom | Cause | Fix |
|---|---|---|
| `DATABASE_URL is not set …` on boot | guard tripped (Render, no env var) | add `DATABASE_URL` in Render → Environment |
| CORS error in the browser console | origin not allowed | `SMARTSPEND_ALLOWED_ORIGINS` must match the Vercel origin exactly, no trailing slash; redeploy |
| Login works locally, fails on Vercel | frontend built without `VITE_API_BASE_URL` | add the env var and rebuild |
| `Network is unreachable` reaching Supabase | direct `db.<ref>.supabase.co` host is IPv6-only | use the pooler host on port 6543 |
| 502 / timeout on the first request | Render free cold start | retry once; that is the free tier |
| Everything 500s after ~7 idle days | Supabase free project paused | Supabase dashboard → Restore project |
| `password authentication failed` | password not URL-encoded | encode `@`→`%40`, `#`→`%23` |

## 8. Alternatives (still free)

- **Railway**: `railway init`, `railway variables set DATABASE_URL=… SMARTSPEND_ALLOWED_ORIGINS=…`,
  `railway up` (uses the same `Dockerfile`; no volume needed).
- **Fly.io**: `fly launch --no-deploy` → `fly secrets set DATABASE_URL=…` → `fly deploy`
  (`fly.toml` has no volume mount now).
- **Koyeb / PythonAnywhere** work too: run the same start command and set the same two variables.
