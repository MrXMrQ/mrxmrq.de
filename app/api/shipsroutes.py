"""Pixel-Ships routes: lobbies for two and the game over a WebSocket (see docs/games.md#pixel-ships).

The server is the referee: it keeps both fleets, checks every action of the seat to move,
resolves shots and abilities and pays the energy (shipsgame.py, shipsrules.py); a result is
stored once (shipsdb.finish). Like Pixel-Pasch everything is `async` on the event loop, so two
messages never change a game at the same time; every action also names the version of the game
it was made on, so a repeated or outdated one is refused.

- **Lobby**: an account opens it, chooses the mode (classic, or tactics with commanders) and
  shares the code (or lists it publicly); one other player joins (account, or guest with a
  name). Each places the fleet in the browser and picks a commander; the guest sends both with
  "Bereit", the host with "Start". Fleets and commanders stay on the server: the other seat only
  learns that the guest is ready. Who begins is drawn.
- **Game**: each seat gets its own view (shipsgame.Game.view), never the opponent's fleet.

Running games live in `games` and in the database (stored after every action), so they continue
after a restart of the api. Lobbies live in memory only. Seats authenticate with the session
cookie (accounts) or a seat token (guests, kept in the browser's local storage; only its HMAC
is stored).
"""

import asyncio
import logging
import random
from dataclasses import dataclass, field

from fastapi import APIRouter, Request, WebSocket, WebSocketDisconnect
from pydantic import BaseModel, Field, StrictBool

import gamify
import rooms
import security
import shipsdb
from daily import now_ms
from errors import ApiError
from limits import Limiter
from shipsgame import Game, Player
from shipsrules import CHARACTERS, MODES, fleet_layout, parse_fleet
from web import client_ip, current_session, too_many

log = logging.getLogger("uvicorn.error")

router = APIRouter(prefix="/api/ships")

MIN = 60_000
LOBBY_MAX = 50
LOBBY_IDLE_MS = 30 * MIN
SEAT_GRACE_MS = 2 * MIN  # host of a lobby gone this long: lobby closed; the guest: seat freed
KEEP_FINISHED_MS = 30 * MIN  # finished games stay in memory for their players (result, next round)
TICK_SECONDS = 0.25
SWEEP_MS = 10_000
PURGE_MS = 3600 * 1000
TOKEN_HEADER = "x-ships-token"
MAX_PLAYERS = 2

MINUTE = 60
limits = {
    "create_ip": Limiter(20, 60 * MINUTE),
    "join_ip": Limiter(40, 15 * MINUTE),
}


@dataclass
class Lobby:
    """A game before its start: the host and at most one guest (Player objects with their fleet
    and commander, which become the game's seats with their connections)."""

    id: str
    host: Player
    mode: str
    public: bool
    last_ms: int
    guest: Player | None = None
    # coins each seat puts in (gamify.STAKES); then guests can't take part. With gamify.CUSTOM
    # every account enters its own amount: user_id -> coins
    stake: int = 0
    pledges: dict[int, int] = field(default_factory=dict)

    @property
    def seats(self) -> list[Player]:
        return [self.host] if self.guest is None else [self.host, self.guest]

    @property
    def full(self) -> bool:
        return self.guest is not None

    @property
    def startable(self) -> bool:
        return self.guest is not None and self.guest.ready and self.guest.connected


lobbies: dict[str, Lobby] = {}
games: dict[str, Game] = {}
_last = {"sweep": 0, "purge": 0}


# ---------- helpers ----------


def _new_id(length: int = 6) -> str:
    while True:
        gid = rooms.code(lobbies.keys() | games.keys(), length)
        if not shipsdb.game(gid):
            return gid


def _session_id(conn) -> int | None:
    session = current_session(conn)
    return session["id"] if session else None


def _hit(request: Request, limit: str) -> None:
    ip = client_ip(request)
    if wait := limits[limit].blocked(ip):
        raise too_many(wait)
    limits[limit].hit(ip)


def _setup(seat: Player, mode: str, msg: dict) -> None:
    """Takes the fleet and (tactics) the commander a seat sent; ApiError if they aren't valid."""
    fleet = parse_fleet(msg.get("fleet"))
    character = msg.get("character")
    if mode == "tactics" and character not in CHARACTERS:
        raise ApiError(400, "Wähle einen Kommandanten.")
    seat.fleet = fleet
    seat.character = character if mode == "tactics" else None


# ---------- lobbies ----------


def _lobby_view(lobby: Lobby, seat: Player) -> dict:
    return {
        "type": "lobby",
        "id": lobby.id,
        "you": lobby.seats.index(seat),
        "public": lobby.public,
        "mode": lobby.mode,
        "max": MAX_PLAYERS,
        # only whether the guest is ready: fleets and commanders stay secret until the start
        "players": [
            {"name": p.name, "guest": p.guest, "connected": p.connected, "ready": p.ready, "host": p is lobby.host,
             "pledge": lobby.pledges.get(p.user_id, 0) if p.user_id is not None else 0}
            for p in lobby.seats
        ],
        # the own fleet and commander as last sent (after a reload)
        "setup": {"fleet": fleet_layout(seat.fleet), "character": seat.character} if seat.fleet else None,
        "startable": lobby.startable,
        "stake": lobby.stake,
        "stakes": list(gamify.STAKES),
    }


async def _broadcast_lobby(lobby: Lobby) -> None:
    for seat in lobby.seats:
        await rooms.send(seat.socket, _lobby_view(lobby, seat))


async def _close_lobby(lobby: Lobby, reason: str) -> None:
    lobbies.pop(lobby.id, None)
    for seat in lobby.seats:
        if seat.socket is not None:
            await rooms.close(seat.socket, {"type": "closed", "reason": reason})
            seat.socket = None


async def _lobby_message(lobby: Lobby, seat: Player, msg: dict) -> None:
    kind = msg.get("type")
    host = seat is lobby.host
    lobby.last_ms = now_ms()
    if kind == "ready" and not host:
        if msg.get("ready"):
            _setup(seat, lobby.mode, msg)
        seat.ready = bool(msg.get("ready"))
    elif kind == "leave" and not host:
        lobby.guest = None
        await rooms.close(seat.socket, {"type": "closed", "reason": "Du hast die Lobby verlassen."})
        seat.socket = None
    elif kind == "mode" and host:
        mode = msg.get("mode")
        if mode not in MODES:
            raise ApiError(400, "Diesen Modus gibt es nicht.")
        if mode != lobby.mode and lobby.guest is not None:
            lobby.guest.ready = False  # the guest agreed to the other mode
        lobby.mode = mode
    elif kind == "public" and host:
        lobby.public = bool(msg.get("public"))
    elif kind == "stake" and host:
        stake = gamify.check_stake(msg.get("stake"))
        if stake and lobby.guest is not None and lobby.guest.guest:
            raise ApiError(409, "Um Coins spielen nur Konten. Dein Gegner ist ein Gast.")
        if stake != lobby.stake and lobby.guest is not None:
            lobby.guest.ready = False  # the guest agreed to the other stake
        lobby.stake = stake
    elif kind == "pledge":
        amount = gamify.check_pledge(lobby.stake, seat.user_id, msg.get("amount"))
        if lobby.pledges.get(seat.user_id, 0) != amount:
            lobby.pledges[seat.user_id] = amount
            if host and lobby.guest is not None:
                lobby.guest.ready = False  # the guest agreed to another pot
    elif kind == "kick" and host:
        if lobby.guest is None:
            raise ApiError(404, "Diesen Spieler gibt es nicht.")
        guest, lobby.guest = lobby.guest, None
        await rooms.close(guest.socket, {"type": "kicked"})
        guest.socket = None
    elif kind == "close" and host:
        await _close_lobby(lobby, "Der Host hat die Lobby geschlossen.")
        return
    elif kind == "start" and host:
        if not lobby.startable:
            raise ApiError(409, "Dein Gegner ist noch nicht bereit." if lobby.guest else "Warte auf deinen Gegner.")
        _setup(seat, lobby.mode, msg)
        await _start_lobby(lobby)
        return
    else:
        raise ApiError(400, "Das darfst du hier nicht.")
    await _broadcast_lobby(lobby)


async def _drop_gone(lobby: Lobby) -> bool:
    """Deleted accounts leave the lobby before a game with them fails; True if someone had to."""
    gone = rooms.gone_accounts(lobby.seats)
    if not gone:
        return False
    if any(seat is lobby.host for seat in gone):
        await _close_lobby(lobby, "Der Host hat sein Konto gelöscht.")
        return True
    guest, lobby.guest = lobby.guest, None
    await rooms.close(guest.socket, {"type": "closed", "reason": "Dein Konto gibt es nicht mehr."})
    await rooms.send(lobby.host.socket, {"type": "error", "error": "Dein Gegner hat sein Konto gelöscht."})
    await _broadcast_lobby(lobby)
    return True


async def _start_lobby(lobby: Lobby) -> None:
    if await _drop_gone(lobby):
        return
    now = now_ms()
    order = list(lobby.seats)
    random.SystemRandom().shuffle(order)  # who begins, by lot
    for p in order:
        p.ready = False
    game = Game(lobby.id, lobby.mode, order, now, host=order.index(lobby.host), stake=lobby.stake,
                pledges=[lobby.pledges.get(p.user_id, 0) if p.user_id is not None else 0 for p in order])
    shipsdb.insert_game(game)  # with a stake: ApiError if someone has too few coins, nothing started
    lobbies.pop(lobby.id, None)
    games[game.id] = game
    await broadcast(game)


# ---------- games ----------


async def broadcast(game: Game) -> None:
    now = now_ms()
    for seat, p in enumerate(game.players):
        await rooms.send(p.socket, {"type": "state", "game": game.view(seat, now)})


async def _changed(game: Game) -> None:
    """After an action or a time rule: store (the end exactly once) and tell both."""
    if game.status != "active":
        if not game.stored:
            shipsdb.finish(game)
        await broadcast(game)
        return
    shipsdb.save(game)
    await broadcast(game)


async def _game_message(game: Game, player: Player, msg: dict) -> None:
    kind = msg.get("type")
    seat = game.seat_of(player)
    now = now_ms()
    if game.tick(now):
        await _changed(game)
        if game.status != "active":
            raise ApiError(409, "Das Spiel ist vorbei.")
    if kind == "rematch":
        await _rematch(game, seat)
        return
    if kind == "fire":
        game.fire(seat, msg.get("cell"), msg.get("v"), now)
    elif kind == "ability":
        game.use(seat, msg.get("ability"), msg.get("target"), msg.get("v"), now)
    elif kind == "leave":
        game.forfeit(seat, "left", now)
    else:
        raise ApiError(400, "Das darfst du hier nicht.")
    await _changed(game)


async def _rematch(game: Game, seat: int) -> None:
    """The host opens the lobby of the next round with the opponent, if they stayed (their seat
    token stays valid); the other one follows the link. Fleets are placed anew."""
    if game.status == "active":
        raise ApiError(409, "Eine neue Runde gibt es nach dem Spiel.")
    if seat != game.host:
        raise ApiError(403, "Die neue Runde startet der Host.")
    if game.rematch is None or game.rematch not in lobbies:
        now = now_ms()
        host, other = game.players[game.host], game.players[1 - game.host]
        for old in [l for l in lobbies.values() if l.host.user_id == host.user_id]:
            await _close_lobby(old, "Der Host hat eine neue Lobby eröffnet.")
        lobby = Lobby(_new_id(), Player(host.user_id, host.name, host.token_hash, gone_ms=now), game.mode, False, now, stake=game.stake,
                      pledges={p.user_id: a for p, a in zip(game.players, game.pledges) if p.user_id is not None and a})
        if other.out != "left":
            lobby.guest = Player(other.user_id, other.name, other.token_hash, gone_ms=now)
        lobbies[lobby.id] = lobby
        game.rematch = lobby.id
    await broadcast(game)
    for p in game.players:
        if p.out != "left":  # only those who have a seat in the new lobby
            await rooms.send(p.socket, {"type": "rematch", "game": game.rematch})


@router.websocket("/ws/game/{gid}")
async def game_socket(socket: WebSocket, gid: str):
    if not rooms.origin_ok(socket):
        await socket.close(code=1008)
        return
    await socket.accept()
    seat: Player | None = None
    try:
        hello = await rooms.hello(socket)
        token, user_id = str(hello.get("token") or ""), _session_id(socket)
        lobby, game = lobbies.get(gid), games.get(gid)
        if lobby:
            seat = rooms.find_seat(lobby.seats, token, user_id)
        elif game:
            seat = rooms.find_seat(game.players, token, user_id)
        if seat is None:
            if not lobby and not game and shipsdb.game(gid):
                await rooms.close(socket, {"type": "closed", "finished": True, "reason": "Das Spiel ist vorbei."})
            else:
                await rooms.close(socket, {"type": "closed", "reason": "Dieses Spiel gibt es nicht (mehr) oder du bist nicht dabei."})
            return
        # the same seat opened elsewhere: the newest wins
        await rooms.close(seat.socket, {"type": "closed", "reason": "Du bist in einem anderen Fenster dabei."})
        seat.socket, seat.gone_ms = socket, None
        if lobby:
            await _broadcast_lobby(lobby)
        else:
            await broadcast(game)

        async def handle(msg: dict) -> None:
            if msg.get("type") == "ping":
                await rooms.send(socket, {"type": "pong"})
            elif gid in lobbies:
                await _lobby_message(lobbies[gid], seat, msg)
            elif gid in games:
                await _game_message(games[gid], seat, msg)
            else:
                raise ApiError(409, "Dieses Spiel gibt es nicht mehr.")

        await rooms.serve(socket, handle)
    except (WebSocketDisconnect, asyncio.TimeoutError, ValueError):
        pass
    finally:
        if seat is not None and seat.socket is socket:
            seat.socket, seat.gone_ms = None, now_ms()
            if gid in lobbies:
                await _broadcast_lobby(lobbies[gid])
            elif gid in games:
                await broadcast(games[gid])


@router.get("/games/{gid}")
async def get_game(gid: str, request: Request):
    """A finished game for its two players: both seas, as the end screen shows them."""
    row = shipsdb.game(gid)
    if not row:
        raise ApiError(404, "Dieses Spiel gibt es nicht.")
    game = games.get(gid) or shipsdb.load(row, now_ms())
    seat = rooms.find_seat(game.players, request.headers.get(TOKEN_HEADER, ""), _session_id(request))
    if seat is None:
        raise ApiError(403, "Dieses Spiel ist privat.")
    if game.status == "active":
        raise ApiError(409, "Das Spiel läuft noch.")
    return {"game": game.view(game.seat_of(seat), now_ms())}


# ---------- lobby HTTP ----------


class LobbyBody(BaseModel):
    mode: str = Field(default="tactics", max_length=16)
    public: StrictBool = False
    stake: int = 0


class JoinBody(BaseModel):
    name: str | None = Field(default=None, max_length=32)


@router.post("/lobbies")
async def create_lobby(body: LobbyBody, request: Request):
    session = current_session(request)
    if not session:
        raise ApiError(401, "Zum Erstellen brauchst du ein Konto. Mitspielen geht auch als Gast.")
    if body.mode not in MODES:
        raise ApiError(400, "Diesen Modus gibt es nicht.")
    gamify.check_stake(body.stake)
    _hit(request, "create_ip")
    # one open lobby per account: a new one replaces the old
    for old in [l for l in lobbies.values() if l.host.user_id == session["id"]]:
        await _close_lobby(old, "Der Host hat eine neue Lobby eröffnet.")
    if len(lobbies) >= LOBBY_MAX:
        raise ApiError(503, "Gerade sind zu viele Lobbys offen. Bitte versuch es später nochmal.")
    token, now = security.new_token(), now_ms()
    host = Player(session["id"], session["name"], security.hash_secret(token), gone_ms=now)
    lobby = Lobby(_new_id(), host, body.mode, body.public, now, stake=body.stake)
    lobbies[lobby.id] = lobby
    return {"id": lobby.id, "token": token}


@router.get("/lobbies")
async def list_lobbies():
    """Public lobbies that wait for an opponent: the host and the mode (no other names)."""
    open_ = [
        {"id": l.id, "status": "full" if l.full else "open", "host": l.host.name, "mode": l.mode, "stake": l.stake}
        for l in lobbies.values() if l.public
    ]
    return {"lobbies": sorted(open_, key=lambda l: (l["status"] == "full", l["host"].lower()))}


@router.get("/lobbies/{gid}")
async def get_lobby(gid: str):
    """What an invitation link shows before joining."""
    lobby = lobbies.get(gid)
    if lobby:
        return {"id": lobby.id, "status": "full" if lobby.full else "open", "host": lobby.host.name, "mode": lobby.mode,
                "stake": lobby.stake}
    if gid in games or shipsdb.game(gid):
        return {"id": gid, "status": "started"}
    raise ApiError(404, "Diese Lobby gibt es nicht (mehr).")


@router.post("/lobbies/{gid}/join")
async def join_lobby(gid: str, body: JoinBody, request: Request):
    lobby = lobbies.get(gid)
    if not lobby:
        if gid in games:
            raise ApiError(409, "Das Spiel läuft schon.")
        raise ApiError(404, "Diese Lobby gibt es nicht (mehr).")
    _hit(request, "join_ip")
    session = current_session(request)
    if session and session["id"] == lobby.host.user_id:
        raise ApiError(409, "Das ist deine eigene Lobby.")
    again = lobby.guest is not None and session is not None and lobby.guest.user_id == session["id"]
    if lobby.full and not again:
        raise ApiError(409, "Die Lobby ist schon voll.")
    if lobby.stake and not session:
        raise ApiError(401, "In dieser Lobby wird um Coins gespielt: dafür brauchst du ein Konto.")
    if session:
        user_id, name = session["id"], session["name"]
    else:
        user_id, name = None, rooms.guest_name(body.name)
    if name.casefold() == lobby.host.name.casefold():
        raise ApiError(409, "Diesen Namen hat in der Lobby schon jemand.", field="name")
    token = security.new_token()
    seat = Player(user_id, name, security.hash_secret(token), gone_ms=now_ms())
    if again:  # the same account again (another device): the old window goes
        await rooms.close(lobby.guest.socket, {"type": "closed", "reason": "Du bist in einem anderen Fenster dabei."})
    lobby.guest = seat
    lobby.last_ms = now_ms()
    await _broadcast_lobby(lobby)
    return {"token": token}


# ---------- overview and leaderboard ----------


@router.get("/me")
async def overview(request: Request):
    session = current_session(request)
    me = None
    if session:
        uid = session["id"]
        active = [
            {"id": g.id, "mode": g.mode, "opponent": next((p.name for p in g.players if p.user_id != uid), "?")}
            for g in games.values() if g.status == "active" and any(p.user_id == uid for p in g.players)
        ]
        lobby = next((l.id for l in lobbies.values() if l.host.user_id == uid), None)
        me = {"name": session["name"], **shipsdb.stats(uid), "recent": shipsdb.recent(uid), "active": active, "lobby": lobby}
    return {
        "playing": sum(1 for g in games.values() if g.status == "active"),
        "lobbies": sum(1 for l in lobbies.values() if l.public),
        "me": me,
    }


@router.get("/leaderboard")
async def leaderboard():
    return {"players": [dict(r) for r in shipsdb.leaderboard()]}


# ---------- time, restart, housekeeping ----------


def restore() -> None:
    """Running games from the database (at start): both count as disconnected from now on and
    the running turn starts anew."""
    now = now_ms()
    for row in shipsdb.active_games():
        if row["id"] not in games:
            games[row["id"]] = shipsdb.load(row, now)
    log.info("ships: %d running games restored", len(games))


async def tick(now: int | None = None) -> None:
    now = now_ms() if now is None else now
    for game in list(games.values()):
        if game.tick(now):
            await _changed(game)
    if now - _last["sweep"] >= SWEEP_MS:
        _last["sweep"] = now
        await sweep(now)
    if now - _last["purge"] >= PURGE_MS:
        _last["purge"] = now
        shipsdb.purge(now)


async def sweep(now: int) -> None:
    """Lobbies without action or whose host is gone close; a guest gone too long frees the seat;
    finished games leave memory after a while."""
    for lobby in list(lobbies.values()):
        if now - lobby.last_ms > LOBBY_IDLE_MS:
            await _close_lobby(lobby, "Die Lobby war zu lange ohne Aktion.")
        elif lobby.host.gone_ms is not None and now - lobby.host.gone_ms > SEAT_GRACE_MS:
            await _close_lobby(lobby, "Der Host ist gegangen.")
        elif lobby.guest is not None and lobby.guest.gone_ms is not None and now - lobby.guest.gone_ms > SEAT_GRACE_MS:
            lobby.guest = None
            await _broadcast_lobby(lobby)
    for game in list(games.values()):
        if game.status != "active" and now - (game.finished_ms or now) > KEEP_FINISHED_MS:
            games.pop(game.id, None)
            for p in game.players:
                await rooms.close(p.socket, {"type": "closed", "finished": True, "reason": "Das Spiel ist vorbei."})


async def ticker() -> None:
    while True:
        await asyncio.sleep(TICK_SECONDS)
        try:
            await tick()
        except Exception as err:
            log.error("ships ticker: %s", type(err).__name__)
