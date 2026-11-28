# FIXES v3 — "demo data still appears for every new user"

**Date:** 27 Nov 2026 · **Build fingerprint:** `2026-11-27-zerostart`
**Status:** root cause located, both remaining sources removed, verified against real database rows.

---

## (a) Exact root cause

There were **three** distinct sources of the ₹25,000 / ₹22,000 numbers. Two are gone, one is the reason you
still see them on your live site.

### 1. Your deployed site is running the pre-fix build (this is what you are seeing)

The **v1** single-file build contained a hardcoded demo profile and wrote it into the app whenever a
browser had no saved data:

```js
// v1 source — this literal no longer exists anywhere in the current build
state.profile = { name:'Aarav Sharma', income:25000, budget:22000, savingsTarget:4000, currency:'INR' };
state.expenses = demoExpenses(3);   // 135 sample rows
state.seeded = true;
save();
```

Every new registration on that build therefore "inherited" the same income ₹25,000 / budget ₹22,000 /
savings goal / sample expenses — exactly the symptom you reported. **Any account created on that file
will show those numbers forever, no matter which email you use.**

Verification:

| Check | v1 build | current build |
|---|---|---|
| `grep -c "income:25000"` | 1 | **0** |
| `grep -c "Aarav Sharma"` (profile literal) | 1 | **0** |
| `grep -c "budget:22000"` | 1 | **0** |
| build stamp on the sign-in screen | none | `build 2026-11-27-zerostart` |

### 2. A "fallback that auto-loads existing data" survived into the fixed build — now deleted

There was a migration block that copied the **old pre-login `localStorage` bucket** (`smartspend-ai-v1`,
which holds the demo profile + 135 demo expenses from v1) into **whichever account signed in first**:

```js
const legacy = Storage.read(LS_KEY);
if (legacy && Array.isArray(legacy.expenses) && legacy.expenses.length) {
  state.expenses = legacy.expenses;                       // ← copied into the new account
  state.profile  = { ...DEFAULT_PROFILE, ...legacy.profile, ... };
  state.seeded = true;
  Storage.remove(LS_KEY);
}
```

So even after the UI was "fixed", a browser that had ever opened v1 would re-inject the demo dataset into a
brand-new account on its first sign-in. **This block is deleted.** The old key is now *never read*, and is
left on disk untouched so nothing of yours is destroyed.

### 3. `DEFAULT_PROFILE` carried money values (fallback base for every merge)

```js
// before → after
{ name:'Student', income:null, budget:20000, savingsTarget:5000, currency:'INR' }
{ name:'Student', income:null, budget:0,     savingsTarget:0,    currency:'INR' }
```

It was spread into the state in four places, so any code path that rendered before data loaded could show
₹20,000. It is now all zeros — a fallback can only ever show ₹0.

### The database/backend was never the source

Verified directly: `POST /api/auth/register` inserts `monthly_income=0, monthly_budget=0,
savings_target=0, onboarded=0` and **zero** rows in `expenses`. `init_db()` runs only `_migrate_legacy()`
+ `SCHEMA` — no seeds. The only writer of sample rows is `POST /api/demo/load`, which is called **only**
when a user presses "Load demo data". No `seed` call exists anywhere in the request paths
(`grep generate_demo` → definition + one call inside the demo endpoint).

### Why your Vercel deployment cannot fix this on its own

`deploy/index.html` is a **static single file** — there is no server, so there is no shared database and no
server-side user id. "Accounts" there are `localStorage` buckets in *one browser*. If your live URL
serves a static file, redeploying is mandatory after this fix, and real cross-device accounts require
the FastAPI build (section f).

---

## (b) Files modified (this round)

| File | Change |
|---|---|
| `smartspend-ai-standalone.html` · `smartspend/standalone.html` · `deploy/index.html` (identical, md5 `bc6ed558…`) | deleted legacy-bucket adoption block; zeroed `DEFAULT_PROFILE`; neutral placeholders (`Your name`, `Monthly take-home`); added `window.SMARTSPEND_BUILD` + `build 2026-11-27-zerostart` on the sign-in footer; added the mandated welcome copy on the empty dashboard |
| `smartspend/frontend/src/pages/Dashboard.jsx` | empty state now reads exactly: *"Welcome to SmartSpend AI! Start by setting up your financial profile and adding your first expense."* |
| `smartspend/frontend/src/pages/Auth.jsx` | name placeholder `Aarav Sharma` → `Your name` |
| `smartspend/backend/static/assets/index-Ct900EFv.js` (rebuilt), `index-CnIOj0fE.css` | rebuilt bundle served by uvicorn |
| `smartspend/backend/tests/test_no_demo_seed.py` | **new** — 7 regression guards (DB-level + static audit) |
| `smartspend/tests/verify_two_accounts.py` | **new** — ACCOUNT A/B script that prints raw `users` / `user_settings` / `expenses` rows |
| `smartspend/tests/test_two_accounts_standalone.py` | **new** — A/B on the standalone build *with a polluted legacy bucket planted first* |
| `smartspend/backend/tests/test_ui_playwright.py`, `smartspend/tests/test_auth_playwright.py` | assertions updated to the new welcome copy |
| `smartspend-ai.zip` (18.3 MB, 160 files), `smartspend-ai-lite.zip` (0.58 MB, 71 files) | repacked with all of the above |

Nothing was redesigned: black + orange theme, layout, animations, navigation, charts, AI assistant,
analytics, expense management and the standalone build all remain.

---

## (c) Demo-data sources removed / corrected

| # | Location | Before | After |
|---|---|---|---|
| 1 | standalone, `loadUserData()` | adopted `localStorage['smartspend-ai-v1']` (demo profile + expenses) into the first account | **deleted**; key never read, left intact |
| 2 | standalone, `DEFAULT_PROFILE` | `budget:20000, savingsTarget:5000` | `budget:0, savingsTarget:0` |
| 3 | standalone, new-account branch | merged defaults + legacy profile | explicit `income:null, budget:0, savingsTarget:0, expenses:[]` |
| 4 | React store `AppContext.jsx` | audited | clean — only `smartspend-theme` in localStorage, zero financial defaults, no demo fallback; `loadDemo()` is an explicit API call |
| 5 | React `Onboarding.jsx` | audited | fields blank, `demo: false` unchecked by default |
| 6 | Backend `seed.py` | opt-in only | unchanged — reachable only from `POST /api/demo/load` |
| 7 | placeholders (`Aarav Sharma`, `e.g. 25000`) | looked like defaults | neutral text, both builds |

Remaining, intentional demo entry points (user-clicked only):
`Onboarding → "Demo data"` chip · empty-dashboard `Load demo data` button · `Settings → demo`.
Default choice in every case is **empty / zero**.

---

## (d) Database changes

**Schema unchanged this round** — no migration needed, **no data deleted**.

- `users` — one row per registration, id `usr_xxxxxxxxxxxxxxxx`.
- `user_settings` — PK `user_id`, `monthly_income/monthly_budget/savings_target DEFAULT 0`,
  `onboarded DEFAULT 0`; written at register time with explicit `0, 0, 0`.
- `expenses` — `user_id` FK `ON DELETE CASCADE`, indexed `(user_id, date)`, `(user_id, category)`;
  **zero rows** created at registration.
- Every read filters on the authenticated id (verified: `user_id = ?` in every query; cross-user
  GET/PUT/DELETE return 404, not 403-with-data).
- Sessions: `sessions` table, SHA-256 token fingerprint, 30-day expiry; logout deletes the row (replay → 401).
- Legacy tables `legacy_profile` / `legacy_expenses` are preserved, never joined into a user's data.

New guard tests (`backend/tests/test_no_demo_seed.py`) fail the build if anyone reintroduces:
non-zero settings on register · any expense row on register · another user's rows changing on register ·
a non-zeroed dashboard for a fresh account · demo writes outside `POST /api/demo/load` ·
any `income:25000` / `budget:22000` / `Aarav Sharma` / non-zero `DEFAULT_PROFILE` literal in the shipped
standalone · the legacy-adoption string · a third `demoExpenses(3)` call site.

---

## (e) Actual two-account test results

### Server build (FastAPI + SQLite) — `tests/verify_two_accounts.py`, run 27 Nov 2026

Rows below are read straight out of `backend/smartspend.db` after each step (not UI text).

```
[1] register ACCOUNT A  → HTTP 201, user.id usr_102cd9a97f81e216
    user_settings: monthly_income 0.0 · monthly_budget 0.0 · savings_target 0.0 · onboarded 0
    expenses:      0 row(s), sum 0
    dashboard:     total_spent 0 · transactions 0 · monthly_budget 0.0 · has_budget False
[2] A sets income 5000 · budget 2000 · savings goal 1000 → HTTP 200
    user_settings: 5000.0 · 2000.0 · 1000.0 · onboarded 1
[3] A adds ₹500 expense → HTTP 201
    expenses:      1 row, sum 500.0  ({'id':1,'amount':500.0,'category':'Food','name':'Groceries'})
    dashboard:     total_spent 500 · transactions 1 · remaining_budget 1500
[4] A logs out → 200; A's token replayed afterwards → 401
[5] register ACCOUNT B  → HTTP 201, user.id usr_c679360905e057af (different id)
    user_settings: 0.0 · 0.0 · 0.0 · onboarded 0
    expenses:      0 row(s);  expense list length 0
    dashboard:     all zeros
[6] B tries A's expense: GET 404 · DELETE 404 · PUT 404
    A's rows re-checked afterwards: 5000/2000/1000, 1 expense ₹500 — untouched
[7] A logs back in → 200
    user_settings: 5000.0 · 2000.0 · 1000.0
    dashboard:     total_spent 500 · transactions 1
[8] B logs in again → dashboard total_spent 0 · transactions 0

RESULT: ALL CHECKS PASSED
```

### Standalone build — `tests/test_two_accounts_standalone.py` (legacy demo bucket planted first)

Setup: `localStorage['smartspend-ai-v1']` pre-filled with the v1 demo profile
(₹25,000 / ₹22,000 / ₹4,000 + 3 sample expenses) — i.e. a "polluted" browser like yours.

```
[0] legacy bucket present before signup            ✅
[1] A signs up → setup screen fields blank         ✅ (budget '', income '', savings '')
    default start mode = 'empty' (not demo)        ✅
[2] A enters 5000 / 2000 / 1000, starts empty      ✅ profile saved
    A starts with 0 expenses (legacy NOT adopted)   ✅
    legacy bucket left untouched (nothing deleted)  ✅
[3] A adds ₹500 expense via the UI                  ✅ 1 expense, total 500
    A's bucket: {income 5000, budget 2000, savingsTarget 1000} + 1 expense
[4] A signs out                                     ✅
[5] B signs up, different user id                   ✅
    B has no expenses from A or from legacy         ✅ 0 / 0
    B does not show A's income/budget/savings       ✅
[6] A signs back in                                 ✅ 5000 / 2000 / 1000, 1 expense, total ₹500
[7] loadDemo() (explicit user button) still works   ✅; 0 console errors

RESULT: ALL CHECKS PASSED
```

### Full regression run (all suites, 27 Nov 2026)

| Suite | Result |
|---|---|
| `backend/` pytest (functional + no-demo guards) | **15 passed** |
| `tests/test_multiuser_api.py` | **21 passed** |
| `tests/test_multiuser_playwright.py` (journey) | **66/66** |
| `backend/tests/test_ui_playwright.py` | **20/20** |
| `tests/test_auth_playwright.py` | **103/103** |
| `tests/test_standalone_playwright.py` | **57/57** |
| `tests/test_two_accounts_standalone.py` | **all passed** |
| `tests/verify_two_accounts.py` (server + DB rows) | **all passed** |

Packaged copy re-verified: extract `smartspend-ai-lite.zip` → `cd smartspend/backend` →
`pytest` → 15 passed; extracted `standalone.html` contains the build stamp and none of the demo literals.

---

## (f) Manual configuration required

### 1. First: confirm which build your live URL is serving (10 seconds)

- Sign-in screen footer → must read **`build 2026-11-27-zerostart`**. If that line is absent, you are on
  the old file and no amount of testing on my side changes what you see.
- Or open DevTools console on your site and run `window.SMARTSPEND_BUILD` → expect `"2026-11-27-zerostart"`.
  `undefined` = old build.
- Old build also asks for a mobile number + 6-digit OTP on signup; the new one has the same flow, so the
  build stamp is the reliable signal.

### 2. Redeploy the fixed file

- **Vercel (static):** replace the deployed `index.html` with `deploy/index.html` from this package
  (or drop `smartspend-ai-standalone.html` in and rename to `index.html`), then **Redeploy**.
  Static hosts cache aggressively — verify with a hard reload (Ctrl/Cmd+Shift+R) or an incognito window,
  and confirm the build stamp again. Keep the filename/URL identical so no other config changes.
- **Local:** just open `smartspend-ai-standalone.html` (works on double-click, no server).
- **FastAPI build (real database):** `pip install -r backend/requirements.txt` then `./run.sh`
  (or `uvicorn app.main:app --app-dir backend`). Frontend bundle is already in `backend/static`.

### 3. If you need real multi-user accounts (recommended for a demo/judging panel)

A static file cannot have a database. For server-side authentication + a shared database:


> **SUPERSEDED (28 Nov 2026):** the project now runs on free hosting — Supabase PostgreSQL + a
> Render **free** service with **no disk**. See `MIGRATION-REPORT.md`, `SUPABASE-SETUP.md` and
> `DEPLOY-SERVER.md`. The text below is kept as the historical record of that round.

1. Deploy the backend to a host with a **persistent disk** — Render/Railway/Fly (Vercel serverless is
   read-only except `/tmp`, so SQLite is not durable there).
2. Env vars: `SMARTSPEND_DB=/var/data/smartspend.db` (path on the mounted disk),
   `SMARTSPEND_SESSION_HOURS=720`, `SMARTSPEND_ALLOWED_ORIGINS=https://<your-vercel-domain>`,
   optional `OPENAI_API_KEY` (without it the AI is rule-based and labelled as such).
3. Frontend on Vercel: root directory `frontend`, env `VITE_API_BASE_URL=https://<backend-host>`.
4. Health check after deploy: `GET /api/health` → `{"status":"ok","version":"2.0.0"}`.
   If that 404s, your URL is serving the static file with no backend — which is also why data could never
   be per-account there.

### 4. Cleaning up accounts that already have demo records

- Nothing is auto-deleted (per your instruction). The old `smartspend-ai-v1` key is simply no longer read.
- To clear demo rows from an existing account: **Settings → delete the demo expenses / Reset data**
  (`POST /api/data/reset` on the server build, which deletes only the authenticated user's rows).
- To start a truly clean device state for a demo: DevTools → Application → Local Storage → delete
  `smartspend-ai-v1*` keys for that origin (only after exporting anything you want to keep).

### 5. Honest limitation, unchanged

The standalone single-file build has **no server**: its accounts, PBKDF2 hashes and the 6-digit challenge
live in that browser only. The code labels this in the UI ("accounts and expenses stay in this browser"),
and `GET /api/meta` on the server build reports `auth.email_verification: false` — no real email/SMS
gateway is configured. Real, cross-device accounts come from the FastAPI build in this same package.
