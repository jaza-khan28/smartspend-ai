# SmartSpend AI — Your Personal Finance & Smart Savings Assistant

> **Track Smarter. Spend Better. Save More.**

A complete, working **AI-powered personal expense tracker** built as a B.Tech CSE (AI/ML) mini-project.
It is not a UI prototype: every expense is stored in SQLite, every number on screen is calculated
from those rows, and the AI assistant answers questions using your *actual* records.

| | |
|---|---|
| **Frontend** | React 18 + Vite + Tailwind CSS + Recharts + Lucide icons |
| **Backend** | FastAPI (Python 3.10+) with Pydantic validation |
| **Database** | SQLite (persistent, file-based, zero setup) |
| **AI** | Built-in rule-based financial engine + optional LLM adapter |
| **Theme** | Premium dark fintech UI (deep black + vibrant orange), light mode included |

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

| Method | Endpoint | Purpose |
|---|---|---|
| GET | `/api/health`, `/api/meta` | health, categories, active AI engine |
| GET/PUT | `/api/profile` | read / update name, income, budget, savings target, currency |
| GET | `/api/expenses` | list with `search`, `category`, `month`, `period`, `sort_by`, `order` |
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
| POST | `/api/demo/load?months=3&replace=true` | insert demo dataset |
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

* **Single local user.** There is no login, so records are not partitioned per user. Adding auth
  (JWT + a `user_id` column, already isolated behind `fetch_expenses`) is the natural next step.
* **Rule-based NLP.** Intent detection is keyword-based; unusual phrasings fall back to a helpful
  generic answer. Configure an LLM key to handle arbitrary language.
* **Currency.** INR is the default and the UI symbol follows the profile setting; conversions between
  currencies are not calculated (amounts are stored as plain numbers).
* Possible extensions: recurring expenses, receipt upload, savings goals with deadlines, monthly PDF
  reports, multi-user accounts, cloud sync.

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

## 11. Accounts: password login, sign-up and one-time codes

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
