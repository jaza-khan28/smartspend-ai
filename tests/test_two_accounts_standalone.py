#!/usr/bin/env python3
"""Standalone build: ACCOUNT A / ACCOUNT B isolation + no demo-data adoption.

Deliberately plants the OLD pre-login bucket (`smartspend-ai-v1`) holding the v1
demo profile (₹25,000 / ₹22,000 / ₹4,000 + 3 sample expenses) before signup, to
prove a new account on a *polluted* browser still starts at zero and that the
legacy numbers are never copied into a user's own bucket.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

HTML = Path(__file__).resolve().parents[1] / "standalone.html"
SHOTS = Path(__file__).resolve().parents[1] / "screenshots"
PW = "Str0ngPass!2026"
LEGACY = {
    "profile": {"name": "Aarav Sharma", "income": 25000, "budget": 22000,
                "savingsTarget": 4000, "currency": "INR"},
    "expenses": [
        {"id": 1, "date": "2026-10-02", "name": "Old canteen", "amount": 120,
         "category": "Food", "description": ""},
        {"id": 2, "date": "2026-10-05", "name": "Old cab", "amount": 240,
         "category": "Transport", "description": ""},
        {"id": 3, "date": "2026-10-09", "name": "Old books", "amount": 800,
         "category": "Education", "description": ""},
    ],
    "theme": "dark", "seeded": True,
}
fails: list[str] = []
errors: list[str] = []


def check(ok: bool, label: str, detail: str = ""):
    print(("  ✅ " if ok else "  ❌ ") + label + (f"  [{detail}]" if detail and not ok else ""))
    if not ok:
        fails.append(label + (f" [{detail}]" if detail else ""))


def signup(page, name: str, email: str, mobile: str):
    page.click('[data-goto="signup"]'); page.wait_for_timeout(350)
    page.fill("#au-name", name)
    page.fill("#au-email", email)
    page.fill("#au-mobile", mobile)
    page.fill("#au-pass", PW)
    page.fill("#au-pass2", PW)
    page.click("#auSignupBtn"); page.wait_for_timeout(1000)
    code = page.evaluate("() => Auth.otp().code")
    for i, ch in enumerate(code):
        page.fill(f"#au-otp-{i}", ch)
    page.click("#auOtpBtn"); page.wait_for_timeout(1400)


def login(page, ident: str):
    """Sign in from whichever auth screen we are on (login form or 'start over' link)."""
    if not page.query_selector("#auLoginForm"):
        link = page.query_selector('[data-goto="login"]') or page.query_selector('[data-goto="logout-setup"]')
        if link:
            link.click(); page.wait_for_timeout(500)
    page.fill("#au-ident", ident)
    page.fill("#au-pass", PW)
    page.click("#auLoginBtn"); page.wait_for_timeout(1800)


def bucket(page):
    return page.evaluate("""() => {
        const uid = Auth.current().id;
        for (const k of Object.keys(localStorage)) {
            if (k.indexOf(LS_KEY + ':u:') === 0 && k.indexOf(uid) > -1) return JSON.parse(localStorage.getItem(k));
        }
        return null;
    }""")


def snapshot(page):
    return page.evaluate("""() => ({
        user: Auth.current() ? Auth.current().email : null,
        uid: Auth.current() ? Auth.current().id : null,
        income: state.profile.income, budget: state.profile.budget,
        savings: state.profile.savingsTarget,
        expenses: state.expenses.length,
        total: state.expenses.reduce((a, e) => a + Number(e.amount || 0), 0),
        seeded: state.seeded,
        legacyStillThere: !!localStorage.getItem(LS_KEY),
        body: document.body.innerText.replace(/\\s+/g, ' ').slice(0, 240),
    })""")


with sync_playwright() as p:
    b = p.chromium.launch()
    ctx = b.new_context(viewport={"width": 1440, "height": 950})
    page = ctx.new_page()
    page.on("console", lambda m: errors.append(m.text) if m.type == "error"
            and "Failed to load resource" not in m.text else None)
    page.on("pageerror", lambda e: errors.append(str(e)))

    print("\n[0] Plant the old pre-login bucket, then load the app")
    page.goto(HTML.as_uri())
    page.evaluate("(legacy) => localStorage.setItem('smartspend-ai-v1', JSON.stringify(legacy))",
                  LEGACY)
    page.reload(); page.wait_for_timeout(700)
    planted = page.evaluate("() => !!localStorage.getItem('smartspend-ai-v1')")
    check(planted, "legacy bucket present before signup (polluted-browser simulation)")

    print("\n[1] ACCOUNT A — sign up on the polluted browser")
    signup(page, "Account A", "account.a@example.com", "9000000001")
    mode = page.evaluate("() => AuthUI.mode()")
    check(mode == "setup", f"first-run setup screen shown (got {mode})")
    fields = page.evaluate("""() => ({
        b: document.getElementById('au-budget').value,
        i: document.getElementById('au-income').value,
        s: document.getElementById('au-savings').value,
        start: (document.querySelector('#auStart label.on') || {}).dataset?.mode,
    })""")
    print(f"   setup form prefilled values: {fields}")
    check(fields["b"] == "" and fields["i"] == "" and fields["s"] == "",
          "setup form starts blank — no demo/legacy numbers pre-filled", str(fields))
    check(fields["start"] == "empty", "default start mode is 'empty', not demo", str(fields["start"]))
    a_uid = page.evaluate("() => Auth.current().id")
    print(f"   A user id: {a_uid}")

    print("\n[2] ACCOUNT A — enter ₹5,000 / ₹2,000 / ₹1,000 and start empty")
    page.fill("#au-budget", "2000")
    page.fill("#au-income", "5000")
    page.fill("#au-savings", "1000")
    page.click("#auSetupBtn"); page.wait_for_timeout(1600)
    s = snapshot(page)
    print(f"   state: {json.dumps({k: s[k] for k in ('income','budget','savings','expenses','total','seeded')})}")
    check(s["income"] == 5000 and s["budget"] == 2000 and s["savings"] == 1000, "A values saved")
    check(s["expenses"] == 0, "A starts with 0 expenses (legacy rows NOT adopted)", str(s["expenses"]))
    check(s["legacyStillThere"], "legacy bucket left untouched (no data destroyed)")

    print("\n[3] ACCOUNT A — add a ₹500 expense through the UI")
    page.evaluate("() => { location.hash = '#/add'; }")
    page.wait_for_timeout(900)
    page.fill("#f-name", "Groceries")
    page.fill("#f-amount", "500")
    page.fill("#f-date", "2026-11-27")
    page.click("#expenseForm button[type=submit]"); page.wait_for_timeout(1200)
    s = snapshot(page)
    check(s["expenses"] == 1 and s["total"] == 500, "1 expense of ₹500 saved",
          f"{s['expenses']}/{s['total']}")
    a_data = bucket(page)
    print(f"   A bucket: profile={a_data.get('profile')} expenses={len(a_data.get('expenses') or [])}")

    print("\n[4] ACCOUNT A — sign out")
    page.click('[data-action="sign-out"]'); page.wait_for_timeout(1200)
    out = page.evaluate("() => ({user: !!Auth.current(), authed: document.body.classList.contains('authed')})")
    check(not out["user"] and not out["authed"], "signed out, back on the auth screen", str(out))

    print("\n[5] ACCOUNT B — brand-new account on the same browser")
    signup(page, "Account B", "account.b@example.com", "9000000002")
    s = snapshot(page)
    print(f"   state: {json.dumps({k: s[k] for k in ('income','budget','savings','expenses','total','seeded')})}")
    check(s["uid"] != a_uid, "B has a different user id", f"{s['uid']} vs {a_uid}")
    if page.evaluate("() => AuthUI.mode()") == "setup":
        page.fill("#au-budget", "0"); page.fill("#au-income", "0"); page.fill("#au-savings", "0")
        page.click("#auSetupBtn"); page.wait_for_timeout(1500)
        s = snapshot(page)
    check(s["expenses"] == 0 and s["total"] == 0, "B has no expenses from A or from legacy",
          f"{s['expenses']}/{s['total']}")
    check(not (s["income"] == 5000 or s["budget"] == 2000 or s["savings"] == 1000),
          "B does not show A's income/budget/savings",
          f"{s['income']}/{s['budget']}/{s['savings']}")
    page.screenshot(path=str(SHOTS / "demo-b2-account-b-empty.png"))

    print("\n[6] ACCOUNT A — sign back in")
    if page.query_selector('[data-action="sign-out"]'):
        page.click('[data-action="sign-out"]')
    elif page.query_selector('[data-goto="logout-setup"]'):
        page.click('[data-goto="logout-setup"]')   # B is still on the first-run setup screen
    page.wait_for_timeout(1200)
    login(page, "account.a@example.com")
    s = snapshot(page)
    print(f"   state: {json.dumps({k: s[k] for k in ('income','budget','savings','expenses','total')})}")
    check(s["income"] == 5000 and s["budget"] == 2000 and s["savings"] == 1000,
          "A's profile restored after re-login")
    check(s["expenses"] == 1 and s["total"] == 500, "A's ₹500 expense restored after re-login")
    page.screenshot(path=str(SHOTS / "demo-b1-account-a-restored.png"))

    print("\n[7] Regression guard — demo data exists only behind explicit actions")
    page.evaluate("() => loadDemo()"); page.wait_for_timeout(900)
    s = snapshot(page)
    check(s["expenses"] > 1, "loadDemo() (user-clicked button) still works", str(s["expenses"]))
    page.evaluate("() => { localStorage.removeItem(LS_KEY); }")

    check(len([e for e in errors if "evict" not in e]) == 0, "no console/page errors",
          "; ".join(errors[:3]))
    b.close()

print("\n" + "=" * 74)
print("RESULT:", "ALL CHECKS PASSED" if not fails else f"{len(fails)} FAILURE(S)")
for f in fails:
    print("  ✗", f)
print("=" * 74)
sys.exit(1 if fails else 0)
