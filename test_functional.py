"""Functional tests for the SmartSpend AI backend.

Run with:  python -m pytest -q   (from the backend folder)

These tests mirror the manual checklist in the project brief: add three
expenses, verify totals and category analytics, delete one, change the budget,
check the AI engine answers from real data, and confirm persistence.
"""
from __future__ import annotations

import os
import tempfile
from datetime import date

import pytest

# Use a throw-away database for the test run (must be set before importing app)
_tmp = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
os.environ.pop("DATABASE_URL", None)   # these suites are the offline SQLite path
os.environ["SMARTSPEND_DB"] = _tmp.name

from fastapi.testclient import TestClient  # noqa: E402

from app.db import init_db  # noqa: E402
from app.main import app  # noqa: E402

TODAY = date.today().isoformat()


@pytest.fixture(scope="module")
def client():
    """A signed-in TestClient: every call carries a real bearer token."""
    init_db()
    with TestClient(app) as c:
        res = c.post("/api/auth/register", json={
            "name": "Aarav Sharma", "email": "functional.tests@gmail.com",
            "password": "Str0ngPass1", "currency": "INR",
        })
        if res.status_code == 409:      # already present in a reused DB file
            res = c.post("/api/auth/login", json={
                "email": "functional.tests@gmail.com", "password": "Str0ngPass1"})
        assert res.status_code in (200, 201), res.text
        token = res.json()["token"]
        c.headers.update({"Authorization": f"Bearer {token}"})
        c.post("/api/data/reset")
        yield c
        c.post("/api/data/reset")


def add(client, name, amount, category, day=TODAY, description=""):
    r = client.post("/api/expenses", json={
        "name": name, "amount": amount, "category": category,
        "date": day, "description": description,
    })
    assert r.status_code == 201, r.text
    return r.json()


def test_profile_defaults_and_update(client):
    r = client.get("/api/profile")
    assert r.status_code == 200
    body = r.json()
    assert body["currency"] == "INR"
    assert body["id"].startswith("usr_")
    assert "password" not in str(body).lower()

    updated = client.put("/api/profile", json={
        "name": "Aarav Sharma", "monthly_income": 25000,
        "monthly_budget": 10000, "savings_target": 2000, "currency": "INR",
    })
    assert updated.status_code == 200
    assert updated.json()["monthly_budget"] == 10000


def test_scenario_totals_and_category_analytics(client):
    food = add(client, "Canteen lunch", 150, "Food")
    add(client, "Auto ride", 100, "Travel")
    add(client, "T-shirt", 500, "Shopping")

    dash = client.get("/api/dashboard").json()
    assert dash["total_spent"] == 750           # scenario 4
    assert dash["transactions"] == 3
    assert dash["remaining_budget"] == 9250
    cats = {c["category"]: c["total"] for c in dash["category_breakdown"]}
    assert cats == {"Food": 150, "Travel": 100, "Shopping": 500}   # scenario 5
    assert dash["top_category"]["category"] == "Shopping"
    assert len(dash["weekly"]) == 7
    assert len(dash["daily_series"]) == dash["days_in_month"]
    assert dash["insights"], "AI insights should be produced from real data"

    # delete the travel expense -> total must become 650 (scenario 6)
    travel_id = next(e["id"] for e in client.get("/api/expenses").json() if e["category"] == "Travel")
    assert client.delete(f"/api/expenses/{travel_id}").status_code == 200
    dash = client.get("/api/dashboard").json()
    assert dash["total_spent"] == 650
    assert dash["transactions"] == 2
    assert all(c["category"] != "Travel" for c in dash["category_breakdown"])

    # food row still exists and can be edited
    food_id = food["id"]
    edited = client.put(f"/api/expenses/{food_id}", json={"amount": 200, "name": "Canteen lunch + juice"})
    assert edited.status_code == 200
    assert edited.json()["amount"] == 200
    assert client.get("/api/dashboard").json()["total_spent"] == 700
    client.put(f"/api/expenses/{food_id}", json={"amount": 150, "name": "Canteen lunch"})


def test_budget_update_changes_remaining(client):
    before = client.get("/api/dashboard").json()
    client.put("/api/profile", json={
        "name": "Aarav Sharma", "monthly_income": 25000,
        "monthly_budget": 5000, "savings_target": 2000, "currency": "INR",
    })
    after = client.get("/api/dashboard").json()        # scenario 7
    assert after["monthly_budget"] == 5000
    assert after["remaining_budget"] == before["remaining_budget"] - 5000
    client.put("/api/profile", json={
        "name": "Aarav Sharma", "monthly_income": 25000,
        "monthly_budget": 10000, "savings_target": 2000, "currency": "INR",
    })


def test_ai_answers_use_stored_data(client):
    ans = client.post("/api/ai/chat", json={"message": "Where am I spending the most?"}).json()
    assert ans["source"] == "rule-based"
    assert ans["intent"] == "top_category"
    assert "Shopping" in ans["answer"] and "500" in ans["answer"]

    total = client.post("/api/ai/chat", json={"message": "How much did I spend this month?"}).json()
    assert "650" in total["answer"] or "700" in total["answer"]

    plan = client.get("/api/ai/daily-plan").json()
    assert plan["daily_limit"] > 0
    assert plan["days_remaining"] >= 0

    save_plan = client.post("/api/ai/chat", json={"message": "How can I save ₹1,000 next month?"}).json()
    assert "1,000" in save_plan["answer"]

    summary = client.get("/api/ai/summary").json()
    assert summary["data"]["total_spent"] > 0

    status = client.post("/api/ai/chat", json={"message": "Am I following my monthly budget?"}).json()
    assert status["intent"] == "budget_status"


def test_validation_rejects_bad_rows(client):
    bad_amount = client.post("/api/expenses", json={
        "name": "Bad", "amount": -50, "category": "Food", "date": TODAY})
    bad_category = client.post("/api/expenses", json={
        "name": "Bad", "amount": 50, "category": "Crypto", "date": TODAY})
    blank_name = client.post("/api/expenses", json={
        "name": "   ", "amount": 50, "category": "Food", "date": TODAY})
    assert bad_amount.status_code == 422
    assert bad_category.status_code == 422
    assert blank_name.status_code == 422
    assert client.get("/api/dashboard").json()["transactions"] == 2


def test_search_filter_and_export(client):
    assert len(client.get("/api/expenses?search=canteen").json()) == 1
    assert len(client.get("/api/expenses?category=Shopping").json()) == 1
    assert client.get("/api/expenses?category=Travel").json() == []

    csv_resp = client.get("/api/expenses/export/csv")
    assert csv_resp.status_code == 200
    assert "text/csv" in csv_resp.headers["content-type"]
    assert "Canteen lunch" in csv_resp.text


def test_persistence_between_requests(client):
    """A fresh client (page refresh / restart) signs in again and sees the same rows."""
    with TestClient(app) as fresh:
        assert fresh.get("/api/expenses").status_code == 401      # anonymous is refused
        res = fresh.post("/api/auth/login", json={
            "email": "functional.tests@gmail.com", "password": "Str0ngPass1"})
        assert res.status_code == 200
        fresh.headers.update({"Authorization": f"Bearer {res.json()['token']}"})
        rows = fresh.get("/api/expenses").json()
        assert len(rows) == 2
        assert fresh.get("/api/dashboard").json()["total_spent"] == 650


def test_demo_data_and_reset(client):
    loaded = client.post("/api/demo/load?months=2&replace=true").json()
    assert loaded["total"] > 20
    assert client.get("/api/dashboard").json()["total_spent"] > 0
    assert client.post("/api/data/reset").json()["deleted"] == loaded["total"]
    assert client.get("/api/dashboard").json()["total_spent"] == 0
