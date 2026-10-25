"""Pixel-Quiz routes: lobbies over HTTP, the game over a WebSocket (see docs/games.md).

Lobbies live in memory only: a party game, nothing is kept. Everything here is `async`, so the
state is only ever touched from the event loop (HTTP and WebSocket never race).

Every seat (the host and each player) has a token, given when the lobby is created or joined
and sent as the first WebSocket message; only its HMAC is kept. The host needs an account,
players may be guests with a name. Camera pictures don't pass through here: the WebSocket only
relays the WebRTC handshake ("signal") between two seats.
"""

import asyncio
import json
import logging
import re
import secrets
import time
from dataclasses import dataclass, field
from urllib.parse import urlsplit

from fastapi import APIRouter, Request, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

import quizboard
import security
from errors import ApiError
from limits import Limiter
from quizgame import Game, Player
from web import client_ip, current_session, too_many

log = logging.getLogger("uvicorn.error")

router = APIRouter(prefix="/api/quiz")

LOBBY_MAX = 20
PLAYERS = (2, 6)
HOST_GRACE = 120  # seconds the host may be gone before the lobby closes
IDLE = 30 * 60
AFTER_END = 10 * 60
MESSAGE_MAX = 32 * 1024
MESSAGES_PER_SECOND = 30
TOKEN_HEADER = "x-quiz-token"
NAME = re.compile(r"[A-Za-z0-9ÄÖÜäöüß_ .-]{2,16}")
_CODE = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"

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
    socket: WebSocket | None = None
    # message budget for the rate limit
    window: float = 0.0
    count: int = 0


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


lobbies: dict[str, Lobby] = {}


# ---------- helpers ----------


def _code() -> str:
    while True:
        code = "".join(secrets.choice(_CODE) for _ in range(6))
        if code not in lobbies:
            return code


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
            "hostSeat": {"id": "host", "name": lobby.host.name, "camera": lobby.host.camera, "connected": lobby.host.socket is not None},
        },
        "game": lobby.game.view(host, _media(lobby)),
    }


async def _send(socket: WebSocket | None, message: dict) -> None:
    if socket is None:
        return
    try:
        await socket.send_text(json.dumps(message, separators=(",", ":")))
    except Exception:  # closed in the meantime; the receive loop cleans up
        pass


async def broadcast(lobby: Lobby, event: dict | None = None) -> None:
    """The new state to every seat (each sees its own view), then the event (for sounds)."""
    for seat in (lobby.host, *lobby.seats.values()):
        await _send(seat.socket, _state(lobby, seat))
        if event:
            await _send(seat.socket, {"type": "event", **event})


async def close_lobby(lobby: Lobby, reason: str) -> None:
    lobbies.pop(lobby.id, None)
    quizboard.remove(lobby.id)
    for seat in (lobby.host, *lobby.seats.values()):
        if seat.socket is not None:
            await _send(seat.socket, {"type": "closed", "reason": reason})
            try:
                await seat.socket.close()
            except Exception:
                pass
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
        id=_code(),
        name=name,
        user_id=session["id"],
        host=Seat("host", security.hash_secret(token), session["name"], guest=False),
        password_hash=security.hash_secret(password) if password else None,
        max_players=body.maxPlayers,
        board_label=board["name"],
        game=Game(board),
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
    lobby.game = Game(board)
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
        name, guest = re.sub(r"\s+", " ", body.name or "").strip(), True
        if not NAME.fullmatch(name):
            raise ApiError(400, "Der Name braucht 2 bis 16 Zeichen: Buchstaben, Ziffern, Leerzeichen, _ . -", field="name")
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

HOST_ACTIONS = {"start", "pick", "reveal", "hint", "release", "judge", "close", "next-round", "end", "kick"}


async def _host_action(lobby: Lobby, msg: dict) -> dict | None:
    """Runs a host action; returns the event the others should hear."""
    game = lobby.game
    action = msg.get("action")
    if action == "start":
        game.start()
        return {"event": "start"}
    if action == "pick":
        game.pick(msg.get("cat"), msg.get("q"))
        return {"event": "open"}
    if action == "reveal":
        game.reveal()
        return {"event": "reveal"}
    if action == "hint":
        game.hint()
        return {"event": "hint"}
    if action == "release":
        game.release()
        return {"event": "release"}
    if action == "judge":
        if not isinstance(msg.get("correct"), bool):
            raise ApiError(400, "Richtig oder falsch?")
        return {"event": "judge", **game.judge(msg["correct"])}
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
    if action == "kick":
        seat = lobby.seats.pop(str(msg.get("player")), None)
        if not seat:
            raise ApiError(404, "Diesen Spieler gibt es nicht.")
        game.remove(seat.id)
        await _send(seat.socket, {"type": "kicked"})
        if seat.socket is not None:
            try:
                await seat.socket.close()
            except Exception:
                pass
        return {"event": "leave", "player": seat.id}
    raise ApiError(400, "Unbekannte Aktion.")


async def _handle(lobby: Lobby, seat: Seat, msg: dict) -> None:
    kind = msg.get("type")
    host = seat is lobby.host
    if kind == "ping":
        await _send(seat.socket, {"type": "pong"})
        return
    if kind == "signal":
        # WebRTC handshake for the cameras: passed on to exactly one other seat
        target = lobby.host if msg.get("to") == "host" else lobby.seats.get(str(msg.get("to")))
        if target is not None and target is not seat and isinstance(msg.get("data"), dict):
            await _send(target.socket, {"type": "signal", "from": seat.id, "data": msg["data"]})
        return
    if kind == "camera":
        seat.camera = bool(msg.get("on"))
        player = lobby.game.player(seat.id)
        if player:
            player.camera = seat.camera
        await broadcast(lobby)
        return
    lobby.last_action = time.monotonic()
    if kind == "buzz" and not host:
        if lobby.game.buzz(seat.id):
            await broadcast(lobby, {"event": "buzz", "player": seat.id})
        return
    if kind == "leave" and not host:
        lobby.seats.pop(seat.id, None)
        lobby.game.remove(seat.id)
        await broadcast(lobby, {"event": "leave", "player": seat.id})
        return
    if kind == "action" and host and msg.get("action") in HOST_ACTIONS:
        event = await _host_action(lobby, msg)
        await broadcast(lobby, event)
        return
    raise ApiError(400, "Das darfst du hier nicht.")


def _origin_ok(socket: WebSocket) -> bool:
    origin = socket.headers.get("origin")
    return not origin or urlsplit(origin).netloc == socket.headers.get("host")


@router.websocket("/ws/{lobby_id}")
async def play(socket: WebSocket, lobby_id: str):
    # browsers don't apply CORS to WebSockets: refuse other sites (the token is needed anyway)
    if not _origin_ok(socket):
        await socket.close(code=1008)
        return
    await socket.accept()
    lobby = lobbies.get(lobby_id)
    seat = None
    try:
        hello = json.loads(await asyncio.wait_for(socket.receive_text(), timeout=10))
        if lobby and isinstance(hello, dict):
            seat = _seat_by_token(lobby, str(hello.get("token", "")))
        if seat is None:
            await _send(socket, {"type": "closed", "reason": "Diese Lobby gibt es nicht (mehr) oder du bist nicht dabei."})
            await socket.close(code=1008)
            return
        if seat.socket is not None:  # the same seat opened elsewhere: the newest wins
            await _send(seat.socket, {"type": "closed", "reason": "Du bist in einem anderen Fenster dabei."})
            try:
                await seat.socket.close()
            except Exception:
                pass
        seat.socket = socket
        if seat is lobby.host:
            lobby.host_gone = None
        elif player := lobby.game.player(seat.id):
            player.connected = True
        await broadcast(lobby)

        while True:
            text = await socket.receive_text()
            now = time.monotonic()
            if now - seat.window > 1:
                seat.window, seat.count = now, 0
            seat.count += 1
            if seat.count > MESSAGES_PER_SECOND or len(text) > MESSAGE_MAX:
                continue
            try:
                msg = json.loads(text)
                if not isinstance(msg, dict):
                    raise ApiError(400, "Ungültige Nachricht.")
                await _handle(lobby, seat, msg)
            except ApiError as err:
                await _send(socket, {"type": "error", "error": err.message})
            except ValueError:
                await _send(socket, {"type": "error", "error": "Ungültige Nachricht."})
    except (WebSocketDisconnect, asyncio.TimeoutError, ValueError):
        pass
    finally:
        if seat is not None and seat.socket is socket:
            seat.socket = None
            seat.camera = False
            if seat is lobby.host:
                lobby.host_gone = time.monotonic()
            elif player := lobby.game.player(seat.id):
                player.connected = False
                player.camera = False
            if lobby.id in lobbies:
                await broadcast(lobby, {"event": "gone", "player": seat.id})
