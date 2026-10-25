"""SQLite database of the accounts (Python's sqlite3, no ORM).

Only what the accounts need: a name, hashes and timestamps. Game results get their own tables
together with the browser games; everything belonging to a user is removed with the user
(ON DELETE CASCADE).
"""

import os
import sqlite3
import threading
from datetime import datetime, timedelta, timezone

FILE = os.environ.get("ACCOUNTS_DB", "/data/accounts.db")

# Schema steps; the database remembers how many it has applied (PRAGMA user_version)
MIGRATIONS = [
    """
    CREATE TABLE users (
        id INTEGER PRIMARY KEY,
        name TEXT NOT NULL UNIQUE COLLATE NOCASE,
        password_hash TEXT NOT NULL,
        recovery_hash TEXT NOT NULL,
        leaderboards INTEGER NOT NULL DEFAULT 1,
        created_at TEXT NOT NULL,
        password_changed_at TEXT NOT NULL
    );
    CREATE TABLE sessions (
        token_hash TEXT PRIMARY KEY,
        user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
        created_at TEXT NOT NULL,
        expires_at TEXT NOT NULL
    );
    CREATE INDEX sessions_user ON sessions(user_id);
    """,
]


def _connect() -> sqlite3.Connection:
    os.makedirs(os.path.dirname(FILE) or ".", exist_ok=True)
    conn = sqlite3.connect(FILE, check_same_thread=False, isolation_level=None)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode = WAL")
    conn.execute("PRAGMA foreign_keys = ON")
    conn.execute("PRAGMA busy_timeout = 5000")
    version = conn.execute("PRAGMA user_version").fetchone()[0]
    for i in range(version, len(MIGRATIONS)):
        conn.executescript(f"BEGIN; {MIGRATIONS[i]} PRAGMA user_version = {i + 1}; COMMIT;")
    return conn


_conn = _connect()
# one connection shared by the request threads, one statement at a time
_lock = threading.Lock()


def _run(sql: str, *args):
    with _lock:
        return _conn.execute(sql, args)


def _one(sql: str, *args) -> sqlite3.Row | None:
    with _lock:
        return _conn.execute(sql, args).fetchone()


def _all(sql: str, *args) -> list[sqlite3.Row]:
    with _lock:
        return _conn.execute(sql, args).fetchall()


def iso(at: datetime) -> str:
    return at.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def now() -> str:
    return iso(datetime.now(timezone.utc))


def in_days(days: float) -> str:
    return iso(datetime.now(timezone.utc) + timedelta(days=days))


def close() -> None:
    with _lock:
        _conn.close()


# ---------- users ----------


def user_by_name(name: str):
    return _one("SELECT * FROM users WHERE name = ?", name)


def user_by_id(user_id: int):
    return _one("SELECT * FROM users WHERE id = ?", user_id)


def create_user(name: str, password_hash: str, recovery_hash: str) -> int:
    at = now()
    cur = _run(
        "INSERT INTO users (name, password_hash, recovery_hash, created_at, password_changed_at) VALUES (?, ?, ?, ?, ?)",
        name, password_hash, recovery_hash, at, at,
    )
    return cur.lastrowid


def set_password(user_id: int, password_hash: str, changed: bool = True) -> None:
    if changed:
        _run("UPDATE users SET password_hash = ?, password_changed_at = ? WHERE id = ?", password_hash, now(), user_id)
    else:  # same password, stronger hash
        _run("UPDATE users SET password_hash = ? WHERE id = ?", password_hash, user_id)


def set_recovery(user_id: int, recovery_hash: str) -> None:
    _run("UPDATE users SET recovery_hash = ? WHERE id = ?", recovery_hash, user_id)


def set_leaderboards(user_id: int, on: bool) -> None:
    _run("UPDATE users SET leaderboards = ? WHERE id = ?", 1 if on else 0, user_id)


def rename_user(user_id: int, name: str) -> None:
    _run("UPDATE users SET name = ? WHERE id = ?", name, user_id)


def delete_user(user_id: int) -> None:
    """Removes the account and, through the foreign keys, everything that belongs to it."""
    _run("DELETE FROM users WHERE id = ?", user_id)


def list_users() -> list[sqlite3.Row]:
    return _all("SELECT id, name, leaderboards, created_at FROM users ORDER BY name COLLATE NOCASE")


def count_users() -> int:
    return _one("SELECT COUNT(*) FROM users")[0]


# ---------- sessions ----------


def create_session(token_hash: str, user_id: int, expires_at: str) -> None:
    _run("INSERT INTO sessions (token_hash, user_id, created_at, expires_at) VALUES (?, ?, ?, ?)",
         token_hash, user_id, now(), expires_at)


def get_session(token_hash: str):
    """The session joined with its user (user columns plus token_hash and expires_at), or None."""
    return _one(
        "SELECT s.token_hash, s.expires_at, u.* FROM sessions s JOIN users u ON u.id = s.user_id WHERE s.token_hash = ?",
        token_hash,
    )


def extend_session(token_hash: str, expires_at: str) -> None:
    _run("UPDATE sessions SET expires_at = ? WHERE token_hash = ?", expires_at, token_hash)


def delete_session(token_hash: str) -> None:
    _run("DELETE FROM sessions WHERE token_hash = ?", token_hash)


def delete_other_sessions(user_id: int, keep_hash: str) -> None:
    _run("DELETE FROM sessions WHERE user_id = ? AND token_hash != ?", user_id, keep_hash)


def delete_all_sessions(user_id: int) -> None:
    _run("DELETE FROM sessions WHERE user_id = ?", user_id)


def user_sessions(user_id: int) -> list[sqlite3.Row]:
    return _all("SELECT created_at, expires_at FROM sessions WHERE user_id = ? ORDER BY created_at", user_id)


def purge_sessions() -> None:
    _run("DELETE FROM sessions WHERE expires_at < ?", now())
