"""Regression guards: no demo/seed financial data may ever appear for a new user.

These tests exist so the "every new account shows ₹25,000 / ₹22,000 / sample
transactions" bug can never silently return. They assert against the database
itself, plus a static audit that the shipped artefacts contain no demo profile
literals and no automatic adoption of another account's data.

Run:  python -m pytest tests/test_no_demo_seed.py -q   (from the backend folder)
"""
from __future__ import annotations

import os
import re
import sqlite3
import tempfile
from pathlib import Path

import pytest

_tmp = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
os.environ.pop("DATABASE_URL", None)   # these suites are the offline SQLite path
os.environ["SMARTSPEND_DB"] = _tmp.name

from fastapi.testclient import TestClient  # noqa: E402

from app.db import DB_PATH, init_db  # noqa: E402
from app.main import app  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]          # /home/user/smartspend
STANDALONE = ROOT / "standalone.html"


def _row(sql: str, args=()):
    with sqlite3.connect(DB_PATH) as c:
        c.row_factory = sqlite3.Row
        return c.execute(sql, args).fetchone()


def _register(c: TestClient, email: str):
    res = c.post("/api/auth/register", json={
        "name": "Guard User", "email": email, "password": "Str0ngPass1", "currency": "INR"})
    assert res.status_code == 201, res.text
    return res.json()


@pytest.fixture(scope="module")
def client():
    init_db()
    with TestClient(app) as c:
        yield c


# ─────────────────────────────────────────────── database-level guards

def test_register_creates_zeroed_settings_row(client):
    data = _register(client, "guard.zero@gmail.com")
    uid = data["user"]["id"]
    row = _row("SELECT * FROM user_settings WHERE user_id = ?", (uid,))
    assert row is not None, "register must create a settings row for the new user"
    assert row["monthly_income"] == 0
    assert row["monthly_budget"] == 0
    assert row["savings_target"] == 0
    assert row["onboarded"] == 0
    assert data["profile"]["monthly_budget"] == 0
    assert data["profile"]["savings_target"] == 0
    assert data["profile"]["onboarded"] is False


def test_register_creates_no_expenses(client):
    uid = _register(client, "guard.noexp@gmail.com")["user"]["id"]
    row = _row("SELECT COUNT(*) AS n FROM expenses WHERE user_id = ?", (uid,))
    assert row["n"] == 0, "a new account must own zero expense rows"


def test_register_does_not_touch_other_users_rows(client):
    a = _register(client, "guard.a@gmail.com")
    client.put("/api/profile", headers={"Authorization": f"Bearer {a['token']}"},
               json={"name": "A", "monthly_income": 5000, "monthly_budget": 2000,
                     "savings_target": 1000, "currency": "INR"})
    client.post("/api/expenses", headers={"Authorization": f"Bearer {a['token']}"},
                json={"name": "x", "amount": 500, "category": "Food",
                      "date": "2026-11-27", "description": ""})
    before = _row("SELECT monthly_income, monthly_budget FROM user_settings WHERE user_id = ?",
                  (a["user"]["id"],))
    _register(client, "guard.b@gmail.com")          # second account registers
    after = _row("SELECT monthly_income, monthly_budget FROM user_settings WHERE user_id = ?",
                 (a["user"]["id"],))
    assert tuple(before) == tuple(after) == (5000, 2000)
    n = _row("SELECT COUNT(*) AS n FROM expenses WHERE user_id = ?", (a["user"]["id"],))["n"]
    assert n == 1


def test_dashboard_is_zeroed_for_fresh_account(client):
    tok = _register(client, "guard.dash@gmail.com")["token"]
    d = client.get("/api/dashboard", headers={"Authorization": f"Bearer {tok}"}).json()
    assert (d["total_spent"], d["transactions"], d["monthly_budget"]) == (0, 0, 0)
    assert d["has_budget"] is False and d["has_income"] is False
    assert d["recent_expenses"] == [] and d["top_expenses"] == []


def test_demo_loading_is_opt_in_only(client):
    """The only writer of sample rows is POST /api/demo/load, and only on request."""
    tok = _register(client, "guard.demo@gmail.com")["token"]
    h = {"Authorization": f"Bearer {tok}"}
    assert client.get("/api/expenses", headers=h).json() == []
    res = client.post("/api/demo/load", headers=h)      # explicit user action
    assert res.status_code == 200
    assert len(client.get("/api/expenses", headers=h).json()) > 1


# ─────────────────────────────────────────────── static guards

@pytest.mark.skipif(not STANDALONE.exists(), reason="standalone build not present")
def test_standalone_has_no_hardcoded_demo_profile():
    html = STANDALONE.read_text(encoding="utf-8", errors="replace")
    banned = {
        "v1 demo profile literal": r"income:\s*25000",
        "v1 demo budget literal": r"budget:\s*22000",
        "v1 demo savings literal": r"savingsTarget:\s*(?:5000|4000)",
        "v1 demo name": r"Aarav Sharma",
        "non-zero default profile": r"DEFAULT_PROFILE\s*=\s*\{[^}]*budget:\s*[1-9]",
    }
    for label, pattern in banned.items():
        assert not re.search(pattern, html), f"{label} found in the shipped standalone build"


@pytest.mark.skipif(not STANDALONE.exists(), reason="standalone build not present")
def test_standalone_never_adopts_legacy_bucket_automatically():
    html = STANDALONE.read_text(encoding="utf-8", errors="replace")
    assert "legacy.expenses" not in html, \
        "the pre-login bucket must never be copied into an account automatically"
    # demoExpenses() may only be reached from applyOnboarding(withDemo) and loadDemo()
    calls = [m.start() for m in re.finditer(r"demoExpenses\(\s*3\s*\)", html)]
    assert len(calls) == 2, f"unexpected demoExpenses call sites: {len(calls)}"
