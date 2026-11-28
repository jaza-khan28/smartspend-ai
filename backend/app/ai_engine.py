"""SmartSpend AI — financial intelligence layer.

Two things live here:

1. `RuleBasedEngine` — a deterministic financial-analysis engine. It reads the
   user's real stored expenses + profile and produces insights, a monthly
   summary, a daily budget plan and answers to natural-language questions via
   keyword/intent matching. This is what runs by default and every number it
   quotes comes from SQLite.

2. `LLMProvider` — an *optional* adapter. If OPENAI_API_KEY (or a compatible
   base URL) is configured on the server, the engine sends the same factual
   context to the model; the response is then labelled `source: "llm"`.
   Without a key the app never pretends an LLM answered: `source` is always
   `"rule-based"` and the UI shows that badge honestly.

No API keys are ever stored in or sent to the frontend.
"""
from __future__ import annotations

import json
import os
import re
from datetime import date
from typing import Optional

from .analytics import build_summary, money

CATEGORY_TIPS = {
    "Food": "Cook at home 2–3 extra days a week and cap food-delivery orders — food is usually the easiest category to trim.",
    "Shopping": "Try a 48-hour rule before non-essential purchases; add items to a wishlist instead of buying instantly.",
    "Travel": "Combine trips, use public transport or share rides, and book tickets in advance for lower fares.",
    "Entertainment": "Rotate subscriptions instead of keeping all of them active, and look for student discounts.",
    "Education": "Use free resources first (library, open courseware) and buy only material you will finish.",
    "Healthcare": "Keep a small health buffer and prefer generic medicines — planned care is cheaper than emergency care.",
    "Bills & Utilities": "Track your recurring bills: switching plans or unplugging idle devices cuts this quietly every month.",
    "Others": "Give these one-off spends a name and a category — untracked money is the hardest to control.",
}


# --------------------------------------------------------------------- helpers
def _pct(part: float, whole: float) -> float:
    return round(part / whole * 100, 1) if whole else 0.0


def _signed(value: float) -> str:
    return f"+{value}" if value > 0 else f"{value}"


class RuleBasedEngine:
    def __init__(self, profile: dict, expenses: list[dict], anchor: Optional[date] = None,
                 month: Optional[str] = None):
        self.profile = profile
        self.expenses = expenses
        self.anchor = anchor or date.today()
        self.currency = profile.get("currency", "INR")
        self.s = build_summary(profile, expenses, anchor=self.anchor, month=month)

    # ------------------------------------------------------------- formatting
    def m(self, value: float, decimals: int = 0) -> str:
        return money(value, self.currency, decimals)

    # --------------------------------------------------------------- insights
    def insights(self) -> list[dict]:
        s = self.s
        out: list[dict] = []
        cur_total = s["total_spent"]
        budget = s["monthly_budget"]

        if not self.expenses:
            return [{
                "id": "empty",
                "type": "info",
                "icon": "Sparkles",
                "title": "No data to analyse yet",
                "message": "Add your first expense (or load the demo data) and I will start analysing your real spending patterns instantly.",
                "metric": None,
            }]

        # 1. Budget pace — the most important signal
        if cur_total == 0 and s["is_current_month"]:
            out.append({
                "id": "no-spend",
                "type": "success",
                "icon": "ShieldCheck",
                "title": "Clean slate this month",
                "message": f"You have not recorded any expense in {s['month_label']} yet. Your full budget of {self.m(budget)} is intact — recording even small spends keeps the analysis honest.",
                "metric": self.m(budget),
            })
        elif s["budget_used_pct"] > 100:
            over = cur_total - budget
            out.append({
                "id": "over-budget",
                "type": "danger",
                "icon": "TriangleAlert",
                "title": "You are over budget",
                "message": f"You have spent {self.m(cur_total)} against a budget of {self.m(budget)} — that is {self.m(over)} over ({s['budget_used_pct']}% used) with {s['days_remaining']} day(s) left in {s['month_label']}. Pause discretionary categories like {self._discretionary().lower()} for the rest of the month to limit the damage.",
                "metric": f"{self.m(over)} over",
            })
        elif not s["on_track"]:
            gap = round(s["budget_used_pct"] - s["time_elapsed_pct"], 1)
            out.append({
                "id": "pace-warning",
                "type": "warning",
                "icon": "Gauge",
                "title": "Spending ahead of the calendar",
                "message": f"{s['days_elapsed']} of {s['days_in_month']} days have passed ({s['time_elapsed_pct']}% of the month) but you have used {s['budget_used_pct']}% of your budget. At this pace the month is projected to end at {self.m(s['projected_spend'])}, which is {self.m(max(s['projected_spend'] - budget, 0))} above your limit. Keep daily spends under {self.m(s['daily_limit'])} to recover.",
                "metric": f"{gap}% ahead of pace",
            })
        else:
            out.append({
                "id": "on-track",
                "type": "success",
                "icon": "ShieldCheck",
                "title": "You are on track",
                "message": f"Only {s['budget_used_pct']}% of your budget is used while {s['time_elapsed_pct']}% of the month has passed. Keep daily spends under {self.m(s['daily_limit'])} and you will finish with about {self.m(max(s['remaining_budget'], 0))} to spare.",
                "metric": f"{self.m(max(s['remaining_budget'], 0))} left",
            })

        # 2. Highest category
        top = s["top_category"]
        if top and top["total"] > 0:
            out.append({
                "id": "top-category",
                "type": "info",
                "icon": "PieChart",
                "title": f"{top['category']} is your biggest expense",
                "message": f"You have spent {self.m(top['total'])} on {top['category']} across {top['count']} transaction(s) — that is {top['pct']}% of this month's spending."
                              + (f" This is {abs(top['change_pct'])}% {'more' if (top['change_pct'] or 0) > 0 else 'less'} than {s['prev_month_label']}." if top["change_pct"] is not None else ""),
                "metric": f"{top['pct']}% of spend",
            })

        # 3. Personalised 15% cut suggestion on the #1 category
        if top and top["total"] > 0:
            weekly_rate = top["total"] / max(s["days_elapsed"], 1) * 7
            savings = round(top["total"] * 0.15, 0)
            out.append({
                "id": "cut-suggestion",
                "type": "tip",
                "icon": "PiggyBank",
                "title": f"Save about {self.m(savings)} by trimming {top['category']} 15%",
                "message": f"You spend roughly {self.m(weekly_rate)} a week on {top['category']}. Cutting it by just 15% saves about {self.m(savings)} this month. {CATEGORY_TIPS.get(top['category'], '')}".strip(),
                "metric": f"save {self.m(savings)}",
            })

        # 4. Category growing vs last month
        growing = [c for c in s["category_breakdown"]
                   if c["change_pct"] is not None and c["change_pct"] >= 25 and c["total"] >= 200]
        growing.sort(key=lambda c: c["change_pct"], reverse=True)
        if growing:
            g = growing[0]
            out.append({
                "id": "rising-category",
                "type": "warning",
                "icon": "TrendingUp",
                "title": f"{g['category']} is rising fast",
                "message": f"{g['category']} spending went from {self.m(g['prev_total'])} in {s['prev_month_label']} to {self.m(g['total'])} this month ({_signed(g['change_pct'] or 0)}%). Watch this category before it becomes your new normal.",
                "metric": f"{_signed(g['change_pct'] or 0)}%",
            })

        # 5. Single large transaction outlier
        if s["top_expenses"]:
            biggest = s["top_expenses"][0]
            share = _pct(biggest["amount"], budget)
            if share >= 20:
                out.append({
                    "id": "big-transaction",
                    "type": "warning",
                    "icon": "Receipt",
                    "title": "One purchase took a big bite",
                    "message": f"'{biggest['name']}' ({self.m(biggest['amount'])}, {biggest['category']}) alone used {share}% of your monthly budget. Large one-off spends are fine if planned — just account for them when setting the rest of the month's limit.",
                    "metric": f"{share}% of budget",
                })

        # 6. Projection
        if s["is_current_month"] and s["days_elapsed"] >= 3 and cur_total > 0:
            diff = s["projected_spend"] - budget
            out.append({
                "id": "projection",
                "type": "info" if diff <= 0 else "warning",
                "icon": "Calculator",
                "title": "Month-end projection",
                "message": (f"At your current average of {self.m(s['avg_daily'])}/day you are projected to spend {self.m(s['projected_spend'])} by the end of {s['month_label']}, "
                            + (f"which is {self.m(diff)} under your budget." if diff <= 0 else f"which is {self.m(diff)} over your budget.")),
                "metric": self.m(s["projected_spend"]),
            })

        # 7. Savings goal progress
        if s["savings_target"] > 0:
            out.append({
                "id": "savings-goal",
                "type": "success" if s["remaining_budget"] >= s["savings_target"] else "info",
                "icon": "Target",
                "title": "Savings target progress",
                "message": (f"Your monthly savings target is {self.m(s['savings_target'])}. You currently have {self.m(max(s['remaining_budget'], 0))} unspent "
                            + (f"— target already covered if the month ended today." if s["remaining_budget"] >= s["savings_target"]
                               else f"— you need to hold back about {self.m(s['savings_target'] - max(s['remaining_budget'], 0))} more from the remaining {s['days_remaining']} day(s).")),
                "metric": f"{s['savings_progress_pct']}%",
            })

        # 8. Weekend / weekday pattern
        wp = s["weekday_pattern"]
        if sum(w["total"] for w in wp) > 0:
            peak = max(wp, key=lambda w: w["total"])
            out.append({
                "id": "peak-day",
                "type": "tip",
                "icon": "CalendarDays",
                "title": f"{peak['label']} is your costliest day",
                "message": f"Most of your money leaves on {peak['label']}s ({self.m(peak['total'])} this month). Plan that day's spending in advance — a pre-decided limit is easier to respect.",
                "metric": self.m(peak["total"]),
            })

        return out

    def _discretionary(self) -> str:
        order = ["Shopping", "Entertainment", "Food", "Others"]
        totals = {c["category"]: c["total"] for c in self.s["category_breakdown"]}
        for cat in order:
            if totals.get(cat, 0) > 0:
                return cat
        return "Shopping"

    # ------------------------------------------------------------ AI summary
    def monthly_summary(self) -> str:
        s = self.s
        if not self.expenses:
            return ("I do not have any expenses to summarise yet. Add a few expenses (or use the demo data button) "
                    "and I will instantly produce a full monthly summary with category insights.")
        lines = [
            f"**{s['month_label']} summary**",
            f"• Total spent: **{self.m(s['total_spent'])}** across {s['transactions']} transaction(s).",
            f"• Highest spending category: **{s['top_category']['category']} — {self.m(s['top_category']['total'])}** ({s['top_category']['pct']}% of spending).",
            f"• Average daily spend: **{self.m(s['avg_daily'])}** (over {s['days_elapsed']} day(s)).",
            f"• Budget utilisation: **{s['budget_used_pct']}%** of {self.m(s['monthly_budget'])} used, {self.m(max(s['remaining_budget'], 0))} left.",
            f"• Estimated month-end spend: **{self.m(s['projected_spend'])}**.",
            f"• Suggested daily limit for the remaining {s['days_remaining']} day(s): **{self.m(s['daily_limit'])}**.",
        ]
        if s["prev_total"] > 0:
            direction = "more" if (s["month_change_pct"] or 0) >= 0 else "less"
            lines.append(f"• Compared with {s['prev_month_label']} ({self.m(s['prev_total'])}), you are spending "
                         f"**{abs(s['month_change_pct'] or 0)}% {direction}** this month.")
        return "\n".join(lines)

    def daily_plan(self, budget_override: Optional[float] = None) -> dict:
        """Question C — daily budget planner."""
        s = self.s
        budget = float(budget_override or s["monthly_budget"])
        spent = s["total_spent"]
        remaining = round(budget - spent, 2)
        days_left = s["days_remaining"]
        per_day = round(max(remaining, 0) / days_left, 2) if days_left > 0 and remaining > 0 else 0.0  # noqa: F821
        message = (
            f"You have **{self.m(max(remaining, 0))}** remaining from a budget of {self.m(budget)} and "
            f"**{days_left} day(s)** left in {s['month_label']}. Your suggested daily budget is "
            f"**{self.m(per_day)}**."
            if remaining > 0 else
            f"Your budget of {self.m(budget)} is fully used ({self.m(spent)} spent) with {days_left} day(s) left. "
            f"Any further spending this month comes out of your savings."
        )
        # category-wise daily caps (keep proportions of current mix, 20% trimmed)
        mix = [c for c in s["category_breakdown"] if c["total"] > 0][:4]
        caps = []
        for c in mix:
            caps.append({
                "category": c["category"],
                "share_pct": c["pct"],
                "daily_cap": round(per_day * (c["total"] / max(s["total_spent"], 1)) * 0.8, 2),
            })
        return {
            "month": s["month"],
            "month_label": s["month_label"],
            "monthly_budget": budget,
            "spent": spent,
            "remaining": round(max(remaining, 0), 2),
            "days_remaining": days_left,
            "days_in_month": s["days_in_month"],
            "daily_limit": per_day,
            "burn_rate": s["avg_daily"],
            "status": "over" if remaining < 0 else ("tight" if remaining < budget * 0.15 else "healthy"),
            "message": message,
            "category_caps": caps,
            "already_spent_today": s["today_spent"],
            "today_available": round(max(per_day - s["today_spent"], 0), 2),
        }

    # --------------------------------------------------------------- chatbot
    def chat(self, message: str, budget_override: Optional[float] = None) -> dict:
        text = message.lower().strip()
        s = self.s
        intent = self._detect_intent(text)
        answer, suggestions, data = self._answer(intent, text, budget_override)
        return {
            "answer": answer,
            "intent": intent,
            "source": "rule-based",
            "suggestions": suggestions,
            "data": data,
        }

    def _detect_intent(self, text: str) -> str:
        t = text
        has = lambda *words: any(w in t for w in words)  # noqa: E731

        if has("what can you do", "help me", "help", "how do you work") and len(t) < 40:
            return "help"
        if re.match(r"^(hi|hey|hello|yo|namaste|good morning|good evening)\b", t):
            return "greeting"
        if has("am i following", "within budget", "over budget", "budget status", "on track", "am i on budget", "following my budget", "exceed my budget"):
            return "budget_status"
        if has("how much can i spend", "daily budget", "daily limit", "spend today", "today's limit", "todays limit", "can i spend"):
            return "daily_limit"
        if ("save" in t or "saving" in t) and ("how" in t or "can i" in t or "tip" in t or "plan" in t) :
            return "save_plan"
        if has("where am i spending", "spending the most", "most money", "highest", "biggest category", "top category", "most on"):
            return "top_category"
        if has("which category", "should i reduce", "cut down", "reduce my", "reduce spending", "where can i cut", "spend less"):
            return "reduce_category"
        if has("average", "per day", "daily average"):
            return "avg_daily"
        if has("how many", "number of transactions", "transaction count", "count of expense"):
            return "count"
        if has("biggest expense", "largest expense", "most expensive", "single expense"):
            return "biggest_expense"
        if has("compare", "last month", "previous month", "trend", "increasing", "more than last"):
            return "compare"
        if has("end of month", "projected", "projection", "estimate", "will i exceed", "forecast"):
            return "projection"
        if has("this week", "weekly", "last week"):
            return "weekly"
        if has("savings target", "saving goal", "my goal", "target", "goal"):
            return "savings_goal"
        if has("summary", "summarise", "summarize", "overview", "report"):
            return "summary"
        if has("remaining", "left", "how much money"):
            if has("budget", "remaining"):
                return "remaining"
        if has("total", "how much did i spend", "how much have i spent", "spent this month", "my expense"):
            return "total_spent"
        # category-specific question: "how much on food"
        for cat in ["food", "travel", "shopping", "education", "entertainment", "healthcare", "bills", "others"]:
            if cat in t:
                return "category_amount"
        if has("spend") and has("today"):
            return "today_spend"
        if has("expense", "spend", "money", "budget", "save", "spent"):
            return "overview"
        return "fallback"

    # ------------------------------------------------------------- answer map
    def _answer(self, intent: str, text: str, budget_override):
        s = self.s
        name = self.profile.get("name", "there")
        cur = s["month_label"]
        chips_base = [
            "Where am I spending the most?",
            "How much can I spend today?",
            "Am I following my monthly budget?",
            "How can I save ₹1,000 next month?",
        ]

        if intent == "greeting":
            return (
                f"Hi {name}! I am SmartSpend AI, your financial assistant. I read your {s['transactions']} recorded "
                f"transaction(s) for {cur} — total {self.m(s['total_spent'])} against a budget of {self.m(s['monthly_budget'])}. "
                "Ask me anything about your spending, or pick a suggestion below.",
                chips_base, {},
            )

        if intent == "help":
            return (
                "I analyse the expenses you have actually stored, so every answer uses your real data. You can ask me:\n"
                "• Where am I spending the most?\n"
                "• How much did I spend this month?\n"
                "• What is my average daily spending?\n"
                "• Which category should I reduce?\n"
                "• How much can I spend today?\n"
                "• Am I following my monthly budget?\n"
                "• How can I save ₹1,000 next month?\n"
                "• Compare this month with last month\n"
                "I run on a transparent rule-based engine in this build — replies are labelled accordingly, and an LLM can be plugged in via the server without touching the data layer.",
                chips_base, {},
            )

        if intent == "total_spent":
            if s["transactions"] == 0:
                return (f"You have not recorded any expense in {cur} yet. Once you add some, I will total them up and analyse the pattern.", chips_base, {})
            extra = ""
            if s["prev_total"] > 0:
                direction = "more" if (s["month_change_pct"] or 0) >= 0 else "less"
                extra = (f" That is {abs(s['month_change_pct'] or 0)}% {direction} than {s['prev_month_label']} "
                         f"({self.m(s['prev_total'])}).")
            return (
                f"You have spent **{self.m(s['total_spent'])}** in {cur} across {s['transactions']} transaction(s)."
                f"{extra} Your average daily spend is {self.m(s['avg_daily'])}.",
                chips_base, {"total_spent": s["total_spent"]},
            )

        if intent == "today_spend":
            return (
                f"You have spent **{self.m(s['today_spent'])}** today. With {self.m(max(s['remaining_budget'], 0))} left "
                f"for the remaining {s['days_remaining']} day(s), your daily limit is about {self.m(s['daily_limit'])}.",
                chips_base, {"today_spent": s["today_spent"]},
            )

        if intent == "top_category":
            if not s["top_category"]:
                return ("No expenses recorded this month yet, so there is no top category to report. Add a few expenses and ask me again.", chips_base, {})
            top = s["top_category"]
            ranking = ", ".join(f"{c['category']} {self.m(c['total'])}" for c in s["category_breakdown"][:4])
            change = ""
            if top["change_pct"] is not None:
                change = (f" That is {abs(top['change_pct'])}% {'higher' if top['change_pct'] > 0 else 'lower'} than "
                          f"{s['prev_month_label']} ({self.m(top['prev_total'])}).")
            return (
                f"You have spent **{self.m(top['total'])} on {top['category']}** this month, which is your highest "
                f"expense category — {top['pct']}% of everything you spent across {top['count']} transaction(s).{change}\n"
                f"Full ranking: {ranking}. " + CATEGORY_TIPS.get(top["category"], ""),
                chips_base, {"top_category": top["category"], "top_total": top["total"]},
            )

        if intent == "avg_daily":
            return (
                f"Your average daily spending in {cur} is **{self.m(s['avg_daily'])}**, calculated from "
                f"{self.m(s['total_spent'])} across {s['days_elapsed']} day(s). "
                f"At this rate the month ends around {self.m(s['projected_spend'])}. "
                f"The most you spent in a single day was {self.m(s['largest_day']['total']) if s['largest_day'] else self.m(0)}.",
                chips_base, {"avg_daily": s["avg_daily"]},
            )

        if intent == "daily_limit":
            plan = self.daily_plan(budget_override)
            if plan["already_spent_today"] > 0:
                tail = (f" You have already spent {self.m(plan['already_spent_today'])} today, so "
                        + (f"about {self.m(plan['today_available'])} is left for the rest of today."
                           if plan["today_available"] > 0 else
                           "today's share is already used — keep the rest of the day spend-free."))
            else:
                tail = " Nothing is recorded for today yet, so the full amount is available."
            return (plan["message"] + tail, chips_base, plan)

        if intent == "budget_status":
            used, elapsed = s["budget_used_pct"], s["time_elapsed_pct"]
            if s["transactions"] == 0:
                verdict = "You have not recorded spending this month, so you are trivially within budget — but also not tracking. Add expenses to make this meaningful."
            elif used > 100:
                verdict = (f"No — you are **over budget**. You have used {used}% of {self.m(s['monthly_budget'])} "
                           f"({self.m(s['total_spent'])} spent, {self.m(s['total_spent'] - s['monthly_budget'])} over) "
                           f"with {s['days_remaining']} day(s) left.")
            elif not s["on_track"]:
                verdict = (f"You are **slightly ahead of your budget pace**. {used}% of your budget is used while only "
                           f"{elapsed}% of the month has passed. Keep daily spends under {self.m(s['daily_limit'])} to get back on track.")
            else:
                verdict = (f"**Yes — you are on track.** You have used {used}% of your budget and {elapsed}% of {cur} has passed, "
                           f"leaving {self.m(max(s['remaining_budget'], 0))} for {s['days_remaining']} day(s) "
                           f"(≈ {self.m(s['daily_limit'])}/day).")
            return verdict, chips_base, {"budget_used_pct": used, "on_track": s["on_track"]}

        if intent == "remaining":
            return (
                f"You have **{self.m(s['remaining_budget'])}** remaining from your {self.m(s['monthly_budget'])} budget "
                f"for {cur}. With {s['days_remaining']} day(s) left, that is about {self.m(s['daily_limit'])} per day.",
                chips_base, {"remaining_budget": s["remaining_budget"]},
            )

        if intent == "reduce_category":
            if not s["category_breakdown"]:
                return ("I need at least a few recorded expenses to advise on cuts. Add some spending first.", chips_base, {})
            ranked = [c for c in s["category_breakdown"] if c["total"] > 0][:3]
            tips = "\n".join(
                f"• **{c['category']}** — {self.m(c['total'])} ({c['pct']}% of spend). A 15% cut saves {self.m(round(c['total']*0.15))}. "
                f"{CATEGORY_TIPS.get(c['category'], '')}"
                for c in ranked
            )
            target = self._discretionary()
            return (
                f"Based on your real spending, start with **{target}** — it is the least essential of your big categories. "
                f"Here is where a 15% trim works best:\n{tips}\n"
                f"Trimming all three by 15% would free about "
                f"**{self.m(round(sum(c['total'] for c in ranked) * 0.15))}** this month without changing your lifestyle much.",
                chips_base,
                {"reduce": [c["category"] for c in ranked]},
            )

        if intent == "save_plan":
            return self._savings_plan(text, budget_override)

        if intent == "count":
            return (
                f"You have recorded **{s['transactions']} transaction(s)** in {cur} totalling {self.m(s['total_spent'])}"
                f" (average {self.m(round(s['total_spent'] / s['transactions'], 2), 2) if s['transactions'] else self.m(0)} per transaction). "
                f"All-time, the tracker holds {s['expense_count_total']} expense record(s).",
                chips_base, {"transactions": s["transactions"]},
            )

        if intent == "biggest_expense":
            if not s["top_expenses"]:
                return ("No expenses recorded this month yet — nothing to compare.", chips_base, {})
            top3 = s["top_expenses"][:3]
            listing = "\n".join(f"• {e['name']} — {self.m(e['amount'])} ({e['category']}, {e['date']})" for e in top3)
            return (f"Your largest expenses in {cur} are:\n{listing}\nThe biggest one used "
                    f"{_pct(top3[0]['amount'], s['monthly_budget'])}% of your monthly budget.",
                    chips_base, {"biggest": top3[0]})

        if intent == "compare":
            if s["prev_total"] <= 0:
                return (f"I need expenses from {s['prev_month_label']} to compare. Currently only {cur} has records, "
                        f"totalling {self.m(s['total_spent'])}. Once last month has data I can show the trend per category.",
                        chips_base, {})
            direction = "more" if (s["month_change_pct"] or 0) >= 0 else "less"
            movers = [c for c in s["category_breakdown"] if c["change_pct"] is not None]
            up = sorted([c for c in movers if (c["change_pct"] or 0) > 0], key=lambda c: c["change_pct"], reverse=True)[:3]
            down = sorted([c for c in movers if (c["change_pct"] or 0) < 0], key=lambda c: c["change_pct"])[:3]
            lines = [f"**{cur}: {self.m(s['total_spent'])}** vs **{s['prev_month_label']}: {self.m(s['prev_total'])}** — "
                     f"you are spending {abs(s['month_change_pct'] or 0)}% {direction}."]
            if up:
                lines.append("Increasing: " + ", ".join(f"{c['category']} {_signed(c['change_pct'] or 0)}%" for c in up))
            if down:
                lines.append("Decreasing: " + ", ".join(f"{c['category']} {_signed(c['change_pct'] or 0)}%" for c in down))
            return ("\n".join(lines), chips_base, {"month_change_pct": s["month_change_pct"]})

        if intent == "projection":
            if s["days_elapsed"] == 0:
                return ("The month has just started, so a projection is not meaningful yet. Add a few days of spending and I will forecast the month-end total.", chips_base, {})
            over = s["projected_spend"] - s["monthly_budget"]
            verdict = (f"which means you would exceed your budget by {self.m(over)}." if over > 0
                       else f"which keeps you {self.m(abs(over))} under budget.")
            return (f"At your current pace of {self.m(s['avg_daily'])}/day, you are projected to spend "
                    f"**{self.m(s['projected_spend'])}** by the end of {cur} — {verdict} "
                    f"To land exactly on budget, keep the remaining {s['days_remaining']} day(s) at {self.m(s['daily_limit'])}/day.",
                    chips_base, {"projected": s["projected_spend"]})

        if intent == "weekly":
            week_total = sum(d["total"] for d in s["weekly"])
            best = max(s["weekly"], key=lambda d: d["total"]) if s["weekly"] else None
            prev_week = s["weekly_series"][-2]["total"] if len(s["weekly_series"]) > 1 else 0
            change = ""
            if prev_week > 0:
                diff_pct = round((week_total - prev_week) / prev_week * 100, 1)
                change = f" Last week you spent {self.m(prev_week)}, so this week is {abs(diff_pct)}% {'higher' if diff_pct >= 0 else 'lower'}."
            return (f"In the last 7 days you spent **{self.m(week_total)}**"
                    + (f", with {best['label']} ({best['date']}) the costliest day at {self.m(best['total'])}." if best else ".")
                    + change,
                    chips_base, {"week_total": week_total})

        if intent == "savings_goal":
            if s["savings_target"] <= 0:
                return ("You have not set a monthly savings target yet. Set one in Profile / Settings and I will track it and suggest a plan to reach it.", chips_base, {})
            unspent = max(s["remaining_budget"], 0)
            if unspent >= s["savings_target"]:
                return (f"Your target is {self.m(s['savings_target'])} and you currently have {self.m(unspent)} unspent — "
                        f"you are **{s['savings_progress_pct']}% of the way there**. Hold this position: {self.m(s['daily_limit'])}/day for the rest of the month.",
                        chips_base, {})
            return (f"Your target is {self.m(s['savings_target'])} but only {self.m(unspent)} of your budget is unspent "
                    f"({s['savings_progress_pct']}% progress). You need to free up {self.m(s['savings_target'] - unspent)} more from the "
                    f"remaining {s['days_remaining']} day(s). Cutting 15% from {self._discretionary().lower()} would help most.",
                    chips_base, {})

        if intent == "summary":
            return (self.monthly_summary(), chips_base, {"month": s["month"]})

        if intent == "category_amount":
            cat = self._match_category(text)
            row = next((c for c in s["category_breakdown"] if c["category"] == cat), None)
            if not row:
                return (f"You have not recorded any {cat} expense in {cur}. Your spending so far is {self.m(s['total_spent'])} across {s['transactions']} transaction(s).",
                        chips_base, {})
            return (f"You spent **{self.m(row['total'])} on {cat}** this month across {row['count']} transaction(s) — "
                    f"{row['pct']}% of your total spend."
                    + (f" That is {_signed(row['change_pct'])}% vs {s['prev_month_label']}." if row["change_pct"] is not None else "")
                    + f" {CATEGORY_TIPS.get(cat, '')}",
                    chips_base, {"category": cat, "total": row["total"]})

        if intent == "overview":
            return (
                f"Here is where you stand in {cur}: spent **{self.m(s['total_spent'])}** of {self.m(s['monthly_budget'])} "
                f"({s['budget_used_pct']}%), {s['transactions']} transaction(s), top category "
                f"**{s['top_category']['category'] if s['top_category'] else 'n/a'}**. "
                f"Remaining: {self.m(max(s['remaining_budget'], 0))} for {s['days_remaining']} day(s) ≈ {self.m(s['daily_limit'])}/day. "
                "Ask me a specific question for a deeper answer.",
                chips_base, {},
            )

        return (
            "I can answer that best with your expense data in front of me. Try asking:\n"
            "• Where am I spending the most?\n"
            "• How much did I spend this month?\n"
            "• How much can I spend today?\n"
            "• Which category should I reduce?\n"
            "• Am I following my monthly budget?",
            chips_base, {},
        )

    def _match_category(self, text: str) -> str:
        mapping = {
            "food": "Food", "eat": "Food", "travel": "Travel", "transport": "Travel", "shopping": "Shopping",
            "education": "Education", "study": "Education", "entertainment": "Entertainment", "movie": "Entertainment",
            "health": "Healthcare", "medical": "Healthcare", "bills": "Bills & Utilities", "utility": "Bills & Utilities",
            "rent": "Bills & Utilities", "other": "Others",
        }
        for key, cat in mapping.items():
            if key in text:
                return cat
        return "Others"

    def _savings_plan(self, text: str, budget_override) -> tuple[str, list[str], dict]:
        s = self.s
        match = re.search(r"(?:₹|rs\.?|inr)?\s*([\d,]+(?:\.\d+)?)\s*(?:k\b)?", text.replace("₹", " ₹"))
        target_amount = None
        if match:
            raw = match.group(1).replace(",", "")
            try:
                target_amount = float(raw)
                if re.search(r"\d\s*k\b", text):
                    target_amount *= 1000
            except ValueError:
                target_amount = None
        if not target_amount or target_amount <= 0:
            target_amount = float(self.profile.get("savings_target") or 1000)

        ranked = [c for c in s["category_breakdown"] if c["total"] > 0]
        if not ranked:
            return ("I need some recorded expenses before I can build a savings plan. Add your recent spending first "
                    "(or load demo data), then ask again.", [], {})

        # Only flexible (non-essential) categories should carry the plan
        essential = {"Bills & Utilities", "Healthcare", "Education"}
        flexible = [c for c in ranked if c["category"] not in essential] or ranked
        flexible_total = sum(c["total"] for c in flexible)
        needed_pct = round(target_amount / flexible_total * 100, 1) if flexible_total else 0

        capacity = flexible_total                      # cannot cut more than you actually spend
        achievable = min(target_amount, capacity)
        if target_amount > capacity:
            needed_pct = 100.0
        lines = [f"To save **{self.m(target_amount)}** next month, here is a plan built from your own numbers:"]
        if target_amount > capacity:
            lines.append(f"Note: {self.m(target_amount)} is more than your entire flexible spending this month "
                         f"({self.m(capacity)}), so cutting categories alone cannot get you there — the rest has to "
                         f"come from income you have not spent.")
        for i, c in enumerate(flexible[:3], start=1):
            share = c["total"] / capacity
            cut = min(round(achievable * share, 0), c["total"])
            pct = round(cut / c["total"] * 100) if c["total"] else 0
            lines.append(f"{i}. **{c['category']}** — currently {self.m(c['total'])}. Cut about {self.m(cut)} "
                         f"(≈{pct}%) by: {CATEGORY_TIPS.get(c['category'], '')}")
        lines.append(f"Together that is {min(round(needed_pct), 100)}% off your flexible spending — achievable without touching bills or healthcare.")
        if s["days_remaining"] > 0:
            new_daily = max(s["daily_limit"] - round(target_amount / max(s["days_remaining"], 1), 0), 0)
            lines.append(f"For the rest of this month, aim for about {self.m(new_daily)}/day instead of {self.m(s['daily_limit'])}/day.")
        lines.append(f"Track it daily — if you hit {self.m(target_amount)} under budget, your savings target of "
                     f"{self.m(s['savings_target'])} becomes realistic.")
        return "\n".join(lines), [
            "Which category should I reduce?",
            "How much can I spend today?",
            "Compare this month with last month",
            "Give me my monthly summary",
        ], {"target_amount": target_amount, "needed_pct": needed_pct}


class LLMProvider:
    """Optional adapter — used only when an API key is configured server-side."""

    def __init__(self) -> None:
        self.api_key = os.getenv("OPENAI_API_KEY") or os.getenv("SMARTSPEND_LLM_API_KEY")
        self.base_url = os.getenv("OPENAI_BASE_URL", "https://api.openai.com/v1").rstrip("/")
        self.model = os.getenv("SMARTSPEND_LLM_MODEL", "gpt-4o-mini")

    @property
    def available(self) -> bool:
        return bool(self.api_key)

    def describe(self) -> dict:
        return {"available": self.available, "model": self.model if self.available else None,
                "provider": "openai-compatible" if self.available else None}

    def ask(self, question: str, context: dict, fallback: str) -> tuple[str, str]:
        """Return (answer, source). Falls back to the rule-based answer on any error."""
        if not self.available:
            return fallback, "rule-based"
        try:
            import httpx  # imported lazily so the app runs without it
            system = (
                "You are SmartSpend AI, a personal finance assistant for an Indian student. "
                "Use ONLY the JSON context provided; never invent numbers. Be concise (max 5 short sentences or bullets), "
                "friendly and specific. Amounts are already formatted with the user's currency symbol."
            )
            payload = {
                "model": self.model,
                "messages": [
                    {"role": "system", "content": system},
                    {"role": "user", "content": f"CONTEXT:\n{json.dumps(context, default=str)[:6000]}\n\nQUESTION: {question}"},
                ],
                "temperature": 0.3,
                "max_tokens": 400,
            }
            r = httpx.post(f"{self.base_url}/chat/completions",
                           headers={"Authorization": f"Bearer {self.api_key}"},
                           json=payload, timeout=20)
            r.raise_for_status()
            content = r.json()["choices"][0]["message"]["content"].strip()
            return (content or fallback), "llm"
        except Exception:
            return fallback, "rule-based"


llm_provider = LLMProvider()


def llm_context(engine: RuleBasedEngine) -> dict:
    """Compact, factual context handed to an LLM if one is configured."""
    s = engine.s
    return {
        "currency": s["currency"],
        "month": s["month_label"],
        "profile": {k: engine.profile.get(k) for k in ("name", "monthly_income", "monthly_budget", "savings_target")},
        "totals": {"spent": s["total_spent"], "transactions": s["transactions"],
                   "remaining_budget": s["remaining_budget"], "budget_used_pct": s["budget_used_pct"],
                   "avg_daily": s["avg_daily"], "projected_spend": s["projected_spend"],
                   "days_remaining": s["days_remaining"], "daily_limit": s["daily_limit"],
                   "prev_month_total": s["prev_total"]},
        "categories": s["category_breakdown"],
        "top_expenses": s["top_expenses"],
        "insights": [i["message"] for i in engine.insights()][:6],
    }
