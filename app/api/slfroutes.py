"""Stadt, Land, Fluss routes: lobbies over HTTP, the game over a WebSocket (see docs/games.md#stadt-land-fluss).

The server is the referee: it draws the letter, keeps the fields, collects the votes and counts
every point (slfgame.py, slfrules.py); browsers only send what a player typed and how they voted.
Everything is `async` on the event loop, so two messages never change a room at the same time, and
every game message names its round, so a late or repeated one changes nothing.

- **Lobby**: an account opens it and chooses the categories and rules, the others join with the
  code or link (accounts, or guests with a name) and say ready. The host plays too, so a match
  needs two seats. Changing a rule takes back the others' "ready": they agreed to the old one.
- **Game**: each seat gets its own view; `Game.tick` applies every deadline, so nobody can hold
  the match up. "Nochmal spielen" goes back to the same lobby with the same rules and the same code.

Like the Pixel-Quiz a room lives in memory only: a party game, and answers are free text that
nobody needs to keep. A refresh or a lost connection comes back to the same seat; a restart of the
api ends the room. Seats authenticate with the session cookie (accounts) or a seat token (kept in
the browser's local storage; only its HMAC is stored).
"""

import asyncio
import logging
from dataclasses import dataclass, field

from fastapi import APIRouter, Request, WebSocket, WebSocketDisconnect
from pydantic import BaseModel, Field, StrictBool

import rooms
import security
import slfrules
from daily import now_ms
from errors import ApiError
from limits import Limiter
from slfgame import MAX_PLAYERS, MIN_PLAYERS, Game, Player
from slfrules import Settings, default_settings
from web import client_ip, current_session, too_many

log = logging.getLogger("uvicorn.error")

router = APIRouter(prefix="/api/slf")

MIN = 60_000
ROOM_MAX = 50
LOBBY_IDLE_MS = 30 * MIN
SEAT_GRACE_MS = 2 * MIN  # host of a lobby gone this long: lobby closed; a guest: seat freed
KEEP_ENDED_MS = 30 * MIN  # a finished game stays for its players (results, "Nochmal spielen")
TICK_SECONDS = 0.25
SWEEP_MS = 10_000

MINUTE = 60
limits = {
    "create_ip": Limiter(20, 60 * MINUTE),
    "join_ip": Limiter(40, 15 * MINUTE),
}


@dataclass
class Room:
    """A lobby and, once started, its game; "Nochmal spielen" is the same room again."""

    id: str
    host: Player
    public: bool
    last_ms: int
    settings: Settings
    guests: list[Player] = field(default_factory=list)
    game: Game | None = None

    @property
    def seats(self) -> list[Player]:
        return [self.host, *self.guests]

    @property
    def full(self) -> bool:
        return len(self.seats) >= MAX_PLAYERS

    @property
    def startable(self) -> bool:
        return (
            len(self.seats) >= MIN_PLAYERS and slfrules.categories_ready(self.settings.categories)
            and all(g.ready and g.connected for g in self.guests)
        )


lobbies: dict[str, Room] = {}
_last = {"sweep": 0}


# ---------- helpers ----------


def _session_id(conn) -> int | None:
    session = current_session(conn)
    return session["id"] if session else None


def _hit(request: Request, limit: str) -> None:
    ip = client_ip(request)
    if wait := limits[limit].blocked(ip):
        raise too_many(wait)
    limits[limit].hit(ip)


def _in_game(room: Room) -> list[Player]:
    return room.game.players if room.game else room.seats


def _lobby_view(room: Room, seat: Player) -> dict:
    voters = max(1, len(room.seats) - 1)  # nobody votes on their own answers
    return {
        "type": "lobby",
        "id": room.id,
        "you": room.seats.index(seat),
        "public": room.public,
        "max": MAX_PLAYERS,
        "min": MIN_PLAYERS,
        "players": [
            {"name": p.name, "guest": p.guest, "connected": p.connected, "ready": p.ready or p is room.host, "host": p is room.host}
            for p in room.seats
        ],
        "settings": room.settings.view(),
        "required": slfrules.required_votes(voters, room.settings.approval),
        "startable": room.startable,
    }


async def broadcast(room: Room) -> None:
    """The state to every seat; each sees only its own view."""
    if room.game is None:
        for seat in room.seats:
            await rooms.send(seat.socket, _lobby_view(room, seat))
        return
    game, now = room.game, now_ms()
    for seat, p in enumerate(game.players):
        await rooms.send(p.socket, {"type": "state", "game": game.view(seat, now)})


async def _close_room(room: Room, reason: str, host_reason: str | None = None) -> None:
    """Removes the room; every seat hears why (`gone`: it no longer exists, the seat is void)."""
    lobbies.pop(room.id, None)
    for seat in _in_game(room):
        if seat.socket is not None:
            text = host_reason if host_reason and seat is room.host else reason
            await rooms.close(seat.socket, {"type": "closed", "gone": True, "reason": text})
            seat.socket = None


# ---------- lobby messages ----------


async def _lobby_message(room: Room, seat: Player, msg: dict) -> None:
    kind = msg.get("type")
    host = seat is room.host
    room.last_ms = now_ms()
    if kind == "ready" and not host:
        seat.ready = bool(msg.get("ready"))
    elif kind == "leave" and not host:
        room.guests.remove(seat)
        await rooms.close(seat.socket, {"type": "closed", "gone": True, "reason": "Du hast die Lobby verlassen."})
        seat.socket = None
    elif kind == "public" and host:
        room.public = bool(msg.get("public"))
    elif kind == "settings" and host:
        changes = msg.get("settings")
        if not isinstance(changes, dict):
            raise ApiError(400, "Ungültige Einstellung.")
        before = room.settings.view()
        slfrules.apply_settings(room.settings, changes)
        if room.settings.view() != before:
            for guest in room.guests:
                guest.ready = False  # they said ready to the old rules
    elif kind == "kick" and host:
        name = str(msg.get("name", "")).casefold()
        guest = next((g for g in room.guests if g.name.casefold() == name), None)
        if guest is None:
            raise ApiError(404, "Diesen Spieler gibt es nicht.")
        room.guests.remove(guest)
        await rooms.close(guest.socket, {"type": "kicked"})
        guest.socket = None
    elif kind == "close" and host:
        await _close_room(room, "Der Host hat die Lobby geschlossen.", "Du hast die Lobby geschlossen.")
        return
    elif kind == "start" and host:
        if len(room.seats) < MIN_PLAYERS:
            raise ApiError(409, "Dafür braucht es mindestens zwei Spieler.")
        if not slfrules.categories_ready(room.settings.categories):
            raise ApiError(409, f"Es braucht {slfrules.CATEGORIES_MIN} bis {slfrules.CATEGORIES_MAX} Kategorien.")
        if not room.startable:
            raise ApiError(409, "Noch sind nicht alle bereit.")
        for p in room.seats:
            p.ready = False
        room.game = Game(room.id, room.seats, room.settings, now_ms())
    else:
        raise ApiError(400, "Das darfst du hier nicht.")
    await broadcast(room)


# ---------- game messages ----------


async def _game_message(room: Room, seat: Player, msg: dict) -> None:
    game = room.game
    kind = msg.get("type")
    index = game.seat_of(seat)
    now = now_ms()
    room.last_ms = now
    if game.tick(now):
        await broadcast(room)
    number = msg.get("round")
    if kind == "answers":
        game.type_in(index, number, msg.get("answers"))
    elif kind == "submit":
        if game.submit(index, number, msg.get("answers"), now):
            await broadcast(room)
    elif kind == "stop":
        if game.stop(index, number, msg.get("answers"), now):
            await broadcast(room)
    elif kind in ("vote", "vote-rest"):
        # only this voter's own view changes: the others learn nothing until the end
        if kind == "vote":
            game.vote(index, number, msg.get("seat"), msg.get("cat"), msg.get("valid"))
        else:
            game.vote_rest(index, number)
        await rooms.send(seat.socket, {"type": "state", "game": game.view(index, now)})
    elif kind == "vote-done":
        game.finish_voting(index, number, now)
        await broadcast(room)
    elif kind == "continue":
        if game.go_on(index, number, now):
            await broadcast(room)
    elif kind == "leave":
        game.leave(index, "left", now)
        await rooms.close(seat.socket, {"type": "closed", "gone": True, "reason": "Du hast das Spiel verlassen."})
        seat.socket = None
        await broadcast(room)
    elif kind == "remove":
        await _remove(room, index, msg.get("seat"), now)
    elif kind == "rematch":
        await _rematch(room, index)
    else:
        raise ApiError(400, "Das darfst du hier nicht.")


async def _remove(room: Room, index: int, target, now: int) -> None:
    game = room.game
    if index != game.host:
        raise ApiError(403, "Das darf nur der Host.")
    if type(target) is not int or not 0 <= target < len(game.players) or target == index:
        raise ApiError(404, "Diesen Spieler gibt es nicht.")
    game.leave(target, "removed", now)
    seat = game.players[target]
    await rooms.close(seat.socket, {"type": "kicked"})
    seat.socket = None
    await broadcast(room)


async def _rematch(room: Room, index: int) -> None:
    """Back to the lobby with everyone who stayed, the same rules and the same code."""
    game = room.game
    if game.status == "active":
        raise ApiError(409, "Nochmal gibt es nach dem Spiel.")
    if index != game.host:
        raise ApiError(403, "Das darf nur der Host.")
    stay = [p for p in game.players if p.out not in ("left", "removed")]
    host = game.players[game.host]
    room.host, room.guests = host, [p for p in stay if p is not host]
    for p in room.seats:
        p.out, p.ready = None, False
    room.game = None
    room.last_ms = now_ms()
    await broadcast(room)


# ---------- WebSocket ----------


@router.websocket("/ws/{rid}")
async def game_socket(socket: WebSocket, rid: str):
    if not rooms.origin_ok(socket):
        await socket.close(code=1008)
        return
    await socket.accept()
    seat: Player | None = None
    room = lobbies.get(rid)
    try:
        hello = await rooms.hello(socket)
        if room:
            seat = rooms.find_seat(_in_game(room), str(hello.get("token") or ""), _session_id(socket))
        if seat is not None and seat.out in ("left", "removed"):
            await rooms.close(socket, {"type": "closed", "gone": True, "reason": "Du bist nicht mehr dabei."})
            seat = None
            return
        if seat is None:
            await rooms.close(socket, {"type": "closed", "reason": "Dieses Spiel gibt es nicht (mehr) oder du bist nicht dabei."})
            return
        # the same seat opened elsewhere: the newest wins
        await rooms.close(seat.socket, {"type": "closed", "reason": "Du bist in einem anderen Fenster dabei."})
        seat.socket, seat.gone_ms = socket, None
        if room.game:
            room.game.connected(room.game.seat_of(seat))
        await broadcast(room)

        async def handle(msg: dict) -> None:
            if msg.get("type") == "ping":
                await rooms.send(socket, {"type": "pong"})
            elif lobbies.get(rid) is not room:
                raise ApiError(409, "Dieses Spiel gibt es nicht mehr.")
            elif room.game:
                await _game_message(room, seat, msg)
            else:
                await _lobby_message(room, seat, msg)

        await rooms.serve(socket, handle)
    except (WebSocketDisconnect, asyncio.TimeoutError, ValueError):
        pass
    finally:
        if seat is not None and seat.socket is socket:
            seat.socket, seat.gone_ms = None, now_ms()
            if lobbies.get(rid) is room:
                await broadcast(room)


# ---------- HTTP ----------


class LobbyBody(BaseModel):
    public: StrictBool = False
    # the language of the first categories; names from a template follow each reader's language
    lang: str = Field(default="de", max_length=2)


class JoinBody(BaseModel):
    name: str | None = Field(default=None, max_length=32)


def _info(room: Room) -> dict:
    if room.game:
        return {"id": room.id, "status": "started"}
    return {
        "id": room.id, "status": "full" if room.full else "open", "host": room.host.name,
        "players": [p.name for p in room.seats], "max": MAX_PLAYERS, "categories": list(room.settings.categories),
    }


@router.get("/templates")
async def templates():
    return {"templates": slfrules.TEMPLATES, "limits": {"min": slfrules.CATEGORIES_MIN, "max": slfrules.CATEGORIES_MAX, "name": slfrules.CATEGORY_MAX}}


@router.post("/lobbies")
async def create_lobby(body: LobbyBody, request: Request):
    session = current_session(request)
    if not session:
        raise ApiError(401, "Zum Erstellen brauchst du ein Konto. Mitspielen geht auch als Gast.")
    _hit(request, "create_ip")
    # one room per account: a new one replaces the old
    for old in [r for r in lobbies.values() if r.host.user_id == session["id"]]:
        await _close_room(old, "Der Host hat eine neue Lobby eröffnet.")
    if len(lobbies) >= ROOM_MAX:
        raise ApiError(503, "Gerade sind zu viele Lobbys offen. Bitte versuch es später nochmal.")
    token, now = security.new_token(), now_ms()
    host = Player(session["id"], session["name"], security.hash_secret(token), gone_ms=now)
    room = Room(rooms.code(lobbies), host, body.public, now, default_settings(body.lang))
    lobbies[room.id] = room
    return {"id": room.id, "token": token}


@router.get("/lobbies")
async def list_lobbies():
    """Public lobbies that wait for players: the host and how many sit there (no other names)."""
    open_ = [
        {"id": r.id, "status": "full" if r.full else "open", "host": r.host.name, "count": len(r.seats), "max": MAX_PLAYERS, "categories": len(r.settings.categories)}
        for r in lobbies.values() if r.public and r.game is None
    ]
    return {"lobbies": sorted(open_, key=lambda l: (l["status"] == "full", l["host"].lower()))}


@router.get("/lobbies/{rid}")
async def get_lobby(rid: str):
    """What an invitation link shows before joining."""
    room = lobbies.get(rid)
    if not room:
        raise ApiError(404, "Diese Lobby gibt es nicht (mehr).")
    return _info(room)


@router.post("/lobbies/{rid}/join")
async def join_lobby(rid: str, body: JoinBody, request: Request):
    room = lobbies.get(rid)
    if not room:
        raise ApiError(404, "Diese Lobby gibt es nicht (mehr).")
    if room.game:
        raise ApiError(409, "Das Spiel läuft schon.")
    _hit(request, "join_ip")
    session = current_session(request)
    if session and session["id"] == room.host.user_id:
        raise ApiError(409, "Das ist deine eigene Lobby.")
    old = next((g for g in room.guests if session and g.user_id == session["id"]), None)
    if old is None and room.full:
        raise ApiError(409, "Die Lobby ist schon voll.")
    if session:
        user_id, name = session["id"], session["name"]
    else:
        user_id, name = None, rooms.guest_name(body.name)
    if any(p.name.casefold() == name.casefold() for p in room.seats if p is not old):
        raise ApiError(409, "Diesen Namen hat in der Lobby schon jemand.", field="name")
    token = security.new_token()
    seat = Player(user_id, name, security.hash_secret(token), gone_ms=now_ms())
    if old is not None:  # the same account again (another device): the old window goes
        room.guests[room.guests.index(old)] = seat
        await rooms.close(old.socket, {"type": "closed", "reason": "Du bist in einem anderen Fenster dabei."})
    else:
        room.guests.append(seat)
    room.last_ms = now_ms()
    await broadcast(room)
    return {"token": token}


@router.get("/me")
async def overview(request: Request):
    session = current_session(request)
    mine = None
    if session:
        uid = session["id"]
        mine = next(
            ({"id": r.id, "started": r.game is not None} for r in lobbies.values() if any(p.user_id == uid and p.out is None for p in _in_game(r))),
            None,
        )
    return {
        "playing": sum(1 for r in lobbies.values() if r.game and r.game.status == "active"),
        "lobbies": sum(1 for r in lobbies.values() if r.public and r.game is None),
        "me": {"room": mine} if session else None,
    }


# ---------- time, housekeeping ----------


async def tick(now: int | None = None) -> None:
    now = now_ms() if now is None else now
    for room in list(lobbies.values()):
        if room.game and room.game.tick(now):
            await broadcast(room)
    if now - _last["sweep"] >= SWEEP_MS:
        _last["sweep"] = now
        await sweep(now)


async def sweep(now: int) -> None:
    """Lobbies without action or whose host is gone close; a guest gone too long frees the seat;
    a finished game leaves after a while. A running game ends by its own clocks."""
    for room in list(lobbies.values()):
        game = room.game
        if game:
            if game.ended_ms is not None and now - game.ended_ms > KEEP_ENDED_MS:
                await _close_room(room, "Das Spiel ist vorbei.")
        elif now - room.last_ms > LOBBY_IDLE_MS:
            await _close_room(room, "Die Lobby war zu lange ohne Aktion.")
        elif room.host.gone_ms is not None and now - room.host.gone_ms > SEAT_GRACE_MS:
            await _close_room(room, "Der Host ist gegangen.")
        else:
            gone = [g for g in room.guests if g.gone_ms is not None and now - g.gone_ms > SEAT_GRACE_MS]
            if gone:
                room.guests = [g for g in room.guests if g not in gone]
                await broadcast(room)


async def ticker() -> None:
    while True:
        await asyncio.sleep(TICK_SECONDS)
        try:
            await tick()
        except Exception as err:
            log.error("slf ticker: %s", type(err).__name__)
