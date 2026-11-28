# SmartSpend AI v2 — what was broken and what changed

Short engineering report for the multi-user fix (full detail: `README.md` §12).

## Root causes

| # | Symptom you reported | Actual cause in the old code |
|---|---|---|
| 1 | "I register, I get into the dashboard, but signing in later says no account exists" | There was **no account system at all**. The FastAPI build had a single `profile` row (`id = 1`) and one shared `expenses` table — no `users`, no passwords, no sessions. The deployed static single-file build kept accounts in `localStorage`, so a different browser / cache / deploy had nothing to authenticate against. |
| 2 | Dashboard shows ₹25,000 income / ₹22,000 budget / ₹10,000 savings for a *new* user | Those values were seeded into the singleton `profile` row on first boot and served to every visitor as if they were theirs. |
| 3 | Saving financial details does not stick / old values reappear | `PUT /api/profile` updated that same singleton row, and every page load re-read the seeded defaults. There was no per-user record and no reload after save. |
| 4 | Users could see each other's data | `expenses` had no owner column and no endpoint checked who was calling. |
| 5 | AI gave advice based on the wrong numbers | The engine was built from the global profile, not the signed-in user. |

## Changes

**Database (`backend/app/db.py`)**
`users` (unique case-insensitive email, scrypt hash, lockout counters) · `user_settings` (one row per
user, defaults **0/0/0**, `onboarded` flag) · `sessions` (SHA-256 fingerprint + expiry) ·
`expenses` (`user_id` FK, `ON DELETE CASCADE`, indexes on `user_id+date` / `user_id+category`).
The old tables are renamed `legacy_profile` / `legacy_expenses` and kept — nothing is deleted or
silently adopted.

**Auth (`backend/app/security.py`, `backend/app/main.py`)**
`POST /auth/register`, `/auth/login`, `/auth/logout`, `GET /auth/session`, `POST /auth/password`,
`DELETE /auth/account`. scrypt (N=16384, r=8, p=1, 16-byte salt) — never plain text. Opaque random
session tokens, hashed at rest, 30-day expiry, revoked instantly on logout. 409 duplicate email,
404 unknown email, 401 wrong password (with attempts left), 429 after 5 failures.
`require_user` guards **every** data route; ownership is part of every lookup
(`WHERE id = ? AND user_id = ?`), so a foreign id returns 404.

**Frontend**
New `pages/Auth.jsx` (sign in / create account, validation, honest "email verification not
configured" notice), `pages/Onboarding.jsx` (step 3 of 3 — your income / budget / savings goal,
optional demo data**, default empty**), `store/AuthContext.jsx`, token-aware `lib/api.js`,
account chip with sign-out in the sidebar, Account & security card in Settings (user id, change
password, delete account), a "set up your financial profile" banner on the dashboard while the
budget is 0, and CSV export through the authenticated client. Design, palette, layout, charts,
animations and all existing pages are unchanged.

**Calculations** (`analytics.build_summary`) — total expenses, remaining budget, utilisation,
actual savings = **income − expenses**, savings goal progress, average daily spend, category split.
All zero-safe (no division by zero when budget/income/target are 0), all derived from stored rows.

**AI** — `engine_for(user)` re-reads that user's settings + rows on every request; insights, daily
plan and chat answers therefore always quote the latest saved numbers. Fixed a savings-plan bug that
could suggest cutting more than 100 % of a category.

## Email verification

Not implemented, and not faked: `GET /api/meta` reports `auth.email_verification: false`, the
sign-up screen says so in plain words, and no code is ever displayed or claimed to be sent. To make
it real, add SMTP credentials (`.env.example`) and send a token from `register()`.

## Deployment

**Vercel alone cannot host this backend** — its functions have no writable disk, so a SQLite file
would be lost on every deploy/cold start. Two working options:

* **A (recommended, one URL):** deploy the whole project to Render/Railway/Fly. `render.yaml` is
  included: it builds the React app into `backend/static`, starts
  `uvicorn app.main:app --host 0.0.0.0 --port $PORT --app-dir backend`, mounts a 1 GB disk at
  
> **SUPERSEDED (28 Nov 2026):** the project now runs on free hosting — Supabase PostgreSQL + a
> Render **free** service with **no disk**. See `MIGRATION-REPORT.md`, `SUPABASE-SETUP.md` and
> `DEPLOY-SERVER.md`. The text below is kept as the historical record of that round.

`/var/data` and sets `SMARTSPEND_DB=/var/data/smartspend.db`. `Procfile` included for Railway.
* **B (Vercel frontend + Render API):** deploy `frontend/` to Vercel with
  `VITE_API_BASE_URL=https://your-api.onrender.com` (and `frontend/vercel.json` is ready), then set
  `SMARTSPEND_ALLOWED_ORIGINS=https://your-app.vercel.app` on the backend. This split was tested
  locally (Vite build on :8099 → API on :8000) and works end to end.

Environment variables: `SMARTSPEND_DB`, `SMARTSPEND_SESSION_HOURS` (720), 
`SMARTSPEND_ALLOWED_ORIGINS` (`*`), `VITE_API_BASE_URL` (build-time), optional
`OPENAI_API_KEY`/`SMARTSPEND_LLM_MODEL`. No auth secrets are required — hashing happens server-side.

## Test results (all run against the real server + SQLite)

| Suite | Result |
|---|---|
| `tests/test_multiuser_api.py` (pytest, 21 tests) | **21 passed** |
| `backend/tests/test_functional.py` (pytest, 8 tests) | **8 passed** |
| `tests/test_multiuser_playwright.py` (browser, 6 scenarios) | **66/66 checks, 0 console errors** |
| `backend/tests/test_ui_playwright.py` (browser regression) | **20/20** |
| offline single-file build (`tests/test_standalone_playwright.py`, `test_auth_playwright.py`) | **57/57**, **103/103** |

Scenario-by-scenario (from `test_multiuser_playwright.py`):

1. **New user registration** — account row created with a `usr_…` id, financials `0/0/0`,
   0 expenses, dashboard shows the "set up your profile" prompt, no demo values, duplicate email
   rejected. ✅
2. **Financial profile update** — 5000 / 2000 / 1000 saved, success toast, identical values on
   dashboard + budget page, unchanged after a full reload. ✅
3. **Expense management** — Food 150 + Travel 100 + Shopping 500 = ₹750; delete Travel → ₹650
   (API, dashboard, charts and after reload). ✅
4. **Logout and login** — old token rejected with 401 by the server, same email (typed in a
   different case) + password signs in, settings and expenses intact, user id unchanged. ✅
5. **Multiple accounts** — second account has its own id, numbers and expenses; its token gets 404
   on the first user's expense (read, update and delete) and the record survives; first user's data
   is intact afterwards. ✅
6. **AI assistant** — answers quote the user's own ₹1,350 remaining from ₹2,000; after changing the
   budget to ₹800 the next answer says ₹800 / ₹150 left; the second user's assistant reports only
   their own ₹2,000 and never mentions the first user's categories. ✅
