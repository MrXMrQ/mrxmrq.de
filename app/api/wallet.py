"""Coins of an account: the balance and every booking (tables of migration 9 in db.py).

Every change of a balance is a row in `coin_tx` with the balance after it, written in the same
transaction as the balance. A booking with a `ref` (a run, a match, a quest) can exist only once
per account and kind (unique index), so a repeated or concurrent request never pays twice.
Kinds: play:<game> (a game), quest, tournament, slot-bet, slot-win, giga-bet, giga-win, giga-risk and
giga-double (the Giga-Slots and their "double or nothing"), bj-bet and bj-win (Pixel-Jack), rl-bet and rl-win (Pixel-Roulette).
"""

import json
import sqlite3

import db
from db import _all, _one, _run
from errors import ApiError

# kinds whose coins count as earned (the level and the "Coins verdient" figure); a slot win counts
# with its profit over the bet only (the spin route passes `earns`); stakes, pots and "double or
# nothing" never (a fair coin flip would otherwise raise the level at no cost)
EARNING = ("play:", "quest", "tournament", "pasch-roll", "daily")


def _earning(kind: str) -> bool:
    return any(kind.startswith(k) for k in EARNING)


def ensure(user_id: int, now_ms: int) -> bool:
    """The account's wallet exists; True if it was just made."""
    cur = _run(
        "INSERT OR IGNORE INTO wallets (user_id, balance, earned, created_ms, updated_ms) VALUES (?, 0, 0, ?, ?)",
        user_id, now_ms, now_ms,
    )
    return cur.rowcount == 1


def get(user_id: int) -> sqlite3.Row | None:
    return _one("SELECT * FROM wallets WHERE user_id = ?", user_id)


def balance(user_id: int) -> int:
    row = get(user_id)
    return row["balance"] if row else 0


def booking(user_id: int, kind: str, ref: str) -> sqlite3.Row | None:
    return _one("SELECT * FROM coin_tx WHERE user_id = ? AND kind = ? AND ref = ?", user_id, kind, ref)


def book(
    user_id: int, amount: int, kind: str, ref: str | None, detail: dict, now_ms: int, earns: int | None = None,
) -> int | None:
    """Adds (or with a negative amount takes) coins; returns the booking's id, None if that ref
    was booked already. Taking more than the balance raises 409 and changes nothing. `earns`
    overrides how much of it counts as earned (otherwise all of it for an earning kind)."""
    with db.transaction():
        ensure(user_id, now_ms)
        if ref is not None and booking(user_id, kind, ref):
            return None
        wallet = get(user_id)
        after = wallet["balance"] + amount
        if after < 0:
            raise ApiError(409, "Dafür reichen deine Coins nicht.")
        earned = max(0, earns) if earns is not None else amount if amount > 0 and _earning(kind) else 0
        cur = _run(
            "INSERT INTO coin_tx (user_id, amount, balance, kind, ref, detail, at_ms) VALUES (?, ?, ?, ?, ?, ?, ?)",
            user_id, amount, after, kind, ref, json.dumps(detail, separators=(",", ":")), now_ms,
        )
        _run(
            "UPDATE wallets SET balance = ?, earned = earned + ?, updated_ms = ? WHERE user_id = ?",
            after, earned, now_ms, user_id,
        )
        return cur.lastrowid


def count_since(user_id: int, kind: str, since_ms: int) -> int:
    """Bookings of a kind that paid something since a moment (for the daily full-reward count)."""
    return _one(
        "SELECT COUNT(*) FROM coin_tx WHERE user_id = ? AND kind = ? AND at_ms >= ? AND amount > 0", user_id, kind, since_ms,
    )[0]


def history(user_id: int, limit: int = 30, before: int | None = None) -> list[sqlite3.Row]:
    if before:
        return _all("SELECT * FROM coin_tx WHERE user_id = ? AND id < ? ORDER BY id DESC LIMIT ?", user_id, before, limit)
    return _all("SELECT * FROM coin_tx WHERE user_id = ? ORDER BY id DESC LIMIT ?", user_id, limit)


def public_tx(row: sqlite3.Row) -> dict:
    return {
        "id": row["id"], "amount": row["amount"], "balance": row["balance"], "kind": row["kind"],
        "ref": row["ref"], "detail": json.loads(row["detail"]), "at": row["at_ms"],
    }
