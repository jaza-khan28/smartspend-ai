"""PostgreSQL (Supabase) parity tests — run against a REAL Postgres database.

These are skipped unless ``TEST_DATABASE_URL`` points at a PostgreSQL instance:

    TEST_DATABASE_URL=postgresql://postgres:pass@localhost:5432/sp_test \\
        python -m pytest tests/test_postgres_parity.py -q

    # against your Supabase project (use a throw-away project or the same DB):
    TEST_DATABASE_URL="$DATABASE_URL" python -m pytest tests/test_postgres_parity.py -q

They cover the acceptance list: registration, login, logout/re-login, two users with
separate financial data, expense add/edit/delete, income + budget updates, total and
savings maths, AI answers built from the caller's own rows, schema/migration
idempotency and database-level isolation (RLS + foreign keys).
"""
from __future__ import annotations

import os
import time
import uuid

import pytest

TEST_DATABASE_URL = os.getenv("TEST_DATABASE_URL", "").strip()
pytestmark = pytest.mark.skipif(not TEST_DATABASE_URL,
                                reason="set TEST_DATABASE_URL to run the PostgreSQL suite")

os.environ["DATABASE_URL"] = TEST_DATABASE_URL
os.environ.pop("SMARTSPEND_DB", None)
os.environ.pop("OPENAI_API_KEY", None)

from fastapi.testclient import TestClient  # noqa: E402

from app.db import ENGINE, apply_migrations, connection, db_info, init_db  # noqa: E402

# The engine is fixed when `app.db` is first imported. If another suite already
# imported it against SQLite, this module cannot switch engines mid-process — say so
# clearly instead of failing with confusing assertions.
if ENGINE != "postgres":
    pytest.skip("run the PostgreSQL suite on its own: "
                "TEST_DATABASE_URL=postgresql://… python -m pytest tests/test_postgres_parity.py",
                allow_module_level=True)

from app.main import app  # noqa: E402

PW = "Str0ngPass!2026"
TODAY = time.strftime("%Y-%m-%d")


def _email(tag: str) -> str:
    return f"pg.{tag}.{uuid.uuid4().hex[:10]}@example.com"


def _clean_tables() -> None:
    with connection() as conn:
        conn.execute("DELETE FROM expenses")
        conn.execute("DELETE FROM sessions")
        conn.execute("DELETE FROM user_settings")
        conn.execute("DELETE FROM users")


@pytest.fixture(scope="module")
def client():
    init_db()
    with TestClient(app) as c:
        yield c
    _clean_tables()


@pytest.fixture()
def fresh(client):
    _clean_tables()
    return client


def auth(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}


def register(c: TestClient, tag: str, currency: str = "INR"):
    email = _email(tag)
    res = c.post("/api/auth/register", json={"name": f"PG {tag}", "email": email,
                                             "password": PW, "currency": currency})
    assert res.status_code == 201, res.text
    return res.json(), email


# ------------------------------------------------------------------ engine + schema
def test_engine_really_is_postgres(fresh):
    assert ENGINE == "postgres"
    info = db_info()
    assert info["engine"] == "postgres" and info["durable"] is True
    assert "001_init" in info["migrations"]
    assert info["version"].startswith("PostgreSQL")


def test_migrations_are_idempotent(fresh):
    before = db_info()["migrations"]
    assert apply_migrations() == []          # nothing left to apply
    init_db()                                # re-running must not raise or duplicate
    assert db_info()["migrations"] == before


def test_timestamps_and_identity_work(fresh):
    data, _ = register(fresh, "identity")
    tok = data["token"]
    res = fresh.post("/api/expenses", headers=auth(tok),
                     json={"name": "Identity", "amount": 10, "category": "Food",
                           "date": TODAY, "description": ""})
    assert res.status_code == 201, res.text
    body = res.json()
    assert isinstance(body["id"], int) and body["id"] > 0
    with connection() as conn:
        row = conn.execute("SELECT created_at, updated_at FROM expenses WHERE id = ?",
                           (body["id"],)).fetchone()
    assert row["created_at"].endswith("+00:00") and row["updated_at"].endswith("+00:00")


def test_rls_is_enabled_on_every_table(fresh):
    with connection() as conn:
        rows = conn.execute(
            "SELECT relname, relrowsecurity FROM pg_class "
            "WHERE relname IN ('users','user_settings','sessions','expenses')"
        ).fetchall()
    assert {r["relname"] for r in rows} == {"users", "user_settings", "sessions", "expenses"}
    assert all(r["relrowsecurity"] for r in rows), "RLS must stay on (Supabase anon key safety)"


# -------------------------------------------------------------------------- auth
def test_registration_creates_zeroed_rows(fresh):
    data, email = register(fresh, "zero")
    uid = data["user"]["id"]
    assert (data["profile"]["monthly_income"], data["profile"]["monthly_budget"],
            data["profile"]["savings_target"]) == (0, 0, 0)
    assert data["profile"]["onboarded"] is False
    with connection() as conn:
        settings = conn.execute("SELECT * FROM user_settings WHERE user_id = ?", (uid,)).fetchone()
        expenses = conn.execute("SELECT COUNT(*) AS n FROM expenses WHERE user_id = ?",
                                (uid,)).fetchone()
    assert settings["monthly_income"] == 0 and settings["monthly_budget"] == 0
    assert expenses["n"] == 0
    assert email.lower() == email


def test_duplicate_email_is_rejected_case_insensitively(fresh):
    _, email = register(fresh, "dup")
    res = fresh.post("/api/auth/register", json={"name": "Dup", "email": email.upper(),
                                                 "password": PW, "currency": "INR"})
    assert res.status_code == 409, res.text


def test_login_logout_login(fresh):
    data, email = register(fresh, "session")
    uid = data["user"]["id"]

    bad = fresh.post("/api/auth/login", json={"email": email, "password": "WrongPass!123"})
    assert bad.status_code == 401

    ok = fresh.post("/api/auth/login", json={"email": email, "password": PW})
    assert ok.status_code == 200
    tok = ok.json()["token"]
    assert ok.json()["user"]["id"] == uid

    assert fresh.get("/api/profile", headers=auth(tok)).status_code == 200
    assert fresh.post("/api/auth/logout", headers=auth(tok)).status_code == 200
    assert fresh.get("/api/profile", headers=auth(tok)).status_code == 401

    again = fresh.post("/api/auth/login", json={"email": email, "password": PW})
    assert again.status_code == 200 and again.json()["user"]["id"] == uid


def test_password_is_hashed_not_plaintext(fresh):
    data, _ = register(fresh, "hash")
    with connection() as conn:
        row = conn.execute("SELECT password_hash FROM users WHERE id = ?",
                           (data["user"]["id"],)).fetchone()
    assert row["password_hash"].startswith("scrypt$")
    assert PW not in row["password_hash"]


# ------------------------------------------------------------ user-owned finances
def test_profile_updates_persist(fresh):
    data, _ = register(fresh, "profile")
    tok = data["token"]
    res = fresh.put("/api/profile", headers=auth(tok),
                    json={"name": "PG Profile", "monthly_income": 5000,
                          "monthly_budget": 2000, "savings_target": 1000, "currency": "INR"})
    assert res.status_code == 200
    again = fresh.get("/api/profile", headers=auth(tok)).json()
    assert (again["monthly_income"], again["monthly_budget"], again["savings_target"]) == \
           (5000, 2000, 1000)
    with connection() as conn:
        row = conn.execute("SELECT * FROM user_settings WHERE user_id = ?",
                           (data["user"]["id"],)).fetchone()
    assert (row["monthly_income"], row["monthly_budget"], row["savings_target"]) == (5000, 2000, 1000)


def test_expense_crud_and_totals(fresh):
    data, _ = register(fresh, "crud")
    tok = data["token"]
    h = auth(tok)
    fresh.put("/api/profile", headers=h, json={"name": "CRUD", "monthly_income": 5000,
                                               "monthly_budget": 2000, "savings_target": 1000,
                                               "currency": "INR"})

    created = []
    for name, amount, cat in (("Canteen", 120, "Food"), ("Cab", 180, "Travel"),
                              ("Book", 300, "Education")):
        res = fresh.post("/api/expenses", headers=h,
                         json={"name": name, "amount": amount, "category": cat,
                               "date": TODAY, "description": ""})
        assert res.status_code == 201, res.text
        created.append(res.json()["id"])

    dash = fresh.get("/api/dashboard", headers=h).json()
    assert dash["total_spent"] == 600 and dash["transactions"] == 3
    assert dash["remaining_budget"] == 1400
    assert dash["budget_used_pct"] == 30.0
    assert {c["category"] for c in dash["category_breakdown"]} == {"Food", "Travel", "Education"}

    edited = fresh.put(f"/api/expenses/{created[0]}", headers=h,
                       json={"amount": 220, "category": "Shopping"})
    assert edited.status_code == 200 and edited.json()["amount"] == 220
    dash = fresh.get("/api/dashboard", headers=h).json()
    assert dash["total_spent"] == 700

    assert fresh.delete(f"/api/expenses/{created[1]}", headers=h).status_code == 200
    dash = fresh.get("/api/dashboard", headers=h).json()
    assert dash["total_spent"] == 520 and dash["transactions"] == 2

    with connection() as conn:
        n = conn.execute("SELECT COUNT(*) AS n FROM expenses WHERE user_id = ?",
                         (data["user"]["id"],)).fetchone()["n"]
    assert n == 2


def test_two_users_are_fully_isolated(fresh):
    a, _ = register(fresh, "iso-a")
    b, _ = register(fresh, "iso-b")
    ha, hb = auth(a["token"]), auth(b["token"])
    fresh.put("/api/profile", headers=ha, json={"name": "A", "monthly_income": 5000,
                                                "monthly_budget": 2000, "savings_target": 1000,
                                                "currency": "INR"})
    exp = fresh.post("/api/expenses", headers=ha,
                     json={"name": "A only", "amount": 500, "category": "Shopping",
                           "date": TODAY, "description": "private"}).json()

    # B sees nothing of A's
    assert fresh.get("/api/dashboard", headers=hb).json()["total_spent"] == 0
    assert fresh.get("/api/expenses", headers=hb).json() == []
    assert fresh.get("/api/profile", headers=hb).json()["monthly_budget"] == 0
    for method in ("get", "put", "delete"):
        res = getattr(fresh, method)(f"/api/expenses/{exp['id']}", headers=hb) \
            if method != "put" else \
            fresh.put(f"/api/expenses/{exp['id']}", headers=hb, json={"amount": 1})
        assert res.status_code == 404, (method, res.status_code)

    # A's rows are untouched by B's attempts
    with connection() as conn:
        row = conn.execute("SELECT amount FROM expenses WHERE id = ?", (exp["id"],)).fetchone()
        settings = conn.execute("SELECT monthly_budget FROM user_settings WHERE user_id = ?",
                                (a["user"]["id"],)).fetchone()
    assert row["amount"] == 500 and settings["monthly_budget"] == 2000


def test_ai_uses_only_the_callers_rows(fresh):
    a, _ = register(fresh, "ai-a")
    b, _ = register(fresh, "ai-b")
    ha, hb = auth(a["token"]), auth(b["token"])
    fresh.post("/api/expenses", headers=ha,
               json={"name": "A laptop", "amount": 900, "category": "Education",
                     "date": TODAY, "description": ""})
    fresh.post("/api/expenses", headers=hb,
               json={"name": "B lunch", "amount": 90, "category": "Food",
                     "date": TODAY, "description": ""})

    ia = fresh.get("/api/ai/insights", headers=ha).json()
    ib = fresh.get("/api/ai/insights", headers=hb).json()
    text_a = str(ia).lower()
    text_b = str(ib).lower()
    assert "education" in text_a and "food" not in text_a
    assert "food" in text_b and "education" not in text_b

    ans_a = fresh.post("/api/ai/chat", headers=ha,
                       json={"message": "Where am I spending the most?"}).json()
    ans_b = fresh.post("/api/ai/chat", headers=hb,
                       json={"message": "Where am I spending the most?"}).json()
    assert "education" in ans_a["answer"].lower()
    assert "food" in ans_b["answer"].lower()
    assert ans_a["source"] in ("rule-based", "llm")


def test_savings_math(fresh):
    data, _ = register(fresh, "savings")
    h = auth(data["token"])
    fresh.put("/api/profile", headers=h, json={"name": "Save", "monthly_income": 5000,
                                               "monthly_budget": 2000, "savings_target": 1000,
                                               "currency": "INR"})
    fresh.post("/api/expenses", headers=h, json={"name": "Spend", "amount": 500,
                                                 "category": "Food", "date": TODAY,
                                                 "description": ""})
    dash = fresh.get("/api/dashboard", headers=h).json()
    assert dash["remaining_budget"] == 1500
    assert dash["actual_savings"] == 4500          # income − spent (5000 − 500)
    assert dash["savings_target"] == 1000
    assert dash["savings_progress_pct"] == 100.0   # capped at 100
    assert dash["under_budget"] == 1500            # budget − spent (2000 − 500)


def test_deleting_account_cascades_rows(fresh):
    data, email = register(fresh, "cascade")
    h = auth(data["token"])
    fresh.post("/api/expenses", headers=h, json={"name": "x", "amount": 5,
                                                 "category": "Food", "date": TODAY,
                                                 "description": ""})
    uid = data["user"]["id"]
    assert fresh.request("DELETE", "/api/auth/account", headers=h,
                         json={"password": PW}).status_code == 200
    with connection() as conn:
        u = conn.execute("SELECT COUNT(*) AS n FROM users WHERE id = ?", (uid,)).fetchone()["n"]
        e = conn.execute("SELECT COUNT(*) AS n FROM expenses WHERE user_id = ?", (uid,)).fetchone()["n"]
        s = conn.execute("SELECT COUNT(*) AS n FROM user_settings WHERE user_id = ?", (uid,)).fetchone()["n"]
        sess = conn.execute("SELECT COUNT(*) AS n FROM sessions WHERE user_id = ?", (uid,)).fetchone()["n"]
    assert (u, e, s, sess) == (0, 0, 0, 0)
