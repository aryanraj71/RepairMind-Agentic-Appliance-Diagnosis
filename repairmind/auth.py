"""User accounts: registration, sign-in and bearer tokens.

SQLite + the standard library only. Passwords are stored as salted PBKDF2-SHA256
hashes; tokens are random 256-bit strings of which only the SHA-256 digest is kept,
so a leaked database does not leak usable sessions.
"""

from __future__ import annotations

import hashlib
import hmac
import re
import secrets
import sqlite3
import threading
from datetime import datetime, timedelta
from typing import Optional, Tuple

from . import config

DB_PATH = config.PROJECT_ROOT / "data" / "repairmind.db"

PBKDF2_ITERATIONS = 200_000
TOKEN_TTL = timedelta(days=7)
MIN_PASSWORD_LENGTH = 8
EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")

DEMO_NAME = "Demo User"
DEMO_EMAIL = "demo@repairmind.app"
DEMO_PASSWORD = "repairmind123"

_lock = threading.Lock()
_conn: Optional[sqlite3.Connection] = None


class AuthError(Exception):
    def __init__(self, status: int, message: str):
        super().__init__(message)
        self.status = status
        self.message = message


def _db() -> sqlite3.Connection:
    global _conn
    if _conn is None:
        DB_PATH.parent.mkdir(parents=True, exist_ok=True)
        _conn = sqlite3.connect(DB_PATH, check_same_thread=False)
        _conn.row_factory = sqlite3.Row
    return _conn


def _now() -> str:
    return datetime.now().isoformat(timespec="seconds")


def _hash_password(password: str, salt: bytes) -> str:
    return hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, PBKDF2_ITERATIONS).hex()


def _digest(token: str) -> str:
    return hashlib.sha256(token.encode("ascii")).hexdigest()


def init_db() -> None:
    with _lock:
        db = _db()
        db.executescript("""
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                email TEXT NOT NULL UNIQUE,
                password_hash TEXT NOT NULL,
                salt TEXT NOT NULL,
                created_at TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS tokens (
                token_hash TEXT PRIMARY KEY,
                user_id INTEGER NOT NULL REFERENCES users(id),
                created_at TEXT NOT NULL,
                expires_at TEXT NOT NULL
            );
        """)
        db.commit()
    if _find_by_email(DEMO_EMAIL) is None:
        _create_user(DEMO_NAME, DEMO_EMAIL, DEMO_PASSWORD)


def public_user(row: sqlite3.Row) -> dict:
    parts = [p for p in row["name"].split() if p]
    initials = "".join(p[0] for p in parts[:2]).upper() or row["email"][0].upper()
    return {"id": row["id"], "name": row["name"], "email": row["email"],
            "initials": initials, "created_at": row["created_at"]}


def _find_by_email(email: str) -> Optional[sqlite3.Row]:
    with _lock:
        return _db().execute("SELECT * FROM users WHERE email = ?",
                             (email.strip().lower(),)).fetchone()


def _create_user(name: str, email: str, password: str) -> sqlite3.Row:
    salt = secrets.token_bytes(16)
    with _lock:
        db = _db()
        cursor = db.execute(
            "INSERT INTO users (name, email, password_hash, salt, created_at) VALUES (?, ?, ?, ?, ?)",
            (name.strip(), email.strip().lower(), _hash_password(password, salt), salt.hex(), _now()))
        db.commit()
        return db.execute("SELECT * FROM users WHERE id = ?", (cursor.lastrowid,)).fetchone()


def _issue_token(user_id: int) -> str:
    token = secrets.token_urlsafe(32)
    now = datetime.now()
    with _lock:
        db = _db()
        db.execute("INSERT INTO tokens (token_hash, user_id, created_at, expires_at) VALUES (?, ?, ?, ?)",
                   (_digest(token), user_id, now.isoformat(timespec="seconds"),
                    (now + TOKEN_TTL).isoformat(timespec="seconds")))
        db.commit()
    return token


def register(name: str, email: str, password: str) -> Tuple[str, dict]:
    name, email = (name or "").strip(), (email or "").strip().lower()
    if not name:
        raise AuthError(422, "Please enter your name.")
    if not EMAIL_RE.match(email):
        raise AuthError(422, "Please enter a valid email address.")
    if len(password or "") < MIN_PASSWORD_LENGTH:
        raise AuthError(422, f"Password must be at least {MIN_PASSWORD_LENGTH} characters.")
    if _find_by_email(email) is not None:
        raise AuthError(409, "An account with this email already exists.")
    row = _create_user(name, email, password)
    return _issue_token(row["id"]), public_user(row)


def login(email: str, password: str) -> Tuple[str, dict]:
    row = _find_by_email(email or "")
    if row is None or not hmac.compare_digest(
            _hash_password(password or "", bytes.fromhex(row["salt"])), row["password_hash"]):
        raise AuthError(401, "Incorrect email or password.")
    return _issue_token(row["id"]), public_user(row)


def user_for_token(token: str) -> Optional[dict]:
    if not token:
        return None
    with _lock:
        row = _db().execute(
            "SELECT users.*, tokens.expires_at FROM tokens JOIN users ON users.id = tokens.user_id "
            "WHERE tokens.token_hash = ?", (_digest(token),)).fetchone()
    if row is None or row["expires_at"] < _now():
        return None
    return public_user(row)


def logout(token: str) -> None:
    with _lock:
        db = _db()
        db.execute("DELETE FROM tokens WHERE token_hash = ?", (_digest(token),))
        db.commit()


def change_password(user_id: int, current: str, new: str) -> None:
    with _lock:
        row = _db().execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
    if row is None:
        raise AuthError(404, "Account not found.")
    if not hmac.compare_digest(_hash_password(current or "", bytes.fromhex(row["salt"])),
                               row["password_hash"]):
        raise AuthError(400, "Your current password is incorrect.")
    if len(new or "") < MIN_PASSWORD_LENGTH:
        raise AuthError(422, f"New password must be at least {MIN_PASSWORD_LENGTH} characters.")
    salt = secrets.token_bytes(16)
    with _lock:
        db = _db()
        db.execute("UPDATE users SET password_hash = ?, salt = ? WHERE id = ?",
                   (_hash_password(new, salt), salt.hex(), user_id))
        db.commit()
