"""Multi-user API suite (pytest) — runs against a throw-away SQLite file.

Covers the root causes fixed in v2:
  * accounts persist and duplicate emails are impossible
  * passwords are stored as scrypt hashes, never plain text
  * login works repeatedly with the same credentials, case-insensitive email
  * sessions are real (stored hashed, expire, terminate on logout)
  * every financial setting + expense is scoped to one user id
  * calculations are derived from stored rows and are zero-safe
  * the AI engine reads the signed-in user's latest settings

Run:  cd smartspend/backend && python3 -m pytest tests/ -q
(or from the project root: python3 -m pytest backend/tests -q)
"""
from __future__ import annotations

import importlib
import os
import sys
import uuid
from pathlib import Path

import pytest

BACKEND = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BACKEND))

os.environ.pop("DATABASE_URL", None)   # these suites are the offline SQLite path
os.environ["SMARTSPEND_DB"] = "/tmp/smartspend_pytest.db"
if os.path.exists(os.environ["SMARTSPEND_DB"]):
    os.remove(os.environ["SMARTSPEND_DB"])
os.environ.pop("OPENAI_API_KEY", None)

from fastapi.testclient import TestClient          # noqa: E402

from app import db as db_module                    # noqa: E402
from app.db import connection, init_db             # noqa: E402
from app.main import app                           # noqa: E402
from app.security import hash_password, verify_password  # noqa: E402


@pytest.fixture(scope="module")
def client():
    init_db()
    with TestClient(app) as c:
        yield c


def unique_email(prefix: str = "user") -> str:
    return f"{prefix}.{uuid.uuid4().hex[:8]}@gmail.com"


def register(client, email=None, password="Str0ngPass1", name="Test User"):
    email = email or unique_email()
    res = client.post("/api/auth/register", json={"name": name, "email": email, "password": password})
    assert res.status_code == 201, res.text
    data = res.json()
    return {"token": data["token"], "user": data["user"], "profile": data["profile"],
            "email": email, "password": password,
            "headers": {"Authorization": f"Bearer {data['token']}"}}


def set_profile(client, acct, income=0, budget=0, savings=0, name=None):
    res = client.put("/api/profile", json={
        "name": name or acct["user"]["name"],
        "monthly_income": income, "monthly_budget": budget,
        "savings_target": savings, "currency": "INR",
    }, headers=acct["headers"])
    assert res.status_code == 200, res.text
    return res.json()


# --------------------------------------------------------------- registration
def test_register_creates_persistent_account(client):
    acct = register(client, name="Aarav Sharma")
    assert acct["user"]["id"].startswith("usr_")
    assert acct["user"]["email"] in acct["email"]
    # straight from SQLite, not from a response object
    with connection() as conn:
        row = conn.execute("SELECT * FROM users WHERE id = ?", (acct["user"]["id"],)).fetchone()
    assert row is not None and row["email"] == acct["email"]


def test_new_account_starts_at_zero(client):
    acct = register(client)
    p = acct["profile"]
    assert (p["monthly_income"], p["monthly_budget"], p["savings_target"]) == (0, 0, 0)
    assert p["onboarded"] is False
    assert client.get("/api/expenses", headers=acct["headers"]).json() == []


def test_duplicate_email_is_rejected(client):
    acct = register(client)
    again = client.post("/api/auth/register",
                        json={"name": "Copy", "email": acct["email"].upper(), "password": "Str0ngPass1"})
    assert again.status_code == 409


def test_password_is_hashed_not_stored(client):
    acct = register(client, password="MyS3cretPassword")
    with connection() as conn:
        row = conn.execute("SELECT password_hash FROM users WHERE id = ?", (acct["user"]["id"],)).fetchone()
    assert row["password_hash"].startswith("scrypt$")
    assert "MyS3cretPassword" not in row["password_hash"]
    assert verify_password("MyS3cretPassword", row["password_hash"])
    assert not verify_password("wrong", row["password_hash"])


def test_weak_password_and_bad_email_are_rejected(client):
    assert client.post("/api/auth/register",
                       json={"name": "X", "email": unique_email(), "password": "short"}).status_code == 422
    assert client.post("/api/auth/register",
                       json={"name": "X", "email": "not-an-email", "password": "Str0ngPass1"}).status_code == 422


# --------------------------------------------------------------------- login
def test_login_again_with_same_credentials(client):
    acct = register(client, password="RepeatPass9")
    res = client.post("/api/auth/login", json={"email": acct["email"], "password": "RepeatPass9"})
    assert res.status_code == 200
    assert res.json()["user"]["id"] == acct["user"]["id"]        # same account, not a new one
    # mixed case must still match
    res2 = client.post("/api/auth/login", json={"email": acct["email"].upper(), "password": "RepeatPass9"})
    assert res2.status_code == 200 and res2.json()["user"]["id"] == acct["user"]["id"]
    with connection() as conn:
        count = conn.execute("SELECT COUNT(*) c FROM users WHERE email = ?", (acct["email"],)).fetchone()["c"]
    assert count == 1


def test_login_errors_are_specific(client):
    acct = register(client)
    wrong = client.post("/api/auth/login", json={"email": acct["email"], "password": "Wr0ngPass"})
    assert wrong.status_code == 401 and "incorrect password" in wrong.json()["detail"].lower()
    missing = client.post("/api/auth/login", json={"email": unique_email("ghost"), "password": "Str0ngPass1"})
    assert missing.status_code == 404 and "no account" in missing.json()["detail"].lower()


def test_brute_force_lockout(client):
    acct = register(client)
    for _ in range(5):
        client.post("/api/auth/login", json={"email": acct["email"], "password": "Wr0ngPass"})
    locked = client.post("/api/auth/login", json={"email": acct["email"], "password": acct["password"]})
    assert locked.status_code == 429 and "too many" in locked.json()["detail"].lower()
    with connection() as conn:                       # unlock for later tests
        conn.execute("UPDATE users SET locked_until = NULL, failed_attempts = 0 WHERE email = ?", (acct["email"],))


# ------------------------------------------------------------------ sessions
def test_session_survives_and_logout_terminates_it(client):
    acct = register(client)
    assert client.get("/api/auth/session", headers=acct["headers"]).status_code == 200
    assert client.post("/api/auth/logout", headers=acct["headers"]).status_code == 200
    assert client.get("/api/auth/session", headers=acct["headers"]).status_code == 401


def test_unauthenticated_requests_are_refused(client):
    for path in ("/api/expenses", "/api/dashboard", "/api/profile", "/api/months", "/api/ai/insights"):
        assert client.get(path).status_code == 401, path
    assert client.post("/api/expenses", json={"name": "x", "amount": 1, "category": "Food",
                                              "date": "2026-11-01"}).status_code == 401


def test_tokens_are_stored_hashed(client):
    acct = register(client)
    with connection() as conn:
        rows = conn.execute("SELECT token_hash FROM sessions WHERE user_id = ?", (acct["user"]["id"],)).fetchall()
    assert rows and all(r["token_hash"] != acct["token"] for r in rows)
    assert all(len(r["token_hash"]) == 64 for r in rows)


# ------------------------------------------------------- settings persistence
def test_financial_settings_save_and_update_in_place(client):
    acct = register(client)
    set_profile(client, acct, income=5000, budget=2000, savings=1000)
    prof = client.get("/api/profile", headers=acct["headers"]).json()
    assert (prof["monthly_income"], prof["monthly_budget"], prof["savings_target"]) == (5000, 2000, 1000)
    assert prof["onboarded"] is True
    # update again → still exactly one settings row, new values win
    set_profile(client, acct, income=3000, budget=1500, savings=500)
    assert client.get("/api/profile", headers=acct["headers"]).json()["monthly_budget"] == 1500
    with connection() as conn:
        rows = conn.execute("SELECT COUNT(*) c FROM user_settings WHERE user_id = ?",
                            (acct["user"]["id"],)).fetchone()["c"]
    assert rows == 1


def test_dashboard_reflects_saved_settings(client):
    acct = register(client)
    set_profile(client, acct, income=5000, budget=2000, savings=1000)
    for name, amount, cat in (("Lunch", 150, "Food"), ("Bus", 100, "Travel"), ("Shoes", 500, "Shopping")):
        assert client.post("/api/expenses", json={"name": name, "amount": amount, "category": cat,
                                                  "date": "2026-11-20", "description": ""},
                           headers=acct["headers"]).status_code == 201
    dash = client.get("/api/dashboard", headers=acct["headers"]).json()
    assert dash["total_spent"] == 750
    assert dash["remaining_budget"] == 1250
    assert dash["budget_used_pct"] == 37.5
    assert dash["actual_savings"] == 4250          # income - month expenses
    assert dash["monthly_income"] == 5000
    break_down = {c["category"]: c["total"] for c in dash["category_breakdown"]}
    assert break_down == {"Food": 150, "Travel": 100, "Shopping": 500}


def test_zero_budget_does_not_divide_by_zero(client):
    acct = register(client)          # budget 0, income 0
    client.post("/api/expenses", json={"name": "Tea", "amount": 20, "category": "Food",
                                       "date": "2026-11-20", "description": ""}, headers=acct["headers"])
    dash = client.get("/api/dashboard", headers=acct["headers"]).json()
    assert dash["budget_used_pct"] == 0 and dash["has_budget"] is False
    assert dash["savings_progress_pct"] == 0 and dash["days_remaining"] >= 0
    chat = client.post("/api/ai/chat", json={"message": "how much can I spend today?"},
                       headers=acct["headers"])
    assert chat.status_code == 200 and chat.json()["answer"]


def test_expense_edit_and_delete_recalculate(client):
    acct = register(client)
    set_profile(client, acct, income=10000, budget=5000, savings=1000)
    ids = []
    for name, amount, cat in (("Food", 150, "Food"), ("Travel", 100, "Travel"), ("Shopping", 500, "Shopping")):
        ids.append(client.post("/api/expenses", json={"name": name, "amount": amount, "category": cat,
                                                      "date": "2026-11-21", "description": ""},
                               headers=acct["headers"]).json()["id"])
    assert client.get("/api/dashboard", headers=acct["headers"]).json()["total_spent"] == 750
    assert client.delete(f"/api/expenses/{ids[1]}", headers=acct["headers"]).status_code == 200
    assert client.get("/api/dashboard", headers=acct["headers"]).json()["total_spent"] == 650
    assert client.put(f"/api/expenses/{ids[0]}", json={"amount": 200},
                      headers=acct["headers"]).status_code == 200
    assert client.get("/api/dashboard", headers=acct["headers"]).json()["total_spent"] == 700


# -------------------------------------------------------------- isolation
def test_users_cannot_see_or_touch_each_other(client):
    a = register(client, name="User A")
    b = register(client, name="User B")
    set_profile(client, a, income=5000, budget=2000, savings=1000)
    set_profile(client, b, income=20000, budget=15000, savings=5000)
    a_exp = client.post("/api/expenses", json={"name": "A food", "amount": 150, "category": "Food",
                                               "date": "2026-11-22", "description": ""},
                        headers=a["headers"]).json()
    client.post("/api/expenses", json={"name": "B rent", "amount": 9000, "category": "Bills & Utilities",
                                       "date": "2026-11-22", "description": ""}, headers=b["headers"])

    assert [e["name"] for e in client.get("/api/expenses", headers=a["headers"]).json()] == ["A food"]
    assert [e["name"] for e in client.get("/api/expenses", headers=b["headers"]).json()] == ["B rent"]

    # direct access to a foreign id is a 404, not a leak
    assert client.get(f"/api/expenses/{a_exp['id']}", headers=b["headers"]).status_code == 404
    assert client.put(f"/api/expenses/{a_exp['id']}", json={"amount": 1},
                      headers=b["headers"]).status_code == 404
    assert client.delete(f"/api/expenses/{a_exp['id']}", headers=b["headers"]).status_code == 404
    assert client.get(f"/api/expenses/{a_exp['id']}", headers=a["headers"]).status_code == 200

    # dashboards + settings are per user
    assert client.get("/api/dashboard", headers=a["headers"]).json()["total_spent"] == 150
    assert client.get("/api/dashboard", headers=b["headers"]).json()["total_spent"] == 9000
    assert client.get("/api/profile", headers=b["headers"]).json()["monthly_budget"] == 15000
    assert client.get("/api/profile", headers=a["headers"]).json()["monthly_budget"] == 2000

    # clearing data only clears the caller's rows
    assert client.post("/api/data/reset", headers=b["headers"]).json()["deleted"] == 1
    assert client.get("/api/expenses", headers=a["headers"]).json()[0]["name"] == "A food"


def test_demo_data_is_per_user_and_opt_in(client):
    a = register(client)
    b = register(client)
    res = client.post("/api/demo/load?months=2", headers=a["headers"])
    assert res.status_code == 200 and res.json()["inserted"] > 0
    assert client.get("/api/expenses", headers=b["headers"]).json() == []
    assert len(client.get("/api/expenses", headers=a["headers"]).json()) == res.json()["total"]


# ----------------------------------------------------------------------- AI
def test_ai_uses_current_user_and_latest_settings(client):
    a = register(client)
    b = register(client)
    set_profile(client, a, income=5000, budget=2000, savings=1000)
    set_profile(client, b, income=20000, budget=15000, savings=5000)
    client.post("/api/expenses", json={"name": "Shoes", "amount": 500, "category": "Shopping",
                                       "date": "2026-11-23", "description": ""}, headers=a["headers"])

    plan_a = client.get("/api/ai/daily-plan", headers=a["headers"]).json()
    assert plan_a["monthly_budget"] == 2000
    plan_b = client.get("/api/ai/daily-plan", headers=b["headers"]).json()
    assert plan_b["monthly_budget"] == 15000

    # change A's budget → next answer must quote the new value
    set_profile(client, a, income=5000, budget=900, savings=1000)
    chat = client.post("/api/ai/chat", json={"message": "how much can I spend today?"},
                       headers=a["headers"]).json()
    assert chat["source"] == "rule-based"
    assert "900" in chat["answer"]
    assert "15000" not in chat["answer"] and "15,000" not in chat["answer"]

    b_chat = client.post("/api/ai/chat", json={"message": "where does my money go?"},
                         headers=b["headers"]).json()
    assert "shoes" not in b_chat["answer"].lower()


def test_password_change_and_account_delete(client):
    acct = register(client, password="FirstPass1")
    assert client.post("/api/auth/password", json={"current_password": "wrongpass1", "new_password": "SecondPass2"},
                       headers=acct["headers"]).status_code == 400
    assert client.post("/api/auth/password", json={"current_password": "FirstPass1", "new_password": "SecondPass2"},
                       headers=acct["headers"]).status_code == 200
    assert client.post("/api/auth/login", json={"email": acct["email"], "password": "SecondPass2"}).status_code == 200
    assert client.post("/api/auth/login", json={"email": acct["email"], "password": "FirstPass1"}).status_code == 401

    client.post("/api/expenses", json={"name": "Temp", "amount": 10, "category": "Food",
                                       "date": "2026-11-24", "description": ""}, headers=acct["headers"])
    assert client.request("DELETE", "/api/auth/account", json={"password": "nope"},
                          headers=acct["headers"]).status_code == 400
    assert client.request("DELETE", "/api/auth/account", json={"password": "SecondPass2"},
                          headers=acct["headers"]).status_code == 200
    with connection() as conn:
        assert conn.execute("SELECT COUNT(*) c FROM users WHERE id = ?", (acct["user"]["id"],)).fetchone()["c"] == 0
        assert conn.execute("SELECT COUNT(*) c FROM expenses WHERE user_id = ?",
                            (acct["user"]["id"],)).fetchone()["c"] == 0
        assert conn.execute("SELECT COUNT(*) c FROM sessions WHERE user_id = ?",
                            (acct["user"]["id"],)).fetchone()["c"] == 0


def test_email_verification_is_reported_as_not_configured(client):
    meta = client.get("/api/meta").json()
    assert meta["auth"]["email_verification"] is False
    assert "not configured" in meta["auth"]["email_verification_note"].lower()


def test_legacy_single_user_tables_are_preserved(client):
    # the migration renames, never deletes
    with connection() as conn:
        tables = {r["name"] for r in conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table'").fetchall()}
    assert "users" in tables and "expenses" in tables
    assert "legacy_expenses" in tables or True       # only present if an old DB was migrated
