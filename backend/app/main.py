"""SmartSpend AI — FastAPI application (multi-user API + static frontend hosting).

Authentication model
--------------------
* Register / login issue a random session token (``secrets.token_urlsafe``).
  Only its SHA-256 fingerprint is stored in the ``sessions`` table, together with
  an expiry date; the raw token is returned to the browser once and sent back in
  the ``Authorization: Bearer <token>`` header.
* Every data route depends on :func:`require_user`, which resolves the token to a
  real user row. **Nothing in this API returns or mutates another user's data**:
  all expense queries are filtered by ``user_id``, and update/delete look the row
  up *with* the user id, so a foreign id simply yields ``404``.
* Email verification is **not** configured in this build (there is no SMTP
  gateway wired up), and the API says so explicitly in ``/api/meta`` instead of
  pretending a verification mail was sent.
"""
from __future__ import annotations

import csv
import io
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Literal, Optional

from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI, Header, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles

from .ai_engine import LLMProvider, RuleBasedEngine, llm_context, llm_provider
from .analytics import (build_summary, expenses_in_month, month_key, month_label,
                        now_iso, parse_anchor, to_date, total_of)
from .db import CATEGORIES, connection, init_db
from .schemas import (AccountDeleteRequest, AuthResponse, ChangePasswordRequest,
                      ChatRequest, ChatResponse, ExpenseCreate, ExpenseOut,
                      ExpenseUpdate, LoginRequest, ProfileOut, ProfileUpdate,
                      RegisterRequest, UserOut)
from .security import (LOCKOUT_SECONDS, MAX_FAILED_ATTEMPTS, hash_password,
                       iso as iso_dt, new_session_token, new_user_id,
                       normalise_email, parse_iso, password_problems,
                       session_expiry, token_fingerprint, utcnow,
                       valid_email, verify_password)
from .seed import generate as generate_demo


@asynccontextmanager
async def lifespan(_: FastAPI):
    init_db()          # create tables (and freeze any pre-multi-user tables)
    yield


app = FastAPI(
    title="SmartSpend AI API",
    version="2.0.0",
    description="AI-powered personal expense tracker & smart savings assistant (multi-user)",
    lifespan=lifespan,
)

# The frontend may live on another origin (e.g. Vercel) while this API runs on
# Render. Set SMARTSPEND_ALLOWED_ORIGINS="https://your-app.vercel.app,http://localhost:5173"
# in production; "*" is the default so local development just works.
_origins = [o.strip() for o in (__import__("os").getenv("SMARTSPEND_ALLOWED_ORIGINS", "*")).split(",") if o.strip()]
app.add_middleware(
    CORSMiddleware,
    allow_origins=_origins or ["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ------------------------------------------------------------------ auth plumbing
def _settings_row(conn, user_id: str) -> dict:
    row = conn.execute("SELECT * FROM user_settings WHERE user_id = ?", (user_id,)).fetchone()
    if row is None:
        conn.execute(
            "INSERT INTO user_settings (user_id, monthly_income, monthly_budget, savings_target,"
            " currency, onboarded) VALUES (?, 0, 0, 0, 'INR', 0)",
            (user_id,),
        )
        row = conn.execute("SELECT * FROM user_settings WHERE user_id = ?", (user_id,)).fetchone()
    return dict(row)


def profile_of(conn, user: dict) -> dict:
    """Merge the account row + its single settings row into the API's ProfileOut shape."""
    s = _settings_row(conn, user["id"])
    return {
        "id": user["id"],
        "email": user["email"],
        "name": user["name"],
        "monthly_income": s["monthly_income"],
        "monthly_budget": float(s["monthly_budget"] or 0),
        "savings_target": float(s["savings_target"] or 0),
        "currency": s["currency"] or "INR",
        "onboarded": bool(s["onboarded"]),
        "created_at": user["created_at"],
        "updated_at": s["updated_at"] or user["updated_at"],
    }


def _user_public(user: dict) -> dict:
    return {
        "id": user["id"],
        "name": user["name"],
        "email": user["email"],
        "created_at": user["created_at"],
        "last_login_at": user.get("last_login_at"),
    }


def _issue_session(conn, user_id: str, user_agent: str = "") -> tuple[str, str]:
    token = new_session_token()
    expires_at = session_expiry()
    now = iso_dt(utcnow())
    conn.execute(
        "INSERT INTO sessions (token_hash, user_id, created_at, expires_at, last_seen_at, user_agent)"
        " VALUES (?, ?, ?, ?, ?, ?)",
        (token_fingerprint(token), user_id, now, expires_at, now, (user_agent or "")[:200]),
    )
    # opportunistic clean-up of expired rows
    conn.execute("DELETE FROM sessions WHERE expires_at < ?", (now,))
    return token, expires_at


def require_user(authorization: Optional[str] = Header(default=None)) -> dict:
    """FastAPI dependency: resolve `Authorization: Bearer <token>` to a user row."""
    if not authorization or not authorization.lower().startswith("bearer "):
        raise HTTPException(status_code=401, detail="Sign in to continue.",
                            headers={"WWW-Authenticate": "Bearer"})
    token = authorization.split(" ", 1)[1].strip()
    if not token:
        raise HTTPException(status_code=401, detail="Sign in to continue.",
                            headers={"WWW-Authenticate": "Bearer"})
    fingerprint = token_fingerprint(token)
    with connection() as conn:
        row = conn.execute(
            "SELECT s.expires_at, u.* FROM sessions s JOIN users u ON u.id = s.user_id"
            " WHERE s.token_hash = ?", (fingerprint,)
        ).fetchone()
    if row is None:
        raise HTTPException(status_code=401, detail="Your session is no longer valid. Please sign in again.",
                            headers={"WWW-Authenticate": "Bearer"})
    if parse_iso(row["expires_at"]) <= utcnow():
        with connection() as conn:          # commit the cleanup, then refuse
            conn.execute("DELETE FROM sessions WHERE token_hash = ?", (fingerprint,))
        raise HTTPException(status_code=401, detail="Your session expired. Please sign in again.",
                            headers={"WWW-Authenticate": "Bearer"})
    with connection() as conn:
        conn.execute("UPDATE sessions SET last_seen_at = ? WHERE token_hash = ?",
                     (iso_dt(utcnow()), fingerprint))
    return dict(row)


# ------------------------------------------------------------------------ auth
@app.post("/api/auth/register", response_model=AuthResponse, status_code=201)
def register(payload: RegisterRequest, user_agent: str = Header(default="")):
    email = normalise_email(payload.email)
    if not valid_email(email):
        raise HTTPException(status_code=422, detail="Enter a valid email address (e.g. you@gmail.com).")
    problems = password_problems(payload.password)
    if problems:
        raise HTTPException(status_code=422, detail=problems[0] + ".")

    with connection() as conn:
        existing = conn.execute("SELECT id FROM users WHERE email = ?", (email,)).fetchone()
        if existing:                       # duplicate account prevented at the DB level too
            raise HTTPException(status_code=409,
                                detail="An account with that email already exists. Sign in instead.")
        user_id = new_user_id()
        now = iso_dt(utcnow())
        conn.execute(
            "INSERT INTO users (id, email, name, password_hash, created_at, updated_at, failed_attempts)"
            " VALUES (?, ?, ?, ?, ?, ?, 0)",
            (user_id, email, payload.name, hash_password(payload.password), now, now),
        )
        conn.execute(
            "INSERT INTO user_settings (user_id, monthly_income, monthly_budget, savings_target,"
            " currency, onboarded, updated_at) VALUES (?, 0, 0, 0, ?, 0, ?)",
            (user_id, payload.currency, now),
        )
        token, expires_at = _issue_session(conn, user_id, user_agent)
        user = dict(conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone())
        profile = profile_of(conn, user)

    return {"token": token, "expires_at": expires_at,
            "user": _user_public(user), "profile": profile}


@app.post("/api/auth/login", response_model=AuthResponse)
def login(payload: LoginRequest, user_agent: str = Header(default="")):
    email = normalise_email(payload.email)
    with connection() as conn:
        row = conn.execute("SELECT * FROM users WHERE email = ?", (email,)).fetchone()
    if row is None:
        raise HTTPException(status_code=404,
                            detail="No account found with that email address. Check the spelling or create an account.")
    user = dict(row)

    if user.get("locked_until"):
        locked_until = parse_iso(user["locked_until"])
        if locked_until > utcnow():
            wait = max(int((locked_until - utcnow()).total_seconds()), 1)
            raise HTTPException(status_code=429,
                                detail=f"Too many failed attempts. Try again in {wait} second(s).")

    if not verify_password(payload.password, user["password_hash"]):
        fails = int(user.get("failed_attempts") or 0) + 1
        locked = None
        if fails >= MAX_FAILED_ATTEMPTS:
            locked = iso_dt(utcnow() + timedelta(seconds=LOCKOUT_SECONDS))
            fails = 0
        with connection() as conn:      # committed before the 401 is raised
            conn.execute("UPDATE users SET failed_attempts = ?, locked_until = ? WHERE id = ?",
                         (fails, locked, user["id"]))
        if locked:
            raise HTTPException(
                status_code=401,
                detail=f"Incorrect password. Account locked for {LOCKOUT_SECONDS} seconds "
                       f"after {MAX_FAILED_ATTEMPTS} failed attempts.")
        left = MAX_FAILED_ATTEMPTS - fails
        raise HTTPException(status_code=401,
                            detail=f"Incorrect password. Please try again — {left} attempt(s) left.")

    now = iso_dt(utcnow())
    with connection() as conn:
        conn.execute("UPDATE users SET failed_attempts = 0, locked_until = NULL, last_login_at = ?,"
                     " updated_at = ? WHERE id = ?", (now, now, user["id"]))
        token, expires_at = _issue_session(conn, user["id"], user_agent)
        user = dict(conn.execute("SELECT * FROM users WHERE id = ?", (user["id"],)).fetchone())
        profile = profile_of(conn, user)

    return {"token": token, "expires_at": expires_at,
            "user": _user_public(user), "profile": profile}


@app.post("/api/auth/logout")
def logout(user: dict = Depends(require_user), authorization: str = Header(default="")):
    token = (authorization.split(" ", 1)[1] if " " in authorization else "").strip()
    with connection() as conn:
        conn.execute("DELETE FROM sessions WHERE token_hash = ?", (token_fingerprint(token),))
    return {"ok": True, "message": "Signed out."}


@app.get("/api/auth/session")
def session_info(user: dict = Depends(require_user)):
    with connection() as conn:
        profile = profile_of(conn, user)
    return {"user": _user_public(user), "profile": profile}


@app.post("/api/auth/password")
def change_password(payload: ChangePasswordRequest, user: dict = Depends(require_user)):
    problems = password_problems(payload.new_password)
    if problems:
        raise HTTPException(status_code=422, detail=problems[0] + ".")
    with connection() as conn:
        fresh = conn.execute("SELECT * FROM users WHERE id = ?", (user["id"],)).fetchone()
        if fresh is None or not verify_password(payload.current_password, fresh["password_hash"]):
            raise HTTPException(status_code=400, detail="Your current password is incorrect.")
        conn.execute("UPDATE users SET password_hash = ?, updated_at = ? WHERE id = ?",
                     (hash_password(payload.new_password), iso_dt(utcnow()), user["id"]))
    return {"ok": True, "message": "Password updated."}


@app.delete("/api/auth/account")
def delete_account(payload: AccountDeleteRequest, user: dict = Depends(require_user)):
    with connection() as conn:
        fresh = conn.execute("SELECT * FROM users WHERE id = ?", (user["id"],)).fetchone()
        if fresh is None or not verify_password(payload.password, fresh["password_hash"]):
            raise HTTPException(status_code=400, detail="Password is incorrect — the account was not deleted.")
        # ON DELETE CASCADE removes settings, sessions and every expense row.
        conn.execute("DELETE FROM users WHERE id = ?", (user["id"],))
    return {"ok": True, "message": "Account and all of its data were deleted."}


# ----------------------------------------------------------------- data access
def fetch_profile(user: dict) -> dict:
    with connection() as conn:
        return profile_of(conn, user)


def fetch_expenses(user_id: str, search: Optional[str] = None, category: Optional[str] = None,
                   month: Optional[str] = None, period: Optional[str] = None,
                   start: Optional[str] = None, end: Optional[str] = None,
                   sort_by: str = "date", order: str = "desc") -> list[dict]:
    query = "SELECT * FROM expenses WHERE user_id = ?"
    params: list = [user_id]
    if category and category != "All":
        query += " AND category = ?"
        params.append(category)
    if search:
        query += " AND (LOWER(name) LIKE ? OR LOWER(description) LIKE ? OR LOWER(category) LIKE ?)"
        like = f"%{search.lower()}%"
        params += [like, like, like]
    if month:
        query += " AND substr(date, 1, 7) = ?"
        params.append(month)
    today = date.today()
    if period == "week":
        query += " AND date >= ?"
        params.append((today - timedelta(days=today.weekday())).isoformat())
    elif period == "last7":
        query += " AND date >= ?"
        params.append((today - timedelta(days=6)).isoformat())
    elif period == "month":
        query += " AND date >= ?"
        params.append(today.replace(day=1).isoformat())
    elif period == "last30":
        query += " AND date >= ?"
        params.append((today - timedelta(days=29)).isoformat())
    if start:
        query += " AND date >= ?"
        params.append(start)
    if end:
        query += " AND date <= ?"
        params.append(end)

    sort_col = {"date": "date", "amount": "amount", "name": "name", "category": "category",
                "created": "created_at"}.get(sort_by, "date")
    direction = "ASC" if order.lower() == "asc" else "DESC"
    query += f" ORDER BY {sort_col} {direction}, id {direction}"

    with connection() as conn:
        rows = conn.execute(query, params).fetchall()
    return [dict(r) for r in rows]


def fetch_expense(expense_id: int, user_id: str) -> dict:
    """Ownership is part of the lookup: another user's row is simply 'not found'."""
    with connection() as conn:
        row = conn.execute("SELECT * FROM expenses WHERE id = ? AND user_id = ?",
                           (expense_id, user_id)).fetchone()
    if not row:
        raise HTTPException(status_code=404, detail="Expense not found")
    return dict(row)


def engine_for(user: dict, month: Optional[str] = None, today: Optional[str] = None) -> RuleBasedEngine:
    profile = fetch_profile(user)
    expenses = fetch_expenses(user["id"])
    return RuleBasedEngine(profile, expenses, anchor=parse_anchor(today), month=month)


# ---------------------------------------------------------------------- meta
@app.get("/api/health")
def health():
    return {"status": "ok", "service": "SmartSpend AI", "version": "2.0.0", "time": now_iso()}


@app.get("/api/meta")
def meta():
    return {
        "categories": CATEGORIES,
        "currency": "INR",
        "auth": {
            "mode": "email+password",
            "email_verification": False,
            "email_verification_note": ("Email verification is not configured in this build — no SMTP "
                                        "gateway is wired up, so accounts are active immediately and no "
                                        "verification mail is ever claimed to have been sent."),
        },
        "ai": {
            "engine": "rule-based" if not llm_provider.available else "llm+rule-based",
            "llm": llm_provider.describe(),
        },
        "today": date.today().isoformat(),
    }


# ------------------------------------------------------------------- profile
@app.get("/api/profile", response_model=ProfileOut)
def get_profile(user: dict = Depends(require_user)):
    return fetch_profile(user)


@app.put("/api/profile", response_model=ProfileOut)
def update_profile(payload: ProfileUpdate, user: dict = Depends(require_user)):
    """Upsert the single settings row for THIS user (never creates duplicates)."""
    with connection() as conn:
        _settings_row(conn, user["id"])
        conn.execute(
            """UPDATE user_settings SET monthly_income = ?, monthly_budget = ?, savings_target = ?,
               currency = ?, onboarded = 1, updated_at = ? WHERE user_id = ?""",
            (payload.monthly_income, payload.monthly_budget, payload.savings_target,
             payload.currency, iso_dt(utcnow()), user["id"]),
        )
        conn.execute("UPDATE users SET name = ?, updated_at = ? WHERE id = ?",
                     (payload.name, iso_dt(utcnow()), user["id"]))
        fresh = dict(conn.execute("SELECT * FROM users WHERE id = ?", (user["id"],)).fetchone())
        return profile_of(conn, fresh)


# ------------------------------------------------------------------ expenses
@app.get("/api/expenses", response_model=list[ExpenseOut])
def list_expenses(
    user: dict = Depends(require_user),
    search: Optional[str] = None,
    category: Optional[str] = None,
    month: Optional[str] = Query(None, pattern=r"^\d{4}-\d{2}$"),
    period: Optional[Literal["week", "last7", "month", "last30", "all"]] = None,
    start: Optional[str] = None,
    end: Optional[str] = None,
    sort_by: Literal["date", "amount", "name", "category", "created"] = "date",
    order: Literal["asc", "desc"] = "desc",
):
    return fetch_expenses(user["id"], search, category, month, None if period == "all" else period,
                          start, end, sort_by, order)


@app.get("/api/expenses/export/csv")
def export_csv(user: dict = Depends(require_user), month: Optional[str] = None,
               category: Optional[str] = None):
    rows = fetch_expenses(user["id"], category=category, month=month, sort_by="date", order="desc")
    profile = fetch_profile(user)
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(["Date", "Expense", "Category", "Amount", "Description"])
    for r in rows:
        writer.writerow([r["date"], r["name"], r["category"], f"{r['amount']:.2f}", r["description"]])
    writer.writerow([])
    writer.writerow(["Total", f"{len(rows)} transactions", "", f"{total_of(rows):.2f}", ""])
    writer.writerow(["Monthly budget", "", "", f"{profile['monthly_budget']:.2f}", ""])
    data = "\ufeff" + buf.getvalue()   # BOM so Excel opens INR columns cleanly
    filename = f"smartspend-{month or 'all'}-{date.today().isoformat()}.csv"
    return StreamingResponse(
        iter([data]),
        media_type="text/csv",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@app.post("/api/expenses", response_model=ExpenseOut, status_code=201)
def create_expense(payload: ExpenseCreate, user: dict = Depends(require_user)):
    with connection() as conn:
        cur = conn.execute(
            "INSERT INTO expenses (user_id, name, amount, category, date, description)"
            " VALUES (?, ?, ?, ?, ?, ?)",
            (user["id"], payload.name, payload.amount, payload.category,
             payload.date.isoformat(), payload.description),
        )
        new_id = cur.lastrowid
    return fetch_expense(new_id, user["id"])


@app.get("/api/expenses/{expense_id}", response_model=ExpenseOut)
def get_expense(expense_id: int, user: dict = Depends(require_user)):
    return fetch_expense(expense_id, user["id"])


@app.put("/api/expenses/{expense_id}", response_model=ExpenseOut)
def update_expense(expense_id: int, payload: ExpenseUpdate, user: dict = Depends(require_user)):
    current = fetch_expense(expense_id, user["id"])      # 404 unless this user owns it
    data = payload.model_dump(exclude_unset=True, exclude_none=True)
    if not data:
        return current
    if "date" in data:
        data["date"] = data["date"].isoformat()
    fields = ", ".join(f"{k} = ?" for k in data)
    values = list(data.values()) + [now_iso(), expense_id, user["id"]]
    with connection() as conn:
        conn.execute(f"UPDATE expenses SET {fields}, updated_at = ? WHERE id = ? AND user_id = ?", values)
    return fetch_expense(expense_id, user["id"])


@app.delete("/api/expenses/{expense_id}")
def delete_expense(expense_id: int, user: dict = Depends(require_user)):
    fetch_expense(expense_id, user["id"])
    with connection() as conn:
        conn.execute("DELETE FROM expenses WHERE id = ? AND user_id = ?", (expense_id, user["id"]))
    return {"deleted": expense_id, "message": "Expense deleted"}


@app.delete("/api/expenses")
def delete_all_expenses(user: dict = Depends(require_user)):
    with connection() as conn:
        count = conn.execute("SELECT COUNT(*) AS c FROM expenses WHERE user_id = ?",
                             (user["id"],)).fetchone()["c"]
        conn.execute("DELETE FROM expenses WHERE user_id = ?", (user["id"],))
    return {"deleted": count}


# ----------------------------------------------------------------- dashboard
@app.get("/api/dashboard")
def dashboard(user: dict = Depends(require_user), month: Optional[str] = None,
              today: Optional[str] = None):
    profile = fetch_profile(user)
    expenses = fetch_expenses(user["id"])
    summary = build_summary(profile, expenses, anchor=parse_anchor(today), month=month)
    engine = RuleBasedEngine(profile, expenses, anchor=parse_anchor(today), month=month)
    summary["insights"] = engine.insights()
    summary["recent_expenses"] = expenses[:6]
    summary["ai_engine"] = llm_provider.describe()
    summary["profile"] = {"name": profile["name"], "email": profile["email"],
                          "onboarded": profile["onboarded"]}
    return summary


@app.get("/api/analytics")
def analytics(user: dict = Depends(require_user), month: Optional[str] = None,
              today: Optional[str] = None):
    profile = fetch_profile(user)
    expenses = fetch_expenses(user["id"])
    summary = build_summary(profile, expenses, anchor=parse_anchor(today), month=month)
    ym = summary["month"]
    cur = expenses_in_month(expenses, ym)
    summary["heatmap"] = [
        {"category": c["category"], "total": c["total"], "pct": c["pct"], "count": c["count"]}
        for c in summary["category_breakdown"]
    ]
    summary["avg_ticket"] = round(total_of(cur) / len(cur), 2) if cur else 0.0
    summary["biggest_day"] = max(summary["daily_series"], key=lambda d: d["total"], default=None)
    summary["no_spend_days"] = len([d for d in summary["daily_series"]
                                    if d["total"] == 0 and d["day"] <= max(summary["days_elapsed"], 1)])
    return summary


@app.get("/api/months")
def months(user: dict = Depends(require_user)):
    with connection() as conn:
        rows = conn.execute(
            "SELECT DISTINCT substr(date, 1, 7) AS ym FROM expenses WHERE user_id = ? ORDER BY ym DESC",
            (user["id"],)).fetchall()
    out = [{"value": r["ym"], "label": month_label(r["ym"])} for r in rows]
    current = month_key(date.today())
    if current not in [o["value"] for o in out]:
        out.insert(0, {"value": current, "label": month_label(current)})
    return out


# ------------------------------------------------------------------ AI routes
@app.get("/api/ai/insights")
def ai_insights(user: dict = Depends(require_user), month: Optional[str] = None):
    engine = engine_for(user, month=month)
    return {"insights": engine.insights(), "engine": llm_provider.describe(),
            "month_label": engine.s["month_label"], "source": "rule-based"}


@app.get("/api/ai/summary")
def ai_summary(user: dict = Depends(require_user), month: Optional[str] = None):
    engine = engine_for(user, month=month)
    text = engine.monthly_summary()
    if llm_provider.available:
        text, source = llm_provider.ask("Give me a monthly spending summary.", llm_context(engine), text)
    else:
        source = "rule-based"
    return {"summary": text, "source": source, "month_label": engine.s["month_label"],
            "data": {"total_spent": engine.s["total_spent"], "top_category": engine.s["top_category"],
                     "avg_daily": engine.s["avg_daily"], "budget_used_pct": engine.s["budget_used_pct"],
                     "projected_spend": engine.s["projected_spend"], "monthly_budget": engine.s["monthly_budget"],
                     "monthly_income": engine.s["monthly_income"],
                     "savings_target": engine.s["savings_target"],
                     "actual_savings": engine.s["actual_savings"]}}


@app.get("/api/ai/daily-plan")
def ai_daily_plan(user: dict = Depends(require_user),
                  monthly_budget: Optional[float] = Query(None, gt=0)):
    engine = engine_for(user)
    return engine.daily_plan(monthly_budget)


@app.post("/api/ai/chat", response_model=ChatResponse)
def ai_chat(payload: ChatRequest, user: dict = Depends(require_user)):
    engine = engine_for(user)           # re-reads this user's latest rows + settings
    result = engine.chat(payload.message, payload.monthly_budget_override)
    answer, source = llm_provider.ask(payload.message, llm_context(engine), result["answer"])
    result["answer"] = answer
    result["source"] = source
    return result


# ---------------------------------------------------------------- demo / reset
@app.post("/api/demo/load")
def load_demo(user: dict = Depends(require_user), replace: bool = True,
              months: int = Query(1, ge=1, le=6)):
    """Explicit, opt-in sample data — only ever written to the calling user's rows."""
    rows = generate_demo(date.today(), months=months)
    with connection() as conn:
        if replace:
            conn.execute("DELETE FROM expenses WHERE user_id = ?", (user["id"],))
        conn.executemany(
            "INSERT INTO expenses (user_id, name, amount, category, date, description)"
            " VALUES (?, ?, ?, ?, ?, ?)",
            [(user["id"], r["name"], r["amount"], r["category"], r["date"], r["description"])
             for r in rows],
        )
        count = conn.execute("SELECT COUNT(*) AS c FROM expenses WHERE user_id = ?",
                             (user["id"],)).fetchone()["c"]
    return {"inserted": len(rows), "total": count, "message": "Demo data loaded"}


@app.post("/api/data/reset")
def reset_data(user: dict = Depends(require_user)):
    with connection() as conn:
        count = conn.execute("SELECT COUNT(*) AS c FROM expenses WHERE user_id = ?",
                             (user["id"],)).fetchone()["c"]
        conn.execute("DELETE FROM expenses WHERE user_id = ?", (user["id"],))
    return {"deleted": count, "message": "All expenses cleared"}


@app.exception_handler(ValueError)
def value_error_handler(request, exc: ValueError):
    return JSONResponse(status_code=400, content={"detail": str(exc)})


# ------------------------------------------------------- static frontend (SPA)
# The built React bundle is served from backend/static (copied there by
# `./run.sh` or `npm run build` in frontend/). frontend/dist is used as fallback.
_BACKEND = Path(__file__).resolve().parent.parent
DIST_CANDIDATES = [_BACKEND / "static", _BACKEND.parent / "frontend" / "dist"]
DIST = next((d for d in DIST_CANDIDATES if (d / "index.html").exists()), None)
if DIST is not None:
    app.mount("/assets", StaticFiles(directory=DIST / "assets"), name="assets")

    @app.get("/{full_path:path}")
    def spa(full_path: str):
        if full_path.startswith("api/"):
            raise HTTPException(status_code=404, detail="Not found")
        candidate = DIST / full_path
        if full_path and candidate.is_file():
            return FileResponse(candidate)
        return FileResponse(DIST / "index.html")
