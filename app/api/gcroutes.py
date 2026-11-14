"""Routes of the Gamecenter under /api/gc/ (see docs/gamecenter.md): wallet, quests, the slot
machine, notifications and the player directory with profiles.

Coins only ever change on the server: games and quests pay through gamify.py, the slot machine
here, always in one transaction with its booking. The browser sends a bet, never a result.
"""

import json
import sqlite3

from fastapi import APIRouter, Request
from pydantic import BaseModel, Field

import blackjack
import daily
import db
import gamify
import giga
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
    "giga": Limiter(2000, 3600),
    "gamble": Limiter(600, 3600),
    # every Blackjack request (deal and each action)
    "bj": Limiter(6000, 3600),
}


class Spin(BaseModel):
    bet: int


class Gamble(BaseModel):
    spin: int
    pick: str


class Deal(BaseModel):
    bet: int


class Act(BaseModel):
    hand: int
    action: str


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
        "giga": giga.table(),
        "blackjack": blackjack.table(),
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
        "daily": gamify.daily_view(session["id"]),
        "serverNow": daily.now_ms(),
    }


@router.post("/daily")
def claim_daily(request: Request):
    """Today's Daily Coins: 50 on the first day, 10 more every day in a row (gamify.claim_daily)."""
    session = require_session(request)
    return gamify.claim_daily(session["id"])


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


# ---------- Giga-Slots ----------


def _giga_row(r: sqlite3.Row, now: int) -> dict:
    return {
        "id": r["id"], "bet": r["bet"], "win": r["win"], "payout": r["payout"], "times": r["times"] / 100,
        "label": r["label"], "pattern": r["pattern"], "free": r["free"], "gamble": r["gamble"],
        "open": bool(r["open"]) and now - r["at_ms"] < giga.GAMBLE_MS, "at": r["at_ms"],
    }


def _giga_round(r: dict, bet: int) -> dict:
    """One grid and its tumble for the browser, with the amounts in coins."""
    return {
        "grid": r["grid"],
        "steps": [
            {
                "grid": s["grid"],
                "coins": giga.coins(bet, s["pays"]),
                "wins": [{**w, "times": w["pays"] / 100, "coins": giga.coins(bet, w["pays"])} for w in s["wins"]],
            }
            for s in r["steps"]
        ],
        "orbs": r["orbs"],
        "crowns": r["crowns"],
        "multi": r["multi"],
        "base": giga.coins(bet, r["base"]),
        "coins": giga.coins(bet, r["pays"]),
        "more": r.get("more", 0),
    }


@router.get("/giga")
def giga_state(request: Request):
    session = current_session(request)
    out: dict = {"table": giga.table()}
    if session:
        now = daily.now_ms()
        out["balance"] = wallet.balance(session["id"])
        out["spins"] = [_giga_row(r, now) for r in db._all(
            "SELECT * FROM giga_spins WHERE user_id = ? ORDER BY id DESC LIMIT 12", session["id"],
        )]
    return out


@router.post("/giga/spin")
def giga_spin(body: Spin, request: Request):
    """One spin of the Giga-Slots with its whole tumble and free spins, decided and paid here in
    one step; the browser only plays it back."""
    session = require_session(request)
    user_id = session["id"]
    if body.bet not in giga.BETS:
        raise ApiError(400, "Diesen Einsatz gibt es nicht.")
    if wait := limits["giga"].blocked(str(user_id)):
        raise too_many(wait)
    now = daily.now_ms()
    with db.transaction():
        last = _one("SELECT at_ms FROM giga_spins WHERE user_id = ? ORDER BY id DESC LIMIT 1", user_id)
        if last and now - last["at_ms"] < giga.GAP_MS:
            raise ApiError(429, "Die Walzen drehen sich noch.")
        if wallet.balance(user_id) < body.bet:
            raise ApiError(409, "Dafür reichen deine Coins nicht.")
        result = giga.spin()
        win = giga.coins(body.bet, result["total"])
        label = giga.label(result)
        pattern = giga.best_pattern(result)
        free = len(result["free"]["rounds"]) if result["free"] else 0
        # a new spin ends "double or nothing" of the one before
        _run("UPDATE giga_spins SET open = 0 WHERE user_id = ? AND open = 1", user_id)
        cur = _run(
            "INSERT INTO giga_spins (user_id, bet, win, payout, times, label, pattern, free, open, at_ms) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            user_id, body.bet, win, win, result["total"], label, pattern, free, 1 if win else 0, now,
        )
        ref = str(cur.lastrowid)
        wallet.book(user_id, -body.bet, "giga-bet", ref, {}, now)
        if win:
            # like the small machine: what it won over the bet counts as earned
            wallet.book(user_id, win, "giga-win", ref, {"times": result["total"] / 100, "free": free}, now, earns=win - body.bet)
        new = gamify.evaluate(user_id, now) if free or label == "giga" else []
        row = _one("SELECT * FROM giga_spins WHERE id = ?", cur.lastrowid)
    limits["giga"].hit(str(user_id))
    bet = body.bet
    return {
        "spin": _giga_row(row, now),
        "base": _giga_round(result["base"], bet),
        "free": {
            **{k: result["free"][k] for k in ("count", "extra", "multi")},
            "coins": giga.coins(bet, result["free"]["pays"]),
            "rounds": [_giga_round(r, bet) for r in result["free"]["rounds"]],
        } if result["free"] else None,
        "capped": result["capped"],
        "balance": wallet.balance(user_id),
        "quests": new,
    }


@router.post("/giga/gamble")
def giga_gamble(body: Gamble, request: Request):
    """Double or nothing on the newest spin's win: pick diamond or skull, a fair coin decides.
    Allowed GAMBLE_MAX times, within GAMBLE_MS, until the next spin; a loss takes the whole win."""
    session = require_session(request)
    user_id = session["id"]
    if body.pick not in ("diamond", "skull"):
        raise ApiError(400, "Wähle Diamant oder Schädel.")
    if wait := limits["gamble"].blocked(str(user_id)):
        raise too_many(wait)
    now = daily.now_ms()
    with db.transaction():
        row = _one("SELECT * FROM giga_spins WHERE user_id = ? ORDER BY id DESC LIMIT 1", user_id)
        if (
            not row or row["id"] != body.spin or not row["open"] or not row["payout"]
            or row["gamble"] >= giga.GAMBLE_MAX or now - row["at_ms"] >= giga.GAMBLE_MS
        ):
            raise ApiError(409, "Dieser Gewinn kann nicht mehr riskiert werden.")
        stake = row["payout"]
        step = row["gamble"] + 1
        ref = f"{row['id']}:{step}"
        wallet.book(user_id, -stake, "giga-risk", ref, {"spin": row["id"], "step": step}, now)
        side = giga.flip()
        won = side == body.pick
        payout = stake * 2 if won else 0
        if won:
            wallet.book(user_id, payout, "giga-double", ref, {"spin": row["id"], "step": step}, now)
        _run(
            "UPDATE giga_spins SET payout = ?, gamble = ?, open = ? WHERE id = ?",
            payout, step, 1 if won and step < giga.GAMBLE_MAX else 0, row["id"],
        )
        row = _one("SELECT * FROM giga_spins WHERE id = ?", row["id"])
    limits["gamble"].hit(str(user_id))
    return {"side": side, "won": won, "spin": _giga_row(row, now), "balance": wallet.balance(user_id)}


# ---------- Blackjack ----------


def _bj_row(r: sqlite3.Row) -> dict:
    """A finished hand for the list: the cards of both sides and what came back."""
    state = json.loads(r["state"])
    return {
        "id": r["id"], "bet": r["bet"], "staked": r["staked"], "payout": r["payout"], "label": r["label"],
        "dealer": blackjack.total(state["dealer"])[0], "hands": [blackjack.total(h["cards"])[0] for h in state["hands"]],
        "at": r["at_ms"],
    }


def _bj_answer(user_id: int, r: sqlite3.Row, state: dict, quests_done: list | None = None) -> dict:
    balance = wallet.balance(user_id)
    return {
        "hand": {
            "id": r["id"], "bet": r["bet"], "staked": r["staked"], "payout": r["payout"], "label": r["label"],
            **blackjack.view(state), "actions": blackjack.actions(state, balance),
        },
        "balance": balance,
        "quests": quests_done or [],
    }


def _bj_store(user_id: int, hand_id: int, state: dict, now: int) -> list:
    """Writes the hand back; a finished one is paid (the profit counts as earned, like a slot win)."""
    done = state["phase"] == "done"
    staked = blackjack.staked(state)
    payout = blackjack.payout(state) if done else None
    label = blackjack.label(state) if done else None
    _run(
        "UPDATE bj_hands SET staked = ?, payout = ?, label = ?, state = ?, done_ms = ? WHERE id = ?",
        staked, payout, label, json.dumps(state, separators=(",", ":")), now if done else None, hand_id,
    )
    if not done:
        return []
    if payout:
        wallet.book(
            user_id, payout, "bj-win", str(hand_id),
            {"label": label, "staked": staked, "hands": len(state["hands"])}, now, earns=payout - staked,
        )
    return gamify.evaluate(user_id, now) if label in ("win", "blackjack") else []


@router.get("/blackjack")
def bj_state(request: Request):
    """The table, and with an account the balance, the open hand (to go on after a reload) and the last hands."""
    session = current_session(request)
    out: dict = {"table": blackjack.table()}
    if session:
        user_id = session["id"]
        out["balance"] = wallet.balance(user_id)
        row = _one("SELECT * FROM bj_hands WHERE user_id = ? AND done_ms IS NULL", user_id)
        out["hand"] = _bj_answer(user_id, row, json.loads(row["state"]))["hand"] if row else None
        out["hands"] = [_bj_row(r) for r in db._all(
            "SELECT * FROM bj_hands WHERE user_id = ? AND done_ms IS NOT NULL ORDER BY id DESC LIMIT 12", user_id,
        )]
    return out


@router.post("/blackjack/deal")
def bj_deal(body: Deal, request: Request):
    """A new hand: the bet is taken and the cards are dealt here; a blackjack on either side ends it at once."""
    session = require_session(request)
    user_id = session["id"]
    if problem := blackjack.check_bet(body.bet):
        raise ApiError(400, problem)
    if wait := limits["bj"].blocked(str(user_id)):
        raise too_many(wait)
    now = daily.now_ms()
    with db.transaction():
        if _one("SELECT 1 FROM bj_hands WHERE user_id = ? AND done_ms IS NULL", user_id):
            raise ApiError(409, "Spiel erst deine offene Hand zu Ende.")
        if wallet.balance(user_id) < body.bet:
            raise ApiError(409, "Dafür reichen deine Coins nicht.")
        state = blackjack.deal(body.bet)
        cur = _run(
            "INSERT INTO bj_hands (user_id, bet, staked, state, at_ms) VALUES (?, ?, ?, '{}', ?)",
            user_id, body.bet, body.bet, now,
        )
        hand_id = cur.lastrowid
        wallet.book(user_id, -body.bet, "bj-bet", str(hand_id), {"what": "bet"}, now)
        new = _bj_store(user_id, hand_id, state, now)
        row = _one("SELECT * FROM bj_hands WHERE id = ?", hand_id)
    limits["bj"].hit(str(user_id))
    return _bj_answer(user_id, row, state, new)


@router.post("/blackjack/act")
def bj_act(body: Act, request: Request):
    """One move on the open hand: hit, stand, double, split, insure or no-insure. Doubling,
    splitting and insurance take their coins in the same step."""
    session = require_session(request)
    user_id = session["id"]
    if wait := limits["bj"].blocked(str(user_id)):
        raise too_many(wait)
    now = daily.now_ms()
    with db.transaction():
        row = _one("SELECT * FROM bj_hands WHERE user_id = ? AND done_ms IS NULL", user_id)
        if not row or row["id"] != body.hand:
            raise ApiError(409, "Diese Hand ist schon vorbei.")
        state = json.loads(row["state"])
        if body.action not in blackjack.actions(state, wallet.balance(user_id)):
            raise ApiError(409, "Das geht gerade nicht.")
        if extra := blackjack.cost(state, body.action):
            # one booking per move: the n-th extra stake of this hand
            n = _one("SELECT COUNT(*) FROM coin_tx WHERE user_id = ? AND kind = 'bj-bet' AND ref LIKE ?", user_id, f"{row['id']}:%")[0]
            wallet.book(user_id, -extra, "bj-bet", f"{row['id']}:{n + 1}", {"what": body.action}, now)
        blackjack.apply(state, body.action)
        new = _bj_store(user_id, row["id"], state, now)
        row = _one("SELECT * FROM bj_hands WHERE id = ?", row["id"])
    limits["bj"].hit(str(user_id))
    return _bj_answer(user_id, row, state, new)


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
