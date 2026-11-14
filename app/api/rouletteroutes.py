"""Pixel-Roulette tables: open a table, play alone against the bank, or with whoever joins
(docs/gamecenter.md, "Pixel-Roulette").

A table lives in memory, like a Stadt, Land, Fluss room; its rounds are stored as they are played
(`rl_rounds`), each one paid in one transaction before the ball rolls, so a restart of the api can't
lose a bet or a win (it only closes the tables). Accounts only: the chips are coins.

A round:
- **betting**: every seat lays its chips (`bets`, the whole set each time, checked against the
  balance and `roulette.MAX_TOTAL`). Alone, "Drehen" (`ready`) spins at once. With others, the
  first chip starts a countdown (`BET_MS`); it spins when it runs out or when everyone connected
  said "Fertig", whichever comes first.
- **spin**: the server draws the number, books every seat's bet and win, and sends the result; the
  browsers roll the ball (`SPIN_MS`) and show the wins (`RESULT_MS`), then the next round starts.

The table's own standing ("Tischwertung") is each seat's profit since it sat down.
"""

import asyncio
import json
import logging
from dataclasses import dataclass, field

from fastapi import APIRouter, Request, WebSocket, WebSocketDisconnect
from pydantic import BaseModel, StrictBool

import db
import gamify
import roulette
import rooms
import wallet
from daily import now_ms
from db import _one, _run
from errors import ApiError
from limits import Limiter
from web import client_ip, current_session, too_many

log = logging.getLogger("uvicorn.error")

router = APIRouter(prefix="/api/roulette")

MIN = 60_000
MAX_SEATS = 6
TABLE_MAX = 50
BET_MS = 25_000  # with others: from the first chip of a round to the spin
SPIN_MS = 6_000  # the ball rolls in the browser
RESULT_MS = 3_500  # the result stays before the next round
IDLE_MS = 30 * MIN  # a table without a spin this long closes
SEAT_GRACE_MS = 2 * MIN  # a seat disconnected this long is freed
TICK_SECONDS = 0.25
SWEEP_MS = 10_000
HISTORY = 15

limits = {
    "create_ip": Limiter(20, 3600),
    "join_ip": Limiter(40, 900),
}


@dataclass
class Seat:
    user_id: int
    name: str
    socket: WebSocket | None = None
    gone_ms: int | None = None
    bets: dict[str, int] = field(default_factory=dict)
    ready: bool = False
    # since sitting down: rounds played, profit (the table's standing), the best single win
    rounds: int = 0
    net: int = 0
    best: int = 0
    # the last round this seat played: staked, came back, the winning spots; None before
    last: dict | None = None
    # the bets of that round, for "Wiederholen"
    last_bets: dict[str, int] = field(default_factory=dict)

    @property
    def connected(self) -> bool:
        return self.socket is not None

    @property
    def total(self) -> int:
        return sum(self.bets.values())


@dataclass
class Table:
    id: str
    host_id: int
    public: bool
    last_ms: int
    seats: list[Seat] = field(default_factory=list)
    round: int = 1
    phase: str = "betting"  # betting, spin
    until: int | None = None  # betting: the countdown; spin: when the next round starts
    number: int | None = None  # the last number drawn
    history: list[int] = field(default_factory=list)

    @property
    def full(self) -> bool:
        return len(self.seats) >= MAX_SEATS

    @property
    def solo(self) -> bool:
        return len(self.seats) == 1

    def seat_of(self, user_id: int) -> Seat | None:
        return next((s for s in self.seats if s.user_id == user_id), None)


tables: dict[str, Table] = {}
_last = {"sweep": 0}


# ---------- views ----------


def _view(table: Table, me: Seat, now: int) -> dict:
    return {
        "type": "state",
        "id": table.id,
        "you": table.seats.index(me),
        "host": me.user_id == table.host_id,
        "public": table.public,
        "round": table.round,
        "phase": table.phase,
        "left": max(0, table.until - now) if table.until else None,
        "spinMs": SPIN_MS,
        "number": table.number,
        "history": table.history,
        "max": MAX_SEATS,
        "balance": wallet.balance(me.user_id),
        # this seat's bets of its last round, for "Wiederholen"
        "lastBets": me.last_bets,
        "seats": [
            {
                "name": s.name, "host": s.user_id == table.host_id, "connected": s.connected, "ready": s.ready,
                "bets": s.bets, "total": s.total, "rounds": s.rounds, "net": s.net, "best": s.best, "last": s.last,
            }
            for s in table.seats
        ],
    }


async def broadcast(table: Table) -> None:
    now = now_ms()
    for seat in table.seats:
        if seat.socket is not None:
            await rooms.send(seat.socket, _view(table, seat, now))


async def _close(table: Table, reason: str) -> None:
    tables.pop(table.id, None)
    for seat in table.seats:
        await rooms.close(seat.socket, {"type": "closed", "gone": True, "reason": reason})
        seat.socket = None


async def _remove(table: Table, seat: Seat, message: dict | None) -> None:
    """A seat leaves the table (its bets of a round not yet spun go back to nobody: nothing was
    booked). The host's role passes on; the last one out closes the table."""
    table.seats.remove(seat)
    if seat.socket is not None:
        await rooms.close(seat.socket, message)
        seat.socket = None
    if not table.seats:
        tables.pop(table.id, None)
        return
    if seat.user_id == table.host_id:
        table.host_id = table.seats[0].user_id
    _after_change(table, now_ms())
    await broadcast(table)


async def _leave_others(user_id: int, keep: str | None = None) -> None:
    """One table per account: sitting down somewhere else leaves the old one."""
    for table in list(tables.values()):
        seat = table.seat_of(user_id)
        if seat and table.id != keep:
            await _remove(table, seat, {"type": "closed", "gone": True, "reason": "Du sitzt jetzt an einem anderen Tisch."})


# ---------- the round ----------


def _after_change(table: Table, now: int) -> None:
    """Keeps the countdown right after bets, joins and leaves: alone there is none; with others it
    runs from the first chip of the round."""
    if table.phase != "betting":
        return
    if table.solo or not any(s.bets for s in table.seats):
        table.until = None
    elif table.until is None:
        table.until = now + BET_MS


def _all_ready(table: Table) -> bool:
    present = [s for s in table.seats if s.connected]
    return bool(present) and all(s.ready for s in present) and any(s.bets for s in table.seats)


def _spin(table: Table, now: int) -> None:
    """No more bets: the number is drawn, every seat with chips pays its bet and gets its win, all
    booked before anyone sees the ball."""
    number = roulette.spin()
    players = sum(1 for s in table.seats if s.bets)
    for seat in table.seats:
        seat.ready = False
        if not seat.bets:
            continue
        staked = seat.total
        back, wins = roulette.settle(seat.bets, number)
        try:
            with db.transaction():
                if wallet.balance(seat.user_id) < staked:
                    raise ApiError(409, "Dafür reichen deine Coins nicht.")
                cur = _run(
                    "INSERT INTO rl_rounds (user_id, table_id, number, staked, payout, bets, straight, players, at_ms) "
                    "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                    seat.user_id, table.id, number, staked, back, json.dumps(seat.bets, separators=(",", ":")),
                    1 if f"n{number}" in wins else 0, players, now,
                )
                ref = str(cur.lastrowid)
                wallet.book(seat.user_id, -staked, "rl-bet", ref, {"number": number}, now)
                if back:
                    # like the other casino games: what a round won over its bet counts as earned
                    wallet.book(seat.user_id, back, "rl-win", ref, {"number": number}, now, earns=back - staked)
                if back > staked or players > 1:
                    gamify.evaluate(seat.user_id, now)
        except ApiError:
            seat.last = {"round": table.round, "skipped": True, "staked": 0, "payout": 0, "wins": {}}
            seat.bets = {}
            continue
        seat.rounds += 1
        seat.net += back - staked
        seat.best = max(seat.best, back - staked)
        seat.last = {"round": table.round, "staked": staked, "payout": back, "wins": wins}
        seat.last_bets = dict(seat.bets)
    table.number = number
    table.history = [number, *table.history][:HISTORY]
    table.phase, table.until, table.last_ms = "spin", now + SPIN_MS + RESULT_MS, now


def _next_round(table: Table) -> None:
    table.round += 1
    table.phase, table.until = "betting", None
    for seat in table.seats:
        seat.bets, seat.ready = {}, False


def tick_table(table: Table, now: int) -> bool:
    """Applies the table's clock; True if something changed."""
    if table.until is None or now < table.until:
        return False
    if table.phase == "spin":
        _next_round(table)
    elif any(s.bets for s in table.seats):
        _spin(table, now)
    else:
        table.until = None
    return True


# ---------- messages ----------


async def _message(table: Table, seat: Seat, msg: dict) -> None:
    kind = msg.get("type")
    now = now_ms()
    host = seat.user_id == table.host_id
    if kind in ("bets", "ready"):
        if table.phase != "betting" or msg.get("round") != table.round:
            raise ApiError(409, "Nichts geht mehr: die Kugel rollt schon.")
    if kind == "bets":
        try:
            bets = roulette.check(msg.get("bets"))
        except ValueError as err:
            raise ApiError(400, str(err)) from None
        if sum(bets.values()) > wallet.balance(seat.user_id):
            raise ApiError(409, "Dafür reichen deine Coins nicht.")
        seat.bets, seat.ready = bets, False
        _after_change(table, now)
    elif kind == "ready":
        seat.ready = bool(msg.get("ready"))
        if seat.ready and not any(s.bets for s in table.seats):
            seat.ready = False
            raise ApiError(409, "Leg zuerst Chips auf den Tisch.")
        if _all_ready(table):
            _spin(table, now)
    elif kind == "leave":
        await _remove(table, seat, {"type": "closed", "gone": True, "reason": "Du hast den Tisch verlassen."})
        return
    elif kind == "public" and host:
        table.public = bool(msg.get("public"))
    elif kind == "kick" and host:
        name = str(msg.get("name", "")).casefold()
        target = next((s for s in table.seats if s.name.casefold() == name and s is not seat), None)
        if target is None:
            raise ApiError(404, "Diesen Spieler gibt es nicht.")
        await _remove(table, target, {"type": "kicked"})
        return
    elif kind == "close" and host:
        await _close(table, "Der Host hat den Tisch geschlossen.")
        return
    else:
        raise ApiError(400, "Das darfst du hier nicht.")
    await broadcast(table)


@router.websocket("/ws/{tid}")
async def table_socket(socket: WebSocket, tid: str):
    if not rooms.origin_ok(socket):
        await socket.close(code=1008)
        return
    await socket.accept()
    seat: Seat | None = None
    table = tables.get(tid)
    try:
        session = current_session(socket)
        seat = table.seat_of(session["id"]) if table and session else None
        if seat is None:
            await rooms.close(socket, {"type": "closed", "reason": "Diesen Tisch gibt es nicht (mehr) oder du sitzt nicht daran."})
            return
        # the same seat opened elsewhere: the newest wins
        await rooms.close(seat.socket, {"type": "closed", "reason": "Du bist in einem anderen Fenster dabei."})
        seat.socket, seat.gone_ms = socket, None
        await broadcast(table)

        async def handle(msg: dict) -> None:
            if msg.get("type") == "ping":
                await rooms.send(socket, {"type": "pong"})
            elif tables.get(tid) is not table or seat not in table.seats:
                raise ApiError(409, "Diesen Tisch gibt es nicht mehr.")
            else:
                await _message(table, seat, msg)

        await rooms.serve(socket, handle)
    except (WebSocketDisconnect, asyncio.TimeoutError, ValueError):
        pass
    finally:
        if seat is not None and seat.socket is socket:
            seat.socket, seat.gone_ms = None, now_ms()
            if tables.get(tid) is table and seat in table.seats:
                # someone who left the room can't hold the others up: their "Fertig" no longer counts
                if _all_ready(table) and table.phase == "betting":
                    _spin(table, now_ms())
                await broadcast(table)


# ---------- HTTP ----------


class TableBody(BaseModel):
    public: StrictBool = False


def _require(request: Request) -> dict:
    session = current_session(request)
    if not session:
        raise ApiError(401, "Für Roulette brauchst du ein Konto: gesetzt wird mit deinen Coins.")
    return session


def _hit(request: Request, limit: str) -> None:
    ip = client_ip(request)
    if wait := limits[limit].blocked(ip):
        raise too_many(wait)
    limits[limit].hit(ip)


def _info(table: Table) -> dict:
    host = next((s.name for s in table.seats if s.user_id == table.host_id), "")
    return {
        "id": table.id, "host": host, "count": len(table.seats), "max": MAX_SEATS,
        "status": "full" if table.full else "open", "history": table.history[:5],
    }


@router.get("/table")
async def rules():
    """The rules for the page: chips, limits, the wheel, the house edge."""
    return {"table": roulette.table(), "maxSeats": MAX_SEATS, "betMs": BET_MS}


@router.post("/tables")
async def create_table(body: TableBody, request: Request):
    session = _require(request)
    _hit(request, "create_ip")
    await _leave_others(session["id"])
    if len(tables) >= TABLE_MAX:
        raise ApiError(503, "Gerade sind zu viele Tische offen. Bitte versuch es später nochmal.")
    now = now_ms()
    table = Table(rooms.code(tables), session["id"], body.public, now, [Seat(session["id"], session["name"], gone_ms=now)])
    tables[table.id] = table
    return {"id": table.id}


@router.get("/tables")
async def list_tables():
    """Open public tables: the host, how many sit there, the last numbers."""
    rows = [_info(t) for t in tables.values() if t.public]
    return {"tables": sorted(rows, key=lambda t: (t["status"] == "full", -t["count"], t["host"].lower()))}


@router.get("/tables/{tid}")
async def get_table(tid: str):
    table = tables.get(tid)
    if not table:
        raise ApiError(404, "Diesen Tisch gibt es nicht (mehr).")
    return _info(table)


@router.post("/tables/{tid}/join")
async def join_table(tid: str, request: Request):
    session = _require(request)
    table = tables.get(tid)
    if not table:
        raise ApiError(404, "Diesen Tisch gibt es nicht (mehr).")
    if table.seat_of(session["id"]):
        return {"id": table.id}
    _hit(request, "join_ip")
    if table.full:
        raise ApiError(409, "An diesem Tisch ist kein Platz mehr.")
    await _leave_others(session["id"], keep=table.id)
    table.seats.append(Seat(session["id"], session["name"], gone_ms=now_ms()))
    table.last_ms = now_ms()
    _after_change(table, now_ms())
    await broadcast(table)
    return {"id": table.id}


@router.get("/me")
async def me(request: Request):
    """The own table (to go back to) and the own figures over all rounds."""
    session = current_session(request)
    out: dict = {"tables": sum(1 for t in tables.values() if t.public), "me": None}
    if session:
        uid = session["id"]
        mine = next((t.id for t in tables.values() if t.seat_of(uid)), None)
        row = _one(
            "SELECT COUNT(*) AS rounds, COALESCE(SUM(payout - staked), 0) AS net, COALESCE(MAX(payout - staked), 0) AS best, "
            "COALESCE(SUM(straight), 0) AS straight FROM rl_rounds WHERE user_id = ?", uid,
        )
        out["me"] = {"table": mine, "rounds": row["rounds"], "net": row["net"], "best": row["best"], "straight": row["straight"]}
    return out


# ---------- time, housekeeping ----------


async def tick(now: int | None = None) -> None:
    now = now_ms() if now is None else now
    for table in list(tables.values()):
        if tick_table(table, now):
            await broadcast(table)
    if now - _last["sweep"] >= SWEEP_MS:
        _last["sweep"] = now
        await sweep(now)


async def sweep(now: int) -> None:
    """Seats gone too long are freed; a table without a spin for a long time closes."""
    for table in list(tables.values()):
        if now - table.last_ms > IDLE_MS:
            await _close(table, "Der Tisch war zu lange ohne Spiel.")
            continue
        for seat in [s for s in table.seats if s.gone_ms is not None and now - s.gone_ms > SEAT_GRACE_MS]:
            if tables.get(table.id) is table:
                await _remove(table, seat, None)


async def ticker() -> None:
    while True:
        await asyncio.sleep(TICK_SECONDS)
        try:
            await tick()
        except Exception as err:
            log.error("roulette ticker: %s", type(err).__name__)
