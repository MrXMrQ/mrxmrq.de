"""Routes of the Gamecenter under /api/gc/ (see docs/gamecenter.md): wallet, quests, the slot
machine, notifications and the player directory with profiles.

Coins only ever change on the server: games and quests pay through gamify.py, the slot machine
here, always in one transaction with its booking. The browser sends a bet, never a result.
"""

import sqlite3

from fastapi import APIRouter, Request
from pydantic import BaseModel, Field

import daily
import db
import gamify
import quests
import rewards
import slots
import wallet
from db import _one, _run
from errors import ApiError
from limits import Limiter
from web import current_session, require_session, too_many

router = APIRouter(prefix="/api/gc")

limits = {
    # an hour of autospin stays below it (a spin takes about 2 s on screen; GAP_MS is the hard floor)
    "spin": Limiter(3000, 3600),
}


class Spin(BaseModel):
    bet: int


class Seen(BaseModel):
    upTo: int = Field(ge=0)


# ---------- what everyone may read ----------


@router.get("/catalog")
def catalog():
    """Rewards per game, quests with their badges and the slot machine's paytable."""
    return {
        "rewards": rewards.catalog(),
        "permanent": [q.public() for q in quests.PERMANENT],
        "daily": [[q.public() for q in group] for group in quests.DAILY_GROUPS],
        "dailyBonus": quests.DAILY_ALL.public(),
        "rarities": quests.RARITY_COINS,
        "slots": slots.table(),
    }


@router.get("/quests")
def quest_board(request: Request):
    """Today's quests and the permanent ones; with an account the progress (catching up first)."""
    session = current_session(request)
    if session:
        gamify.evaluate(session["id"])
    return gamify.quest_board(session["id"] if session else None)


# ---------- the own wallet ----------


@router.get("/me")
def me(request: Request, after: int = 0):
    """Balance, level and notifications (all newer than `after`, or the latest ones)."""
    session = require_session(request)
    gamify.evaluate(session["id"])
    if not after:
        gamify.purge_notifications(session["id"])
    return {
        **gamify.wallet_view(session["id"]),
        "unseen": gamify.unseen(session["id"]),
        "notifications": gamify.notifications(session["id"], after=after),
        "serverNow": daily.now_ms(),
    }


@router.post("/notifications/seen")
def seen(body: Seen, request: Request):
    session = require_session(request)
    gamify.mark_seen(session["id"], body.upTo)
    return {"unseen": gamify.unseen(session["id"])}


@router.get("/history")
def history(request: Request, before: int | None = None):
    """The own bookings, newest first, 30 at a time."""
    session = require_session(request)
    rows = wallet.history(session["id"], limit=30, before=before)
    return {"transactions": [wallet.public_tx(r) for r in rows], "more": len(rows) == 30}


# ---------- slot machine ----------


def _spin_row(r: sqlite3.Row) -> dict:
    return {"id": r["id"], "bet": r["bet"], "payout": r["payout"], "reels": r["reels"].split(","), "line": r["line"], "at": r["at_ms"]}


@router.get("/slots")
def slot_state(request: Request):
    session = current_session(request)
    out: dict = {"table": slots.table()}
    if session:
        out["balance"] = wallet.balance(session["id"])
        out["spins"] = [_spin_row(r) for r in db._all(
            "SELECT * FROM slot_spins WHERE user_id = ? ORDER BY id DESC LIMIT 12", session["id"],
        )]
    return out


@router.post("/slots/spin")
def spin(body: Spin, request: Request):
    """One spin: the bet is taken, the reels are drawn here, the win is paid, all in one step."""
    session = require_session(request)
    user_id = session["id"]
    if body.bet not in slots.BETS:
        raise ApiError(400, "Diesen Einsatz gibt es nicht.")
    if wait := limits["spin"].blocked(str(user_id)):
        raise too_many(wait)
    now = daily.now_ms()
    with db.transaction():
        last = _one("SELECT at_ms FROM slot_spins WHERE user_id = ? ORDER BY id DESC LIMIT 1", user_id)
        if last and now - last["at_ms"] < slots.GAP_MS:
            raise ApiError(429, "Die Walzen drehen sich noch.")
        if wallet.balance(user_id) < body.bet:
            raise ApiError(409, "Dafür reichen deine Coins nicht.")
        reels = slots.spin()
        times, line = slots.outcome(reels)
        payout = body.bet * times
        cur = _run(
            "INSERT INTO slot_spins (user_id, bet, payout, reels, line, at_ms) VALUES (?, ?, ?, ?, ?, ?)",
            user_id, body.bet, payout, ",".join(reels), line, now,
        )
        ref = str(cur.lastrowid)
        wallet.book(user_id, -body.bet, "slot-bet", ref, {"reels": list(reels)}, now)
        if payout:
            # what the spin won over its bet counts as earned (the level), like the "+" in the spin list
            wallet.book(
                user_id, payout, "slot-win", ref, {"reels": list(reels), "line": line, "times": times}, now,
                earns=payout - body.bet,
            )
        new = gamify.evaluate(user_id, now) if line == "jackpot" else []
        row = _one("SELECT * FROM slot_spins WHERE id = ?", cur.lastrowid)
    limits["spin"].hit(str(user_id))
    return {"spin": _spin_row(row), "times": times, "balance": wallet.balance(user_id), "quests": new}


# ---------- players ----------


@router.get("/players")
def players(q: str | None = None):
    return {"players": gamify.directory(q[:24] if q else None)}


@router.get("/players/{name}")
def player(name: str, request: Request):
    user = db.user_by_name(name[:24])
    session = current_session(request)
    mine = bool(user and session and session["id"] == user["id"])
    if not user or not (user["leaderboards"] or mine):
        raise ApiError(404, "Dieses Profil gibt es nicht.")
    if mine:
        gamify.evaluate(user["id"])
    return gamify.profile(user, mine)
