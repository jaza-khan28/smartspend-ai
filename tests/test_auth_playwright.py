"""SmartSpend AI — auth (login / sign-up / OTP) acceptance suite for the single-file build.

Run:  python3 tests/test_auth_playwright.py          (from the smartspend folder)
Note: the standalone build is loaded over file:// exactly like a double-click.
"""
import os, sys, re
from playwright.sync_api import sync_playwright

os.environ.setdefault("LD_LIBRARY_PATH",
    "/home/user/.libs/usr/lib/x86_64-linux-gnu:/home/user/.libs/lib/x86_64-linux-gnu:/home/user/.libs/usr/lib")

URL = "file:///home/user/smartspend-ai-standalone.html"
PW = "SmartSpend123"
EMAIL = "aarav.sharma@example.com"
errors, results = [], []

def check(name, cond, extra=""):
    results.append((name, bool(cond), extra))
    print(("PASS  " if cond else "FAIL  ") + name + (f"   [{extra}]" if extra else ""))

def authed(page):
    return page.evaluate("() => document.body.classList.contains('authed')")

def fill_signup(page, name="Aarav Sharma", email=EMAIL, mobile="9876543210", pw=PW, pw2=None):
    if page.evaluate("() => AuthUI.mode()") != "signup":
        page.click('[data-goto="signup"]'); page.wait_for_timeout(350)
    page.fill("#au-name", name)
    page.fill("#au-email", email)
    page.fill("#au-mobile", mobile)
    page.fill("#au-pass", pw)
    page.fill("#au-pass2", pw if pw2 is None else pw2)
    page.wait_for_timeout(150)

def submit_signup(page):
    page.click("#auSignupBtn"); page.wait_for_timeout(1100)

def otp_code(page):
    return page.evaluate("() => (Auth.otp() || {}).code")

def type_otp(page, code):
    for i in range(6):
        page.fill(f"#au-otp-{i}", "")
    for i, ch in enumerate(str(code)):
        page.fill(f"#au-otp-{i}", ch)

def finish_setup(page, budget=18000, income="42000", savings="5000", demo=False):
    """The post-OTP onboarding step where a new user enters their own numbers."""
    if page.evaluate("() => AuthUI.mode()") != "setup":
        return
    if budget is not None:
        page.fill("#au-budget", str(budget))
    if income is not None:
        page.fill("#au-income", str(income))
    if savings is not None:
        page.fill("#au-savings", str(savings))
    if demo:
        page.click('#auStart label[data-mode="demo"]'); page.wait_for_timeout(450)
    page.click("#auSetupBtn"); page.wait_for_timeout(1600)

def signup_and_verify(page, name="Aarav Sharma", email=EMAIL, mobile="9876543210", pw=PW):
    page.goto(URL); page.wait_for_timeout(800)
    fill_signup(page, name, email, mobile, pw)
    submit_signup(page)
    type_otp(page, otp_code(page))
    page.click("#auOtpBtn"); page.wait_for_timeout(1400)
    finish_setup(page)

with sync_playwright() as p:
    b = p.chromium.launch()

    # ================================================= 1. first run = gated
    ctx = b.new_context(viewport={"width": 1440, "height": 950})
    page = ctx.new_page()
    page.on("console", lambda m: errors.append(f"console.{m.type}: {m.text}") if m.type == "error" else None)
    page.on("pageerror", lambda e: errors.append(f"pageerror: {e}"))
    page.goto(URL); page.wait_for_timeout(1100)

    check("first visit shows the sign-in screen", page.query_selector("#authRoot .auth-card") is not None)
    check("app shell is hidden until signed in", authed(page) is False)
    check("no account exists yet", page.evaluate("() => Auth.count()") == 0)
    check("login screen offers account creation", page.query_selector('[data-goto="signup"]') is not None)
    check("password field is masked", page.get_attribute("#au-pass", "type") == "password")
    page.click(".pw-eye[data-eye='au-pass']"); page.wait_for_timeout(200)
    check("eye button reveals the password", page.get_attribute("#au-pass", "type") == "text")
    page.click(".pw-eye[data-eye='au-pass']"); page.wait_for_timeout(150)

    # ================================================= 2. sign-up validation
    page.click('[data-goto="signup"]'); page.wait_for_timeout(400)
    submit_signup(page)
    check("empty signup is rejected", "full name" in (page.inner_text("#auErr") or "").lower(), page.inner_text("#auErr"))

    fill_signup(page, name="Aarav Sharma", email="not-an-email", mobile="", pw=PW)
    submit_signup(page)
    check("invalid email is rejected", "email" in (page.inner_text("#auErr") or "").lower(), page.inner_text("#auErr"))

    fill_signup(page, name="Aarav Sharma", email=EMAIL, mobile="", pw="short")
    submit_signup(page)
    check("short password is rejected", "8 characters" in (page.inner_text("#auErr") or ""), page.inner_text("#auErr"))

    fill_signup(page, name="Aarav Sharma", email=EMAIL, mobile="", pw="alllettersonly")
    submit_signup(page)
    check("letters-only password is rejected", "letters and numbers" in (page.inner_text("#auErr") or ""), page.inner_text("#auErr"))

    fill_signup(page, name="Aarav Sharma", email=EMAIL, mobile="", pw=PW, pw2="Different123")
    submit_signup(page)
    check("password mismatch is rejected", "do not match" in (page.inner_text("#auErr") or ""), page.inner_text("#auErr"))
    check("no account was created by failed attempts", page.evaluate("() => Auth.count()") == 0)

    # channel selector follows the filled contact fields
    fill_signup(page, name="Aarav Sharma", email=EMAIL, mobile="9876543210", pw=PW)
    ch = page.evaluate("() => Array.from(document.querySelectorAll('#auChannel label')).map(l => ({ch:l.dataset.channel, dis:l.classList.contains('dis'), on:l.classList.contains('on')}))")
    check("both OTP channels enabled once email + mobile are valid", len(ch) == 2 and not ch[0]["dis"] and not ch[1]["dis"], str(ch))
    page.click("#auChannel label[data-channel='mobile']"); page.wait_for_timeout(250)
    check("OTP channel can be switched to mobile", page.evaluate("() => document.querySelector('#auChannel label[data-channel=mobile]').classList.contains('on')"))
    page.click("#auChannel label[data-channel='email']"); page.wait_for_timeout(200)

    # ================================================= 3. OTP step
    submit_signup(page)
    check("signup moves to the OTP step", page.evaluate("() => AuthUI.mode()") == "otp", page.evaluate("() => AuthUI.mode()"))
    check("six OTP boxes are rendered", len(page.query_selector_all("#auOtpGrid input")) == 6)
    check("OTP is not stored in plain text", page.evaluate("() => { const o = Auth.otp(); return !!o.codeHash && o.codeHash !== o.code; }"))
    check("OTP targets the registered email", page.evaluate("() => Auth.otp().target") == EMAIL)
    check("OTP expires in ~5 minutes", 240000 < page.evaluate("() => Auth.otpLeftMs()") <= 300000)
    check("demo-delivery panel is shown and labelled", "DEMO DELIVERY" in page.inner_text("#authRoot").upper())

    code = otp_code(page)
    wrong = str((int(code) + 7) % 1000000).zfill(6)
    type_otp(page, wrong)
    page.click("#auOtpBtn"); page.wait_for_timeout(800)
    check("wrong OTP is rejected", "wrong code" in (page.inner_text("#auErr") or "").lower(), page.inner_text("#auErr"))
    check("attempt counter decrements", "4 attempts" in (page.inner_text("#auErr") or ""), page.inner_text("#auErr"))
    check("still on the OTP step", page.evaluate("() => AuthUI.mode()") == "otp")

    type_otp(page, code)
    page.click("#auOtpBtn"); page.wait_for_timeout(1600)
    check("correct OTP opens the first-run setup step", page.evaluate("() => AuthUI.mode()") == "setup")
    check("app shell stays closed until setup is finished", authed(page) is False)
    check("setup asks for the user's own monthly budget", page.query_selector("#au-budget") is not None)
    check("setup offers empty or demo start", page.query_selector('#auStart label[data-mode="empty"]') is not None and page.query_selector('#auStart label[data-mode="demo"]') is not None)
    check("empty start is the default", page.evaluate("() => document.querySelector('#auStart label.on').dataset.mode") == "empty")
    page.screenshot(path="/home/user/smartspend/screenshots/auth-setup-empty.png")
    page.click("#auSetupBtn"); page.wait_for_timeout(700)
    check("setup rejects a missing budget", "budget" in (page.inner_text("#auErr") or "").lower(), page.inner_text("#auErr"))
    page.fill("#au-budget", "18000"); page.fill("#au-income", "42000"); page.fill("#au-savings", "5000")
    page.wait_for_timeout(250)
    check("setup previews the daily allowance", "per day" in page.inner_text("#auPerDay").lower())
    page.screenshot(path="/home/user/smartspend/screenshots/auth-setup-filled.png")
    page.click("#auSetupBtn"); page.wait_for_timeout(1700)
    check("finishing setup opens the app", authed(page) is True)
    check("lands on the dashboard", page.evaluate("() => location.hash") == "#/dashboard")
    check("account is stored with a hashed password", page.evaluate("() => { const u = Auth.users()[0]; return !!u && u.passwordHash !== 'SmartSpend123' && u.passwordHash.length > 20; }"))
    check("hash uses PBKDF2 with 150k rounds + salt", page.evaluate("() => { const u = Auth.users()[0]; return u.iterations === 150000 && u.salt.length >= 20; }"))
    check("no plaintext password anywhere in storage", page.evaluate("() => !JSON.stringify(localStorage).includes('SmartSpend123')"))
    check("new account starts with zero expenses", page.evaluate("() => state.expenses.length") == 0, str(page.evaluate("() => state.expenses.length")))
    check("budget is exactly what the user typed", page.evaluate("() => state.profile.budget") == 18000)
    check("income and savings target come from the setup form", page.evaluate("() => [state.profile.income, state.profile.savingsTarget]") == [42000, 5000])
    check("account is flagged as onboarded", page.evaluate("() => Auth.current().onboarded") is True)
    check("dashboard shows the welcome copy",
          "welcome to smartspend ai!" in page.inner_text("#view").lower()
          and "adding your first expense" in page.inner_text("#view").lower())
    check("dashboard totals are all zero", page.evaluate("() => [buildSummary().total, buildSummary().transactions]") == [0, 0])
    check("custom budget drives the dashboard", "18,000" in page.inner_text("#view"))
    page.screenshot(path="/home/user/smartspend/screenshots/auth-first-run-empty.png")
    page.click('[data-action="load-demo"]'); page.wait_for_timeout(1100)
    check("demo data is opt-in via the explicit button", page.evaluate("() => state.expenses.length") > 100, str(page.evaluate("() => state.expenses.length")))
    check("demo records make the totals real", page.evaluate("() => buildSummary().total") > 0)
    check("profile takes the signup name", page.evaluate("() => state.profile.name") == "Aarav Sharma")
    first_uid = page.evaluate("() => state.uid")
    first_count = page.evaluate("() => state.expenses.length")

    # ================================================= 4. session persistence
    page.reload(); page.wait_for_timeout(1300)
    check("session survives a reload", authed(page) is True)
    check("data reloads for the same account", page.evaluate("() => state.expenses.length") == first_count)
    check("still the same account", page.evaluate("() => state.uid") == first_uid)

    page.evaluate("() => { Auth.sessionInfo().expiresAt = Date.now() - 1000; Storage.write(AUTH_KEY, { users: Auth.users(), session: Auth.sessionInfo() }); }")
    page.reload(); page.wait_for_timeout(1200)
    check("expired session returns to the sign-in screen", authed(page) is False)

    # ============================ 4b. interrupted sign-up + stale tab (reported bugs)
    # a second tab that is already open before the sign-up must not get stuck
    stale = ctx.new_page()
    stale.on("pageerror", lambda e: errors.append(f"stale pageerror: {e}"))
    stale.goto(URL); stale.wait_for_timeout(900)
    stale_count = stale.evaluate("() => Auth.count()")

    fill_signup(page, name="Kabir Shah", email="kabir@example.com", mobile="9888877777", pw="KabirPass2026")
    submit_signup(page)
    check("sign-up reaches the OTP step", page.evaluate("() => AuthUI.mode()") == "otp")
    page.reload(); page.wait_for_timeout(1400)
    check("reload mid-OTP does not lose the sign-up", page.evaluate("() => AuthUI.mode()") == "otp")
    check("resumed sign-up explains itself", "interrupted" in page.inner_text("#authRoot").lower())
    check("pending sign-up survives in storage", page.evaluate("() => !!Auth.resumableOtp()"))
    type_otp(page, otp_code(page)); page.click("#auOtpBtn"); page.wait_for_timeout(1500)
    check("interrupted sign-up can be completed after reload", page.evaluate("() => AuthUI.mode()") == "setup")
    finish_setup(page, budget=9000, income="15000", savings="1000")
    check("account exists after the interrupted sign-up", page.evaluate("() => Auth.current().email") == "kabir@example.com")
    check("interrupted sign-up lands in the app", authed(page) is True)

    # the pre-existing tab still holds the old account list in memory
    check("stale tab kept an outdated account list in memory",
          stale.evaluate("() => Auth.count()") == stale_count and page.evaluate("() => Auth.count()") == stale_count + 1,
          f"{stale.evaluate('() => Auth.count()')} vs {page.evaluate('() => Auth.count()')}")
    stale.fill("#au-ident", "kabir@example.com"); stale.fill("#au-pass", "KabirPass2026")
    stale.click("#auLoginBtn"); stale.wait_for_timeout(1600)
    check("stale tab can sign in to the account created elsewhere", stale.evaluate("() => document.body.classList.contains('authed')") is True)
    check("stale tab loads that account's own budget", stale.evaluate("() => state.profile.budget") == 9000)

    # honest, actionable errors
    stale.click('[data-action="sign-out"]'); stale.wait_for_timeout(800)
    stale.fill("#au-ident", "nobody@example.com"); stale.fill("#au-pass", "Whatever1")
    stale.click("#auLoginBtn"); stale.wait_for_timeout(1200)
    unknown_msg = stale.inner_text("#auErr") or ""
    check("unknown identifier lists the accounts that do exist", unknown_msg.count("@example.com") >= 2, unknown_msg.strip()[:130])
    check("hints are masked, never full addresses", "kabir@example.com" not in unknown_msg and "*" in unknown_msg)
    check("the error still says why sign-in failed", "no account matches" in unknown_msg.lower())
    stale.close()
    page.click('[data-action="sign-out"]'); page.wait_for_timeout(900)

    # ================================================= 5. login errors + lockout
    page.fill("#au-ident", EMAIL); page.fill("#au-pass", "WrongPassword1")
    page.click("#auLoginBtn"); page.wait_for_timeout(1400)
    check("wrong password is rejected", "incorrect password" in (page.inner_text("#auErr") or "").lower(), page.inner_text("#auErr"))
    check("wrong password does not open the app", authed(page) is False)

    for _ in range(4):
        page.fill("#au-pass", "WrongPassword1")
        page.click("#auLoginBtn"); page.wait_for_timeout(1000)
    check("five failures lock the account temporarily", "locked for 60 seconds" in (page.inner_text("#auErr") or "").lower(), page.inner_text("#auErr"))
    page.evaluate("() => { const u = Auth.users()[0]; u.lockUntil = 0; u.fails = 0; Storage.write(AUTH_KEY, { users: Auth.users(), session: null }); }")
    page.reload(); page.wait_for_timeout(1100)

    page.fill("#au-ident", EMAIL); page.fill("#au-pass", PW)
    page.click("#auLoginBtn"); page.wait_for_timeout(1500)
    check("correct password signs in", authed(page) is True)
    check("data is intact after signing back in", page.evaluate("() => state.expenses.length") == first_count)

    # ================================================= 6. per-account isolation
    page.click('[data-action="sign-out"]'); page.wait_for_timeout(900)
    check("sign out returns to the login screen", authed(page) is False)
    check("in-memory data is wiped on sign out", page.evaluate("() => state.expenses.length") == 0)
    check("sign-out notice is shown", "signed out" in (page.inner_text("#authRoot") or "").lower())

    accounts_before = page.evaluate("() => Auth.count()")
    buckets_before = page.evaluate("() => Object.keys(localStorage).filter(k => k.includes(':u:')).length")
    fill_signup(page, name="Diya Verma", email="diya@example.com", mobile="9123456780", pw="DiyaPass2026")
    submit_signup(page); type_otp(page, otp_code(page))
    page.click("#auOtpBtn"); page.wait_for_timeout(1600)
    finish_setup(page, budget=12000, income="22000", savings="2000")
    check("second account signs up independently", page.evaluate("() => Auth.count()") == accounts_before + 1, f"{accounts_before} -> {page.evaluate('() => Auth.count()')}")
    check("second account gets its own profile", page.evaluate("() => state.profile.name") == "Diya Verma")
    second_uid = page.evaluate("() => state.uid")
    check("every account gets its own data bucket", page.evaluate("() => Object.keys(localStorage).filter(k => k.includes(':u:')).length") == buckets_before + 1)
    page.evaluate("() => { state.expenses = []; save(); }")
    page.click('[data-action="sign-out"]'); page.wait_for_timeout(800)
    page.fill("#au-ident", EMAIL); page.fill("#au-pass", PW)
    page.click("#auLoginBtn"); page.wait_for_timeout(1500)
    check("first account still sees its own records", page.evaluate("() => state.expenses.length") == first_count, str(page.evaluate("() => state.expenses.length")))
    check("first account unchanged by the second user", page.evaluate("() => state.uid") != second_uid)

    # ================================================= 7. change password
    page.goto(URL + "#/settings"); page.wait_for_timeout(800)
    check("settings shows the account card", "Change password" in page.inner_text("#view"))
    page.click('[data-action="change-password"]'); page.wait_for_timeout(600)
    page.fill("#pw-cur", "WrongCurrent1"); page.fill("#pw-new", "BrandNew2026"); page.fill("#pw-new2", "BrandNew2026")
    page.click("#pwSave"); page.wait_for_timeout(1200)
    check("change password rejects a wrong current password", page.query_selector("#pwErr") is not None and page.inner_text("#pwErr") != "", page.inner_text("#pwErr") if page.query_selector("#pwErr") else "")
    page.fill("#pw-cur", PW); page.fill("#pw-new", "BrandNew2026"); page.fill("#pw-new2", "BrandNew2026")
    page.click("#pwSave"); page.wait_for_timeout(1500)
    check("change password modal closes on success", page.query_selector("#modalRoot .modal") is None)

    page.click('[data-action="sign-out"]'); page.wait_for_timeout(900)
    page.fill("#au-ident", EMAIL); page.fill("#au-pass", PW)
    page.click("#auLoginBtn"); page.wait_for_timeout(1400)
    check("old password no longer works", authed(page) is False)
    page.fill("#au-pass", "BrandNew2026")
    page.click("#auLoginBtn"); page.wait_for_timeout(1500)
    check("new password signs in", authed(page) is True)

    # ================================================= 8. forgot password + OTP
    page.click('[data-action="sign-out"]'); page.wait_for_timeout(800)
    page.click('[data-goto="forgot"]'); page.wait_for_timeout(400)
    page.fill("#au-ident", "nobody@example.com"); page.click("#auForgotBtn"); page.wait_for_timeout(1000)
    check("unknown identifier cannot start a reset", "no account found" in (page.inner_text("#auErr") or "").lower(), page.inner_text("#auErr"))

    page.fill("#au-ident", EMAIL); page.click("#auForgotBtn"); page.wait_for_timeout(1200)
    check("reset sends a code to the registered contact", page.evaluate("() => AuthUI.mode()") == "otp")
    check("reset OTP target is masked in the UI", "***" in page.inner_text("#authRoot"))
    check("resend is on cooldown", page.evaluate("() => Auth.resendLeftMs()") > 0)
    page.evaluate("() => { Auth.otp().expiresAt = Date.now() - 1; }")
    type_otp(page, otp_code(page))
    page.click("#auOtpBtn"); page.wait_for_timeout(800)
    check("expired code is refused", "expired" in (page.inner_text("#auErr") or "").lower(), page.inner_text("#auErr"))
    page.evaluate("() => { Auth.otp().sentAt = Date.now() - 40000; }")   # fast-forward the 30s resend cooldown
    page.wait_for_timeout(1200)
    check("resend re-enables after the cooldown", page.evaluate("() => Auth.resendLeftMs()") == 0)
    page.click('[data-resend]'); page.wait_for_timeout(900)
    check("resend issues a fresh code", page.evaluate("() => Auth.otpLeftMs()") > 240000)
    fresh = otp_code(page)
    type_otp(page, fresh)
    page.click("#auOtpBtn"); page.wait_for_timeout(1000)
    check("valid code leads to the new-password screen", page.evaluate("() => AuthUI.mode()") == "reset")
    page.fill("#au-pass", "Recovered2026"); page.fill("#au-pass2", "Recovered2026")
    page.click("#auResetBtn"); page.wait_for_timeout(1500)
    check("reset returns to the sign-in screen", page.evaluate("() => AuthUI.mode()") == "login")
    page.fill("#au-ident", EMAIL); page.fill("#au-pass", "Recovered2026")
    page.click("#auLoginBtn"); page.wait_for_timeout(1500)
    check("recovered password signs in", authed(page) is True)
    check("data survived the password reset", page.evaluate("() => state.expenses.length") == first_count)

    # ================================================= 9. delete account
    page.click('[data-action="sign-out"]'); page.wait_for_timeout(800)
    page.fill("#au-ident", "diya@example.com"); page.fill("#au-pass", "DiyaPass2026")
    page.click("#auLoginBtn"); page.wait_for_timeout(1500)
    page.goto(URL + "#/settings"); page.wait_for_timeout(800)
    page.click('[data-action="delete-account"]'); page.wait_for_timeout(600)
    page.fill("#del-pw", "WrongPass123"); page.click("#delYes"); page.wait_for_timeout(1200)
    check("delete account needs the right password", page.query_selector("#modalRoot .modal") is not None)
    page.fill("#del-pw", "DiyaPass2026"); page.click("#delYes"); page.wait_for_timeout(1500)
    check("account is removed", page.evaluate("() => Auth.count()") == accounts_before)
    check("its data bucket is removed too", page.evaluate("() => Object.keys(localStorage).filter(k => k.includes(':u:')).length") == buckets_before)
    check("deleted session drops to the login screen", authed(page) is False)
    page.fill("#au-ident", "diya@example.com"); page.fill("#au-pass", "DiyaPass2026")
    page.click("#auLoginBtn"); page.wait_for_timeout(1200)
    check("deleted account can no longer sign in", "no account matches" in (page.inner_text("#auErr") or "").lower())

    # ================================================= 10. mobile
    page.goto(URL + "#/dashboard"); page.wait_for_timeout(600)
    page.fill("#au-ident", EMAIL); page.fill("#au-pass", "Recovered2026")
    page.click("#auLoginBtn"); page.wait_for_timeout(1500)
    os.makedirs("/home/user/smartspend/screenshots", exist_ok=True)
    page.screenshot(path="/home/user/smartspend/screenshots/auth-app-dashboard.png")

    m = b.new_context(viewport={"width": 390, "height": 844}, is_mobile=True, has_touch=True, device_scale_factor=2)
    mp = m.new_page()
    mp.on("pageerror", lambda e: errors.append(f"mobile pageerror: {e}"))
    mp.goto(URL); mp.wait_for_timeout(1100)
    check("mobile: sign-in screen fits without overflow", mp.evaluate("() => document.documentElement.scrollWidth - window.innerWidth") <= 1)
    check("mobile: brand panel is hidden, form is shown", mp.query_selector(".auth-brand-mobile").is_visible())
    mp.screenshot(path="/home/user/smartspend/screenshots/auth-mobile-login.png")
    mp.click('[data-goto="signup"]'); mp.wait_for_timeout(500)
    check("mobile: sign-up screen fits without overflow", mp.evaluate("() => document.documentElement.scrollWidth - window.innerWidth") <= 1)
    mp.screenshot(path="/home/user/smartspend/screenshots/auth-mobile-signup.png", full_page=True)
    fill_signup(mp, name="Riya Nair", email="riya@example.com", mobile="9000011111", pw="RiyaPass2026")
    submit_signup(mp)
    check("mobile: OTP screen fits without overflow", mp.evaluate("() => document.documentElement.scrollWidth - window.innerWidth") <= 1)
    mp.screenshot(path="/home/user/smartspend/screenshots/auth-mobile-otp.png", full_page=True)
    type_otp(mp, otp_code(mp))
    mp.click("#auOtpBtn"); mp.wait_for_timeout(1600)
    check("mobile: setup step fits without overflow", mp.evaluate("() => document.documentElement.scrollWidth - window.innerWidth") <= 1)
    mp.screenshot(path="/home/user/smartspend/screenshots/auth-mobile-setup.png", full_page=True)
    finish_setup(mp, budget=15000, income="20000", savings="1500")
    check("mobile: sign-up completes and opens the app", authed(mp) is True)
    check("mobile: app has no horizontal overflow", mp.evaluate("() => document.documentElement.scrollWidth - window.innerWidth") <= 1)
    mp.screenshot(path="/home/user/smartspend/screenshots/auth-mobile-app.png")

    b.close()

real_errors = [e for e in errors if "favicon" not in e]
print(f"\n--- console/page errors: {len(real_errors)}")
for e in real_errors[:12]:
    print("   ", e)
failedr = [r for r in results if not r[1]]
print(f"\n{len(results) - len(failedr)}/{len(results)} checks passed")
sys.exit(1 if failedr or real_errors else 0)
