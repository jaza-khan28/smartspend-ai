"""Password hashing + session tokens (standard library only).

Design notes
------------
* Passwords are hashed with **scrypt** (memory-hard, in the Python stdlib via
  ``hashlib.scrypt``) using a per-user 16-byte random salt. The stored format is
  ``scrypt$n$r$p$<salt_b64>$<hash_b64>`` so the parameters can be upgraded later
  without invalidating existing accounts.
* Plain-text passwords are never written to the database, logged, or returned by
  any endpoint. Only the hash + salt are persisted.
* Session tokens are 32 random bytes (``secrets.token_urlsafe``). The database
  stores only a SHA-256 fingerprint of the token, so a leaked database dump
  cannot be replayed as a live session.
"""
from __future__ import annotations

import base64
import hashlib
import hmac
import os
import re
import secrets
from datetime import datetime, timedelta, timezone

SCRYPT_N = 2 ** 14        # CPU/memory cost
SCRYPT_R = 8
SCRYPT_P = 1
KEY_LEN = 32
SALT_LEN = 16

SESSION_TTL_HOURS = int(os.getenv("SMARTSPEND_SESSION_HOURS", "720"))  # 30 days
MAX_FAILED_ATTEMPTS = 5
LOCKOUT_SECONDS = 60

EMAIL_RE = re.compile(r"^[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}$")


# --------------------------------------------------------------------- helpers
def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def iso(dt: datetime) -> str:
    return dt.astimezone(timezone.utc).isoformat(timespec="seconds")


def parse_iso(value: str) -> datetime:
    dt = datetime.fromisoformat(value)
    return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)


def _b64(raw: bytes) -> str:
    return base64.b64encode(raw).decode("ascii")


def _unb64(text: str) -> bytes:
    return base64.b64decode(text.encode("ascii"))


# ---------------------------------------------------------------------- emails
def normalise_email(email: str | None) -> str:
    """Trim + lowercase so 'A@Gmail.com' and 'a@gmail.com' are the same account."""
    return (email or "").strip().lower()


def valid_email(email: str) -> bool:
    return bool(EMAIL_RE.match(email)) and len(email) <= 254


# ------------------------------------------------------------------- passwords
def password_problems(password: str) -> list[str]:
    """Return a list of human-readable policy violations (empty = acceptable)."""
    problems: list[str] = []
    if len(password or "") < 8:
        problems.append("Password must be at least 8 characters long")
    if len(password or "") > 128:
        problems.append("Password must be at most 128 characters long")
    if not re.search(r"[A-Za-z]", password or ""):
        problems.append("Password must contain at least one letter")
    if not re.search(r"\d", password or ""):
        problems.append("Password must contain at least one number")
    return problems


def hash_password(password: str) -> str:
    salt = os.urandom(SALT_LEN)
    digest = hashlib.scrypt(
        password.encode("utf-8"), salt=salt,
        n=SCRYPT_N, r=SCRYPT_R, p=SCRYPT_P, dklen=KEY_LEN,
    )
    return f"scrypt${SCRYPT_N}${SCRYPT_R}${SCRYPT_P}${_b64(salt)}${_b64(digest)}"


def verify_password(password: str, stored: str) -> bool:
    try:
        scheme, n, r, p, salt_b64, hash_b64 = (stored or "").split("$")
        if scheme != "scrypt":
            return False
        digest = hashlib.scrypt(
            (password or "").encode("utf-8"), salt=_unb64(salt_b64),
            n=int(n), r=int(r), p=int(p), dklen=len(_unb64(hash_b64)),
        )
        return hmac.compare_digest(digest, _unb64(hash_b64))
    except (ValueError, TypeError):
        return False


# -------------------------------------------------------------------- sessions
def new_session_token() -> str:
    return secrets.token_urlsafe(32)


def token_fingerprint(token: str) -> str:
    return hashlib.sha256((token or "").encode("utf-8")).hexdigest()


def session_expiry() -> str:
    return iso(utcnow() + timedelta(hours=SESSION_TTL_HOURS))


def new_user_id() -> str:
    return "usr_" + secrets.token_hex(8)
