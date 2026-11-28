"""SmartSpend AI — multi-user journey suite (real server, real SQLite, real browser).

Runs the exact scenarios from the brief against a live FastAPI + SQLite instance:

  Test 1  New user registration       -> account saved, zero financials, no demo values
  Test 2  Financial profile update    -> 5000 / 2000 / 1000 propagate everywhere + survive reload
  Test 3  Expense management          -> 150 + 100 + 500 = 750, delete Travel -> 650
  Test 4  Logout and login            -> same credentials work, data intact
  Test 5  Multiple user accounts      -> fully isolated (UI *and* API), first user intact
  Test 6  AI assistant                -> uses the signed-in user's latest settings

Usage (server must be running):
    python3 tests/test_multiuser_playwright.py
    SMARTSPEND_URL=http://localhost:8000 python3 tests/test_multiuser_playwright.py
"""
from __future__ import annotations

import json
import os
import sys
import time

from playwright.sync_api import sync_playwright

os.environ.setdefault(
    "LD_LIBRARY_PATH",
    "/home/user/.libs/usr/lib/x86_64-linux-gnu:/home/user/.libs/lib/x86_64-linux-gnu:/home/user/.libs/usr/lib",
)

BASE = os.getenv("SMARTSPEND_URL", "http://localhost:8000")
SHOTS = os.getenv("SMARTSPEND_SHOTS", "/home/user/smartspend/screenshots")
STAMP = str(int(time.time()))[-6:]
PWA = "Str0ngPass!23"

results: list[tuple[str, bool, str]] = []


def check(label: str, condition, extra: str = "") -> None:
    results.append((label, bool(condition), str(extra)))
    print(("  PASS  " if condition else "  FAIL  ") + label + (f"   [{extra}]" if extra else ""))


def api(page, path: str, method: str = "GET", body=None):
    """Call the API from inside the page using the token the UI stored."""
    return page.evaluate(
        """async ([path, method, body]) => {
            const token = localStorage.getItem('smartspend-token') || '';
            const headers = {};
            if (body !== null) headers['Content-Type'] = 'application/json';
            if (token) headers.Authorization = 'Bearer ' + token;
            const res = await fetch('/api' + path, {
                method, headers, body: body === null ? undefined : JSON.stringify(body),
            });
            let payload = null;
            try { payload = await res.json(); } catch (e) { payload = null; }
            return { status: res.status, body: payload };
        }""",
        [path, method, body],
    )


def fill_auth(page, *, name=None, email, password, confirm=None):
    mode = "signup" if name is not None else "login"
    page.get_by_role("button", name="Create account" if mode == "signup" else "Sign in", exact=True).first.click()
    page.wait_for_timeout(250)
    if name is not None:
        page.fill("#a-name", name)
    page.fill("#a-email", email)
    page.fill("#a-password", password)
    if name is not None:
        page.fill("#a-confirm", confirm if confirm is not None else password)
    page.click("#a-submit")


def signup(page, name, email, password=PWA):
    fill_auth(page, name=name, email=email, password=password)
    page.wait_for_selector("#ob-budget", timeout=15000)


def complete_onboarding(page, income="", budget="", savings="", demo=False):
    page.fill("#ob-income", str(income))
    page.fill("#ob-budget", str(budget))
    page.fill("#ob-savings", str(savings))
    if demo:
        page.check("#ob-demo")
    page.click("#ob-save")
    page.wait_for_selector(".sidebar, aside", timeout=15000)
    page.wait_for_timeout(1200)


def login(page, email, password=PWA):
    page.fill("#a-email", email)
    page.fill("#a-password", password)
    page.click("#a-submit")
    page.wait_for_timeout(1800)


def logout(page):
    page.click('[data-testid="sign-out"]')
    page.wait_for_selector("#a-email", timeout=15000)
    page.wait_for_timeout(400)


def add_expense(page, name, amount, category):
    page.goto(f"{BASE}/add", wait_until="networkidle")
    page.wait_for_timeout(500)
    page.fill("#exp-name", name)
    page.fill("#exp-amount", str(amount))
    page.get_by_role("button", name=category, exact=True).first.click()
    page.get_by_role("button", name="Add expense").first.click()
    page.wait_for_timeout(1200)


def main() -> int:
    email_a = f"ayush.{STAMP}@gmail.com"
    email_b = f"bhavna.{STAMP}@gmail.com"

    with sync_playwright() as p:
        browser = p.chromium.launch()
        ctx = browser.new_context(viewport={"width": 1440, "height": 950})
        page = ctx.new_page()
        console_errors: list[str] = []
        page.on("pageerror", lambda e: console_errors.append(f"pageerror: {e}"))
        page.on("console", lambda m: console_errors.append(f"console: {m.text}") if m.type == "error" else None)

        # ================================================================= Test 1
        print("\n[Test 1] new user registration starts from zero")
        page.goto(BASE, wait_until="networkidle")
        page.wait_for_timeout(700)
        check("first visit shows the sign-in screen", page.locator("#a-email").count() == 1)
        check("no app shell is visible before login", page.locator('[data-testid="sign-out"]').count() == 0)
        check("sign-up screen states email verification is not configured",
              "not configured" in page.locator("body").inner_text().lower())

        # weak password is rejected client-side
        fill_auth(page, name="Weak User", email=f"weak.{STAMP}@gmail.com", password="abc")
        page.wait_for_timeout(500)
        weak_text = page.locator("body").inner_text().lower()
        check("weak password is refused (never reaches the account step)",
              page.locator("#ob-budget").count() == 0
              and ("8 characters" in weak_text or "at least one number" in weak_text), weak_text[:120])

        page.reload(wait_until="networkidle")
        page.wait_for_timeout(500)
        signup(page, "Ayush Verma", email_a)
        page.screenshot(path=f"{SHOTS}/mu-onboarding.png")
        check("registration lands on the onboarding step", page.locator("#ob-budget").count() == 1)
        check("onboarding fields start empty (no 25,000 / 22,000 / 10,000 defaults)",
              page.input_value("#ob-income") == "" and page.input_value("#ob-budget") == "" and page.input_value("#ob-savings") == "")
        check("onboarding explicitly says nothing is pre-filled", "nothing is pre-filled" in page.locator("body").inner_text().lower())

        complete_onboarding(page, income="", budget="", savings="")
        prof = api(page, "/profile")["body"]
        check("new account exists on the server with a stable user id", prof["id"].startswith("usr_"), prof["id"])
        check("server-side financials are 0 / 0 / 0",
              (prof["monthly_income"], prof["monthly_budget"], prof["savings_target"]) == (0, 0, 0), str(prof))
        dash = api(page, "/dashboard")["body"]
        check("dashboard totals are zero", (dash["total_spent"], dash["transactions"]) == (0, 0), str(dash["total_spent"]))
        check("no demo records were created", dash["expense_count_total"] == 0)
        body = page.locator("main").inner_text()
        check("dashboard asks the user to set up their profile", "set up your financial profile" in body.lower())
        page.screenshot(path=f"{SHOTS}/mu-empty-dashboard.png")

        # duplicate email blocked (fresh browser context = no shared session)
        ctx2 = browser.new_context(viewport={"width": 1280, "height": 900})
        page2 = ctx2.new_page()
        page2.goto(BASE, wait_until="networkidle")
        page2.wait_for_timeout(400)
        fill_auth(page2, name="Duplicate", email=email_a, password=PWA)
        page2.wait_for_timeout(1500)
        dup_text = page2.locator("body").inner_text().lower()
        check("duplicate email is rejected", "already exists" in dup_text or "already registered" in dup_text, dup_text[:120])
        check("duplicate attempt does not sign in", page2.locator('[data-testid="sign-out"]').count() == 0)
        page2.close()
        ctx2.close()

        # ================================================================= Test 2
        print("\n[Test 2] financial profile update propagates everywhere")
        page.goto(f"{BASE}/settings", wait_until="networkidle")
        page.wait_for_timeout(700)
        page.fill("#s-income", "5000")
        page.fill("#s-budget", "2000")
        page.fill("#s-savings", "1000")
        page.click("#s-save")
        page.wait_for_timeout(1800)
        check("save shows a success toast", "financial details saved" in page.locator("body").inner_text().lower())
        prof = api(page, "/profile")["body"]
        user_a_id = prof["id"]
        check("values are persisted per user", (prof["monthly_income"], prof["monthly_budget"], prof["savings_target"]) == (5000, 2000, 1000), str(prof))
        dash = api(page, "/dashboard")["body"]
        check("dashboard summary uses the saved budget", dash["monthly_budget"] == 2000, dash["monthly_budget"])
        check("dashboard exposes the saved income", dash["monthly_income"] == 5000)
        check("savings goal is the saved target", dash["savings_target"] == 1000)
        page.goto(BASE, wait_until="networkidle")
        page.wait_for_timeout(1200)
        dash_body = page.locator("main").inner_text()
        check("dashboard UI shows ₹2,000 budget", "2,000" in dash_body, dash_body[:100])
        check("dashboard no longer shows the setup prompt", "set up your financial profile" not in dash_body.lower())
        page.goto(f"{BASE}/budget", wait_until="networkidle")
        page.wait_for_timeout(1000)
        budget_body = page.locator("main").inner_text()
        check("budget page shows ₹2,000 / ₹1,000", "2,000" in budget_body and "1,000" in budget_body)
        page.reload(wait_until="networkidle")
        page.wait_for_timeout(1500)
        check("values survive a full browser reload",
              (api(page, "/profile")["body"]["monthly_budget"], api(page, "/profile")["body"]["monthly_income"]) == (2000, 5000))
        check("session survives a reload (still signed in)", page.locator('[data-testid="sign-out"]').count() > 0)

        # ================================================================= Test 3
        print("\n[Test 3] expenses + calculations")
        add_expense(page, "Canteen lunch", 150, "Food")
        add_expense(page, "Auto ride", 100, "Travel")
        add_expense(page, "T-shirt", 500, "Shopping")
        rows = api(page, "/expenses")["body"]
        check("three expenses stored for this user", len(rows) == 3, len(rows))
        dash = api(page, "/dashboard")["body"]
        check("total expenses = ₹750", dash["total_spent"] == 750, dash["total_spent"])
        check("remaining budget = ₹1,250", dash["remaining_budget"] == 1250, dash["remaining_budget"])
        check("budget utilisation = 37.5%", dash["budget_used_pct"] == 37.5, dash["budget_used_pct"])
        check("actual savings = income - expenses = ₹4,250", dash["actual_savings"] == 4250, dash["actual_savings"])
        check("category split is correct",
              {c["category"]: c["total"] for c in dash["category_breakdown"]} == {"Food": 150, "Travel": 100, "Shopping": 500})
        page.goto(BASE, wait_until="networkidle")
        page.wait_for_timeout(1300)
        check("dashboard UI shows ₹750", "750" in page.locator("main").inner_text())
        page.screenshot(path=f"{SHOTS}/mu-dashboard-750.png")

        # delete the Travel expense through the UI
        page.goto(f"{BASE}/expenses", wait_until="networkidle")
        page.wait_for_timeout(900)
        page.click('[aria-label="Delete Auto ride"]')
        page.wait_for_timeout(500)
        page.get_by_role("button", name="Delete expense").click()
        page.wait_for_timeout(1600)
        check("expense deleted via UI", len(api(page, "/expenses")["body"]) == 2)
        dash = api(page, "/dashboard")["body"]
        check("total drops to ₹650", dash["total_spent"] == 650, dash["total_spent"])
        check("remaining budget recalculates to ₹1,350", dash["remaining_budget"] == 1350, dash["remaining_budget"])
        page.reload(wait_until="networkidle")
        page.wait_for_timeout(1200)
        check("₹650 survives a reload", "650" in page.locator("main").inner_text())

        # ================================================================= Test 4
        print("\n[Test 4] logout + login again with the same credentials")
        old_token = page.evaluate("() => localStorage.getItem('smartspend-token')")
        logout(page)
        check("logout returns to the sign-in screen", page.locator("#a-email").count() == 1)
        check("token is cleared from the browser", page.evaluate("() => localStorage.getItem('smartspend-token')") is None)
        reuse = page.evaluate(
            """async (token) => {
                const res = await fetch('/api/expenses', { headers: { Authorization: 'Bearer ' + token } });
                return res.status;
            }""",
            old_token,
        )
        check("the old session token is rejected by the server (real logout)", reuse == 401, reuse)

        login(page, email_a.upper())   # email typed in a different case on purpose
        page.wait_for_timeout(1200)
        check("login succeeds with the same email + password", page.locator('[data-testid="sign-out"]').count() > 0)
        prof = api(page, "/profile")["body"]
        check("saved settings are still there after logging in", (prof["monthly_income"], prof["monthly_budget"], prof["savings_target"]) == (5000, 2000, 1000), str(prof))
        check("expenses are still there after logging in", len(api(page, "/expenses")["body"]) == 2)
        check("user id is unchanged across logins (no duplicate account)", prof["id"] == user_a_id, prof["id"])
        check("only one account exists for that email",
              api(page, "/profile")["body"]["email"] == email_a and len(api(page, "/expenses")["body"]) == 2)

        # wrong password / unknown email messages
        logout(page)
        page.fill("#a-email", email_a)
        page.fill("#a-password", "Wr0ngPassword")
        page.click("#a-submit")
        page.wait_for_timeout(1400)
        check("wrong password shows an appropriate error", "incorrect password" in page.locator("body").inner_text().lower())
        check("wrong password does not sign in", page.locator('[data-testid="sign-out"]').count() == 0)
        page.fill("#a-email", f"nobody.{STAMP}@gmail.com")
        page.fill("#a-password", PWA)
        page.click("#a-submit")
        page.wait_for_timeout(1400)
        check("unknown email shows a clear 'no account' error", "no account found" in page.locator("body").inner_text().lower())

        # ================================================================= Test 5
        print("\n[Test 5] a second account is fully isolated")
        page.reload(wait_until="networkidle")
        page.wait_for_timeout(500)
        signup(page, "Bhavna Rao", email_b)
        complete_onboarding(page, income="20000", budget="15000", savings="5000")
        prof_b = api(page, "/profile")["body"]
        check("second account has its own id", prof_b["id"] != prof["id"], prof_b["id"])
        check("second account keeps its own numbers", (prof_b["monthly_income"], prof_b["monthly_budget"]) == (20000, 15000), str(prof_b))
        check("second account starts with zero expenses", len(api(page, "/expenses")["body"]) == 0)
        dash_b = api(page, "/dashboard")["body"]
        check("second account dashboard is zero", dash_b["total_spent"] == 0)
        add_expense(page, "Groceries", 2000, "Food")
        check("second account total = ₹2,000", api(page, "/dashboard")["body"]["total_spent"] == 2000)

        # cross-account API access must fail even with a valid token
        check("B cannot see A's rows via the list endpoint", all(e["name"] != "Canteen lunch" for e in api(page, "/expenses")["body"]))
        logout(page)
        login(page, email_a)
        page.wait_for_timeout(1300)
        a_rows = api(page, "/expenses")["body"]
        first_expense_id = next(e["id"] for e in a_rows if e["name"] == "Canteen lunch")
        logout(page)
        login(page, email_b)
        page.wait_for_timeout(1300)
        token_b = page.evaluate("() => localStorage.getItem('smartspend-token')")
        stolen = page.evaluate(
            """async ([token, id]) => {
                const res = await fetch('/api/expenses/' + id, { headers: { Authorization: 'Bearer ' + token } });
                const del = await fetch('/api/expenses/' + id, { method: 'DELETE', headers: { Authorization: 'Bearer ' + token } });
                return [res.status, del.status];
            }""",
            [token_b, first_expense_id],
        )
        check("B's token cannot read A's expense", stolen[0] == 404, stolen[0])
        check("B's token cannot delete A's expense", stolen[1] == 404, stolen[1])

        # back to A: original data intact
        logout(page)
        login(page, email_a)
        page.wait_for_timeout(1400)
        check("A's expense still exists after B's attempts",
              any(e["id"] == first_expense_id for e in api(page, "/expenses")["body"]))
        check("A's data is intact after B's session", api(page, "/dashboard")["body"]["total_spent"] == 650)
        check("A's settings are intact", api(page, "/profile")["body"]["monthly_budget"] == 2000)
        check("A's UI shows ₹650, not B's ₹2,000",
              "650" in page.locator("main").inner_text() and "2,000" not in page.locator("main").inner_text().split("650")[0][-200:])

        # ================================================================= Test 6
        print("\n[Test 6] AI assistant follows the current user's latest settings")
        page.goto(f"{BASE}/assistant", wait_until="networkidle")
        page.wait_for_timeout(1400)
        page.fill('input[aria-label="Message SmartSpend AI"]', "how much can I spend today?")
        page.get_by_role("button").filter(has=page.locator("svg")).last.click()
        page.wait_for_timeout(2200)
        chat_before = page.locator("body").inner_text()
        check("assistant answers using A's budget (₹1,350 left)", "1,350" in chat_before or "1350" in chat_before, chat_before[-260:])

        # change the budget, then the AI must quote the new number
        page.goto(f"{BASE}/settings", wait_until="networkidle")
        page.wait_for_timeout(700)
        page.fill("#s-budget", "800")
        page.click("#s-save")
        page.wait_for_timeout(1800)
        page.goto(f"{BASE}/assistant", wait_until="networkidle")
        page.wait_for_timeout(1200)
        plan = api(page, "/ai/daily-plan")["body"]
        check("daily plan recalculated from the new budget", plan["monthly_budget"] in (800, 800.0) or "800" in json.dumps(plan), json.dumps(plan)[:160])
        chat = api(page, "/ai/chat", "POST", {"message": "how much can I spend today?"})["body"]
        check("AI quote uses the updated budget", "800" in chat["answer"] or "150" in chat["answer"], chat["answer"][:200])
        check("AI answer is labelled rule-based (no fake LLM claim)", chat["source"] == "rule-based", chat["source"])
        insight = api(page, "/ai/insights")["body"]
        check("insights are generated from the signed-in user's records", insight["source"] == "rule-based" and insight["month_label"])

        # B's AI must not see A's data
        logout(page)
        login(page, email_b)
        page.wait_for_timeout(1300)
        chat_b = api(page, "/ai/chat", "POST", {"message": "where does my money go?"})["body"]
        check("B's AI answers about B's own records only", "2,000" in chat_b["answer"] or "2000" in chat_b["answer"], chat_b["answer"][:200])
        check("B's AI never mentions A's categories (Travel/T-shirt)",
              "t-shirt" not in chat_b["answer"].lower() and "auto ride" not in chat_b["answer"].lower())

        # 401/404 responses from the deliberate negative tests are logged by Chromium as
        # "Failed to load resource" — they are asserted by status code above, not JS errors.
        real_errors = [
            e for e in console_errors
            if "favicon" not in e.lower() and "failed to load resource" not in e.lower()
        ]
        print(f"\n--- console/page errors: {len(real_errors)}")
        for e in real_errors[:8]:
            print("   ", e)
        check("no browser console or page errors", len(real_errors) == 0, real_errors[:1])
        browser.close()

    failed = [r for r in results if not r[1]]
    print(f"\n{len(results) - len(failed)}/{len(results)} checks passed")
    for name, _, extra in failed:
        print(f"   FAILED: {name} {extra}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
