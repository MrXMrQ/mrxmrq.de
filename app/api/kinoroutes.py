"""Pixel-Kino routes: rooms over HTTP, watching together over a WebSocket (see docs/games.md#pixel-kino).

Rooms live in memory only (like the Pixel-Quiz lobbies): nothing about them reaches the disk, a
restart of the api closes them. Everything is `async` on the event loop, so two commands never
change a room at the same time; the version in every playback command decides which one counts.

An account opens a room and shares its link; accounts and guests (with a name) join. Seats are
recognised by their seat token (kept in the browser, only its HMAC is stored here) or by the
account's session. The host's role comes from the server's room state, never from a message.
"""

import asyncio
import logging
import secrets

from fastapi import APIRouter, Request, WebSocket, WebSocketDisconnect
from pydantic import BaseModel, Field

import kino
import rooms
import security
from daily import now_ms
from errors import ApiError
from kino import Room, Seat
from limits import Limiter
from web import client_ip, current_session, too_many

log = logging.getLogger("uvicorn.error")

router = APIRouter(prefix="/api/kino")

ROOM_MAX = 50
TICK_SECONDS = 5

MINUTE = 60
limits = {
    "create_ip": Limiter(20, 60 * MINUTE),
    "join_ip": Limiter(40, 15 * MINUTE),
}

rooms_: dict[str, Room] = {}


# ---------- helpers ----------


def _room(rid: str) -> Room:
    room = rooms_.get(rid.upper())
    if room is None:
        raise ApiError(404, "Diesen Raum gibt es nicht (mehr).")
    return room


def _hit(request: Request, limit: str) -> None:
    ip = client_ip(request)
    if wait := limits[limit].blocked(ip):
        raise too_many(wait)
    limits[limit].hit(ip)


async def _to_all(room: Room, message: dict) -> None:
    for seat in list(room.seats.values()):
        await rooms.send(seat.socket, message)


async def send_state(room: Room, seat: Seat) -> None:
    await rooms.send(seat.socket, room.view(seat, now_ms()))


async def send_playback(room: Room) -> None:
    await _to_all(room, {"type": "playback", **room.playback(now_ms())})


async def send_people(room: Room) -> None:
    await _to_all(room, {"type": "people", "host": room.host, "people": room.people(), "status": room.status})


async def notice(room: Room, text: str) -> None:
    """A line in everyone's chat from the room itself (joins, leaves, host changes)."""
    await _to_all(room, {"type": "notice", "text": text, "at": now_ms()})


async def close_room(room: Room, reason: str) -> None:
    rooms_.pop(room.id, None)
    room.status = "closed"
    for seat in list(room.seats.values()):
        await rooms.close(seat.socket, {"type": "closed", "reason": reason})
        seat.socket = None


async def tick(now: int | None = None) -> None:
    now = now_ms() if now is None else now
    for room in list(rooms_.values()):
        out = room.tick(now)
        if out["close"]:
            await close_room(room, out["close"])
            continue
        if out["host"] is not None:
            await notice(room, f"{out['host'].name} ist jetzt Host.")
        if out["host"] is not None or out["removed"]:
            await send_people(room)


async def ticker() -> None:
    """Hands the host's role on, frees long-gone seats and closes empty rooms."""
    while True:
        await asyncio.sleep(TICK_SECONDS)
        try:
            await tick()
        except Exception as err:
            log.error("kino ticker: %s", type(err).__name__)


# ---------- HTTP ----------


class CreateBody(BaseModel):
    name: str | None = Field(default=None, max_length=80)
    url: str | None = Field(default=None, max_length=600)


class JoinBody(BaseModel):
    name: str | None = Field(default=None, max_length=32)


@router.post("/rooms")
async def create_room(body: CreateBody, request: Request):
    session = current_session(request)
    if not session:
        raise ApiError(401, "Zum Eröffnen brauchst du ein Konto. Mitschauen geht auch als Gast.")
    _hit(request, "create_ip")
    name = kino.clean_text(body.name, 80) or f"Kino von {session['name']}"
    if not 2 <= len(name) <= kino.NAME_MAX:
        raise ApiError(400, f"Der Name des Raums braucht 2 bis {kino.NAME_MAX} Zeichen.", field="name")
    now = now_ms()
    token = security.new_token()
    host = Seat("h" + secrets.token_hex(4), session["name"], session["id"], security.hash_secret(token), now, gone_ms=now)
    room = Room(rooms.code(rooms_), name, session["id"], host.id, now, {host.id: host}, updated_ms=now, last_ms=now)
    if body.url:
        room.set_video(host, body.url, now)  # an invalid link fails here, before the room exists
    # one room per account: a new one replaces the old
    for old in [r for r in rooms_.values() if r.owner_id == session["id"]]:
        await close_room(old, "Der Host hat einen neuen Raum eröffnet.")
    if len(rooms_) >= ROOM_MAX:
        raise ApiError(503, "Gerade sind zu viele Räume offen. Bitte versuch es später nochmal.")
    rooms_[room.id] = room
    return {"id": room.id, "token": token}


@router.get("/rooms/{rid}")
async def room_info(rid: str):
    """What an invitation link shows before joining."""
    return _room(rid).info()


@router.post("/rooms/{rid}/join")
async def join_room(rid: str, body: JoinBody, request: Request):
    room = _room(rid)
    _hit(request, "join_ip")
    session = current_session(request)
    old = next((s for s in room.seats.values() if session and s.user_id == session["id"]), None)
    if old is None and room.full:
        raise ApiError(409, "Der Raum ist voll.")
    if session:
        user_id, name = session["id"], session["name"]
    else:
        user_id, name = None, rooms.guest_name(body.name)
    if any(s.name.casefold() == name.casefold() for s in room.seats.values() if s is not old):
        raise ApiError(409, "Diesen Namen hat im Raum schon jemand.", field="name")
    token = security.new_token()
    now = now_ms()
    if old is not None:
        # the same account again (another device): the seat stays, with a new token
        old.token_hash = security.hash_secret(token)
        await rooms.close(old.socket, {"type": "closed", "reason": "Du bist in einem anderen Fenster dabei."})
        old.socket = None
        return {"token": token}
    seat = Seat("p" + secrets.token_hex(4), name, user_id, security.hash_secret(token), now, gone_ms=now)
    room.seats[seat.id] = seat
    room.last_ms = now
    return {"token": token}


# ---------- WebSocket ----------


async def _message(room: Room, seat: Seat, msg: dict) -> None:
    kind = msg.get("type")
    now = now_ms()
    if kind == "time":
        # clock sync: the browser estimates its offset from the server's clock
        await rooms.send(seat.socket, {"type": "time", "t": msg.get("t"), "server": now})
    elif kind == "control":
        try:
            room.control(seat, msg.get("action"), msg.get("v"), msg.get("position"), now)
        except ApiError as err:
            if err.extra.get("stale"):
                await send_playback(room)  # the newest state, so the next click is made on it
            raise
        await send_playback(room)
    elif kind == "video":
        room.set_video(seat, msg.get("url"), now)
        await send_playback(room)
        await notice(room, f"{seat.name} hat ein neues Video gewählt.")
    elif kind == "describe":
        if room.describe(seat, msg.get("video"), msg.get("title"), msg.get("duration")):
            await send_playback(room)
    elif kind == "player":
        if room.report(seat, msg.get("state"), msg.get("error"), msg.get("drift")):
            await send_people(room)
    elif kind == "chat":
        await _to_all(room, {"type": "chat", "message": room.say(seat, msg.get("text"), now)})
    elif kind == "host":
        target = room.hand_over(seat, msg.get("to"))
        await send_people(room)
        await notice(room, f"{target.name} ist jetzt Host.")
    elif kind == "kick":
        target = room.kick(seat, msg.get("who"))
        await rooms.close(target.socket, {"type": "kicked"})
        await send_people(room)
        await notice(room, f"{target.name} wurde aus dem Raum genommen.")
    elif kind == "close":
        if seat.id != room.host:
            raise ApiError(403, "Das darf nur der Host.")
        await close_room(room, f"{seat.name} hat den Raum geschlossen.")
    elif kind == "leave":
        was_host = seat.id == room.host
        room.leave(seat)
        seat.socket = None
        if was_host and room.host == seat.id:  # nobody else here
            await close_room(room, "Der Host hat den Raum verlassen.")
            return
        await send_people(room)
        await notice(room, f"{seat.name} ist gegangen." + (f" {room.host_seat.name} ist jetzt Host." if was_host else ""))
    else:
        raise ApiError(400, "Unbekannte Nachricht.")


@router.websocket("/ws/{rid}")
async def watch(socket: WebSocket, rid: str):
    if not rooms.origin_ok(socket):
        await socket.close(code=1008)
        return
    await socket.accept()
    room = rooms_.get(rid.upper())
    seat: Seat | None = None
    try:
        hello = await rooms.hello(socket)
        session = current_session(socket)
        if room is not None:
            seat = rooms.find_seat(room.seats.values(), str(hello.get("token") or ""), session["id"] if session else None)
        if seat is None:
            await rooms.close(socket, {"type": "closed", "reason": "Diesen Raum gibt es nicht (mehr) oder du bist nicht dabei.", "seat": False})
            return
        # the same seat opened elsewhere: the newest wins
        await rooms.close(seat.socket, {"type": "closed", "reason": "Du bist in einem anderen Fenster dabei."})
        first, seat.arrived = not seat.arrived, True
        seat.socket, seat.gone_ms = socket, None
        await send_state(room, seat)
        await send_people(room)
        if first and seat.id != room.host:
            await notice(room, f"{seat.name} ist dazugekommen.")

        async def handle(msg: dict) -> None:
            if msg.get("type") == "ping":
                await rooms.send(socket, {"type": "pong"})
            elif room.id not in rooms_ or seat.id not in room.seats:
                raise ApiError(409, "Du bist nicht mehr in diesem Raum.")
            else:
                await _message(room, seat, msg)

        await rooms.serve(socket, handle)
    except (WebSocketDisconnect, asyncio.TimeoutError, ValueError):
        pass
    finally:
        if seat is not None and seat.socket is socket:
            seat.socket, seat.gone_ms = None, now_ms()
            if room.id in rooms_ and seat.id in room.seats:
                await send_people(room)
