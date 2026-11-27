# Deploy the real database build (Render / Railway / Fly + Vercel frontend)

This is the deployment that actually satisfies "**database is the source of truth, one profile per
authenticated user id**". It replaces the static-only setup on
`smartspend-ai-orcin.vercel.app` (where `/api/health` → 404 and accounts live in one browser's
`localStorage`).

Everything here is **already tested** in this package — see §7 for the exact results.

---

## 0. What you are deploying

```
┌──────────────────────────┐        HTTPS + Bearer token        ┌────────────────────────────┐
│ Vercel (React SPA)       │ ─────────────────────────────────► │ Render / Railway / Fly     │
│ smartspend-ai-orcin…     │ ◄───────────────────────────────── │ FastAPI + SQLite on a disk │
└──────────────────────────┘        JSON + CORS headers         └────────────────────────────┘
                                                                  /var/data/smartspend.db
```

Two supported topologies:

| Topology | What to deploy | When |
|---|---|---|
| **A · Single service** (recommended, simplest) | Only the backend — it serves the built React app from `backend/static` | You want one URL, no CORS at all |
| **B · Split** | FastAPI on Render + React on Vercel (your current domain) | You want to keep the Vercel URL |

Both are covered below. Topology A needs **one** deploy and no `VITE_API_BASE_URL`.

---

## 1. Files in this package that do the work

| File | Purpose |
|---|---|
| `render.yaml` | Render blueprint: python service, health check `/api/health`, 1 GB disk at `/var/data`, env vars |
| `Dockerfile` + `.dockerignore` | Portable image for Railway / Fly / any Docker host (no Node needed — bundle is committed) |
| `railway.json` | Railway build/deploy config (Dockerfile builder, health check, restart policy) |
| `fly.toml` | Fly.io config with a `/data` volume and Mumbai region |
| `scripts/smoke_prod.py` | **Run this after every deploy.** 30+ end-to-end checks incl. CORS and A/B isolation |
| `.env.example` | Every env var, documented |
| `frontend/.env.example` | `VITE_API_BASE_URL` for topology B |

---

## 2. Topology A — one service on Render (fastest path)

1. Push this folder to GitHub (private repo is fine).
2. Render dashboard → **New +** → **Blueprint** → select the repo. Render reads `render.yaml`.
3. Fill the two prompted secrets:
   - `SMARTSPEND_ALLOWED_ORIGINS` → `*` is fine for topology A (same origin). Set your domain later.
   - `OPENAI_API_KEY` → leave blank unless you want LLM phrasing (the app labels answers as
     rule-based without it).
4. Create the service. First build ≈ 2 min (`pip install` only — no Node build).
5. Confirm:
   ```bash
   curl -s https://<your-service>.onrender.com/api/health
   # {"status":"ok","service":"SmartSpend AI","version":"2.0.0", ...}
   ```
6. Open `https://<your-service>.onrender.com` → register a new account → values must be ₹0 / ₹0 / ₹0.
7. Run the smoke test:
   ```bash
   python3 scripts/smoke_prod.py https://<your-service>.onrender.com
   ```

**Plan note:** Render's **free** plan has no persistent disk — the database is wiped on every deploy
or restart. Use **starter** (or higher) if accounts must survive. `render.yaml` already requests a 1 GB
disk mounted at `/var/data` with `SMARTSPEND_DB=/var/data/smartspend.db`.

---

## 3. Topology B — Render API + your existing Vercel frontend

### 3.1 Backend

Same as §2, but at step 3 set:

```
SMARTSPEND_ALLOWED_ORIGINS = https://smartspend-ai-orcin.vercel.app
```

(comma-separate if you also test from `http://localhost:5173`; **no trailing slash**).

### 3.2 Frontend on Vercel

The API URL is baked in at **build** time (Vite), not read at runtime:

1. Vercel → your project → **Settings → General → Root Directory** = `frontend`.
2. **Settings → Environment Variables** (Production **and** Preview):
   ```
   VITE_API_BASE_URL = https://<your-service>.onrender.com
   ```
3. **Deployments → Redeploy** (env changes require a new build; "Redeploy" without rebuild will not
   pick it up — use *Redeploy with existing Build Cache cleared*, or push a commit).
4. Verify the bundle points at the API:
   ```bash
   curl -s https://smartspend-ai-orcin.vercel.app/ | grep -o '/assets/index-[^"]*\.js'
   curl -s https://smartspend-ai-orcin.vercel.app/assets/<that-file> | grep -c "onrender.com"
   # expect ≥ 1
   ```

> **Do not** deploy `frontend/` to Vercel with an empty `VITE_API_BASE_URL` unless the same domain
> also serves `/api` — otherwise every call 404s.

### 3.3 Verify CORS from the real origin

```bash
python3 scripts/smoke_prod.py https://<your-service>.onrender.com \
        --origin https://smartspend-ai-orcin.vercel.app
```

This runs an actual `OPTIONS` preflight and a real `GET` with an `Origin` header and fails if the API
does not echo your origin. A misconfigured origin is the #1 cause of "login works locally but not on
Vercel" — the browser blocks the response while the server logs look fine.

---

## 4. Railway (alternative to Render)

```bash
railway login
railway init                 # create a project from this folder
railway variables set SMARTSPEND_DB=/var/data/smartspend.db
railway variables set SMARTSPEND_ALLOWED_ORIGINS=https://smartspend-ai-orcin.vercel.app
railway up
```

Then in the Railway dashboard: **Service → Variables → add a Volume**, mount path **`/var/data`**
(without a volume the SQLite file disappears on redeploy). Health check `/api/health` comes from
`railway.json`.

## 5. Fly.io (alternative)

```bash
fly launch --no-deploy            # keeps fly.toml as-is
fly volumes create smartspend_data --size 1 --region bom
fly secrets set SMARTSPEND_ALLOWED_ORIGINS=https://smartspend-ai-orcin.vercel.app
fly deploy
```
`fly.toml` already mounts the volume at `/data` and sets `SMARTSPEND_DB=/data/smartspend.db`.

## 6. Environment variables (all of them)

| Variable | Default | Notes |
|---|---|---|
| `SMARTSPEND_DB` | `backend/smartspend.db` | **must** point at the mounted disk in production, e.g. `/var/data/smartspend.db` |
| `SMARTSPEND_SESSION_HOURS` | `720` | 30-day sessions; logout deletes the row immediately |
| `SMARTSPEND_ALLOWED_ORIGINS` | `*` | comma-separated frontend origins, no trailing slash |
| `OPENAI_API_KEY` / `OPENAI_BASE_URL` / `SMARTSPEND_LLM_MODEL` | unset | optional LLM phrasing; without it answers are rule-based and labelled so |
| `PORT` | — | provided by Render/Railway/Fly; `startCommand` uses `$PORT` |

Frontend (build time, Vercel only): `VITE_API_BASE_URL`.

Not configured (and stated honestly in the UI/API): **email verification** — `GET /api/meta` reports
`auth.email_verification: false`; no SMTP gateway is wired up, and no fake code is generated. Passwords
are stored as `scrypt$…` hashes (never plain text).

---

## 7. Test results for this deployment package (27 Nov 2026)

**Render-like service, real HTTP** (`SMARTSPEND_DB=/tmp/vol/data/smartspend.db`,
`SMARTSPEND_ALLOWED_ORIGINS=https://smartspend-ai-orcin.vercel.app`):

```
python3 scripts/smoke_prod.py http://127.0.0.1:8123 \
        --origin https://smartspend-ai-orcin.vercel.app
  ✓ /api/health ok (version 2.0.0)      ✓ /api/meta works      ✓ / serves the React app
  ✓ served HTML has no demo literals    ✓ /expenses SPA fallback (no 404)
  ✓ /api/dashboard|expenses|profile without token → 401
  ✓ A profile 0/0/0 · A dashboard zeros · A has no expenses
  ✓ PUT profile 5000/2000/1000 · expense ₹500 created · dashboard ₹500 / 1 transaction
  ✓ logout → 200 · replayed token → 401
  ✓ B: different id, 0/0/0, no expenses, A's expense GET/DELETE → 404
  ✓ A re-login: 5000/2000/1000 and ₹500 intact
  ✓ CORS preflight allowed for the Vercel origin · Access-Control-Allow-Origin present
  RESULT: ALL CHECKS PASSED
```

**Negative control** (proves the CORS check is real, not rubber-stamping):
`--origin https://evil.example.com` → `✗ preflight → 400`, `✗ allow-origin=None`, `RESULT: 2 FAILED`.

**Split topology in a real browser** (React build with `VITE_API_BASE_URL=http://127.0.0.1:8123`
served on `:8124`, API on `:8123`, SPA fallback server):

```
[1] A registers cross-origin → onboarding blank · welcome copy shown
[2] A adds ₹500 via /add (CORS POST) → dashboard shows ₹500, remaining ₹1,500
[3] B registers → onboarding blank, cannot see A's expense or income
[4] A re-login → ₹500 restored · settings inputs 2000 / 5000 / 1000 · 0 console/CORS errors
DB rows: A = 5000.0 / 2000.0 / 1000.0 with 1 expense · B = 0.0 / 0.0 / 0.0 with 0 expenses
RESULT: ALL CHECKS PASSED
```

Local regression after these changes: **20/20 UI**, **66/66 journey**, **15 pytest**, plus the earlier
**103/103 auth**, **57/57 standalone**, **21 API**.

---

## 8. After the first deploy — checklist

- [ ] `GET /api/health` returns `version 2.0.0`
- [ ] `scripts/smoke_prod.py <url>` → ALL CHECKS PASSED (add `--origin` for topology B)
- [ ] Register a fresh account in the browser: ₹0 / ₹0 / ₹0, 0 transactions, welcome copy visible
- [ ] Set ₹5,000 / ₹2,000 / ₹1,000 + one ₹500 expense → log out → log in → values still there
- [ ] Register a second account → still zeros, cannot see the first account's rows
- [ ] Delete the two smoke accounts automatically (the script does this unless `--keep`)
- [ ] Restart the service (Render → Manual Deploy → Restart) → accounts still exist (proves the disk)
- [ ] If topology B: no CORS errors in the browser console

## 9. Troubleshooting

| Symptom | Cause | Fix |
|---|---|---|
| `Failed to fetch` / CORS error in console | origin missing from `SMARTSPEND_ALLOWED_ORIGINS` | add the exact Vercel origin (https, no trailing slash), restart |
| Everything 404s under `/api` | `VITE_API_BASE_URL` empty in a split deploy | set it, then **rebuild** (not just redeploy) |
| Accounts vanish after deploy/restart | no persistent disk, or `SMARTSPEND_DB` not on it | add disk + `SMARTSPEND_DB=/var/data/smartspend.db` |
| `sqlite3.OperationalError: unable to open database file` | disk not mounted yet / wrong path | mount at `/var/data`; the app creates dirs on boot |
| 502 on Render right after deploy | slow first boot | health check retries; `--start-period` is 10 s in the Dockerfile |
| Login works locally, fails on Vercel | build used a localhost API URL | rebuild with the production `VITE_API_BASE_URL` |
