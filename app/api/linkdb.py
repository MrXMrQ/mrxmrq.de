"""Queries for Pixel-Link: short links and their statistics (tables of migration 6 in db.py).

A redirect reads one row through the unique index on `code`. Clicks are not written one by one:
linkroutes.Clicks collects them in memory and add_hits() stores a batch in one transaction.
Timestamps are ISO strings in UTC (db.now()), days are game days (daily.py, Europe/Berlin).
"""

import sqlite3

import db
from db import _all, _one, _run

# at most this many referring domains per link; the rest are counted as "andere"
REFERRER_HOSTS = 20
OTHER_HOSTS = "andere"

_COLUMNS = (
    "id, code, target, custom, enabled, blocked, expires_at, created_at, updated_at, clicks, bot_hits, last_click_at, "
    "reports, reported_at"
)


def state(link: sqlite3.Row, now: str | None = None) -> str:
    """active, disabled (by the owner), blocked (by the operator) or expired."""
    if link["blocked"]:
        return "blocked"
    if not link["enabled"]:
        return "disabled"
    if link["expires_at"] and link["expires_at"] <= (now or db.now()):
        return "expired"
    return "active"


# ---------- links ----------


def create(code: str, target: str, user_id: int | None, custom: bool, expires_at: str | None) -> sqlite3.Row:
    """Raises sqlite3.IntegrityError if the code is taken (also by a link created at the same moment)."""
    at = db.now()
    cur = _run(
        """INSERT INTO links (code, target, user_id, custom, expires_at, created_at, updated_at)
           VALUES (?, ?, ?, ?, ?, ?, ?)""",
        code, target, user_id, 1 if custom else 0, expires_at, at, at,
    )
    return by_id(cur.lastrowid)


def by_id(link_id: int) -> sqlite3.Row | None:
    return _one(f"SELECT {_COLUMNS}, user_id FROM links WHERE id = ?", link_id)


def owned(link_id: int, user_id: int) -> sqlite3.Row | None:
    """The link if it belongs to this account; a foreign link looks exactly like a missing one."""
    return _one(f"SELECT {_COLUMNS}, user_id FROM links WHERE id = ? AND user_id = ?", link_id, user_id)


def by_code(code: str) -> sqlite3.Row | None:
    """The redirect's lookup: one row through the unique index (codes compare without case)."""
    return _one("SELECT id, code, target, enabled, blocked, expires_at FROM links WHERE code = ?", code)


def code_taken(code: str) -> bool:
    return _one("SELECT 1 FROM links WHERE code = ?", code) is not None


def of_user(user_id: int) -> list[sqlite3.Row]:
    return _all(f"SELECT {_COLUMNS} FROM links WHERE user_id = ? ORDER BY created_at DESC, id DESC", user_id)


def count_of_user(user_id: int, since: str | None = None) -> int:
    if since:
        return _one("SELECT COUNT(*) FROM links WHERE user_id = ? AND created_at > ?", user_id, since)[0]
    return _one("SELECT COUNT(*) FROM links WHERE user_id = ?", user_id)[0]


def update(link_id: int, user_id: int, **fields) -> sqlite3.Row | None:
    """Sets the given columns (target, enabled, expires_at) of an own link; the caller picks the
    columns, never the request."""
    allowed = {"target", "enabled", "expires_at"}
    if not fields or not set(fields) <= allowed:
        raise ValueError(f"columns {set(fields) - allowed}")
    sets = ", ".join(f"{column} = ?" for column in fields)
    _run(f"UPDATE links SET {sets}, updated_at = ? WHERE id = ? AND user_id = ?",
         *fields.values(), db.now(), link_id, user_id)
    return owned(link_id, user_id)


def delete(link_id: int, user_id: int) -> bool:
    return _run("DELETE FROM links WHERE id = ? AND user_id = ?", link_id, user_id).rowcount == 1


# ---------- statistics ----------


def add_hits(hits: dict[tuple[int, str, str], int], bots: dict[int, int], last: dict[int, str]) -> None:
    """Stores a batch of counted redirects: `hits` (link, day, referring domain) → clicks, `bots`
    link → requests by bots, `last` link → time of its last click. Links deleted in the meantime
    are skipped."""
    with db.transaction():
        for (link_id, day, host), n in hits.items():
            _run(
                """INSERT INTO link_days (link_id, day, clicks) SELECT ?, ?, ? WHERE EXISTS (SELECT 1 FROM links WHERE id = ?)
                   ON CONFLICT (link_id, day) DO UPDATE SET clicks = clicks + excluded.clicks""",
                link_id, day, n, link_id,
            )
            known = _one("SELECT 1 FROM link_referrers WHERE link_id = ? AND host = ?", link_id, host)
            if not known and _one("SELECT COUNT(*) FROM link_referrers WHERE link_id = ?", link_id)[0] >= REFERRER_HOSTS:
                host = OTHER_HOSTS
            _run(
                """INSERT INTO link_referrers (link_id, host, clicks) SELECT ?, ?, ? WHERE EXISTS (SELECT 1 FROM links WHERE id = ?)
                   ON CONFLICT (link_id, host) DO UPDATE SET clicks = clicks + excluded.clicks""",
                link_id, host, n, link_id,
            )
        clicks: dict[int, int] = {}
        for (link_id, _day, _host), n in hits.items():
            clicks[link_id] = clicks.get(link_id, 0) + n
        for link_id in clicks.keys() | bots.keys():
            _run(
                """UPDATE links SET clicks = clicks + ?, bot_hits = bot_hits + ?,
                       last_click_at = CASE WHEN ? IS NULL THEN last_click_at ELSE max(COALESCE(last_click_at, ''), ?) END
                   WHERE id = ?""",
                clicks.get(link_id, 0), bots.get(link_id, 0), last.get(link_id), last.get(link_id), link_id,
            )


def days(link_id: int, since: str) -> list[sqlite3.Row]:
    return _all("SELECT day, clicks FROM link_days WHERE link_id = ? AND day >= ? ORDER BY day", link_id, since)


def referrers(link_id: int, limit: int = REFERRER_HOSTS + 1) -> list[sqlite3.Row]:
    return _all(
        "SELECT host, clicks FROM link_referrers WHERE link_id = ? ORDER BY clicks DESC, host LIMIT ?", link_id, limit
    )


# ---------- reports and moderation (admin.py) ----------


def report(code: str) -> bool:
    return _run("UPDATE links SET reports = reports + 1, reported_at = ? WHERE code = ?", db.now(), code).rowcount == 1


def reported() -> list[sqlite3.Row]:
    return _all(
        """SELECT l.code, l.target, l.reports, l.reported_at, l.blocked, l.enabled, u.name AS owner
           FROM links l LEFT JOIN users u ON u.id = l.user_id WHERE l.reports > 0 ORDER BY l.reported_at DESC"""
    )


def search(text: str = "", limit: int = 50) -> list[sqlite3.Row]:
    """Links whose code, destination or owner contains `text`, newest first (admin.py)."""
    like = f"%{text}%"
    return _all(
        """SELECT l.code, l.target, l.clicks, l.blocked, l.enabled, l.expires_at, l.created_at, l.reports,
                  u.name AS owner
           FROM links l LEFT JOIN users u ON u.id = l.user_id
           WHERE l.code LIKE ? OR l.target LIKE ? OR u.name LIKE ? ORDER BY l.created_at DESC LIMIT ?""",
        like, like, like, limit,
    )


def set_blocked(code: str, blocked: bool) -> bool:
    """Blocked by the operator: no redirect, and the owner cannot switch it on again."""
    return _run("UPDATE links SET blocked = ?, reports = CASE WHEN ? THEN reports ELSE 0 END, updated_at = ? WHERE code = ?",
                1 if blocked else 0, 1 if blocked else 0, db.now(), code).rowcount == 1


def clear_reports(code: str) -> bool:
    return _run("UPDATE links SET reports = 0, reported_at = NULL WHERE code = ?", code).rowcount == 1


def delete_code(code: str) -> bool:
    return _run("DELETE FROM links WHERE code = ?", code).rowcount == 1


# ---------- export ----------


def export(user_id: int) -> list[dict]:
    """Art. 15 / 20 DSGVO: every link of the account with its statistics."""
    out = []
    for link in of_user(user_id):
        out.append({
            "code": link["code"],
            "ziel": link["target"],
            "wunschname": bool(link["custom"]),
            "aktiv": bool(link["enabled"]),
            "gesperrt": bool(link["blocked"]),
            "laeuftAbAm": link["expires_at"],
            "erstelltAm": link["created_at"],
            "geaendertAm": link["updated_at"],
            "aufrufe": link["clicks"],
            "aufrufeVonBots": link["bot_hits"],
            "letzterAufrufAm": link["last_click_at"],
            "gemeldet": link["reports"],
            "zuletztGemeldetAm": link["reported_at"],
            "aufrufeProTag": {r["day"]: r["clicks"] for r in days(link["id"], "")},
            "herkunft": {r["host"] or "direkt": r["clicks"] for r in referrers(link["id"])},
        })
    return out
