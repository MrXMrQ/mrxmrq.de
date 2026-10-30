"""Pixel-Quiz routes: lobbies over HTTP, the game over a WebSocket (see docs/games.md).

Lobbies live in memory only: a party game, nothing is kept. Everything here is `async`, so the
state is only ever touched from the event loop (HTTP and WebSocket never race).

The countdown of the current right to answer runs out on the server: one timer task per lobby
(`_sync_timer`), so every seat sees the same end, also after a reconnect (the state carries the
time left). Running out only shows 0 and plays a sound; the game itself doesn't change.

Every seat (the host and each player) has a token, given when the lobby is created or joined
and sent as the first WebSocket message; only its HMAC is kept. The host needs an account,
players may be guests with a name. Camera pictures don't pass through here: the WebSocket only
relays the WebRTC handshake ("signal") between two seats, and only between seats that agreed to it
(a camera switched on, or "watch"): the handshake shows both browsers' IP addresses.
"""

import asyncio
import logging
import re
import secrets
import time
from dataclasses import dataclass, field

from fastapi import APIRouter, Request, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

import quizboard
import rooms
import security
from errors import ApiError
from limits import Limiter
from quizgame import TIMES_DEFAULT, Game, Player, check_times
from web import client_ip, current_session, too_many

log = logging.getLogger("uvicorn.error")

router = APIRouter(prefix="/api/quiz")

LOBBY_MAX = 20
PLAYERS = (2, 6)
HOST_GRACE = 120  # seconds the host may be gone before the lobby closes
IDLE = 30 * 60
AFTER_END = 10 * 60
# seconds: the start jingle doesn't play over itself. A little less than it lasts (JINGLE_MS in
# src/lib/games/quiz/jingle.ts: 2.1 s), so a click as soon as the button is back always plays
JINGLE_GAP = 2.0
TOKEN_HEADER = "x-quiz-token"

MINUTE = 60
limits = {
    "create_ip": Limiter(10, 60 * MINUTE),
    "join_ip": Limiter(30, 15 * MINUTE),
    "password_ip": Limiter(10, 15 * MINUTE),
}


@dataclass
class Seat:
    id: str
    token_hash: str
    name: str
    guest: bool
    camera: bool = False
    # agreed to see the others' cameras without sending one
    viewing: bool = False
    socket: WebSocket | None = None

    @property
    def watching(self) -> bool:
        """Takes part in camera connections: its browser's IP address goes to the other side."""
        return self.camera or self.viewing


@dataclass
class Lobby:
    id: str
    name: str
    user_id: int
    host: Seat
    password_hash: str | None
    max_players: int
    board_label: str
    game: Game
    seats: dict[str, Seat] = field(default_factory=dict)
    last_action: float = field(default_factory=time.monotonic)
    host_gone: float | None = None
    ended: float | None = None
    # the countdown's timer task and the deadline it waits for
    timer: asyncio.Task | None = None
    timer_deadline: float | None = None
    jingle_at: float = 0.0
    jingles: int = 0


lobbies: dict[str, Lobby] = {}


# ---------- helpers ----------


def _media(lobby: Lobby):
    return lambda name: f"/api/quiz/media/{lobby.id}/{name}"


def _lobby(lobby_id: str) -> Lobby:
    lobby = lobbies.get(lobby_id)
    if not lobby:
        raise ApiError(404, "Diese Lobby gibt es nicht (mehr).")
    return lobby


def _seat_by_token(lobby: Lobby, token: str) -> Seat | None:
    if not token:
        return None
    token_hash = security.hash_secret(token)
    for seat in (lobby.host, *lobby.seats.values()):
        if security.same_secret(token_hash, seat.token_hash):
            return seat
    return None


def _host(lobby: Lobby, request: Request) -> Seat:
    seat = _seat_by_token(lobby, request.headers.get(TOKEN_HEADER, ""))
    if seat is not lobby.host:
        raise ApiError(403, "Das darf nur der Host.")
    return seat


def _sync_cameras(lobby: Lobby, seat: Seat) -> None:
    """The camera flags of a seat in the game's list of players."""
    if player := lobby.game.player(seat.id):
        player.camera, player.watching = seat.camera, seat.watching


def _status(lobby: Lobby) -> str:
    return {"lobby": "waiting", "end": "ended"}.get(lobby.game.phase, "playing")


def _public(lobby: Lobby) -> dict:
    return {
        "id": lobby.id,
        "name": lobby.name,
        "host": lobby.host.name,
        "players": len(lobby.game.players),
        "maxPlayers": lobby.max_players,
        "locked": lobby.password_hash is not None,
        "status": _status(lobby),
        "board": lobby.board_label,
    }


def _state(lobby: Lobby, seat: Seat) -> dict:
    host = seat is lobby.host
    return {
        "type": "state",
        "you": seat.id,
        "role": "host" if host else "player",
        "lobby": {
            **_public(lobby),
            "hostSeat": {
                "id": "host", "name": lobby.host.name, "camera": lobby.host.camera, "watching": lobby.host.watching,
                "connected": lobby.host.socket is not None,
            },
        },
        "game": lobby.game.view(host, _media(lobby)),
    }


async def broadcast(lobby: Lobby, event: dict | None = None) -> None:
    """The new state to every seat (each sees its own view), then the event (for sounds)."""
    for seat in (lobby.host, *lobby.seats.values()):
        await rooms.send(seat.socket, _state(lobby, seat))
        if event:
            await rooms.send(seat.socket, {"type": "event", **event})


async def notify(lobby: Lobby, event: dict) -> None:
    """Only an event (the state is sent already)."""
    for seat in (lobby.host, *lobby.seats.values()):
        await rooms.send(seat.socket, {"type": "event", **event})


def _sync_timer(lobby: Lobby) -> None:
    """Keeps exactly one timer task for the running countdown (none without one: paused,
    cancelled, or the question is over)."""
    q = lobby.game.question
    timer = q.timer if q else None
    deadline = timer.deadline if timer and timer.status == "running" else None
    if deadline == lobby.timer_deadline:
        return
    if lobby.timer is not None and lobby.timer is not asyncio.current_task():
        lobby.timer.cancel()
    lobby.timer, lobby.timer_deadline = None, deadline
    if deadline is not None:
        lobby.timer = asyncio.create_task(_countdown(lobby, deadline))


async def _countdown(lobby: Lobby, deadline: float) -> None:
    await asyncio.sleep(max(0.0, deadline - lobby.game.clock()))
    # a little late is fine, early isn't: wait out the rest if the loop woke up too soon
    while (left := deadline - lobby.game.clock()) > 0:
        await asyncio.sleep(left)
    if lobbies.get(lobby.id) is not lobby:
        return
    expired = lobby.game.expire()
    _sync_timer(lobby)
    if expired:
        await broadcast(lobby, {"event": "timeout"})


async def close_lobby(lobby: Lobby, reason: str) -> None:
    lobbies.pop(lobby.id, None)
    if lobby.timer is not None:
        lobby.timer.cancel()
    quizboard.remove(lobby.id)
    for seat in (lobby.host, *lobby.seats.values()):
        if seat.socket is not None:
            await rooms.close(seat.socket, {"type": "closed", "reason": reason})
            seat.socket = None


async def janitor() -> None:
    """Closes lobbies whose host is gone, that sit idle, or that ended a while ago."""
    while True:
        await asyncio.sleep(20)
        try:
            await sweep()
        except Exception as err:
            log.error("quiz janitor: %s", type(err).__name__)


async def sweep(now: float | None = None) -> None:
    now = time.monotonic() if now is None else now
    for lobby in list(lobbies.values()):
        if lobby.host_gone is not None and now - lobby.host_gone > HOST_GRACE:
            await close_lobby(lobby, "Der Host ist gegangen.")
        elif now - lobby.last_action > IDLE:
            await close_lobby(lobby, "Die Lobby war zu lange ohne Aktion.")
        elif lobby.ended is not None and now - lobby.ended > AFTER_END:
            await close_lobby(lobby, "Das Spiel ist vorbei.")


# ---------- HTTP ----------


class Create(BaseModel):
    name: str = Field(max_length=40)
    password: str | None = Field(default=None, max_length=64)
    maxPlayers: int = 6
    preset: str = Field(max_length=40)
    # the countdown lengths for the whole lobby (an older page sends none: the defaults)
    answerTime: int = TIMES_DEFAULT["answer"]
    buzzerTime: int = TIMES_DEFAULT["buzzer"]


class Join(BaseModel):
    name: str | None = Field(default=None, max_length=32)
    password: str | None = Field(default=None, max_length=64)


@router.get("/presets")
async def get_presets():
    return {"presets": quizboard.presets()}


@router.get("/lobbies")
async def list_lobbies():
    order = {"waiting": 0, "playing": 1}
    open_ = [_public(lobby) for lobby in lobbies.values() if _status(lobby) != "ended"]
    return {"lobbies": sorted(open_, key=lambda l: (order[l["status"]], l["name"].lower()))}


@router.post("/lobbies")
async def create_lobby(body: Create, request: Request):
    session = current_session(request)
    if not session:
        raise ApiError(401, "Zum Hosten brauchst du ein Konto.")
    ip = client_ip(request)
    if wait := limits["create_ip"].blocked(ip):
        raise too_many(wait)
    name = re.sub(r"\s+", " ", body.name).strip()
    if not 2 <= len(name) <= 40:
        raise ApiError(400, "Der Lobby-Name braucht 2 bis 40 Zeichen.", field="name")
    if not PLAYERS[0] <= body.maxPlayers <= PLAYERS[1]:
        raise ApiError(400, f"{PLAYERS[0]} bis {PLAYERS[1]} Spieler.", field="maxPlayers")
    times = check_times(body.answerTime, body.buzzerTime)
    board = quizboard.preset(body.preset)
    # one lobby per account: a new one replaces the old
    for old in [l for l in lobbies.values() if l.user_id == session["id"]]:
        await close_lobby(old, "Der Host hat eine neue Lobby eröffnet.")
    if len(lobbies) >= LOBBY_MAX:
        raise ApiError(503, "Gerade sind zu viele Lobbys offen. Bitte versuch es später nochmal.")
    limits["create_ip"].hit(ip)
    token = security.new_token()
    password = (body.password or "").strip()
    lobby = Lobby(
        id=rooms.code(lobbies),
        name=name,
        user_id=session["id"],
        host=Seat("host", security.hash_secret(token), session["name"], guest=False),
        password_hash=security.hash_secret(password) if password else None,
        max_players=body.maxPlayers,
        board_label=board["name"],
        game=Game(board, times=times),
    )
    lobbies[lobby.id] = lobby
    return {"id": lobby.id, "token": token, "board": quizboard.summary(board)}


@router.post("/lobbies/{lobby_id}/board")
async def set_board(lobby_id: str, request: Request, preset: str | None = None):
    """Another preset (?preset=) or an uploaded board (JSON, or ZIP with images), before the start."""
    lobby = _lobby(lobby_id)
    _host(lobby, request)
    if lobby.game.phase != "lobby":
        raise ApiError(409, "Das Spiel läuft schon.")
    if preset:
        board, media = quizboard.preset(preset), []
    else:
        body = await request.body()
        board, media = quizboard.read_upload(body, request.headers.get("content-type", ""))
    quizboard.store(lobby.id, media)
    players = lobby.game.players
    lobby.game = Game(board, times=lobby.game.times)  # the countdowns stay as chosen
    lobby.game.players = players
    lobby.board_label = board["name"]
    lobby.last_action = time.monotonic()
    await broadcast(lobby)
    return {"board": quizboard.summary(board)}


@router.post("/lobbies/{lobby_id}/join")
async def join(lobby_id: str, body: Join, request: Request):
    lobby = _lobby(lobby_id)
    ip = client_ip(request)
    if wait := max(limits["join_ip"].blocked(ip), limits["password_ip"].blocked(ip)):
        raise too_many(wait)
    limits["join_ip"].hit(ip)
    if lobby.password_hash:
        given = security.hash_secret((body.password or "").strip())
        if not security.same_secret(given, lobby.password_hash):
            limits["password_ip"].hit(ip)
            raise ApiError(403, "Das Passwort stimmt nicht.", field="password")
    if lobby.game.phase != "lobby":
        raise ApiError(409, "Das Spiel läuft schon.")
    if len(lobby.game.players) >= lobby.max_players:
        raise ApiError(409, "Die Lobby ist voll.")
    session = current_session(request)
    if session:
        if session["id"] == lobby.user_id:
            raise ApiError(409, "Du bist hier der Host.")
        name, guest = session["name"], False
    else:
        name, guest = rooms.guest_name(body.name), True
    taken = {lobby.host.name.casefold(), *(p.name.casefold() for p in lobby.game.players)}
    if name.casefold() in taken:
        raise ApiError(409, "Dieser Name ist in der Lobby schon vergeben.", field="name")
    token = security.new_token()
    seat = Seat(f"p{secrets.token_hex(4)}", security.hash_secret(token), name, guest)
    lobby.seats[seat.id] = seat
    lobby.game.add(Player(seat.id, name, guest))
    lobby.last_action = time.monotonic()
    await broadcast(lobby)
    return {"id": seat.id, "token": token}


@router.get("/media/{lobby_id}/{name}")
async def media(lobby_id: str, name: str):
    path = quizboard.media_path(lobby_id, name) if lobby_id in lobbies else None
    if not path:
        raise ApiError(404, "Dieses Bild gibt es nicht.")
    kind = {"png": "image/png", "jpg": "image/jpeg", "gif": "image/gif", "webp": "image/webp"}[name.rsplit(".", 1)[1]]
    return FileResponse(path, media_type=kind, headers={"X-Content-Type-Options": "nosniff"})


# ---------- WebSocket ----------

HOST_ACTIONS = {
    "start", "pick", "mode", "reveal", "hint", "release", "judge", "solve", "countdown", "close", "next-round", "end", "again", "jingle", "kick",
}
UNCHANGED = {}  # an action that changed nothing (a second click): no new state, no sound


async def _host_action(lobby: Lobby, msg: dict) -> dict:
    """Runs a host action; returns the event the others should hear (or UNCHANGED)."""
    game = lobby.game
    action = msg.get("action")
    if action == "start":
        game.start()
        return {"event": "start"}
    if action == "pick":
        game.pick(msg.get("cat"), msg.get("q"))
        return {"event": "open"}
    if action == "mode":
        game.set_mode(msg.get("mode"))
        return {"event": "mode"}
    if action == "reveal":
        return {"event": "reveal"} if game.reveal() else UNCHANGED
    if action == "hint":
        game.hint()
        return {"event": "hint"}
    if action == "release":
        game.release()
        return {"event": "release"}
    if action == "judge":
        if not isinstance(msg.get("correct"), bool):
            raise ApiError(400, "Richtig oder falsch?")
        expected = msg.get("player")
        return {"event": "judge", **game.judge(msg["correct"], expected if isinstance(expected, str) else None)}
    if action == "solve":
        return {"event": "solve"} if game.solve() else UNCHANGED
    if action == "countdown":
        op = msg.get("op")
        return {"event": "countdown", "op": op} if game.countdown(op, msg.get("timer")) else UNCHANGED
    if action == "close":
        game.close()
        return {"event": "close"}
    if action == "next-round":
        game.next_round()
        if game.phase == "end":
            lobby.ended = time.monotonic()
        return {"event": "round" if game.phase == "board" else "end"}
    if action == "end":
        game.end()
        lobby.ended = time.monotonic()
        return {"event": "end"}
    if action == "again":
        game.again()
        lobby.ended = None
        return {"event": "again"}
    if action == "jingle":
        # only plays: nothing in the game changes
        now = time.monotonic()
        if now - lobby.jingle_at < JINGLE_GAP:
            raise ApiError(429, "Der Jingle läuft noch.")
        lobby.jingle_at = now
        lobby.jingles += 1
        return {"event": "jingle", "id": lobby.jingles}
    if action == "kick":
        seat = lobby.seats.pop(str(msg.get("player")), None)
        if not seat:
            raise ApiError(404, "Diesen Spieler gibt es nicht.")
        game.remove(seat.id)
        await rooms.close(seat.socket, {"type": "kicked"})
        return {"event": "leave", "player": seat.id}
    raise ApiError(400, "Unbekannte Aktion.")


async def _handle(lobby: Lobby, seat: Seat, msg: dict) -> None:
    kind = msg.get("type")
    host = seat is lobby.host
    if kind == "ping":
        await rooms.send(seat.socket, {"type": "pong"})
        return
    if kind == "signal":
        # WebRTC handshake for the cameras: passed on to exactly one other seat, if both agreed
        target = lobby.host if msg.get("to") == "host" else lobby.seats.get(str(msg.get("to")))
        if target is not None and target is not seat and seat.watching and target.watching and isinstance(msg.get("data"), dict):
            await rooms.send(target.socket, {"type": "signal", "from": seat.id, "data": msg["data"]})
        return
    if kind in ("camera", "watch"):
        if kind == "camera":
            seat.camera = bool(msg.get("on"))
        else:
            seat.viewing = bool(msg.get("on"))
        _sync_cameras(lobby, seat)
        await broadcast(lobby)
        return
    lobby.last_action = time.monotonic()
    if kind == "buzz" and not host:
        if lobby.game.buzz(seat.id):
            _sync_timer(lobby)
            await broadcast(lobby, {"event": "buzz", "player": seat.id})
        return
    if kind == "leave" and not host:
        lobby.seats.pop(seat.id, None)
        lobby.game.remove(seat.id)
        _sync_timer(lobby)
        await broadcast(lobby, {"event": "leave", "player": seat.id})
        return
    if kind == "action" and host and msg.get("action") in HOST_ACTIONS:
        event = await _host_action(lobby, msg)
        _sync_timer(lobby)
        if event is not UNCHANGED:
            await broadcast(lobby, event)
        return
    raise ApiError(400, "Das darfst du hier nicht.")


@router.websocket("/ws/{lobby_id}")
async def play(socket: WebSocket, lobby_id: str):
    if not rooms.origin_ok(socket):
        await socket.close(code=1008)
        return
    await socket.accept()
    lobby = lobbies.get(lobby_id)
    seat = None
    try:
        hello = await rooms.hello(socket)
        if lobby:
            seat = _seat_by_token(lobby, str(hello.get("token", "")))
        if seat is None:
            await rooms.send(socket, {"type": "closed", "reason": "Diese Lobby gibt es nicht (mehr) oder du bist nicht dabei."})
            await socket.close(code=1008)
            return
        # the same seat opened elsewhere: the newest wins
        await rooms.close(seat.socket, {"type": "closed", "reason": "Du bist in einem anderen Fenster dabei."})
        seat.socket = socket
        if seat is lobby.host:
            lobby.host_gone = None
        elif player := lobby.game.player(seat.id):
            player.connected = True
        await broadcast(lobby)
        await rooms.serve(socket, lambda msg: _handle(lobby, seat, msg))
    except (WebSocketDisconnect, asyncio.TimeoutError, ValueError):
        pass
    finally:
        if seat is not None and seat.socket is socket:
            seat.socket = None
            seat.camera = seat.viewing = False
            _sync_cameras(lobby, seat)
            if seat is lobby.host:
                lobby.host_gone = time.monotonic()
            elif player := lobby.game.player(seat.id):
                player.connected = False
            passed = lobby.game.disconnected(seat.id)
            if lobby.id in lobbies:
                _sync_timer(lobby)
                await broadcast(lobby, {"event": "gone", "player": seat.id})
                if passed:
                    await notify(lobby, {"event": "release", "player": seat.id, "reason": "gone"})
