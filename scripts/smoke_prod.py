#!/usr/bin/env python3
"""Production smoke test for a deployed SmartSpend AI backend.

It proves, over real HTTP against your live URL, that:
  * the API is up and the React bundle is served;
  * a brand-new registration is 0 / 0 / 0 with zero expenses (no demo data);
  * values typed by ACCOUNT A persist across logout + re-login;
  * ACCOUNT B is completely isolated from A (including cross-user 404s);
  * unauthenticated calls are rejected;
  * CORS is configured for your frontend origin (when --origin is given);
  * the SPA deep-link fallback works (/expenses returns index.html, not 404).

Usage
  python3 scripts/smoke_prod.py https://smartspend-ai.onrender.com
  python3 scripts/smoke_prod.py https://smartspend-ai.onrender.com \
      --origin https://smartspend-ai-orcin.vercel.app
  python3 scripts/smoke_prod.py http://127.0.0.1:8000 --keep   # keep the test accounts

Exit code 0 = every check passed, 1 = something failed (safe for CI).
"""
from __future__ import annotations

import argparse
import json
import sys
import time
import urllib.error
import urllib.request

PASSWORD = "Str0ngPass!2026"
fails: list[str] = []


class Client:
    def __init__(self, base: str):
        self.base = base.rstrip("/")

    def call(self, method: str, path: str, token: str | None = None, body: dict | None = None,
             origin: str | None = None, headers: dict | None = None):
        data = json.dumps(body).encode() if body is not None else None
        req = urllib.request.Request(self.base + path, data=data, method=method)
        req.add_header("Content-Type", "application/json")
        if token:
            req.add_header("Authorization", f"Bearer {token}")
        if origin:
            req.add_header("Origin", origin)
        for k, v in (headers or {}).items():
            req.add_header(k, v)
        try:
            with urllib.request.urlopen(req, timeout=25) as r:
                raw = r.read()
                try:
                    return r.status, json.loads(raw) if raw else None, dict(r.headers)
                except json.JSONDecodeError:
                    return r.status, raw.decode(errors="replace"), dict(r.headers)
        except urllib.error.HTTPError as e:
            raw = e.read()
            try:
                payload = json.loads(raw) if raw else None
            except json.JSONDecodeError:
                payload = raw.decode(errors="replace")
            return e.code, payload, dict(e.headers)
        except urllib.error.URLError as exc:
            print(f"\n✗ cannot reach {self.base}: {exc.reason}")
            sys.exit(1)


def check(ok: bool, label: str, detail: str = ""):
    print(("  ✓ " if ok else "  ✗ ") + label + (f"   [{detail}]" if detail and not ok else ""))
    if not ok:
        fails.append(label)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("base", help="base URL of the deployed backend, e.g. https://x.onrender.com")
    ap.add_argument("--origin", default="", help="frontend origin to validate CORS against")
    ap.add_argument("--keep", action="store_true", help="do not delete the two test accounts")
    args = ap.parse_args()

    c = Client(args.base)
    stamp = str(int(time.time()))
    a_email, b_email = f"smoke.a.{stamp}@example.com", f"smoke.b.{stamp}@example.com"

    print(f"\n=== SmartSpend AI production smoke test · {c.base} ===")

    print("\n[1] service health & frontend bundle")
    st, health, _ = c.call("GET", "/api/health")
    check(st == 200 and isinstance(health, dict) and health.get("status") == "ok",
          "GET /api/health returns ok", str(st))
    print(f"     version: {health.get('version') if isinstance(health, dict) else health}")
    st, meta, _ = c.call("GET", "/api/meta")
    check(st == 200, "GET /api/meta works", str(st))
    if isinstance(meta, dict):
        auth_meta = meta.get("auth", {})
        print(f"     email verification configured: {auth_meta.get('email_verification')}")
    st, html, _ = c.call("GET", "/")
    looks_like_app = isinstance(html, str) and "<div id=\"root\"" in html
    check(st == 200 and looks_like_app, "GET / serves the built React app", f"{st} {len(str(html))}B")
    if isinstance(html, str):
        check("Aarav" not in html and "income:25000" not in html,
              "served HTML contains no demo profile literals")
    st, deep, _ = c.call("GET", "/expenses")
    check(st == 200 and isinstance(deep, str) and "<div id=\"root\"" in deep,
          "SPA deep link /expenses falls back to index.html (no 404)", str(st))

    print("\n[2] unauthenticated access is rejected")
    for path in ("/api/dashboard", "/api/expenses", "/api/profile"):
        st, _, _ = c.call("GET", path)
        check(st == 401, f"GET {path} without a token → 401", str(st))

    print("\n[3] ACCOUNT A — brand new account must be all zeros")
    st, a, _ = c.call("POST", "/api/auth/register",
                      body={"name": "Smoke A", "email": a_email, "password": PASSWORD,
                            "currency": "INR"})
    check(st == 201, f"register A → 201", str(st))
    if st != 201:
        print("   cannot continue without a session:", a)
        return 1
    a_tok, a_id = a["token"], a["user"]["id"]
    prof = a["profile"]
    check((prof["monthly_income"] or 0, prof["monthly_budget"], prof["savings_target"]) == (0, 0, 0),
          "A profile is 0 / 0 / 0", str(prof))
    check(prof["onboarded"] is False, "A is not onboarded yet")
    st, dash, _ = c.call("GET", "/api/dashboard", a_tok)
    check((dash["total_spent"], dash["transactions"], dash["monthly_budget"]) == (0, 0, 0),
          "A dashboard is all zeros", str({k: dash[k] for k in ("total_spent", "transactions", "monthly_budget")}))
    st, lst, _ = c.call("GET", "/api/expenses", a_tok)
    check(isinstance(lst, list) and len(lst) == 0, "A has no expenses (no demo seed)", str(len(lst) if isinstance(lst, list) else lst))

    print("\n[4] ACCOUNT A — set ₹5,000 / ₹2,000 / ₹1,000 and add a ₹500 expense")
    st, prof, _ = c.call("PUT", "/api/profile", a_tok,
                         {"name": "Smoke A", "monthly_income": 5000, "monthly_budget": 2000,
                          "savings_target": 1000, "currency": "INR"})
    check(st == 200 and prof["monthly_budget"] == 2000, "PUT /api/profile saved", str(st))
    st, exp, _ = c.call("POST", "/api/expenses", a_tok,
                        {"name": "Groceries", "amount": 500, "category": "Food",
                         "date": time.strftime("%Y-%m-%d"), "description": "smoke"})
    check(st == 201, "POST /api/expenses created a row", str(st))
    a_exp_id = exp["id"] if isinstance(exp, dict) else None
    st, dash, _ = c.call("GET", "/api/dashboard", a_tok)
    check(dash["total_spent"] == 500 and dash["transactions"] == 1, "A dashboard shows ₹500 / 1 transaction",
          str({k: dash[k] for k in ("total_spent", "transactions")}))

    print("\n[5] logout invalidates A's token")
    st, _, _ = c.call("POST", "/api/auth/logout", a_tok)
    check(st == 200, "logout → 200", str(st))
    st, _, _ = c.call("GET", "/api/profile", a_tok)
    check(st == 401, "replayed token after logout → 401", str(st))

    print("\n[6] ACCOUNT B — new account, must not see A's data")
    st, b, _ = c.call("POST", "/api/auth/register",
                      body={"name": "Smoke B", "email": b_email, "password": PASSWORD,
                            "currency": "INR"})
    check(st == 201, "register B → 201", str(st))
    b_tok, b_id = b["token"], b["user"]["id"]
    check(b_id != a_id, "B has a different user id")
    check((b["profile"]["monthly_budget"], b["profile"]["savings_target"]) == (0, 0),
          "B profile is zeroed", str(b["profile"]))
    st, dash, _ = c.call("GET", "/api/dashboard", b_tok)
    check((dash["total_spent"], dash["transactions"]) == (0, 0), "B dashboard is all zeros")
    st, lst, _ = c.call("GET", "/api/expenses", b_tok)
    check(isinstance(lst, list) and len(lst) == 0, "B sees no expenses")
    if a_exp_id:
        st, _, _ = c.call("GET", f"/api/expenses/{a_exp_id}", b_tok)
        check(st == 404, "B reading A's expense → 404", str(st))
        st, _, _ = c.call("DELETE", f"/api/expenses/{a_exp_id}", b_tok)
        check(st == 404, "B deleting A's expense → 404", str(st))

    print("\n[7] ACCOUNT A — sign back in, data intact")
    st, a2, _ = c.call("POST", "/api/auth/login", body={"email": a_email, "password": PASSWORD})
    check(st == 200, "login A → 200", str(st))
    p = a2["profile"]
    check((p["monthly_income"], p["monthly_budget"], p["savings_target"]) == (5000, 2000, 1000),
          "A profile persisted: 5000 / 2000 / 1000", str(p))
    st, dash, _ = c.call("GET", "/api/dashboard", a2["token"])
    check(dash["total_spent"] == 500 and dash["transactions"] == 1, "A expenses persisted: ₹500")
    a_tok = a2["token"]

    if args.origin:
        print(f"\n[8] CORS for frontend origin {args.origin}")
        st, _, hdrs = c.call("OPTIONS", "/api/auth/login", origin=args.origin,
                             headers={"Access-Control-Request-Method": "POST",
                                      "Access-Control-Request-Headers": "content-type,authorization"})
        allow = hdrs.get("access-control-allow-origin") or hdrs.get("Access-Control-Allow-Origin")
        check(st in (200, 204) and allow in (args.origin, "*"),
              "preflight OPTIONS is allowed for your origin", f"{st} allow-origin={allow}")
        st, _, hdrs = c.call("GET", "/api/health", origin=args.origin)
        allow = hdrs.get("access-control-allow-origin") or hdrs.get("Access-Control-Allow-Origin")
        check(allow in (args.origin, "*"), "actual GET carries Access-Control-Allow-Origin",
              f"allow-origin={allow}")

    if not args.keep:
        print("\n[9] cleanup — delete the two smoke-test accounts")
        st, _, _ = c.call("DELETE", "/api/auth/account", a_tok, {"password": PASSWORD})
        check(st == 200, "deleted ACCOUNT A", str(st))
        st, _, _ = c.call("DELETE", "/api/auth/account", b_tok, {"password": PASSWORD})
        check(st == 200, "deleted ACCOUNT B", str(st))

    print("\n" + "=" * 66)
    if fails:
        print(f"RESULT: {len(fails)} CHECK(S) FAILED")
        for f in fails:
            print("  ✗", f)
        print("=" * 66)
        return 1
    print("RESULT: ALL CHECKS PASSED")
    print("=" * 66)
    return 0


if __name__ == "__main__":
    sys.exit(main())
