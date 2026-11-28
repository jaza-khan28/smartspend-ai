# SQLite → Supabase PostgreSQL migration · report

**Date:** 28 Nov 2026 · **Backend:** `v2.0.0` · **Engine:** PostgreSQL 18.7 (tested) / Supabase 15–17 (same SQL)
**Architecture:** Vercel (frontend, unchanged URL) + Render **free** web service + Supabase **free** PostgreSQL
**Cost:** ₹0 — no disk, no paid plan, no paid database, no subscription.

Nothing was rebuilt from scratch: the UI, layout, theme, animations, charts, AI assistant and every
feature are untouched. The data layer was swapped underneath them, and the app still runs on SQLite
locally so `pytest` needs no database.

---

## 1. What changed (files)

| File | Change |
|---|---|
| `backend/app/db.py` | **rewritten data layer**: picks PostgreSQL when `DATABASE_URL` is set, SQLite otherwise. Same `connection()` API, so no endpoint needed rewriting. `?` placeholders are translated to `%s` for psycopg 3; `INSERT … RETURNING id` works on both (SQLite clause stripped, `lastrowid` used); `executemany`/`executescript` abstracted; connection pool (`psycopg_pool`, optional); `apply_migrations()` runs `migrations/*.sql` once each and records them in `schema_migrations`; `assert_production_ready()` refuses to boot a hosted deployment without `DATABASE_URL`; `db_info()` + `redacted_url()` expose engine/version with the password masked |
| `backend/migrations/001_init.sql` | **new** — full PostgreSQL schema: `users`, `user_settings` (all money columns `DEFAULT 0`), `sessions`, `expenses` (FK `ON DELETE CASCADE`, indexes), ISO-timestamp defaults, unique index on `LOWER(email)`, and **RLS enabled with no policies** on all four tables |
| `backend/app/main.py` | expense insert uses `RETURNING id`; `/api/health` now reports `database{engine,durable,version,migrations}`; startup logs the masked target; pool closed on shutdown |
| `backend/requirements.txt` | **added** `psycopg[binary]>=3.1,<4` and `psycopg-pool>=3.2,<4` |
| `render.yaml` | **rewritten for free tier**: `plan: free`, **no `disk:` block**, no SQLite path, `DATABASE_URL` as a secret (`sync: false`), `SMARTSPEND_ALLOWED_ORIGINS` = your Vercel domain, `SMARTSPEND_REQUIRE_POSTGRES=1`, health check `/api/health` |
| `.env.example` | documents `DATABASE_URL` (pooler host/port, URL-encoding), CORS, sessions, optional OpenAI key, and the "no email verification" truth |
| `Dockerfile` | no local data volume / `SMARTSPEND_DB`; image is now stateless (`docker run -e DATABASE_URL=…`) |
| `fly.toml`, `railway.json` | volume mount removed (database is remote); same health check |
| `scripts/migrate.py` | **new** — apply/inspect migrations from your laptop (`--status`, `--sql` to paste into Supabase's SQL editor) |
| `scripts/import_sqlite_to_postgres.py` | **new** — copy an existing SQLite database into Supabase (keeps ids, hashes, timestamps; idempotent; resets the identity sequence) |
| `scripts/smoke_prod.py` | now verifies the database engine (`--expect-db postgres`), durability, applied migrations, and re-reads data in separate requests |
| `tests/verify_two_accounts.py` | dumps rows from PostgreSQL or SQLite automatically, so the two-account proof works on Supabase |
| `backend/tests/test_postgres_parity.py` | **new** — 14 real-Postgres tests (skipped unless `TEST_DATABASE_URL` is set) |
| `backend/tests/test_functional.py`, `test_no_demo_seed.py`, `tests/test_multiuser_api.py` | pinned to the SQLite path so a globally exported `DATABASE_URL` can never make them touch your live Supabase project |
| `tests/test_standalone_playwright.py` | one hardcoded demo amount replaced with a computed one (the demo dataset is generated relative to today's date) |
| `SUPABASE-SETUP.md`, `DEPLOY-SERVER.md` | **new / rewritten** — exact free-tier setup, env vars, verification, troubleshooting |
| `README.md`, `START-HERE.md` | document the new architecture, migration commands and test matrix |

**Not changed:** every file under `frontend/src` (no UI edit), `backend/app/analytics.py`,
`ai_engine.py`, `security.py`, `schemas.py`, `seed.py`, the offline standalone build,
`smartspend/standalone.html`, the Vercel URL and the design.

## 2. Data model on PostgreSQL

```sql
users(id TEXT PK, email, name, password_hash, created_at, updated_at,
      last_login_at, failed_attempts, locked_until)
  └─ UNIQUE INDEX idx_users_email_lower ON users (LOWER(email))

user_settings(user_id PK → users ON DELETE CASCADE,
      monthly_income DOUBLE PRECISION NOT NULL DEFAULT 0,
      monthly_budget DOUBLE PRECISION NOT NULL DEFAULT 0,
      savings_target DOUBLE PRECISION NOT NULL DEFAULT 0,
      currency TEXT DEFAULT 'INR', onboarded INTEGER DEFAULT 0, updated_at)

sessions(token_hash PK, user_id → users ON DELETE CASCADE, created_at,
      expires_at, last_seen_at, user_agent)

expenses(id BIGINT IDENTITY PK, user_id → users ON DELETE CASCADE, name,
      amount DOUBLE PRECISION CHECK (amount > 0), category, date, description,
      created_at, updated_at)
  └─ INDEX (user_id, date), (user_id, category), (user_id, created_at)

schema_migrations(version PK, applied_at)
```

Design decisions, stated honestly:
- **Timestamps stay ISO-8601 UTC text** (with database defaults that produce the same format) so ordering,
  comparisons and API output are byte-identical to the previous build. `TIMESTAMPTZ` would be the next
  step if you ever need timezone-aware SQL functions.
- **Amounts stay `DOUBLE PRECISION`** to keep the existing analytics maths unchanged. For real money you
  would move to `NUMERIC` + `Decimal`; that would touch every calculation in `analytics.py`, which is out
  of scope for this migration.
- **RLS is enabled with no policies**: the API connects as the `postgres` role (bypasses RLS); Supabase's
  public `anon` key can therefore read nothing over PostgREST.

## 3. Test evidence (all run in this session)

| # | Requirement | How it was tested | Result |
|---|---|---|---|
| 1 | New user registration | `POST /api/auth/register` on the Postgres server; rows read back with psql | **PASS** — 201, one `users` row, `user_settings` `0/0/0`, `onboarded=0`, **0** expense rows |
| 2 | Login with registered credentials | `POST /api/auth/login` (correct + wrong password) | **PASS** — 200 with the same `user.id`; wrong password 401 |
| 3 | Logout and login again | logout → replay old token → login again | **PASS** — replay 401, new token 200, same id |
| 4 | Two users, separate data | ACCOUNT A (₹5,000/₹2,000/₹1,000 + ₹500) then ACCOUNT B | **PASS** — B all zeros; A's expense GET/PUT/DELETE from B → **404**; A's rows unchanged |
| 5 | Add / edit / delete expenses | `test_expense_crud_and_totals` on Postgres | **PASS** — create 3 (₹600), edit one (₹700), delete one (₹520, 2 rows left) |
| 6 | Update income & budget | `PUT /api/profile` then re-read | **PASS** — 5000/2000/1000 returned and stored |
| 7 | Totals & savings maths | dashboard assertions | **PASS** — remaining ₹1,500, `budget_used_pct` 25/30, `actual_savings` 4,500 (income−spent), `under_budget` 1,500, savings progress capped at 100 % |
| 8 | AI on the caller's own data | two users, different categories, `/api/ai/insights` + `/api/ai/chat` | **PASS** — A's answers mention only Education, B's only Food; no cross-contamination |
| 9 | Persistence after backend restart | created account + expense, **stopped and restarted uvicorn**, reused the old token | **PASS** — profile 5000/2000/1000, ₹400 expense, 1 transaction, session still valid |
| 10 | Vercel ↔ Render API communication | CORS preflight + real `GET` with `Origin: https://smartspend-ai-orcin.vercel.app`; split-origin browser run earlier (React bundle built with `VITE_API_BASE_URL`) | **PASS** — preflight 200 with the origin echoed; 0 console/CORS errors |

Full suite status:

```
backend pytest (SQLite path)                 15 passed, 1 skipped
backend pytest (TEST_DATABASE_URL=postgres)  14 passed
tests/test_multiuser_api.py                  21 passed
tests/test_multiuser_playwright.py (journey) 66/66   ← run against PostgreSQL
backend/tests/test_ui_playwright.py          20/20   ← run against PostgreSQL
tests/test_auth_playwright.py               103/103  (offline standalone)
tests/test_standalone_playwright.py          57/57   (offline standalone)
scripts/smoke_prod.py --expect-db postgres   ALL CHECKS PASSED (incl. CORS)
tests/verify_two_accounts.py (Postgres rows) ALL CHECKS PASSED
```

Migration of existing data, end-to-end:

```
SQLite side : registered legacy.user…@gmail.com, 4200/1500/800, 3 expenses (₹220)
import      : scripts/import_sqlite_to_postgres.py → users 19, user_settings 19, sessions 21, expenses 150
Postgres    : LOGIN with the same email + password → OK (same user id)
              profile 4200/1500/800, spent ₹220, 3 transactions
RESULT      : existing account migrated intact
```

Free-tier guard:

```
$ RENDER=true uvicorn app.main:app --app-dir backend       # no DATABASE_URL
RuntimeError: DATABASE_URL is not set but this instance looks like a hosted deployment
(detected: RENDER). SQLite on an ephemeral filesystem loses every account on redeploy/restart…
```
That is intentional: it is impossible to silently deploy ephemeral storage.

## 4. How to run it

```bash
# local, no database needed (SQLite dev fallback)
./run.sh

# local, against your Supabase database
export DATABASE_URL="postgresql://postgres.<ref>:<pw>@aws-0-<region>.pooler.supabase.com:6543/postgres"
python3 scripts/migrate.py --status     # verify connectivity + schema
./run.sh                                # logs: database engine=postgres target=…:***@…

# tests
cd backend && python3 -m pytest -q                                   # offline (SQLite)
TEST_DATABASE_URL="$DATABASE_URL" python3 -m pytest tests/test_postgres_parity.py -q

# deployed
python3 scripts/smoke_prod.py https://<service>.onrender.com \
        --origin https://smartspend-ai-orcin.vercel.app --expect-db postgres
```

## 5. What is still not implemented (unchanged, honest)

- **Email verification**: `/api/meta` returns `auth.email_verification: false`. No SMTP gateway is wired up
  and no fake code is generated. Passwords are `scrypt$…` hashes server-side.
- **The offline single-file build** (`standalone.html`) still uses `localStorage` — it is the
  no-server demo. The Supabase build is the FastAPI app.
- **Free-tier realities**: Render free sleeps after 15 min idle (~30–50 s cold start) and Supabase free
  pauses a project after 7 idle days. Both are documented with fixes in `DEPLOY-SERVER.md` §2 and
  `SUPABASE-SETUP.md`.
- **SQLite is still present as a development fallback** (`SMARTSPEND_DB`). It is inert in production: the
  production guard refuses to boot on a hosted platform without `DATABASE_URL`.
