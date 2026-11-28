# SmartSpend AI — complete project folder

B.Tech CSE (AI/ML) mini-project · AI-powered expense tracking & savings assistant
Backend `v2.0.0` · **PostgreSQL (Supabase) in production, SQLite for local dev** · dark theme, black + orange

**Free architecture:** Vercel (frontend) + Render free web service (API) + Supabase free PostgreSQL.
No disk, no paid plan, no subscription. Everything is in this one folder.

---

## 1. Run it in 1 minute (server build — real accounts, real database)

```bash
cd SmartSpend-AI
./run.sh                     # → http://localhost:8000  (SQLite fallback, no setup)

# or against your Supabase PostgreSQL:
export DATABASE_URL="postgresql://postgres.<ref>:<pw>@aws-0-<region>.pooler.supabase.com:6543/postgres"
python3 scripts/migrate.py --status && ./run.sh
```

Windows: `pip install -r backend/requirements.txt` then
`python -m uvicorn app.main:app --app-dir backend --port 8000`.

Opens the API **and** the built React app on the same port. The React bundle is already built
(`backend/static/`), so no Node.js is needed to run it.

## 2. Run it with zero setup (single-file build — double-click)

Open **`standalone/smartspend-ai-standalone.html`** in any browser. No server, no npm, no internet.
Accounts and expenses live in that browser's `localStorage`; the sign-in footer shows
`build 2026-11-27-zerostart`.

## 3. Deploy it

| Target | How | File to read |
|---|---|---|
| **Supabase (free PostgreSQL)** | create project → copy pooler URI | `SUPABASE-SETUP.md` |
| **Render free (API)** | Push to GitHub → New + → Blueprint | `DEPLOY-SERVER.md` §2, `render.yaml` |
| Railway / Fly | `Dockerfile` + `railway.json` / `fly.toml` | `DEPLOY-SERVER.md` §4–5 |
| Vercel (static demo) | upload `deploy/index.html` | `deploy/DEPLOY-FIX.md` |
| Vercel frontend + Render API | `VITE_API_BASE_URL` env var, rebuild | `DEPLOY-SERVER.md` §3 |

Verify any deployment (30+ end-to-end checks, deletes its own test accounts):

```bash
python3 scripts/smoke_prod.py https://your-service.onrender.com \
        --origin https://smartspend-ai-orcin.vercel.app --expect-db postgres
```

Migration/report docs: **`SUPABASE-SETUP.md`** (database), **`DEPLOY-SERVER.md`** (hosting),
**`MIGRATION-REPORT.md`** (what changed, with test evidence).

---

## What's inside

```
SmartSpend-AI/
├── START-HERE.md              ← this file
├── README.md                  ← full documentation (12 sections: features, API, tests, limits)
├── MIGRATION-REPORT.md        ← SQLite → Supabase migration: files changed + test evidence
├── SUPABASE-SETUP.md          ← exact Supabase steps (free), SQL, verification
├── FIXES-v3.md                ← demo-data root cause + the fix + two-account evidence
├── FIXES-v2.md                ← multi-user auth/isolation rework report
├── DEPLOY-SERVER.md           ← Render / Railway / Fly / Vercel runbook + env vars
├── backend/
│   ├── app/                   main.py (all routes), security.py (scrypt + sessions),
│   │                          db.py (PostgreSQL + SQLite engines), analytics.py,
│   │                          ai_engine.py, seed.py (opt-in only)
│   ├── migrations/            001_init.sql — PostgreSQL schema (auto-applied, tracked)
│   ├── static/                built React app served by FastAPI
│   ├── tests/                 test_functional.py · test_ui_playwright.py (20) · test_no_demo_seed.py (7)
│   └── requirements.txt
├── frontend/                  React 18 + Vite + Tailwind source (node_modules excluded)
│   └── src/                   pages: Auth, Onboarding, Dashboard, Analytics, AllExpenses,
│                              AddExpense, Budget, Assistant, Settings · store: AppContext, AuthContext
├── tests/                     test_multiuser_api.py (21) · test_multiuser_playwright.py (66)
│                              test_auth_playwright.py (103) · test_standalone_playwright.py (57)
│                              test_two_accounts_standalone.py · verify_two_accounts.py
├── standalone/                the single-file build (also mirrored at deploy/index.html)
├── deploy/                    index.html · vercel.json · DEPLOY-FIX.md
├── screenshots/               UI + evidence screenshots
├── scripts/smoke_prod.py      post-deploy verifier
├── render.yaml · Dockerfile · railway.json · fly.toml · Procfile · run.sh · dev.sh
│   build_frontend.sh · .env.example · .dockerignore · .gitignore
```

---

## The guarantee this build makes

A **brand-new account is always ₹0 / ₹0 / ₹0, 0 transactions**, on any device, even in a browser that
previously ran the old demo build:

- registration inserts `monthly_income=0, monthly_budget=0, savings_target=0, onboarded=0` and **no**
  expense rows (`backend/app/main.py :: register`);
- the standalone build no longer imports the old `smartspend-ai-v1` bucket or any demo profile;
- demo data exists only behind explicit buttons (Onboarding "Demo data", "Load demo data", Settings,
  `POST /api/demo/load`);
- empty dashboard reads: *"Welcome to SmartSpend AI! Start by setting up your financial profile and
  adding your first expense."*;
- `backend/tests/test_no_demo_seed.py` fails the build if any of this regresses.

## Test status (27 Nov 2026)

| Suite | Result |
|---|---|
| `backend/` pytest (functional 8 + no-demo guards 7) | **15 passed** |
| `backend/tests/test_postgres_parity.py` (real PostgreSQL) | **14 passed** |
| `tests/test_multiuser_api.py` | **21 passed** |
| `tests/test_multiuser_playwright.py` (journey) | **66/66** |
| `backend/tests/test_ui_playwright.py` | **20/20** |
| `tests/test_auth_playwright.py` | **103/103** |
| `tests/test_standalone_playwright.py` | **57/57** |
| `tests/test_two_accounts_standalone.py` | all passed |
| `tests/verify_two_accounts.py` (server + raw DB rows) | all passed |
| `scripts/smoke_prod.py` (Render-like service + CORS) | all passed |

Playwright suites need `pip install playwright && playwright install chromium`, plus
`LD_LIBRARY_PATH` on some Linux images (see `README.md` §7).

## Features (all working, no dead buttons)

Dashboard with month navigation and 4 KPI cards · expense CRUD with search/filter/sort/pagination/CSV ·
analytics (category donut, weekly, monthly trend, weekday pattern, top expenses) · budget & savings plan ·
AI assistant (rule-based engine, labelled honestly; optional OpenAI key for phrasing) · settings
(profile, currency, password, delete account, data reset, theme) · responsive down to 390 px · dark
black/orange theme throughout.

## Honest limitations

- **No email verification**: `GET /api/meta` returns `auth.email_verification: false`; no SMTP gateway is
  wired up and no fake code is ever generated. Passwords are `scrypt$…` hashes, never plain text, and
  never leave the server.
- **The static single file has no database** — its accounts live in one browser. Real cross-device
  accounts need the server build (§1 or §3).
- **SQLite** is the database: perfect for a mini-project; a hosted Postgres would be the next step for
  concurrent production use.
