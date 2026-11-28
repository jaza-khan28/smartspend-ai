"""Aggregation / analytics helpers.

Every number in the app is derived here from rows stored in SQLite — nothing is
hardcoded. The same helpers feed the dashboard API and the AI engine so the
assistant can never disagree with the charts.
"""
from __future__ import annotations

import calendar
from collections import defaultdict
from datetime import date, datetime, timedelta, timezone
from typing import Iterable, Optional

from .db import CATEGORIES

CURRENCY_SYMBOLS = {"INR": "₹", "USD": "$", "EUR": "€", "GBP": "£"}
DAY_LABELS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
MONTH_NAMES = ["January", "February", "March", "April", "May", "June", "July",
               "August", "September", "October", "November", "December"]


# ----------------------------------------------------------------- iso helpers
def to_date(value) -> date:
    if isinstance(value, date):
        return value
    return date.fromisoformat(str(value)[:10])


def month_key(value) -> str:
    d = to_date(value)
    return f"{d.year:04d}-{d.month:02d}"


def shift_month(ym: str, delta: int) -> str:
    y, m = int(ym[:4]), int(ym[5:7])
    m += delta
    while m < 1:
        m += 12
        y -= 1
    while m > 12:
        m -= 12
        y += 1
    return f"{y:04d}-{m:02d}"


def month_label(ym: str) -> str:
    return f"{MONTH_NAMES[int(ym[5:7]) - 1]} {ym[:4]}"


def days_in_month(ym: str) -> int:
    return calendar.monthrange(int(ym[:4]), int(ym[5:7]))[1]


def money(value: float, currency: str = "INR", decimals: int = 0) -> str:
    symbol = CURRENCY_SYMBOLS.get(currency, "₹")
    if decimals:
        return f"{symbol}{value:,.{decimals}f}"
    return f"{symbol}{round(value):,}"


# ------------------------------------------------------------------ aggregates
def expenses_in_month(expenses: Iterable[dict], ym: str) -> list[dict]:
    return [e for e in expenses if month_key(e["date"]) == ym]


def total_of(expenses: Iterable[dict]) -> float:
    return round(sum(float(e["amount"]) for e in expenses), 2)


def by_category(expenses: Iterable[dict]) -> dict[str, dict]:
    agg: dict[str, dict] = {}
    for e in expenses:
        cat = e["category"]
        bucket = agg.setdefault(cat, {"category": cat, "total": 0.0, "count": 0})
        bucket["total"] = round(bucket["total"] + float(e["amount"]), 2)
        bucket["count"] += 1
    return agg


def category_breakdown(cur: list[dict], prev: list[dict]) -> list[dict]:
    cur_agg = by_category(cur)
    prev_agg = by_category(prev)
    total = total_of(cur) or 1.0
    out = []
    for cat in CATEGORIES:
        c = cur_agg.get(cat)
        p = prev_agg.get(cat)
        if not c and not p:
            continue
        c_total = c["total"] if c else 0.0
        p_total = p["total"] if p else 0.0
        change_pct = None
        if p_total > 0:
            change_pct = round((c_total - p_total) / p_total * 100, 1)
        elif c_total > 0:
            change_pct = None  # new spending, no baseline
        out.append({
            "category": cat,
            "total": c_total,
            "count": c["count"] if c else 0,
            "pct": round(c_total / total * 100, 1),
            "prev_total": p_total,
            "change_pct": change_pct,
        })
    out.sort(key=lambda r: r["total"], reverse=True)
    return out


def daily_series(expenses: list[dict], ym: str) -> list[dict]:
    n = days_in_month(ym)
    totals: dict[int, float] = defaultdict(float)
    for e in expenses:
        totals[to_date(e["date"]).day] += float(e["amount"])
    return [
        {"day": d, "label": str(d), "total": round(totals.get(d, 0.0), 2)}
        for d in range(1, n + 1)
    ]


def last_n_days(expenses: list[dict], anchor: date, n: int = 7) -> list[dict]:
    totals: dict[str, float] = defaultdict(float)
    for e in expenses:
        totals[to_date(e["date"]).isoformat()] += float(e["amount"])
    out = []
    for i in range(n - 1, -1, -1):
        d = anchor - timedelta(days=i)
        out.append({
            "date": d.isoformat(),
            "label": DAY_LABELS[d.weekday()],
            "short_label": f"{DAY_LABELS[d.weekday()]} {d.day}",
            "total": round(totals.get(d.isoformat(), 0.0), 2),
        })
    return out


def weekly_series(expenses: list[dict], anchor: date, weeks: int = 8) -> list[dict]:
    """Monday-based weekly buckets ending with the week that contains `anchor`."""
    start_of_week = anchor - timedelta(days=anchor.weekday())
    buckets = []
    for i in range(weeks - 1, -1, -1):
        w_start = start_of_week - timedelta(weeks=i)
        w_end = w_start + timedelta(days=6)
        total = sum(
            float(e["amount"])
            for e in expenses
            if w_start <= to_date(e["date"]) <= w_end
        )
        buckets.append({
            "week_start": w_start.isoformat(),
            "label": f"{w_start.day} {MONTH_NAMES[w_start.month - 1][:3]}",
            "range": f"{w_start.day} {MONTH_NAMES[w_start.month - 1][:3]} – {w_end.day} {MONTH_NAMES[w_end.month - 1][:3]}",
            "total": round(total, 2),
            "is_current": i == 0,
        })
    return buckets


def month_totals_series(expenses: list[dict], anchor: date, months: int = 6) -> list[dict]:
    cur = month_key(anchor)
    out = []
    for i in range(months - 1, -1, -1):
        ym = shift_month(cur, -i)
        total = total_of(expenses_in_month(expenses, ym))
        out.append({"month": ym, "label": MONTH_NAMES[int(ym[5:7]) - 1][:3], "total": total})
    return out


def weekday_pattern(expenses: list[dict], ym: str) -> list[dict]:
    totals = defaultdict(float)
    counts = defaultdict(int)
    for e in expenses_in_month(expenses, ym):
        wd = to_date(e["date"]).weekday()
        totals[wd] += float(e["amount"])
        counts[wd] += 1
    return [{"label": DAY_LABELS[i], "total": round(totals.get(i, 0.0), 2), "count": counts.get(i, 0)} for i in range(7)]


# --------------------------------------------------------------- main summary
def build_summary(profile: dict, expenses: list[dict], anchor: Optional[date] = None,
                  month: Optional[str] = None) -> dict:
    """One canonical snapshot used by the dashboard, analytics page and AI."""
    anchor = anchor or date.today()
    ym = month or month_key(anchor)
    is_current = ym == month_key(anchor)

    cur_all = expenses_in_month(expenses, ym)
    prev_ym = shift_month(ym, -1)
    prev_all = expenses_in_month(expenses, prev_ym)

    total = total_of(cur_all)
    prev_total = total_of(prev_all)
    budget = float(profile["monthly_budget"])
    currency = profile.get("currency", "INR")
    dim = days_in_month(ym)

    if is_current:
        elapsed = anchor.day
    elif ym < month_key(anchor):
        elapsed = dim
    else:
        elapsed = 0

    remaining = round(budget - total, 2)
    days_remaining = max(dim - elapsed, 0) if is_current else (dim if ym > month_key(anchor) else 0)
    avg_daily = round(total / elapsed, 2) if elapsed else 0.0
    projected = round(avg_daily * dim, 2) if elapsed else 0.0

    # spend today
    today_total = total_of([e for e in cur_all if to_date(e["date"]) == anchor]) if is_current else 0.0
    week = last_n_days(cur_all if is_current else prev_all, anchor if is_current else to_date(f"{ym}-{dim:02d}"), 7)

    breakdown = category_breakdown(cur_all, prev_all)
    top = breakdown[0] if breakdown else None

    savings_target = float(profile.get("savings_target") or 0)
    income = profile.get("monthly_income")
    income = float(income) if income not in (None, "") else 0.0
    under_budget = max(budget - total, 0.0)

    # Actual savings = income - expenses for the month being viewed. When the user
    # has not entered an income yet we fall back to "budget - expenses" (the money
    # not spent) and say so, instead of inventing a number.
    if income > 0:
        actual_savings = round(income - total, 2)
        savings_basis = "income"
    else:
        actual_savings = round(under_budget, 2)
        savings_basis = "budget"
    savings_progress = (round(min(max(actual_savings, 0.0) / savings_target * 100, 100), 1)
                        if savings_target > 0 else 0.0)
    savings_remaining = round(max(savings_target - max(actual_savings, 0.0), 0.0), 2) if savings_target else 0.0

    # budget health: pace vs time
    time_pct = round(elapsed / dim * 100, 1) if dim else 0.0
    spend_pct = round(total / budget * 100, 1) if budget else 0.0
    on_track = spend_pct <= time_pct

    daily_limit = round(remaining / days_remaining, 2) if days_remaining > 0 and remaining > 0 else 0.0

    largest_day = max((d for d in daily_series(cur_all, ym)), key=lambda d: d["total"], default=None)

    months_available = sorted({month_key(e["date"]) for e in expenses})
    if is_current and month_key(anchor) not in months_available:
        months_available.append(month_key(anchor))
        months_available.sort()

    return {
        "month": ym,
        "month_label": month_label(ym),
        "is_current_month": is_current,
        "today": anchor.isoformat(),
        "currency": currency,
        "profile_name": profile.get("name", "Student"),
        "total_spent": total,
        "transactions": len(cur_all),
        "monthly_budget": budget,
        "remaining_budget": remaining,
        "budget_used_pct": spend_pct,
        "time_elapsed_pct": time_pct,
        "on_track": on_track,
        "days_in_month": dim,
        "days_elapsed": elapsed,
        "days_remaining": days_remaining,
        "avg_daily": avg_daily,
        "projected_spend": projected,
        "today_spent": today_total,
        "daily_limit": daily_limit,
        "savings_target": savings_target,
        "savings_progress_pct": savings_progress,
        "savings_basis": savings_basis,
        "actual_savings": actual_savings,
        "savings_remaining": savings_remaining,
        "under_budget": round(under_budget, 2),
        "monthly_income": income if income > 0 else None,
        "has_budget": budget > 0,
        "has_income": income > 0,
        "total_expenses_all": total_of(expenses),
        "budget_utilization_pct": spend_pct,
        "prev_month": prev_ym,
        "prev_month_label": month_label(prev_ym),
        "prev_total": prev_total,
        "month_change_pct": round((total - prev_total) / prev_total * 100, 1) if prev_total > 0 else None,
        "category_breakdown": breakdown,
        "top_category": top,
        "weekly": week,
        "daily_series": daily_series(cur_all, ym),
        "weekly_series": weekly_series(expenses, anchor, 8),
        "monthly_series": month_totals_series(expenses, anchor, 6),
        "weekday_pattern": weekday_pattern(cur_all, ym),
        "largest_day": largest_day,
        "top_expenses": sorted(
            [{"id": e.get("id"), "name": e["name"], "amount": e["amount"],
              "category": e["category"], "date": e["date"]} for e in cur_all],
            key=lambda e: e["amount"], reverse=True,
        )[:5],
        "months_available": months_available,
        "expense_count_total": len(expenses),
    }


def parse_anchor(value: Optional[str]) -> Optional[date]:
    if not value:
        return None
    try:
        return date.fromisoformat(value[:10])
    except ValueError:
        return None


def now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")
