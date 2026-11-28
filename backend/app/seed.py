"""Demo data generator — same shape as real rows, so the whole app can be
demonstrated on a fresh install without hand-typing 40 expenses."""
from __future__ import annotations

import random
from datetime import date, timedelta

TEMPLATES = [
    ("Canteen lunch", "Food", 60, 140, "College canteen"),
    ("Swiggy order", "Food", 180, 420, "Late night dinner"),
    ("Grocery run", "Food", 300, 900, "Monthly groceries"),
    ("Tea & snacks", "Food", 30, 90, ""),
    ("Auto to campus", "Travel", 30, 80, "Daily commute"),
    ("Metro card recharge", "Travel", 200, 500, "Delhi metro"),
    ("Bus ticket home", "Travel", 350, 900, "Weekend trip"),
    ("Cab ride", "Travel", 120, 320, "Late class"),
    ("T-shirt", "Shopping", 400, 1200, "Sale purchase"),
    ("Headphones", "Shopping", 900, 2400, "Replaced old pair"),
    ("Stationery", "Shopping", 80, 260, "Notebooks and pens"),
    ("Online course", "Education", 400, 1500, "DSA course"),
    ("Reference book", "Education", 250, 800, "Semester textbook"),
    ("Printouts", "Education", 20, 90, "Lab records"),
    ("Movie ticket", "Entertainment", 150, 400, "Weekend show"),
    ("Spotify", "Entertainment", 59, 119, "Subscription"),
    ("Gaming top-up", "Entertainment", 100, 600, ""),
    ("Medicine", "Healthcare", 80, 450, "Pharmacy"),
    ("Doctor visit", "Healthcare", 300, 900, "Clinic consultation"),
    ("Mobile recharge", "Bills & Utilities", 199, 399, "Prepaid plan"),
    ("Hostel electricity", "Bills & Utilities", 250, 700, "Shared bill"),
    ("Wi-Fi bill", "Bills & Utilities", 300, 600, "Monthly broadband"),
    ("Gift for friend", "Others", 200, 700, "Birthday present"),
    ("Laundry", "Others", 60, 180, ""),
]


def generate(anchor: date, months: int = 2, seed: int = 42) -> list[dict]:
    rnd = random.Random(seed)
    rows: list[dict] = []
    for back in range(months - 1, -1, -1):
        # first day of the target month
        y, m = anchor.year, anchor.month - back
        while m < 1:
            m += 12
            y -= 1
        first = date(y, m, 1)
        last_day = (date(y + (m == 12), (m % 12) + 1, 1) - timedelta(days=1)).day
        max_day = min(last_day, anchor.day) if back == 0 else last_day
        # ~2 spends per elapsed day in the current month, ~2 per day of full month
        count = min(int(max_day * 1.9), 45)
        for _ in range(count):
            name, category, lo, hi, note = rnd.choice(TEMPLATES)
            amount = round(rnd.uniform(lo, hi) / 5) * 5
            day = rnd.randint(1, max(1, max_day))
            rows.append({
                "name": name,
                "amount": float(amount),
                "category": category,
                "date": date(y, m, day).isoformat(),
                "description": note,
            })
    rows.sort(key=lambda r: r["date"])
    return rows
