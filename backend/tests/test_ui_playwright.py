"""End-to-end browser test of the SmartSpend AI UI (Playwright, headless Chromium).

Covers the manual checklist from the brief: add expenses through the form,
verify totals, edit, delete with confirmation, AI chat, budget update,
persistence after reload, light theme, and empty states.
"""
import json
import os
import sys
import urllib.request
from datetime import date

from playwright.sync_api import expect, sync_playwright

BASE = os.getenv("SMARTSPEND_URL", "http://127.0.0.1:8000")
API = f"{BASE}/api"
SHOTS = os.getenv("SMARTSPEND_SHOTS", "/home/user/smartspend/screenshots")
TODAY = date.today().isoformat()
ok, fail = 0, 0


def check(label, condition, extra=""):
    global ok, fail
    if condition:
        ok += 1
        print(f"  PASS  {label}")
    else:
        fail += 1
        print(f"  FAIL  {label} {extra}")


TOKEN = {"value": ""}


def call(path, method="GET", body=None):
    data = json.dumps(body).encode() if body is not None else None
    headers = {"Content-Type": "application/json"}
    if TOKEN["value"]:
        headers["Authorization"] = f"Bearer {TOKEN['value']}"
    req = urllib.request.Request(f"{API}{path}", data=data, method=method, headers=headers)
    with urllib.request.urlopen(req) as r:
        return json.loads(r.read().decode())


def sign_in_for_tests():
    """Register (or log in) the account this UI suite drives, and remember its token."""
    email = "ui.tests@gmail.com"
    payload = {"name": "Aarav Sharma", "email": email, "password": "Str0ngPass1", "currency": "INR"}
    try:
        res = call("/auth/register", "POST", payload)
    except urllib.error.HTTPError as e:
        if e.code != 409:
            raise
        res = call("/auth/login", "POST", {"email": email, "password": "Str0ngPass1"})
    TOKEN["value"] = res["token"]
    return res


def total():
    return call("/dashboard")["total_spent"]


def main():
    print("\n[setup] signing in + resetting this account's data")
    sign_in_for_tests()
    call("/data/reset", "POST")
    call("/profile", "PUT", {"name": "Aarav Sharma", "monthly_income": 25000,
                             "monthly_budget": 3000, "savings_target": 1000, "currency": "INR"})

    with sync_playwright() as p:
        browser = p.chromium.launch()
        ctx = browser.new_context(viewport={"width": 1440, "height": 940})
        ctx.add_init_script(f"localStorage.setItem('smartspend-token', '{TOKEN['value']}');")
        page = ctx.new_page()
        page.goto(BASE, wait_until="networkidle")
        page.wait_for_timeout(1200)

        # ---------------------------------------------------------- add via UI
        print("\n[1-3] adding Food ₹150, Travel ₹100, Shopping ₹500 through the form")
        page.goto(f"{BASE}/add", wait_until="networkidle")
        for name, amount, cat in [("Canteen lunch", "150", "Food"),
                                  ("Auto ride", "100", "Travel"),
                                  ("T-shirt", "500", "Shopping")]:
            page.fill("#exp-name", name)
            page.fill("#exp-amount", amount)
            page.get_by_role("button", name=cat, exact=True).click()
            page.get_by_role("button", name="Add expense").first.click()
            page.wait_for_timeout(900)
        check("three expenses stored", len(call("/expenses")) == 3)

        # --------------------------------------------------- totals on screen
        print("\n[4-5] dashboard totals + category analytics")
        page.goto(BASE, wait_until="networkidle")
        page.wait_for_timeout(1200)
        body = page.inner_text("main")
        check("dashboard shows ₹750 total", "750" in body, body[:120])
        check("dashboard lists Shopping split", "Shopping" in body)
        check("API total is 750", total() == 750)
        cats = {c["category"]: c["total"] for c in call("/dashboard")["category_breakdown"]}
        check("category analytics correct", cats == {"Food": 150, "Travel": 100, "Shopping": 500}, str(cats))
        page.screenshot(path=f"{SHOTS}/test-dashboard.png")

        # ------------------------------------------------- edit then delete
        print("\n[6] editing and deleting an expense through the UI")
        page.goto(f"{BASE}/expenses", wait_until="networkidle")
        page.wait_for_timeout(800)
        page.get_by_label("Edit Auto ride").click()
        page.fill("#exp-amount", "120")
        page.get_by_role("button", name="Save changes").click()
        page.wait_for_timeout(900)
        check("edit persisted (travel -> 120)", total() == 770, str(total()))

        page.get_by_label("Delete Auto ride").click()
        page.wait_for_timeout(400)
        page.get_by_role("button", name="Delete expense").click()
        page.wait_for_timeout(1000)
        check("delete persisted (total 650)", total() == 650, str(total()))
        check("row removed from table", "Auto ride" not in page.inner_text("main"))

        # ----------------------------------------------------- search/filter
        page.fill('input[aria-label="Search expenses"]', "canteen")
        page.wait_for_timeout(500)
        check("search filters to one row", page.inner_text("main").count("Canteen lunch") == 1)
        page.fill('input[aria-label="Search expenses"]', "")

        # -------------------------------------------------------- AI chatbot
        print("\n[8] AI assistant answers from stored data")
        page.goto(f"{BASE}/assistant", wait_until="networkidle")
        page.wait_for_timeout(1200)
        page.get_by_placeholder("Ask about your spending… e.g. how much can I spend today?").fill(
            "Where am I spending the most?")
        page.keyboard.press("Enter")
        page.wait_for_timeout(1800)
        chat = page.inner_text("main")
        check("assistant names Shopping as top category", "Shopping" in chat and "₹500" in chat, chat[-400:])
        check("rule-based label visible", "RULE-BASED" in chat.upper())
        page.screenshot(path=f"{SHOTS}/test-assistant.png")

        # ---------------------------------------------------- budget update
        print("\n[7] updating the monthly budget from settings")
        page.goto(f"{BASE}/settings", wait_until="networkidle")
        page.wait_for_timeout(900)
        page.fill("#s-budget", "5000")
        page.get_by_role("button", name="Save details").click()
        page.wait_for_timeout(1000)
        check("settings form shows saved name", page.input_value("#s-name") == "Aarav Sharma")
        dash = call("/dashboard")
        check("budget updated to 5000", dash["monthly_budget"] == 5000)
        check("remaining recomputed to 4350", dash["remaining_budget"] == 4350, str(dash["remaining_budget"]))
        page.screenshot(path=f"{SHOTS}/test-settings.png")

        # ------------------------------------------------ persistence reload
        print("\n[9] persistence after reload")
        page.reload(wait_until="networkidle")
        page.wait_for_timeout(1200)
        page.goto(f"{BASE}/expenses", wait_until="networkidle")
        page.wait_for_timeout(800)
        check("records survive reload", "Canteen lunch" in page.inner_text("main"))

        # ------------------------------------------------------------ theme
        print("\n[10] theme toggle")
        page.get_by_label("Toggle theme").click()
        page.wait_for_timeout(700)
        check("light theme applied", page.get_attribute("html", "data-theme") == "light")
        page.screenshot(path=f"{SHOTS}/test-light-theme.png")
        page.get_by_label("Toggle theme").click()
        page.wait_for_timeout(500)

        # ------------------------------------------------------ empty states
        print("\n[11] empty states")
        call("/data/reset", "POST")
        page.goto(BASE, wait_until="networkidle")
        page.wait_for_timeout(1300)
        main_txt = page.inner_text("main")
        check("dashboard empty state copy",
              "Welcome to SmartSpend AI!" in main_txt and "adding your first expense" in main_txt,
              main_txt[:200])
        page.screenshot(path=f"{SHOTS}/test-empty-dashboard.png")
        page.goto(f"{BASE}/expenses", wait_until="networkidle")
        page.wait_for_timeout(900)
        check("expenses empty state copy", "No expenses recorded yet" in page.inner_text("main"))

        # mobile responsiveness sanity check
        print("\n[12] mobile viewport")
        m = browser.new_context(viewport={"width": 390, "height": 844}, is_mobile=True, has_touch=True)
        m.add_init_script(f"localStorage.setItem('smartspend-token', '{TOKEN['value']}');")
        mp = m.new_page()
        mp.goto(BASE, wait_until="networkidle")
        mp.wait_for_timeout(1000)
        check("sidebar hidden on mobile", not mp.is_visible("aside >> nth=0") or mp.evaluate(
            "() => getComputedStyle(document.querySelector('aside')).display === 'none'"))
        mp.get_by_label("Open menu").click()
        mp.wait_for_timeout(600)
        check("mobile drawer opens", mp.get_by_role("navigation").get_by_role("link", name="Analytics").is_visible())
        mp.screenshot(path=f"{SHOTS}/test-mobile-menu.png")
        m.close()
        browser.close()

    # restore a nice demo state for the live preview
    print("\n[cleanup] loading 3-month demo dataset")
    call("/demo/load?months=3&replace=true", "POST")
    call("/profile", "PUT", {"name": "Aarav Sharma", "monthly_income": 25000,
                             "monthly_budget": 22000, "savings_target": 4000, "currency": "INR"})

    print(f"\n===== {ok} passed, {fail} failed =====")
    sys.exit(1 if fail else 0)


if __name__ == "__main__":
    main()
