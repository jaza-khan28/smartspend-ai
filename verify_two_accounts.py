#!/usr/bin/env python3
"""ACCOUNT A / ACCOUNT B verification with raw database evidence.

Runs against a live server and prints the actual `users`, `user_settings` and
`expenses` rows after every step, so the result is the database — not the UI.

    python3 tests/verify_two_accounts.py [base_url] [db_path]

Works with both engines: if ``DATABASE_URL`` is set the row dumps come from
PostgreSQL (psycopg), otherwise from the local SQLite file.
"""
from __future__ import annotations

import json
import os
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

BASE = (sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8000").rstrip("/")
DB = Path(sys.argv[2] if len(sys.argv) > 2 else "backend/smartspend.db")
DATABASE_URL = (os.getenv("DATABASE_URL") or "").strip()
STAMP = str(int(time.time()))
A_EMAIL = f"account.a.{STAMP}@gmail.com"
B_EMAIL = f"account.b.{STAMP}@gmail.com"
PW = "Str0ngPass!2026"
WELCOME = ("Welcome to SmartSpend AI! Start by setting up your financial profile "
           "and adding your first expense.")

fails: list[str] = []


def call(method: str, path: str, token: str | None = None, body: dict | None = None):
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(BASE + path, data=data, method=method)
    req.add_header("Content-Type", "application/json")
    if token:
        req.add_header("Authorization", f"Bearer {token}")
    try:
        with urllib.request.urlopen(req, timeout=15) as r:
            raw = r.read()
            return r.status, (json.loads(raw) if raw else None)
    except urllib.error.HTTPError as e:
        raw = e.read()
        try:
            return e.code, json.loads(raw) if raw else None
        except json.JSONDecodeError:
            return e.code, raw.decode(errors="replace")


def rows(sql: str, args=()):
    """Read rows straight from whichever database the app is using."""
    if DATABASE_URL:                       # PostgreSQL / Supabase
        import psycopg
        from psycopg.rows import dict_row

        with psycopg.connect(DATABASE_URL, row_factory=dict_row,
                             prepare_threshold=None, connect_timeout=10) as conn:
            with conn.cursor() as cur:
                cur.execute(sql.replace("?", "%s"), args)
                return [dict(r) for r in cur.fetchall()]
    import sqlite3                          # local SQLite file
    with sqlite3.connect(DB) as conn:
        conn.row_factory = sqlite3.Row
        return [dict(r) for r in conn.execute(sql, args).fetchall()]


def dump(label: str, user_id: str | None = None, email: str | None = None):
    print(f"\n   ── DB ROWS · {label} ──")
    if email:
        u = rows("SELECT id,email,name,created_at FROM users WHERE email=?", (email,))
        if not u:
            print("   users: (no row)")
            return
        user_id = u[0]["id"]
        print(f"   users:            {u[0]}")
    s = rows("SELECT user_id,monthly_income,monthly_budget,savings_target,currency,onboarded "
             "FROM user_settings WHERE user_id=?", (user_id,))
    print(f"   user_settings:    {s[0] if s else '(no row)'}")
    e = rows("SELECT COUNT(*) n, COALESCE(SUM(amount),0) total FROM expenses WHERE user_id=?",
             (user_id,))
    print(f"   expenses:         {e[0]['n']} row(s), sum={e[0]['total']}")
    for r in rows("SELECT id,user_id,date,amount,category,name,description FROM expenses "
                  "WHERE user_id=? ORDER BY date DESC LIMIT 5", (user_id,)):
        print(f"      · {r}")
    return user_id


def check(cond: bool, msg: str):
    print(("   ✅ " if cond else "   ❌ ") + msg)
    if not cond:
        fails.append(msg)


print(f"Server      : {BASE}")
print(f"Database    : {DATABASE_URL.split('@')[-1] if DATABASE_URL else DB.resolve()}")
print(f"ACCOUNT A   : {A_EMAIL}")
print(f"ACCOUNT B   : {B_EMAIL}")

# ─────────────────────────────────────────── 1. register ACCOUNT A
print("\n[1] Register ACCOUNT A (brand new)")
st, a = call("POST", "/api/auth/register",
             body={"email": A_EMAIL, "password": PW, "name": "Account A", "currency": "INR"})
check(st == 201, f"register A → HTTP {st}")
a_tok, a_id = a["token"], a["user"]["id"]
print(f"   user.id = {a_id}")
dump("A immediately after register", email=A_EMAIL)
prof = a["profile"]
check(prof["monthly_income"] == 0, f"A income = 0 (got {prof['monthly_income']})")
check(prof["monthly_budget"] == 0, f"A budget = 0 (got {prof['monthly_budget']})")
check(prof["savings_target"] == 0, f"A savings goal = 0 (got {prof['savings_target']})")
check(prof["onboarded"] is False, "A onboarded = false")

st, d = call("GET", "/api/dashboard", a_tok)
print(f"   dashboard: {d}")
for k in ("total_spent", "transactions", "monthly_budget"):
    check(d[k] == 0, f"A dashboard {k} = 0 (got {d[k]})")
check(d.get("has_budget") is False, "A dashboard has_budget = false")

# ─────────────────────────────────────────── 2. A configures profile
print("\n[2] ACCOUNT A sets income ₹5,000 · budget ₹2,000 · savings goal ₹1,000")
st, p = call("PUT", "/api/profile", a_tok,
             {"name": "Account A", "monthly_income": 5000, "monthly_budget": 2000,
              "savings_target": 1000, "currency": "INR"})
check(st == 200, f"PUT /api/profile → HTTP {st}")
dump("A after saving profile", a_id)

print("\n[3] ACCOUNT A adds a ₹500 expense")
st, e = call("POST", "/api/expenses", a_tok,
             {"name": "Groceries", "date": "2026-11-27", "amount": 500,
              "category": "Food", "description": "weekly shop"})
check(st == 201, f"POST /api/expenses → HTTP {st}")
a_exp_id = e["id"]
dump("A after adding expense", a_id)

st, d = call("GET", "/api/dashboard", a_tok)
print(f"   dashboard: {d}")
check(d["total_spent"] == 500, f"A total_spent = 500 (got {d['total_spent']})")
check(d["transactions"] == 1, f"A transactions = 1 (got {d['transactions']})")
check(d["remaining_budget"] == 1500, f"A remaining_budget = 1500 (got {d['remaining_budget']})")

# ─────────────────────────────────────────── 4. logout A
print("\n[4] ACCOUNT A logs out")
st, _ = call("POST", "/api/auth/logout", a_tok)
check(st in (200, 204), f"logout A → HTTP {st}")
st, _ = call("GET", "/api/profile", a_tok)
check(st == 401, f"A token after logout rejected → HTTP {st}")

# ─────────────────────────────────────────── 5. register ACCOUNT B
print("\n[5] Register ACCOUNT B (brand new, same browser/device)")
st, b = call("POST", "/api/auth/register",
             body={"email": B_EMAIL, "password": PW, "name": "Account B", "currency": "INR"})
check(st == 201, f"register B → HTTP {st}")
b_tok, b_id = b["token"], b["user"]["id"]
print(f"   user.id = {b_id}  (distinct from A: {b_id != a_id})")
check(b_id != a_id, "B has its own unique user id")
dump("B immediately after register", email=B_EMAIL)
check(b["profile"]["monthly_income"] == 0, "B income = 0")
check(b["profile"]["monthly_budget"] == 0, "B budget = 0")
check(b["profile"]["savings_target"] == 0, "B savings goal = 0")

st, d = call("GET", "/api/dashboard", b_tok)
print(f"   dashboard: {d}")
check(d["total_spent"] == 0 and d["transactions"] == 0 and d["monthly_budget"] == 0,
      "B dashboard all zeros")
st, lst = call("GET", "/api/expenses", b_tok)
n = len(lst["items"]) if isinstance(lst, dict) and "items" in lst else len(lst or [])
check(n == 0, f"B expense list is empty (got {n})")

# ─────────────────────────────────────────── 6. isolation probes
print("\n[6] Isolation probes: B must not reach A's data")
st, _ = call("GET", f"/api/expenses/{a_exp_id}", b_tok)
check(st == 404, f"B GET A's expense → HTTP {st} (expect 404)")
st, _ = call("DELETE", f"/api/expenses/{a_exp_id}", b_tok)
check(st == 404, f"B DELETE A's expense → HTTP {st} (expect 404)")
st, _ = call("PUT", f"/api/expenses/{a_exp_id}", b_tok,
             {"amount": 1, "name": "hijack"})
check(st == 404, f"B PUT A's expense → HTTP {st} (expect 404)")
dump("A untouched by B's attempts", a_id)

# ─────────────────────────────────────────── 7. re-login A
print("\n[7] ACCOUNT A logs back in")
st, a2 = call("POST", "/api/auth/login", body={"email": A_EMAIL, "password": PW})
check(st == 200, f"login A → HTTP {st}")
a2_tok = a2["token"]
dump("A after re-login", email=A_EMAIL)
p2 = a2["profile"]
check(p2["monthly_income"] == 5000, f"A income persists = 5000 (got {p2['monthly_income']})")
check(p2["monthly_budget"] == 2000, f"A budget persists = 2000 (got {p2['monthly_budget']})")
check(p2["savings_target"] == 1000, f"A savings goal persists = 1000 (got {p2['savings_target']})")
st, d = call("GET", "/api/dashboard", a2_tok)
print(f"   dashboard: {d}")
check(d["total_spent"] == 500, f"A total_spent after re-login = 500 (got {d['total_spent']})")
check(d["transactions"] == 1, f"A transactions after re-login = 1 (got {d['transactions']})")

# ─────────────────────────────────────────── 8. B still clean
print("\n[8] ACCOUNT B still untouched")
st, b2 = call("POST", "/api/auth/login", body={"email": B_EMAIL, "password": PW})
st, d = call("GET", "/api/dashboard", b2["token"])
print(f"   B dashboard: {d}")
check(d["total_spent"] == 0 and d["transactions"] == 0, "B still at zero after A's activity")

# ─────────────────────────────────────────── 9. welcome text
print("\n[9] Welcome copy for a zeroed account")
try:
    html = urllib.request.urlopen(BASE + "/", timeout=15).read().decode("utf-8", "replace")
    print(f"   index.html served ({len(html)} bytes) — copy lives in the SPA bundle")
except Exception as exc:  # noqa: BLE001
    print(f"   (index.html not served: {exc})")

print("\n" + "=" * 78)
print(f"RESULT: {'ALL CHECKS PASSED' if not fails else f'{len(fails)} FAILURE(S)'}")
for f in fails:
    print("  ✗", f)
print(f"expected welcome copy: {WELCOME}")
print("=" * 78)
sys.exit(1 if fails else 0)
