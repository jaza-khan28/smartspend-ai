import os, sys, json, re
from playwright.sync_api import sync_playwright

os.environ.setdefault("LD_LIBRARY_PATH",
    "/home/user/.libs/usr/lib/x86_64-linux-gnu:/home/user/.libs/lib/x86_64-linux-gnu:/home/user/.libs/usr/lib")

URL = "file:///home/user/smartspend-ai-standalone.html"
errors, results = [], []

def check(name, cond, extra=""):
    results.append((name, bool(cond), extra))
    print(("PASS  " if cond else "FAIL  ") + name + (f"   [{extra}]" if extra else ""))

def txt(page, sel):
    el = page.query_selector(sel)
    return (el.inner_text() if el else "").strip()


AUTH_EMAIL = "test.user@example.com"
AUTH_PW = "TestPass2026"

def bootstrap_auth(page):
    """First-run now opens a login screen — create an account and verify the OTP."""
    page.goto(URL); page.wait_for_timeout(900)
    if page.evaluate("() => document.body.classList.contains('authed')"):
        return
    page.click('[data-goto="signup"]'); page.wait_for_timeout(350)
    page.fill("#au-name", "Test User")
    page.fill("#au-email", AUTH_EMAIL)
    page.fill("#au-mobile", "9876543210")
    page.fill("#au-pass", AUTH_PW)
    page.fill("#au-pass2", AUTH_PW)
    page.click("#auSignupBtn"); page.wait_for_timeout(1100)
    code = page.evaluate("() => Auth.otp().code")
    for i, ch in enumerate(code):
        page.fill(f"#au-otp-{i}", ch)
    page.click("#auOtpBtn"); page.wait_for_timeout(1500)
    # first-run setup: this suite exercises the demo dashboard, so opt in to sample data
    if page.evaluate("() => AuthUI.mode()") == "setup":
        page.fill("#au-budget", "22000")
        page.fill("#au-income", "60000")
        page.fill("#au-savings", "4000")
        page.click('#auStart label[data-mode="demo"]'); page.wait_for_timeout(450)
        page.click("#auSetupBtn"); page.wait_for_timeout(1700)

with sync_playwright() as p:
    b = p.chromium.launch()
    ctx = b.new_context(viewport={"width": 1440, "height": 950})
    page = ctx.new_page()
    page.on("console", lambda m: errors.append(f"console.{m.type}: {m.text}") if m.type == "error" else None)
    page.on("pageerror", lambda e: errors.append(f"pageerror: {e}"))

    bootstrap_auth(page)

    # --- boot + seeded demo data
    body = page.inner_text("body")
    check("page renders without crashing", "SmartSpend" in body)
    nav_count = len(page.query_selector_all(".nav-item"))
    check("7 navigation items", nav_count == 7, f"{nav_count}")
    st = page.evaluate("() => ({n: state.expenses.length, t: state.theme, key: LS_KEY})")
    check("demo data seeded on first visit", st["n"] > 100, f"{st['n']} records")

    dash = page.inner_text("#view")
    check("dashboard shows spend total", "₹" in dash and "total money spent" in dash.lower())
    check("dashboard renders charts", len(page.query_selector_all("#view .bar-col")) >= 7 and page.query_selector("#view .donut") is not None)

    # --- every route
    routes = {
        "/add": "Record a new expense",
        "/expenses": "Expense records",
        "/analytics": "Spending analytics",
        "/assistant": "SmartSpend AI Assistant",
        "/budget": "Update your financial plan",
        "/settings": "Profile & financial details",
        "/dashboard": "total money spent",
    }
    for path, needle in routes.items():
        page.click(f'.nav-item[href="#{path}"]')
        page.wait_for_timeout(450)
        view_txt = page.inner_text("#view").lower()
        ok = needle.lower() in view_txt
        check(f"route {path}", ok, "" if ok else "missing text")
        if path == "/dashboard":
            check("nav highlight follows route", "active" in (page.query_selector(f'.nav-item[href="#{path}"]').get_attribute("class") or ""))

    # --- helper: switch to a clean state
    page.click('.nav-item[href="#/settings"]')
    page.wait_for_timeout(400)
    page.click('[data-action="ask-reset"]')
    page.wait_for_timeout(300)
    check("reset asks for confirmation", page.query_selector("#confirmReset") is not None)
    page.click("#confirmReset")
    page.wait_for_timeout(400)
    n0 = page.evaluate("() => state.expenses.length")
    check("reset clears all expenses", n0 == 0, f"{n0}")

    # --- ANCHOR 1: add 150 + 100 + 500 = 750
    def add_expense(name, amount, category, date="2026-11-27"):
        page.click('.nav-item[href="#/add"]')
        page.wait_for_timeout(350)
        page.fill("#f-name", name)
        page.fill("#f-amount", str(amount))
        page.fill("#f-date", date)
        page.click(f'[data-pick-cat="{category}"]')
        page.click('#expenseForm button[type="submit"]')
        page.wait_for_timeout(300)

    add_expense("Canteen lunch", 150, "Food")
    add_expense("Metro card", 100, "Travel")
    add_expense("Textbook", 500, "Education")
    total = page.evaluate("() => buildSummary().total")
    check("3 expenses sum to ₹750", abs(total - 750) < 0.01, f"{total}")
    check("3 records stored", page.evaluate("() => state.expenses.length") == 3)

    # --- ANCHOR 2: add Travel ₹650 then delete it
    add_expense("Weekend trip", 650, "Travel")
    tot2 = page.evaluate("() => buildSummary().total")
    check("total after travel = ₹1400", abs(tot2 - 1400) < 0.01, f"{tot2}")

    page.click('.nav-item[href="#/expenses"]')
    page.wait_for_timeout(400)
    rows = page.query_selector_all("#recordsArea tbody tr")
    check("expenses table lists 4 rows", len(rows) == 4, f"{len(rows)}")
    page.click('button[data-action="del"][aria-label="Delete Weekend trip"]')
    page.wait_for_timeout(350)
    check("delete shows confirmation modal", page.query_selector("#confirmDel") is not None)
    page.click("#confirmDel")
    page.wait_for_timeout(450)
    tot3 = page.evaluate("() => buildSummary().total")
    check("total back to ₹750 after delete", abs(tot3 - 750) < 0.01, f"{tot3}")
    check("deleted row gone from table", len(page.query_selector_all("#recordsArea tbody tr")) == 3)

    # --- ANCHOR 3: budget change updates remaining
    page.click('.nav-item[href="#/budget"]')
    page.wait_for_timeout(400)
    page.fill("#p-budget", "1000")
    page.click('#planForm button[type="submit"]')
    page.wait_for_timeout(450)
    prof = page.evaluate("() => state.profile.budget")
    rem = page.evaluate("() => buildSummary().remaining")
    check("budget saved as ₹1000", abs(prof - 1000) < 0.01, f"{prof}")
    check("remaining recomputed to ₹250", abs(rem - 250) < 0.01, f"{rem}")
    budget_page = page.inner_text("#view")
    check("budget page reflects new plan", "1,000" in budget_page and "250" in budget_page)

    # --- validation: empty name / zero amount / future date
    page.click('.nav-item[href="#/add"]')
    page.wait_for_timeout(350)
    page.click('#expenseForm button[type="submit"]')
    page.wait_for_timeout(300)
    errs = page.query_selector_all("#expenseForm .err")
    check("empty form shows field validation errors", len(errs) >= 2, f"{len(errs)}")
    page.fill("#f-name", "Future thing")
    page.fill("#f-amount", "0")
    page.fill("#f-date", "2030-01-01")
    page.click('#expenseForm button[type="submit"]')
    page.wait_for_timeout(300)
    check("invalid amount + future date rejected", page.evaluate("() => state.expenses.length") == 3)

    # --- edit an expense
    page.click('.nav-item[href="#/expenses"]')
    page.wait_for_timeout(400)
    page.click('button[data-action="edit"][aria-label="Edit Canteen lunch"]')
    page.wait_for_timeout(350)
    page.fill("#f-amount", "200")
    page.click('#expenseForm button[type="submit"]')
    page.wait_for_timeout(400)
    tot4 = page.evaluate("() => buildSummary().total")
    check("edit updates total to ₹800", abs(tot4 - 800) < 0.01, f"{tot4}")

    # --- filters + search
    page.fill("#searchInput", "metro")
    page.wait_for_timeout(350)
    check("search filters to 1 row", len(page.query_selector_all("#recordsArea tbody tr")) == 1)
    page.fill("#searchInput", "zzz-not-there")
    page.wait_for_timeout(350)
    check("empty state for no matches", "No records match your filters" in page.inner_text("#recordsArea"))
    page.click('[data-action="reset-filters"]')
    page.wait_for_timeout(350)
    check("clear filters restores rows", len(page.query_selector_all("#recordsArea tbody tr")) == 3)
    page.click('#catChips [data-cat="Travel"]')
    page.wait_for_timeout(300)
    check("category chip filters to Travel", len(page.query_selector_all("#recordsArea tbody tr")) == 1)
    page.click('#catChips [data-cat="All"]')
    page.wait_for_timeout(300)

    # --- AI assistant answers from real data
    page.click('.nav-item[href="#/assistant"]')
    page.wait_for_timeout(450)
    def ask(q):
        page.fill("#chatInput", q)
        page.click('#chatForm button[type="submit"]')
        page.wait_for_timeout(900)
    ask("Where am I spending the most?")
    ask("How much can I spend today?")
    ask("Am I following my monthly budget?")
    chat = page.inner_text("#chatBody")
    # assert the answers quote figures that really come from this account's data
    # (the demo dataset is generated relative to today, so no amount is hardcoded)
    candidates = page.evaluate("""() => {
        const s = buildSummary();
        const nums = [s.total, s.budget, s.remaining, s.dailyLimit];
        (s.categories || []).forEach(c => nums.push(c.total));
        return nums.filter(n => Number(n) > 0).map(n => Math.round(Number(n)));
    }""")
    variants = set()
    for n in candidates:
        variants.update({str(n), f"{n:,}"})
    hit = sorted(v for v in variants if v in chat)
    check("assistant answers quote figures from the user's own data",
          bool(hit), f"none of {sorted(set(candidates))[:6]} found in the chat")
    check("assistant reveals budget ₹1000", "1,000" in chat or "1000" in chat)
    check("assistant shows rule-based badges", page.query_selector_all("#chatBody .msg-meta .tag").__len__() >= 3,
          f"{page.query_selector_all('#chatBody .msg-meta .tag').__len__()}")
    check("assistant labels the engine", "Rule-based" in page.inner_text(".chat-note"))
    page.click('[data-action="gen-summary"]')
    page.wait_for_timeout(400)
    check("summary generated from data", "summary" in page.inner_text("#summaryHost").lower())
    page.click('[data-prompt]')
    page.wait_for_timeout(900)
    check("suggestion chip sends a question", page.evaluate("() => ui.chat.filter(m => m.role === 'user').length") >= 4)

    # --- ANCHOR 4: persistence across reload
    page.reload()
    page.wait_for_timeout(900)
    persisted = page.evaluate("() => ({n: state.expenses.length, b: state.profile.budget, t: buildSummary().total})")
    check("records persist after reload", persisted["n"] == 3, f"{persisted}")
    check("budget persists after reload", abs(persisted["b"] - 1000) < 0.01)
    check("totals recomputed after reload", abs(persisted["t"] - 800) < 0.01)

    # --- CSV export
    with page.expect_download() as dl:
        page.click('.nav-item[href="#/expenses"]')
        page.wait_for_timeout(400)
        page.click('[data-action="export-csv"]')
    csv = dl.value
    path = str(csv.path())
    content = open(path, "rb").read().decode("utf-8-sig")
    check("CSV downloads with filename", csv.suggested_filename.endswith(".csv"), csv.suggested_filename)
    check("CSV has header + rows + total", "Category" in content and "Canteen lunch" in content and "Total" in content)

    # --- theme toggle + persistence
    page.click("#themeBtn")
    page.wait_for_timeout(400)
    theme = page.evaluate("() => document.documentElement.getAttribute('data-theme')")
    check("theme toggles to light", theme == "light", theme)
    page.reload(); page.wait_for_timeout(700)
    check("theme persists across reload", page.evaluate("() => document.documentElement.getAttribute('data-theme')") == "light")
    page.click("#themeBtn"); page.wait_for_timeout(300)

    # --- analytics with sparse data
    page.click('.nav-item[href="#/analytics"]')
    page.wait_for_timeout(500)
    ana = page.inner_text("#view")
    check("analytics renders for real data", "Daily spending trend" in ana and "Category breakdown" in ana)
    check("analytics charts drawn", page.query_selector("#view svg.area-chart") is not None)

    # --- demo data reload from settings
    page.click('.nav-item[href="#/settings"]')
    page.wait_for_timeout(400)
    page.click('[data-action="load-demo"]')
    page.wait_for_timeout(500)
    check("demo data loads from settings", page.evaluate("() => state.expenses.length") > 100)

    # --- month switch
    page.click('.nav-item[href="#/dashboard"]')
    page.wait_for_timeout(400)
    opts = page.evaluate("() => Array.from(document.querySelectorAll('[aria-label=\"Select month\"] option')).map(o => o.value).filter(Boolean)")
    check("month selector lists stored months", len(opts) >= 2, f"{opts}")
    if opts:
        page.select_option('[aria-label="Select month"]', opts[-1])
        page.wait_for_timeout(500)
        check("switching month changes totals", page.evaluate("() => buildSummary().month") == opts[-1])

    # screenshots
    os.makedirs("/home/user/smartspend/screenshots/standalone", exist_ok=True)
    for path, name in [("/dashboard", "standalone-dashboard"), ("/analytics", "standalone-analytics"),
                       ("/assistant", "standalone-assistant"), ("/expenses", "standalone-expenses"),
                       ("/budget", "standalone-budget"), ("/settings", "standalone-settings")]:
        page.click(f'.nav-item[href="#{path}"]')
        page.wait_for_timeout(700)
        page.screenshot(path=f"/home/user/smartspend/screenshots/{name}.png")

    # --- mobile
    m = b.new_context(viewport={"width": 390, "height": 844}, is_mobile=True, has_touch=True,
                      user_agent="Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 Mobile/15E148")
    mp = m.new_page()
    mp.on("pageerror", lambda e: errors.append(f"mobile pageerror: {e}"))
    bootstrap_auth(mp)
    check("mobile: sidebar hidden by default", mp.query_selector("#sidebar").is_visible() is False or
          "open" not in (mp.query_selector("#sidebar").get_attribute("class") or ""))
    mp.click("#menuBtn"); mp.wait_for_timeout(400)
    check("mobile: hamburger opens drawer", "open" in (mp.query_selector("#sidebar").get_attribute("class") or ""))
    mp.screenshot(path="/home/user/smartspend/screenshots/standalone-mobile-drawer.png")
    mp.click('.nav-item[href="#/expenses"]'); mp.wait_for_timeout(600)
    check("mobile: drawer closes after nav", "open" not in (mp.query_selector("#sidebar").get_attribute("class") or ""))
    ov = mp.evaluate("() => document.documentElement.scrollWidth - window.innerWidth")
    check("mobile: no horizontal overflow", ov <= 1, f"{ov}px")
    check("mobile: card list replaces table", mp.query_selector("#recordsArea .mobile-list").is_visible() is True)
    mp.screenshot(path="/home/user/smartspend/screenshots/standalone-mobile.png", full_page=False)
    mp.goto(URL + "#/add"); mp.wait_for_timeout(700)
    ov2 = mp.evaluate("() => document.documentElement.scrollWidth - window.innerWidth")
    check("mobile: add page no overflow", ov2 <= 1, f"{ov2}px")
    mp.screenshot(path="/home/user/smartspend/screenshots/standalone-mobile-add.png")

    # tablet
    t = b.new_context(viewport={"width": 820, "height": 1000})
    tp = t.new_page(); bootstrap_auth(tp)
    ovt = tp.evaluate("() => document.documentElement.scrollWidth - window.innerWidth")
    check("tablet: no horizontal overflow", ovt <= 1, f"{ovt}px")

    b.close()

print("\n--- console/page errors:", len([e for e in errors if "favicon" not in e]))
for e in errors[:15]:
    print("   ", e)
failed = [r for r in results if not r[1]]
print(f"\n{len(results) - len(failed)}/{len(results)} checks passed")
sys.exit(1 if failed else 0)
