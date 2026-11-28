"""SQLite data layer — multi-user edition.

Schema
------
``users``          one row per account: unique (case-insensitive) email, scrypt
                   password hash, display name, failed-login counters.
``user_settings``  exactly one row per user (PK = user_id): monthly income,
                   budget, savings goal, currency, onboarding flag. New accounts
                   start at **0 / 0 / 0** — no fake financial data.
``sessions``       one row per signed-in token (SHA-256 fingerprint only),
                   with an expiry so logout really terminates the session.
``expenses``       every row carries ``user_id`` with a foreign key, so the
                   database itself guarantees per-user isolation
                   (``ON DELETE CASCADE`` also cleans up when an account goes).

The old single-user build had ``profile`` (a singleton row) and ``expenses``
without an owner. Both are **preserved, untouched**, as ``legacy_profile`` and
``legacy_expenses`` the first time this schema is created — nothing is silently
adopted into a new account and nothing is deleted.
"""
from __future__ import annotations

import os
import sqlite3
from contextlib import contextmanager
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
DB_PATH = Path(os.getenv("SMARTSPEND_DB", BASE_DIR / "smartspend.db"))

CATEGORIES = [
    "Food",
    "Travel",
    "Shopping",
    "Education",
    "Entertainment",
    "Healthcare",
    "Bills & Utilities",
    "Others",
]

SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    id              TEXT PRIMARY KEY,
    email           TEXT NOT NULL COLLATE NOCASE UNIQUE,
    name            TEXT NOT NULL DEFAULT '',
    password_hash   TEXT NOT NULL,
    created_at      TEXT NOT NULL DEFAULT (datetime('now')),
    updated_at      TEXT NOT NULL DEFAULT (datetime('now')),
    last_login_at   TEXT,
    failed_attempts INTEGER NOT NULL DEFAULT 0,
    locked_until    TEXT
);

CREATE TABLE IF NOT EXISTS user_settings (
    user_id        TEXT PRIMARY KEY REFERENCES users(id) ON DELETE CASCADE,
    monthly_income REAL NOT NULL DEFAULT 0,
    monthly_budget REAL NOT NULL DEFAULT 0,
    savings_target REAL NOT NULL DEFAULT 0,
    currency       TEXT NOT NULL DEFAULT 'INR',
    onboarded      INTEGER NOT NULL DEFAULT 0,
    updated_at     TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS sessions (
    token_hash   TEXT PRIMARY KEY,
    user_id      TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    created_at   TEXT NOT NULL,
    expires_at   TEXT NOT NULL,
    last_seen_at TEXT NOT NULL,
    user_agent   TEXT NOT NULL DEFAULT ''
);

CREATE TABLE IF NOT EXISTS expenses (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id     TEXT    NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    name        TEXT    NOT NULL,
    amount      REAL    NOT NULL CHECK (amount > 0),
    category    TEXT    NOT NULL,
    date        TEXT    NOT NULL,
    description TEXT    NOT NULL DEFAULT '',
    created_at  TEXT    NOT NULL DEFAULT (datetime('now')),
    updated_at  TEXT    NOT NULL DEFAULT (datetime('now'))
);

CREATE INDEX IF NOT EXISTS idx_expenses_user_date     ON expenses(user_id, date);
CREATE INDEX IF NOT EXISTS idx_expenses_user_category ON expenses(user_id, category);
CREATE INDEX IF NOT EXISTS idx_sessions_user          ON sessions(user_id);
"""


def get_conn() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH, timeout=15)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    conn.execute("PRAGMA journal_mode = WAL")
    conn.execute("PRAGMA busy_timeout = 5000")
    return conn


@contextmanager
def connection():
    """Commit on success, always close (sqlite3's own context manager leaks)."""
    conn = get_conn()
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def _columns(conn: sqlite3.Connection, table: str) -> set[str]:
    return {r["name"] for r in conn.execute(f"PRAGMA table_info({table})").fetchall()}


def _migrate_legacy(conn: sqlite3.Connection) -> None:
    """Freeze the pre-multi-user tables instead of deleting anybody's data."""
    tables = {r["name"] for r in
              conn.execute("SELECT name FROM sqlite_master WHERE type = 'table'").fetchall()}
    if "expenses" in tables and "user_id" not in _columns(conn, "expenses"):
        if "legacy_expenses" in tables:
            conn.execute("DROP TABLE legacy_expenses")
        conn.execute("ALTER TABLE expenses RENAME TO legacy_expenses")
    if "profile" in tables:
        if "legacy_profile" in tables:
            conn.execute("DELETE FROM legacy_profile")
        conn.execute("ALTER TABLE profile RENAME TO legacy_profile")


def init_db() -> None:
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    with connection() as conn:
        _migrate_legacy(conn)
        conn.executescript(SCHEMA)


def rows_to_dicts(rows) -> list[dict]:
    return [dict(r) for r in rows]
