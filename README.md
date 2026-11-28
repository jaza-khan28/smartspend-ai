# SmartSpend AI — Your Personal Finance & Smart Savings Assistant

> **Track Smarter. Spend Better. Save More.**

A complete, working **AI-powered personal expense tracker** built as a B.Tech CSE (AI/ML) mini-project.
It is not a UI prototype: every expense is stored in SQLite, every number on screen is calculated
from those rows, and the AI assistant answers questions using your *actual* records.

| | |
|---|---|
| **Frontend** | React 18 + Vite + Tailwind CSS + Recharts + Lucide icons |
| **Backend** | FastAPI (Python 3.10+) with Pydantic validation |
| **Database** | SQLite — `users`, `user_settings`, `sessions`, `expenses` (every row owned by a user id) |
| **Auth** | Email + password (scrypt hashing) with server-side bearer-token sessions |
| **AI** | Built-in rule-based financial engine + optional LLM adapter, always scoped to one user |
| **Theme** | Premium dark fintech UI (deep black + vibrant orange), light mode included |

> **v2 (multi-user).** Accounts are real: register once, sign in any time, and your expenses,
> budget and savings goal are stored against your own user id in SQLite — enforced by the API, not
> by the UI. See **[§12](#12-multi-user-accounts-sessions-and-data-isolation-v2)** for the
> architecture, the schema and the deployment steps.

---

## 1. Quick start

```bash
# single command: installs deps, builds the React app if needed, starts the server
cd smartspend
./run.sh                     # → http://localhost:8000   (docs at /docs)
```

Or manually:

```bash
# backend
cd smartspend/backend
pip install -r requirements.txt
python -m uvicorn app.main:app --port 8000      # serves API *and* the built frontend

# frontend (only needed after changing React code)
cd smartspend
./build_frontend.sh     # npm install + vite build → copies bundle to backend/static
```

Development with hot reload:

```bash
cd smartspend && ./dev.sh      # API on :8000 (auto-reload) + Vite on :5173
```

**First run:** the bundled `backend/smartspend.db` already contains a 3-month demo dataset, so the
dashboard is populated the moment you open it (Settings → *Clear all expenses* starts you fresh).
If the database is missing, it is created automatically and  Click **“Load demo data”** (sidebar, dashboard
or Settings) to insert ~135 realistic transactions across 3 months, or start adding your own.

---

## 2. Screenshots

| Page | Preview |
|---|---|
| Dashboard | `screenshots/dashboard.png`, `screenshots/dashboard-lower.png` |
| All Expenses | `screenshots/expenses.png` |
| Analytics | `screenshots/analytics.png` |
| AI Assistant (chat) | `screenshots/assistant.png`, `screenshots/assistant-chat.png` |
| Budget & Savings | `screenshots/budget.png` |
| Profile / Settings | `screenshots/settings.png` |
| Light theme | `screenshots/light-dashboard.png` |
| Tablet (820 px) | `screenshots/tablet-dashboard.png` |
| Mobile (390 px) | `screenshots/mobile-dashboard.png`, `screenshots/mobile-expenses.png`, `screenshots/mobile-assistant.png`, `screenshots/mobile-add.png`, `screenshots/mobile-menu.png` |

---

## 3. What actually works

### Dashboard
* Total money spent, monthly budget, remaining budget (auto-computed), total transactions.
* Recent expenses list, category doughnut chart, weekly bar chart.
* AI financial insights generated from the stored rows.
* **Everything recalculates after every add / edit / delete** (single `/api/dashboard` call).

### Expense management (full CRUD)
* Add expense: name, amount (₹), category, date, optional description, with validation
  (no negative/zero amounts, no future dates, no blank names).
* All Expenses: search (name, category, description, date), category filter chips, period filter
  (all / this month / this week / last 30 days), sorting (date, amount, name), pagination, CSV export.
* Edit any record in a modal, delete with a confirmation dialog.
* Automatic totals: overall, per category, daily, monthly, remaining budget, transaction count.

### AI Smart Financial Assistant (`/assistant`)
* **Smart spending analysis** — top category, rising categories vs last month, unusually large
  single transactions, costliest weekday, budget-pace detection.
* **Personalised savings suggestions** — e.g. *“You spent ₹5,745 on Shopping… a 15% cut saves ₹862.”*
* **Daily budget planner** — asks/accepts a monthly budget, computes remaining ÷ remaining days,
  per-day category caps, and how much is left for *today*.
* **Monthly spending summary** — total, top category, average daily spend, budget utilisation,
  month-end projection.
* **Chatbot** answering real questions from stored data (see §5).
* Every reply carries a visible badge: **`RULE-BASED`** or **`LLM`** — the app never pretends a
  rule-based answer came from a language model.

### Budget & Savings
* Edit budget / savings target / income, see budget pace (spend % vs month elapsed %).
* Savings-progress ring, gap-to-goal, suggested daily limit, per-category daily caps.
* “What-if” simulator: slide a cut on your biggest category and see the new month-end projection.

### Profile / Settings
* Name, monthly income (optional), monthly budget, savings target, currency (INR default).
* Light/dark theme switch, demo-data loader, CSV export, clear-all-data, AI engine disclosure.

### Extras
Weekly/monthly filters · CSV download · savings progress · empty states everywhere ·
toast confirmations · input validation · demo data · responsive from 390 px to 1440 px+ ·
smooth card/entrance animations · honest AI labelling.

---

## 4. Project structure

```
smartspend/
├── run.sh · dev.sh · .env.example          # run scripts / optional LLM config
├── backend/
│   ├── app/
│   │   ├── main.py        # FastAPI app: routes + static hosting of the SPA
│   │   ├── db.py          # SQLite schema (profile, expenses), connection helper
│   │   ├── schemas.py     # Pydantic models = validation layer
│   │   ├── analytics.py   # all aggregations (budget, daily series, category splits…)
│   │   ├── ai_engine.py   # RuleBasedEngine + optional LLMProvider
│   │   └── seed.py        # demo data generator
│   ├── tests/
│   │   ├── test_functional.py     # 8 pytest API tests (the brief's checklist)
│   │   └── test_ui_playwright.py  # 20 end-to-end browser checks
│   ├── static/            # built React bundle (served by FastAPI)
│   ├── requirements.txt
│   └── smartspend.db      # created on first run
└── frontend/
    ├── src/
    │   ├── pages/         # Dashboard, AddExpense, AllExpenses, Analytics, Assistant, Budget, Settings
    │   ├── components/    # layout, charts, expense form, AI insight cards, UI primitives
    │   ├── store/AppContext.jsx   # single data store, refresh after every mutation
    │   ├── lib/api.js     # typed-ish API client (all calls go to /api)
    │   └── lib/format.js  # ₹ formatting, category colours/icons
    └── tailwind.config.js # design tokens (dark + light themes)
```

**Data model**

```sql
profile(id=1, name, monthly_income, monthly_budget, savings_target, currency, timestamps)
expenses(id, name, amount, category, date, description, created_at, updated_at)
```

Categories: Food · Travel · Shopping · Education · Entertainment · Healthcare · Bills & Utilities · Others.

---

## 5. The AI layer (honest description)

`backend/app/ai_engine.py` contains two clearly separated parts:

**1. `RuleBasedEngine` — active by default.**
A deterministic financial-analysis engine that runs over the same aggregates as the charts
(`analytics.build_summary`), so the assistant can never contradict the dashboard.
It performs intent detection on your message (keyword + regex scoring) and then computes the answer
from your data. Example intents → answers produced from the DB:

| You ask | Engine intent | What it does |
|---|---|---|
| “Where am I spending the most?” | `top_category` | Sums per category, ranks, compares with last month |
| “How much did I spend this month?” | `total_spent` | Month total + transaction count + MoM change |
| “What is my average daily spending?” | `avg_daily` | Total ÷ elapsed days, month-end projection |
| “Which category should I reduce?” | `reduce_category` | Ranks flexible categories, computes 15% cut savings |
| “How can I save ₹1,000 next month?” | `save_plan` | Parses the target amount, splits the cut across categories |
| “How much can I spend today?” | `daily_limit` | Remaining ÷ days left, minus what you already spent today |
| “Am I following my monthly budget?” | `budget_status` | Spend % vs elapsed %, over/under verdict |
| “Compare with last month” | `compare` | Per-category deltas, increasing/decreasing lists |

Insight cards (`/api/ai/insights`) are also rule-generated: budget pace, over-budget alerts,
top-category cut suggestions, fastest-rising category, outlier transaction, month-end projection,
savings-goal progress and costliest weekday.

**2. `LLMProvider` — optional, off unless configured.**
If `OPENAI_API_KEY` (or `SMARTSPEND_LLM_API_KEY`) is set on the server, the engine sends the same
factual JSON context plus your question to an OpenAI-compatible endpoint and returns the model’s
wording with `source: "llm"`. On any error it silently falls back to the rule-based answer.
The key lives only in the backend environment — the frontend never sees it.

> **For the viva:** “The system is a hybrid. The financial reasoning is deterministic and auditable —
> it reads my SQLite records and computes insights. The natural-language layer is swappable: with an
> LLM key configured the same context is phrased by a model, and the UI shows which engine answered.”

---

## 6. API reference

Everything under `/api` except `health`, `meta`, `auth/register` and `auth/login` requires
`Authorization: Bearer <session token>` and returns `401` without it. All data is scoped to that token's user.

| Method | Endpoint | Purpose |
|---|---|---|
| POST | `/api/auth/register` | `{name, email, password, currency}` → `{token, expires_at, user, profile}` |
| POST | `/api/auth/login` | `{email, password}` → session (404 unknown email, 401 bad password, 429 lockout) |
| POST | `/api/auth/logout` | delete the current session (the token stops working immediately) |
| GET | `/api/auth/session` | current user + profile (used to restore the session after a refresh) |
| POST | `/api/auth/password` | change password (requires the current one) |
| DELETE | `/api/auth/account` | delete the account, its settings, sessions and expenses |
| GET | `/api/health`, `/api/meta` | health, categories, active AI engine, auth capabilities |
| GET/PUT | `/api/profile` | read / update name, income, budget, savings target, currency (one row per user) |
| GET | `/api/expenses` | this user's rows with `search`, `category`, `month`, `period`, `sort_by`, `order` |
| POST | `/api/expenses` | create (validated) |
| GET/PUT/DELETE | `/api/expenses/{id}` | read / update / delete one record |
| DELETE | `/api/expenses` | delete all |
| GET | `/api/expenses/export/csv` | CSV download (Excel-friendly BOM) |
| GET | `/api/dashboard` | every dashboard number + charts + insights + recent rows |
| GET | `/api/analytics` | analytics page aggregates |
| GET | `/api/months` | months that contain data (month selector) |
| GET | `/api/ai/insights` | rule-based insight cards |
| GET | `/api/ai/summary` | readable monthly summary |
| GET | `/api/ai/daily-plan?monthly_budget=` | daily budget planner |
| POST | `/api/ai/chat` | `{message}` → `{answer, intent, source, suggestions, data}` |
| POST | `/api/demo/load?months=3&replace=true` | insert demo dataset **for this user** (opt-in) |
| POST | `/api/data/reset` | delete all expenses |

Interactive docs: **http://localhost:8000/docs**

---

## 7. Testing

### API tests (pytest)

```bash
cd backend && python -m pytest -q
# 8 passed
```

They follow the brief's checklist exactly: add Food ₹150 + Travel ₹100 + Shopping ₹500 → total ₹750,
category analytics correct, delete Travel → ₹650, budget change updates remaining, AI answers contain
the real figures, invalid rows rejected (422), CSV export, persistence across clients, demo + reset.

### End-to-end browser tests (Playwright)

```bash
cd backend
python -m pip install playwright && python -m playwright install chromium
python tests/test_ui_playwright.py      # server must be running on :8000
# ===== 20 passed, 0 failed =====
```

These drive the real UI: filling the add-expense form, verifying the dashboard shows ₹750, editing an
amount (→ ₹770), deleting with the confirmation dialog (→ ₹650), searching, chatting with the
assistant, saving a new budget in Settings (remaining → ₹4,350), reloading to prove persistence,
toggling the theme, checking empty states and the mobile drawer at 390 px.

### Manual demo script (5 minutes, for the viva)

1. Dashboard with demo data → point out totals, doughnut, weekly bars, insight cards.
2. Add Expense → Food ₹150 → toast appears, dashboard total changes instantly.
3. All Expenses → search “food”, filter by category, sort by amount, edit an amount, delete one.
4. Ask the assistant *“Where am I spending the most?”* then *“How can I save ₹1,000 next month?”*
5. Budget & Savings → change budget → remaining + daily limit + insights all update.
6. Refresh the page → records are still there (SQLite).
7. Settings → export CSV, toggle light mode, show mobile view.

---

## 8. Design

* Palette: deep black `#0B0B0D`, charcoal `#151518`, graphite `#202024`, accent orange `#FF8C32`,
  with amber / gold / coral / cyan / electric-blue reserved for data visualisation and status.
* Typography: Inter/system stack, tabular numerals for money.
* Cards: rounded 16–20 px, hairline borders, layered shadows, hover lift + orange glow.
* Motion: entrance stagger, count-up KPI numbers, animated rings/progress bars, typing dots in chat,
  slide-in toasts, sheen sweep on primary buttons — all disabled under `prefers-reduced-motion`.
* Responsive: collapsible sidebar + drawer under 1024 px, stacked cards, mobile card list for
  expenses instead of the table, no horizontal overflow at 390 px.

---

## 9. Limitations & future scope

* **Email verification is not configured.** Accounts are active immediately (no SMTP gateway), and
  the UI/API say so instead of showing a fake code. Password reset therefore relies on the user
  knowing their password — there is currently no "forgot password" flow on the server build (the
  offline single-file build implements one with a local code).
* **Sessions, not JWT.** Sessions are opaque random tokens stored (hashed) in SQLite, which makes
  logout instant and revocation trivial. Multi-instance deployments would need a shared database or
  sticky sessions instead of SQLite on a single disk.
* **Rule-based NLP.** Intent detection is keyword-based; unusual phrasings fall back to a helpful
  generic answer. Configure an LLM key to handle arbitrary language.
* **Currency.** INR is the default and the UI symbol follows the profile setting; conversions between
  currencies are not calculated (amounts are stored as plain numbers).
* Possible extensions: recurring expenses, receipt upload, savings goals with deadlines, monthly PDF
  reports, refresh-token rotation, real email verification / password reset over SMTP, and a
  Postgres switch (`DATABASE_URL`) for horizontal scaling.

---

*Built with FastAPI · React · Tailwind CSS · SQLite · Recharts · Lucide — every figure on screen comes from the database.*

---

## 10. Single-file standalone build (no server, no build step)

`standalone.html` (also shipped as `smartspend-ai-standalone.html` in the workspace root) is the
**entire application in one portable HTML file** — double-click it and it runs.

* **Zero dependencies:** no CDN, no fonts, no build step, no Python/npm. All CSS is inlined, all 60
  Lucide icons are inlined as SVG paths, and every chart (donut, bar, area, ring, h-bar) is hand-built
  from SVG/CSS gradients.
* **Same features:** 7 pages (Dashboard, Add Expense, All Expenses, Analytics, AI Assistant,
  Budget & Savings, Profile / Settings), full expense CRUD with search + category + period + sort,
  CSV export, validation, confirmations, toasts, light/dark theme, month switching, demo data.
* **Real persistence:** records are saved to `localStorage` under the key `smartspend-ai-v1` and
  reloaded on every visit, so all totals, charts and AI answers are recomputed from stored data.
* **Same honest AI layer:** the rule-based engine (20 intents) runs in the browser, every reply is
  tagged `RULE-BASED`, and no numbers are invented.
* **Routing:** hash router — `#/dashboard`, `#/add`, `#/expenses`, `#/analytics`, `#/assistant`,
  `#/budget`, `#/settings`.
* **First run:** seeds a demo profile (Aarav Sharma, ₹25,000 income, ₹22,000 budget, ₹4,000 savings
  target, INR) plus 135 demo expenses across 3 months, so every screen is populated immediately.
  *Settings → Clear all expenses* wipes them; *Load demo data* restores them.
* **Verified** with `tests/test_standalone_playwright.py` over `file://` — 57/57 checks, zero console
  errors (all 7 routes, the ₹150+₹100+₹500 anchor, delete of a ₹650 Travel expense, budget change →
  remaining recalculation, reload persistence, CSV, theme persistence, mobile drawer at 390 px).
* Storage is per-browser. Private/incognito windows and cross-origin iframes may block
  `localStorage`; the app detects that, falls back to in-memory state and shows a warning toast.

---

## 11. Offline build: accounts, sign-up and one-time codes (single-file copy)

The standalone build is now gated behind a real account: nothing in the tracker is visible until you
sign in. Each account gets its own bucket of expenses, budget and profile, so two people sharing a
laptop never see each other's data.

### Flow

1. **Sign up** — full name, email and/or 10-digit mobile, a password (8+ chars, letters + numbers),
   confirmation, and which contact should receive the one-time code.
2. **Verify** — a 6-digit code is generated, hashed and checked on the next screen (6 boxes, paste
   supported, resend with a 30-second cooldown).
3. **Set up your numbers (step 3 of 3)** — a brand-new account opens an empty workspace and asks for
   **your own** monthly budget, monthly income and savings target (plus currency). A live line shows
   the resulting daily allowance. Demo data is a *choice* on this screen, never a default.
4. **Dashboard** — the account is created, a session is stored, and the tracker holds exactly what you
   entered: your budget, zero expenses, and a three-step "let's get your tracker going" checklist.
5. **Sign in** — email *or* mobile number + password. `Keep me signed in` = 30 days, otherwise 12 hours.
6. **Forgot password** — enter the registered contact, receive a code, set a new password.
7. **Profile / Settings → Account & security** — change password, sign out, or delete the account
   (deleting removes the account *and* its data bucket).

### Nothing is pre-filled for a new user

| Screen | What a new account sees |
|---|---|
| Budget / savings target | **Empty until the user types them** — `state.profile.budget` is `0` and the setup step refuses to continue without a positive budget. |
| Expenses | **0 records.** No sample rows, no seeded history: every total, chart, donut and AI answer starts at zero and is computed from records the user enters. |
| Demo data | Opt-in only — the `Demo data` chip on the setup screen, `Load demo data` in Settings, or the first-run checklist. One click, clearly labelled, reversible via *Clear demo data*. |
| Profile name | Taken from the name typed at sign-up (editable in Settings). |

### Signing in again always works

Two failure modes were reported and fixed:

1. **Reloading at the OTP step lost the registration.** The pending sign-up now lives in
   `smartspend-auth-v1.pending` (`{draft, hashed code, expiry}`), so a refresh or a closed tab resumes
   the verification screen with a note instead of silently discarding the account. If the user closes
   the tab *after* verifying but before finishing setup, the account is kept with `onboarded: false`
   and the setup step reopens on the next sign-in.
2. **A tab that was already open before the sign-up said "not registered".** The account list was
   cached in memory. `Auth.login()` now re-reads storage before every lookup, and the signed-in user
   is resolved by id (`currentId`) instead of holding an object reference, so a reloaded store can
   never leave a stale copy behind.

Login errors are now specific and actionable instead of a flat "not registered": *no accounts saved in
this browser yet*, *no account matches "…" — saved on this device: `a****a@example.com`* (masked, at
most three hints), *incorrect password — N attempts left*, *locked for 60 s*. If the browser blocks
storage (e.g. a sandboxed preview iframe), a warning banner explains that accounts live in memory only
and will not survive a reload.

### What is actually enforced

| Concern | Implementation |
|---|---|
| Password storage | PBKDF2-SHA-256, **150,000 rounds**, 16-byte random salt per account, Web Crypto. Never stored or logged in plain text. |
| One-time code | 6 digits from `crypto.getRandomValues`, stored **only as a salted SHA-256 hash**, 5-minute expiry, 5 attempts, 30-second resend cooldown, expiry and attempt errors surfaced in the UI. |
| Brute force | 5 wrong passwords locks the account for 60 seconds; every failure is counted per account. |
| Session | Random 24-byte token + expiry timestamp; validated on every load; a watchdog signs you out when it lapses. |
| Data isolation | `smartspend-auth-v1` (accounts + session) and one `smartspend-ai-v1:u:<id>` bucket per account. Sign out wipes the in-memory state, so the next user cannot read it from the console or the DOM. |
| Upgrade path | A device that used the pre-login build keeps its records — they are adopted by the first account created and the old key is deleted. |

### The honest limitation (also labelled on screen)

Delivery of a real SMS or email needs a server holding a gateway key — and **no API key may live in
front-end code**. So in this build the code is generated, hashed, expired and attempt-limited for
real, but instead of travelling over a network it is displayed in a clearly marked
**“Demo delivery”** panel on the verification screen. Everything else about the challenge is genuine.

To make delivery real, deploy the FastAPI build from §1 and add two endpoints:

```python
# POST /api/auth/otp   { identifier }  -> generate + hash a code, store it with expiry,
#                                        send it via SMTP / MSG91 / Twilio (keys stay server-side)
# POST /api/auth/verify { identifier, code } -> compare the hash, clear it, return a JWT
```

The front-end calls in `Auth.sendOtp()` / `Auth.verifyOtp()` are already isolated in one place, so
only those two functions change; hashing, expiry, attempt limits, lockout, sessions and per-account
data isolation stay exactly as they are.

### Tests

`tests/test_auth_playwright.py` — **103 checks** over `file://`: gate before login, every validation
path, OTP wrong/expired/resend/attempts, hashed-password and no-plaintext-in-storage assertions,
first-run setup (empty by default, budget required, own figures stored, zero expenses, checklist),
**reload in the middle of the OTP step**, **sign-in from a tab opened before the sign-up**, masked
"unknown account" hints, opt-in demo data, session persistence and expiry, lockout, second-account
isolation, change password, forgot/reset, delete account, and mobile/tablet layouts.
Run it together with `tests/test_standalone_playwright.py` (57 checks) for the full app regression —
**103/103 + 57/57, zero console or page errors**.

---

## 12. Database: PostgreSQL (Supabase) + free hosting

The API runs on **PostgreSQL** in production and on **SQLite only for local development/tests**.
Everything is selected by one variable:

| `DATABASE_URL` | Engine | Used for |
|---|---|---|
| set (Supabase pooler URI) | PostgreSQL (psycopg 3) | Render free service, any Docker host |
| empty | SQLite file (`SMARTSPEND_DB`) | `./run.sh`, `pytest`, offline work |

```bash
# Supabase (free 500 MB): Project → Settings → Database → Connection string → URI (pooler, port 6543)
export DATABASE_URL="postgresql://postgres.<ref>:<pw>@aws-0-<region>.pooler.supabase.com:6543/postgres"
python3 scripts/migrate.py --status     # connection + schema check
./run.sh                                # logs: database engine=postgres target=…:***@…
curl -s localhost:8000/api/health | python3 -m json.tool   # "database": {"engine": "postgres", …}
```

- **Schema/migrations**: `backend/migrations/*.sql`, applied automatically on boot and tracked in
  `schema_migrations`. Manual: `python3 scripts/migrate.py` (or `--sql` to paste into Supabase).
- **Existing data**: `python3 scripts/import_sqlite_to_postgres.py --sqlite backend/smartspend.db
  --database-url "$DATABASE_URL"` — keeps ids, hashes and timestamps; accounts keep their passwords.
- **Production safety**: `SMARTSPEND_REQUIRE_POSTGRES=1` (already in `render.yaml`) plus auto-detection of
  Render/Fly/Railway makes the app **refuse to boot without `DATABASE_URL`**, so ephemeral SQLite can never
  silently lose accounts in production.
- **Tests**: `pytest` runs offline on SQLite; the real-Postgres suite is
  `TEST_DATABASE_URL=… pytest backend/tests/test_postgres_parity.py` (14 tests).

Setup runbook: **`SUPABASE-SETUP.md`** · deployment runbook: **`DEPLOY-SERVER.md`** ·
migration report + evidence: **`MIGRATION-REPORT.md`**.

## 12a. Deploying with a real database (Render / Railway / Fly)

See **`DEPLOY-SERVER.md`** for the full runbook: `render.yaml` blueprint (**free** instance, **no disk**,
PostgreSQL on Supabase), `Dockerfile` for Railway/Fly, env-var table, CORS setup for a Vercel frontend,
and `scripts/smoke_prod.py` — a 30+ check end-to-end verifier you run against the live URL:

```bash
python3 scripts/smoke_prod.py https://<service>.onrender.com \
        --origin https://smartspend-ai-orcin.vercel.app
```

The static single-file build (`deploy/index.html`) has **no** database by design; accounts there live in
one browser's `localStorage`. Use this server deployment when data must be per-account on the server.

## 12. Zero-start guarantee (v2 · build 2026-11-27-zerostart)

A brand-new account is **always** 0 / 0 / 0 with 0 transactions — in both builds, on any device,
including a browser that previously ran the old demo build.

- registration writes `monthly_income=0, monthly_budget=0, savings_target=0, onboarded=0` and **no**
  expense rows (`backend/app/main.py`, `register()`);
- the standalone build no longer copies the pre-login `smartspend-ai-v1` bucket into an account, and its
  `DEFAULT_PROFILE` carries no money values;
- demo data exists only behind explicit buttons (`Onboarding → Demo data`, empty-dashboard
  “Load demo data”, `Settings`, `POST /api/demo/load`);
- the empty dashboard shows: *“Welcome to SmartSpend AI! Start by setting up your financial profile
  and adding your first expense.”*;
- a deployed build can be identified two ways: the sign-in footer line `build 2026-11-27-zerostart`, or
  `window.SMARTSPEND_BUILD` in the console.

Guarded by `backend/tests/test_no_demo_seed.py` (7 tests: DB rows on register, isolation, demo opt-in,
and a static audit that fails if any demo profile literal or legacy-adoption code returns).

Verification scripts: `tests/verify_two_accounts.py` (server, prints raw DB rows) and
`tests/test_two_accounts_standalone.py` (standalone, with a polluted legacy bucket planted).
Full write-up: **`FIXES-v3.md`**.

## 12. Multi-user accounts, sessions and data isolation (v2)

The first build was single-user: one `profile` row and one shared `expenses` table, filled with
defaults (₹22,000 budget, ₹4,000 target, ₹25,000 income). That is why a new visitor saw "someone
else's" financial data, why logging in again could not work (there was no account at all), and why
two browsers could never hold separate data. v2 replaces that with a real account system.

### 12.1 Database schema (SQLite)

```sql
users(id TEXT PRIMARY KEY, email TEXT UNIQUE COLLATE NOCASE, name, password_hash,
      created_at, updated_at, last_login_at, failed_attempts, locked_until)

user_settings(user_id TEXT PRIMARY KEY REFERENCES users(id) ON DELETE CASCADE,
              monthly_income REAL DEFAULT 0, monthly_budget REAL DEFAULT 0,
              savings_target REAL DEFAULT 0, currency TEXT DEFAULT 'INR',
              onboarded INTEGER DEFAULT 0, updated_at)

sessions(token_hash TEXT PRIMARY KEY, user_id REFERENCES users(id) ON DELETE CASCADE,
         created_at, expires_at, last_seen_at, user_agent)

expenses(id INTEGER PRIMARY KEY, user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
         name, amount CHECK (amount > 0), category, date, description, created_at, updated_at)

CREATE INDEX idx_expenses_user_date     ON expenses(user_id, date);
CREATE INDEX idx_expenses_user_category ON expenses(user_id, category);
```

* **One row per user** in `user_settings` (primary key = `user_id`) — an update can never create a
  duplicate profile. New accounts start at **0 / 0 / 0** with `onboarded = 0`.
* `email` is `UNIQUE COLLATE NOCASE`, so `UserA@Gmail.com` and `usera@gmail.com` cannot become two
  accounts; the API also lowercases on the way in.
* Every `expenses` row carries `user_id`; `ON DELETE CASCADE` removes the user's expenses, settings
  and sessions when the account is deleted.
* **Migration from v1 is non-destructive**: on first boot the old tables are renamed to
  `legacy_profile` / `legacy_expenses` and left untouched. Nothing is adopted into a new account,
  so a fresh sign-up still starts from zero.

### 12.2 Authentication

| Concern | Implementation |
|---|---|
| Password storage | **scrypt** (`hashlib.scrypt`, N=16384, r=8, p=1) with a 16-byte random salt per user, stored as `scrypt$n$r$p$salt$hash`. Plain text is never stored, logged or returned. |
| Registration | `POST /api/auth/register` — validates the email, enforces a password policy (8+ chars, letter + number), rejects duplicates with `409`, creates the user + settings row and returns a session. |
| Login | `POST /api/auth/login` — `404` *"No account found with that email address"* for an unknown email, `401` *"Incorrect password — N attempt(s) left"* for a bad password, `429` after 5 failures (60 s lockout). Email matching is case-insensitive. |
| Session | 32 random bytes (`secrets.token_urlsafe`); the database stores only its **SHA-256 fingerprint** plus an expiry (30 days, `SMARTSPEND_SESSION_HOURS`). Sent as `Authorization: Bearer <token>` and kept in `localStorage`, so a refresh or a browser restart stays signed in. |
| Logout | `POST /api/auth/logout` deletes the session row — the old token is rejected with `401` immediately (verified by a test that replays it). |
| Change password / delete account | `POST /api/auth/password`, `DELETE /api/auth/account` (both require the current password). |
| Email verification | **Not configured** — there is no SMTP gateway, so no code is generated, displayed or claimed. `GET /api/meta` returns `auth.email_verification: false` and the sign-up screen says so in plain words. Add credentials to `.env.example` and send a token from `register()` if you want it for real. |

### 12.3 Data isolation (enforced server-side)

Every data route depends on `require_user`, which resolves the bearer token to a user row. Queries
are filtered by `user_id`, and single-row endpoints look the record up **with** the owner id:

```python
row = conn.execute("SELECT * FROM expenses WHERE id = ? AND user_id = ?", (expense_id, user["id"]))
```

so another user's id is indistinguishable from a missing one (`404`). Confirmed by tests: user B's
valid token gets `404` on read, `PUT` and `DELETE` of user A's expense, and the row is still there
afterwards.

### 12.4 Calculations (no hardcoded numbers)

`build_summary()` derives everything from the signed-in user's rows:

| Value | Formula |
|---|---|
| Total expenses | `SUM(amount)` of the user's rows in the selected month (`total_expenses_all` = all-time) |
| Remaining budget | `monthly_budget − month expenses` |
| Budget utilisation | `month expenses / monthly_budget × 100` (0 when no budget is set — no division by zero) |
| Actual savings | `monthly_income − month expenses` (`savings_basis: "income"`); falls back to `budget − expenses` and says so when no income is entered |
| Savings goal progress | `actual_savings / savings_target × 100`, clamped to 0–100, 0 when no target |
| Average daily spend | `month expenses / days_elapsed` |
| Category split | `SUM(amount) GROUP BY category` |

The dashboard, analytics page, budget page and AI assistant all read this same snapshot, so editing
or deleting an expense updates every screen (and the AI's next answer) at once.

### 12.5 Root causes that were fixed

| Reported symptom | Actual cause | Fix |
|---|---|---|
| "Registered, but signing in says no account exists" | The old API had **no accounts at all** — one shared `profile` row. The static standalone build kept accounts only in `localStorage`, so a different browser/deploy/cleared cache had nothing to log in to. | Real `users` table + password login + persistent sessions (this section). |
| Dashboard shows ₹25,000 / ₹22,000 / ₹10,000 for a new user | Those defaults were written into `profile` on first boot and served to everyone. | Defaults are now `0` and belong to one user; onboarding asks for the real numbers. |
| Settings edits "don't stick" or reappear as old values | `PUT /api/profile` updated the singleton row; every client shared it, and any page load re-read the same hardcoded defaults. | Per-user `user_settings` row, updated in place, returned by the same endpoint and re-read after every save (`refresh()`), so all components update immediately. |
| One user seeing another user's expenses | `expenses` had no owner column. | `user_id` FK + `require_user` on every route + ownership in every lookup. |
| AI quoting the wrong budget | Engine was fed the global profile. | `engine_for(user)` re-reads the caller's settings and rows on every call. |

### 12.6 Automated tests

| Suite | What it proves | Result |
|---|---|---|
| `tests/test_multiuser_api.py` (pytest) | registration, duplicate email, hashing, login repeatedly, lockout, session hashing/logout, unauthenticated 401s, settings upsert, zero-safe maths, per-user isolation, demo opt-in, AI scoping, password change + account deletion | **21 passed** |
| `tests/test_multiuser_playwright.py` | the six scenarios from the brief, driven through the real browser against the live server | **66/66 checks** |
| `backend/tests/test_functional.py` | API behaviour of the expense/summary endpoints | **8 passed** |
| `backend/tests/test_ui_playwright.py` | existing UI regression (add/edit/delete, filters, AI chat, settings, theme, mobile) | **20/20** |
| `tests/test_standalone_playwright.py` + `tests/test_auth_playwright.py` | the offline single-file build (§10/§11) | 57/57 + 103/103 |

Run everything:

```bash
cd smartspend
LD_LIBRARY_PATH=/home/user/.libs/usr/lib/x86_64-linux-gnu:/home/user/.libs/lib/x86_64-linux-gnu:/home/user/.libs/usr/lib \
  python3 -m pytest backend/tests tests/test_multiuser_api.py -q
./run.sh &                                     # then, in another shell:
python3 tests/test_multiuser_playwright.py
```

### 12.7 Deployment — free architecture (Vercel + Render free + Supabase free)

Total cost **₹0**: no Render disk, no paid instance, no paid database, no subscription.
Data lives in **Supabase PostgreSQL**, so nothing depends on a host's filesystem.

```
Vercel (React, unchanged URL) → Render free web service (FastAPI) → Supabase free PostgreSQL (500 MB)
```

**1 · Database — Supabase** (see `SUPABASE-SETUP.md`)

```bash
# Project → Settings → Database → Connection string → URI (POOLER host, port 6543)
export DATABASE_URL="postgresql://postgres.<ref>:<pw>@aws-0-<region>.pooler.supabase.com:6543/postgres"
python3 scripts/migrate.py --status      # creates the schema and prints applied migrations
```

**2 · Backend — Render free**

```bash
# Push to GitHub → Render → New + → Blueprint → pick the repo → paste DATABASE_URL when asked
# start: uvicorn app.main:app --host 0.0.0.0 --port $PORT --app-dir backend
# plan:  free        disk: none        health check: /api/health
```

`render.yaml` already encodes exactly that (`plan: free`, no `disk:` block, `DATABASE_URL` as a secret,
`SMARTSPEND_ALLOWED_ORIGINS` = your Vercel domain, `SMARTSPEND_REQUIRE_POSTGRES=1`). The app **refuses to
boot** on Render without `DATABASE_URL`, so a misconfigured deploy fails loudly instead of silently losing
accounts to ephemeral storage.

**3 · Frontend — Vercel (unchanged URL/design)**

Project root `frontend`, build `npm run build`, output `dist` (`frontend/vercel.json` sets the SPA
rewrite), environment variable **`VITE_API_BASE_URL=https://<your-service>.onrender.com`** for Production
*and* Preview, then **rebuild** (Vite bakes env vars in at build time). The client sends the bearer token;
CORS comes from `SMARTSPEND_ALLOWED_ORIGINS`.

**4 · Verify**

```bash
curl -s https://<service>.onrender.com/api/health   # "engine":"postgres","durable":true
python3 scripts/smoke_prod.py https://<service>.onrender.com \
        --origin https://smartspend-ai-orcin.vercel.app --expect-db postgres
```

Free-tier notes: Render free spins down after 15 min idle (~30–50 s cold start on the next request) and
Supabase free pauses a project after 7 idle days — both have documented remedies in
`DEPLOY-SERVER.md` §7 / `SUPABASE-SETUP.md`.

**Environment variables**

| Variable | Default | Purpose |
|---|---|---|
| `DATABASE_URL` | *(empty)* | **PostgreSQL connection string — required in production** (Supabase pooler URI) |
| `SMARTSPEND_DB` | `backend/smartspend.db` | SQLite path, used **only** when `DATABASE_URL` is empty (local dev/tests) |
| `SMARTSPEND_SESSION_HOURS` | `720` | Session lifetime |
| `SMARTSPEND_ALLOWED_ORIGINS` | `*` | Comma-separated CORS allowlist for the API |
| `VITE_API_BASE_URL` | *(empty)* | Vercel build-time API URL (`https://<service>.onrender.com`) |
| `SMARTSPEND_DB` | `backend/smartspend.db` | SQLite file path — **must** point at the mounted disk in production |
| `SMARTSPEND_SESSION_HOURS` | `720` | Session lifetime |
| `SMARTSPEND_ALLOWED_ORIGINS` | `*` | Comma-separated CORS allowlist for the API |
| `VITE_API_BASE_URL` (frontend build) | empty → same origin | Absolute API URL when the frontend is hosted separately |
| `OPENAI_API_KEY` / `SMARTSPEND_LLM_MODEL` | unset | Optional LLM phrasing; never exposed to the browser |

No secrets are needed for auth: passwords are hashed server-side and no third-party auth provider
is involved.
