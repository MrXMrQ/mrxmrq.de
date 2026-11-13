"""Pixel-Pasch routes: lobbies for up to four, the game over a WebSocket, and knockout tournaments
(see docs/games.md#pixel-pasch).

The server is the referee: it rolls the dice, checks every action of the seat to move and
computes all points (paschgame.py, paschrules.py); a result is stored once
(paschdb.finish). Like chess and the Pixel-Quiz everything is `async` on the event loop, so two
messages never change a game at the same time; every roll and entry also names the version of
the game it was made on, so a repeated or outdated one is refused.

- **Lobby**: an account opens it and shares the code (or lists it publicly); up to three others
  join (accounts, or guests with a name), say ready, the host starts. The turn order is drawn.
- **Tournament**: accounts only, 2 to 4 entrants, 1 v 1 knockout (knockout.py); state over
  /ws/tournament/<id>, actions over HTTP. A tied game is decided by a Stechen.

Running games live in `games` and in the database (stored after every action), so they continue
after a restart of the api. Lobbies live in memory only. Seats authenticate with the session
cookie (accounts) or a seat token (guests, kept in the browser's local storage; only its HMAC
is stored).
"""

import asyncio
import json
import logging
import random
import re
import secrets
from dataclasses import dataclass, field

from fastapi import APIRouter, Request, WebSocket, WebSocketDisconnect
from pydantic import BaseModel, Field, StrictBool

import db
import paschdb
import knockout
import gamify
from paschrules import is_five_kind
import rooms
import security
from daily import now_ms
from errors import ApiError
from paschgame import MAX_PLAYERS, Game, Player
from limits import Limiter
from web import client_ip, current_session, too_many

log = logging.getLogger("uvicorn.error")

router = APIRouter(prefix="/api/pasch")

MIN = 60_000
LOBBY_MAX = 50
LOBBY_IDLE_MS = 30 * MIN
SEAT_GRACE_MS = 2 * MIN  # host of a lobby gone this long: lobby closed; a guest: seat freed
KEEP_FINISHED_MS = 30 * MIN  # finished games stay in memory for their players (result, next round)
TICK_SECONDS = 0.25
SWEEP_MS = 10_000
PURGE_MS = 3600 * 1000
TOKEN_HEADER = "x-pasch-token"
TOURNAMENT_NAME = re.compile(r"[^\x00-\x1f]{2,40}")

MINUTE = 60
limits = {
    "create_ip": Limiter(20, 60 * MINUTE),
    "join_ip": Limiter(40, 15 * MINUTE),
}


@dataclass
class Lobby:
    """A game before its start: the host and up to three guests (Player objects, which become
    the game's seats with their connections)."""

    id: str
    host: Player
    public: bool
    last_ms: int
    guests: list[Player] = field(default_factory=list)
    # coins each seat puts in (gamify.STAKES); then guests can't take part. With gamify.CUSTOM
    # every account enters its own amount: user_id -> coins
    stake: int = 0
    pledges: dict[int, int] = field(default_factory=dict)

    @property
    def seats(self) -> list[Player]:
        return [self.host, *self.guests]

    @property
    def full(self) -> bool:
        return len(self.seats) >= MAX_PLAYERS

    @property
    def startable(self) -> bool:
        return all(g.ready and g.connected for g in self.guests)


lobbies: dict[str, Lobby] = {}
games: dict[str, Game] = {}
# tournament id -> its open sockets and their account (None: a visitor without account)
watchers: dict[str, dict[WebSocket, int | None]] = {}
_last = {"sweep": 0, "purge": 0}


# ---------- helpers ----------


def _new_id(length: int = 6) -> str:
    while True:
        gid = rooms.code(lobbies.keys() | games.keys(), length)
        if not paschdb.game(gid) and not paschdb.tournament(gid):
            return gid


def _session_id(conn) -> int | None:
    session = current_session(conn)
    return session["id"] if session else None


def _require_account(request: Request, message: str):
    session = current_session(request)
    if not session:
        raise ApiError(401, message)
    return session


def _hit(request: Request, limit: str) -> None:
    ip = client_ip(request)
    if wait := limits[limit].blocked(ip):
        raise too_many(wait)
    limits[limit].hit(ip)


def _playing_now(user_id: int) -> Game | None:
    """A running game the account sits at right now (connected), e.g. before a tournament starts:
    its turn limit would run while they play elsewhere. Games everyone left don't count."""
    for game in games.values():
        if game.status == "active" and any(p.user_id == user_id and p.playing and p.connected for p in game.players):
            return game
    return None


# ---------- lobbies ----------


def _lobby_view(lobby: Lobby, seat: Player) -> dict:
    return {
        "type": "lobby",
        "id": lobby.id,
        "you": lobby.seats.index(seat),
        "public": lobby.public,
        "max": MAX_PLAYERS,
        "players": [
            {"name": p.name, "guest": p.guest, "connected": p.connected, "ready": p.ready or p is lobby.host, "host": p is lobby.host,
             "pledge": lobby.pledges.get(p.user_id, 0) if p.user_id is not None else 0}
            for p in lobby.seats
        ],
        "startable": lobby.startable,
        "stake": lobby.stake,
        "stakes": list(gamify.STAKES),
    }


async def _broadcast_lobby(lobby: Lobby) -> None:
    for seat in lobby.seats:
        await rooms.send(seat.socket, _lobby_view(lobby, seat))


async def _close_lobby(lobby: Lobby, reason: str, host_reason: str | None = None) -> None:
    """Removes the lobby; every seat hears why (`gone`: it no longer exists, the seat is void)."""
    lobbies.pop(lobby.id, None)
    for seat in lobby.seats:
        if seat.socket is not None:
            text = host_reason if host_reason and seat is lobby.host else reason
            await rooms.close(seat.socket, {"type": "closed", "gone": True, "reason": text})
            seat.socket = None


async def _lobby_message(lobby: Lobby, seat: Player, msg: dict) -> None:
    kind = msg.get("type")
    host = seat is lobby.host
    lobby.last_ms = now_ms()
    if kind == "ready" and not host:
        seat.ready = bool(msg.get("ready"))
    elif kind == "leave" and not host:
        lobby.guests.remove(seat)
        await rooms.close(seat.socket, {"type": "closed", "reason": "Du hast die Lobby verlassen."})
        seat.socket = None
    elif kind == "public" and host:
        lobby.public = bool(msg.get("public"))
    elif kind == "stake" and host:
        stake = gamify.check_stake(msg.get("stake"))
        if stake and any(g.guest for g in lobby.guests):
            raise ApiError(409, "Um Coins spielen nur Konten. In der Lobby sitzt ein Gast.")
        if stake != lobby.stake:
            lobby.stake = stake
            for g in lobby.guests:  # they agreed to the other stake
                g.ready = False
    elif kind == "pledge":
        amount = gamify.check_pledge(lobby.stake, seat.user_id, msg.get("amount"))
        if lobby.pledges.get(seat.user_id, 0) != amount:
            lobby.pledges[seat.user_id] = amount
            for g in lobby.guests:  # the others agreed to another pot
                if g is not seat:
                    g.ready = False
    elif kind == "kick" and host:
        name = str(msg.get("name", "")).casefold()
        guest = next((g for g in lobby.guests if g.name.casefold() == name), None)
        if guest is None:
            raise ApiError(404, "Diesen Spieler gibt es nicht.")
        lobby.guests.remove(guest)
        await rooms.close(guest.socket, {"type": "kicked"})
        guest.socket = None
    elif kind == "close" and host:
        await _close_lobby(lobby, "Der Host hat die Lobby geschlossen.", "Du hast die Lobby geschlossen.")
        return
    elif kind == "start" and host:
        if not lobby.startable:
            raise ApiError(409, "Noch sind nicht alle bereit.")
        if lobby.stake and not lobby.guests:
            raise ApiError(409, "Um Coins geht es erst zu zweit.")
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
    for seat in gone:
        lobby.guests.remove(seat)
        await rooms.close(seat.socket, {"type": "closed", "reason": "Dein Konto gibt es nicht mehr."})
    await rooms.send(lobby.host.socket, {"type": "error", "error": "Ein Mitspieler hat sein Konto gelöscht."})
    await _broadcast_lobby(lobby)
    return True


async def _start_lobby(lobby: Lobby) -> None:
    if await _drop_gone(lobby):
        return
    now = now_ms()
    order = list(lobby.seats)
    random.SystemRandom().shuffle(order)  # the turn order by lot
    for p in order:
        p.ready = False
    game = Game(lobby.id, "casual", order, now, host=order.index(lobby.host), stake=lobby.stake,
                pledges=[lobby.pledges.get(p.user_id, 0) if p.user_id is not None else 0 for p in order])
    paschdb.insert_game(game)  # with a stake: ApiError if someone has too few coins, nothing started
    lobbies.pop(lobby.id, None)
    games[game.id] = game
    await broadcast(game)


# ---------- games ----------


async def broadcast(game: Game) -> None:
    now = now_ms()
    for seat, p in enumerate(game.players):
        await rooms.send(p.socket, {"type": "state", "game": game.view(seat, now)})
    if game.watchers:
        view = {"type": "state", "game": game.view(None, now)}
        for socket in list(game.watchers):
            await rooms.send(socket, view)


async def _changed(game: Game, save: bool = True) -> None:
    """After an action or a time rule: store (the end exactly once), tell everyone, move the
    tournament on."""
    if game.status != "active":
        if game.stored:
            await broadcast(game)
            return
        stored = paschdb.finish(game)
        await broadcast(game)
        if stored and game.tournament:
            await _advance(game)
        return
    if save:
        paschdb.save(game)
    await broadcast(game)


async def _game_message(game: Game, player: Player | None, msg: dict) -> None:
    kind = msg.get("type")
    seat = game.seat_of(player) if player is not None else None
    now = now_ms()
    if game.tick(now):
        await _changed(game)
        if game.status != "active":
            raise ApiError(409, "Das Spiel ist vorbei.")
    if kind == "rematch":
        await _rematch(game, seat)
        return
    if seat is None:
        raise ApiError(403, "Du schaust nur zu.")
    if kind == "roll":
        game.roll(seat, msg.get("held"), msg.get("v"), now)
        if is_five_kind(game.dice):  # a Pixel-Pasch pays at once (gamify.pasch_rolled)
            gamify.pasch_rolled(game.players[seat].user_id, game.id, game.version, now)
    elif kind == "hold":
        game.hold(seat, msg.get("held"))
        await broadcast(game)  # nothing to store: the roll names the held dice again
        return
    elif kind == "score":
        game.score(seat, msg.get("box"), msg.get("v"), now)
    elif kind == "tiebreak":
        game.tiebreak_roll(seat, msg.get("v"), now)
    elif kind == "leave":
        game.forfeit(seat, "left", now)
    elif kind == "remove":
        game.remove(seat, msg.get("seat"), now)
    else:
        raise ApiError(400, "Das darfst du hier nicht.")
    await _changed(game)


async def _rematch(game: Game, seat: int | None) -> None:
    """The host opens the lobby of the next round with everyone who stayed (their seat tokens
    stay valid); the others follow the link."""
    if game.mode != "casual" or game.status == "active":
        raise ApiError(409, "Eine neue Runde gibt es nach einem Spiel mit Freunden.")
    if seat is None or seat != game.host:
        raise ApiError(403, "Die neue Runde startet der Host.")
    if game.rematch is None or game.rematch not in lobbies:
        now = now_ms()
        host = game.players[game.host]
        for old in [l for l in lobbies.values() if l.host.user_id == host.user_id]:
            await _close_lobby(old, "Der Host hat eine neue Lobby eröffnet.")
        stay = [p for p in game.players if p.out not in ("left", "removed") and p is not host]
        lobby = Lobby(
            _new_id(), Player(host.user_id, host.name, host.token_hash, gone_ms=now), public=False, last_ms=now,
            guests=[Player(p.user_id, p.name, p.token_hash, gone_ms=now) for p in stay], stake=game.stake,
            pledges={p.user_id: a for p, a in zip(game.players, game.pledges) if p.user_id is not None and a},
        )
        lobbies[lobby.id] = lobby
        game.rematch = lobby.id
    await broadcast(game)
    for p in game.players:
        if p.out not in ("left", "removed"):  # only those who have a seat in the new lobby
            await rooms.send(p.socket, {"type": "rematch", "game": game.rematch})


def _may_watch(game: Game, user_id: int | None) -> bool:
    """Tournament games may be watched by the tournament's entrants."""
    if not game.tournament or user_id is None:
        return False
    return any(e["user_id"] == user_id for e in paschdb.entrants(game.tournament))


@router.websocket("/ws/game/{gid}")
async def game_socket(socket: WebSocket, gid: str):
    if not rooms.origin_ok(socket):
        await socket.close(code=1008)
        return
    await socket.accept()
    seat: Player | None = None
    watching: Game | None = None
    try:
        hello = await rooms.hello(socket)
        token, user_id = str(hello.get("token") or ""), _session_id(socket)
        lobby, game = lobbies.get(gid), games.get(gid)
        if lobby:
            seat = rooms.find_seat(lobby.seats, token, user_id)
        elif game:
            seat = rooms.find_seat(game.players, token, user_id)
            if seat is None and _may_watch(game, user_id):
                watching = game
        if seat is None and watching is None:
            if not lobby and not game and paschdb.game(gid):
                await rooms.close(socket, {"type": "closed", "finished": True, "reason": "Das Spiel ist vorbei."})
            else:
                await rooms.close(socket, {"type": "closed", "reason": "Dieses Spiel gibt es nicht (mehr) oder du bist nicht dabei."})
            return
        if watching is not None:
            watching.watchers.add(socket)
            await rooms.send(socket, {"type": "state", "game": watching.view(None, now_ms())})
        else:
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
            elif gid in lobbies and seat is not None:
                await _lobby_message(lobbies[gid], seat, msg)
            elif gid in games:
                await _game_message(games[gid], seat, msg)
            else:
                raise ApiError(409, "Dieses Spiel gibt es nicht mehr.")

        await rooms.serve(socket, handle)
    except (WebSocketDisconnect, asyncio.TimeoutError, ValueError):
        pass
    finally:
        if watching is not None:
            watching.watchers.discard(socket)
        if seat is not None and seat.socket is socket:
            seat.socket, seat.gone_ms = None, now_ms()
            if gid in lobbies:
                await _broadcast_lobby(lobbies[gid])
            elif gid in games:
                await broadcast(games[gid])


@router.get("/games/{gid}")
async def get_game(gid: str, request: Request):
    """A finished game for its players (and the tournament's entrants): sheets and places."""
    row = paschdb.game(gid)
    if not row:
        raise ApiError(404, "Dieses Spiel gibt es nicht.")
    game = games.get(gid) or paschdb.load(row, now_ms())
    seat = rooms.find_seat(game.players, request.headers.get(TOKEN_HEADER, ""), _session_id(request))
    if seat is None and not _may_watch(game, _session_id(request)):
        raise ApiError(403, "Dieses Spiel ist privat.")
    return {"game": game.view(game.seat_of(seat), now_ms())}


# ---------- lobby HTTP ----------


class LobbyBody(BaseModel):
    public: StrictBool = False
    stake: int = 0


class JoinBody(BaseModel):
    name: str | None = Field(default=None, max_length=32)


@router.post("/lobbies")
async def create_lobby(body: LobbyBody, request: Request):
    session = _require_account(request, "Zum Erstellen brauchst du ein Konto. Mitspielen geht auch als Gast.")
    gamify.check_stake(body.stake)
    _hit(request, "create_ip")
    # one open lobby per account: a new one replaces the old
    for old in [l for l in lobbies.values() if l.host.user_id == session["id"]]:
        await _close_lobby(old, "Der Host hat eine neue Lobby eröffnet.")
    if len(lobbies) >= LOBBY_MAX:
        raise ApiError(503, "Gerade sind zu viele Lobbys offen. Bitte versuch es später nochmal.")
    token, now = security.new_token(), now_ms()
    host = Player(session["id"], session["name"], security.hash_secret(token), gone_ms=now)
    lobby = Lobby(_new_id(), host, body.public, now, stake=body.stake)
    lobbies[lobby.id] = lobby
    return {"id": lobby.id, "token": token}


def _lobby_info(lobby: Lobby) -> dict:
    return {
        "id": lobby.id, "status": "full" if lobby.full else "open", "host": lobby.host.name,
        "players": [p.name for p in lobby.seats], "max": MAX_PLAYERS, "stake": lobby.stake,
    }


@router.get("/lobbies")
async def list_lobbies():
    """Public lobbies that wait for players: the host and how many sit there (no other names)."""
    open_ = [
        {"id": l.id, "status": "full" if l.full else "open", "host": l.host.name, "count": len(l.seats), "max": MAX_PLAYERS,
         "stake": l.stake}
        for l in lobbies.values() if l.public
    ]
    return {"lobbies": sorted(open_, key=lambda l: (l["status"] == "full", l["host"].lower()))}


@router.get("/lobbies/{gid}")
async def get_lobby(gid: str):
    """What an invitation link shows before joining."""
    lobby = lobbies.get(gid)
    if lobby:
        return _lobby_info(lobby)
    if gid in games or paschdb.game(gid):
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
    old = next((g for g in lobby.guests if session and g.user_id == session["id"]), None)
    if old is None and lobby.full:
        raise ApiError(409, "Die Lobby ist schon voll.")
    if lobby.stake and not session:
        raise ApiError(401, "In dieser Lobby wird um Coins gespielt: dafür brauchst du ein Konto.")
    if session:
        user_id, name = session["id"], session["name"]
    else:
        user_id, name = None, rooms.guest_name(body.name)
    if any(p.name.casefold() == name.casefold() for p in lobby.seats if p is not old):
        raise ApiError(409, "Diesen Namen hat in der Lobby schon jemand.", field="name")
    token = security.new_token()
    seat = Player(user_id, name, security.hash_secret(token), gone_ms=now_ms())
    if old is not None:  # the same account again (another device): the old window goes
        lobby.guests[lobby.guests.index(old)] = seat
        await rooms.close(old.socket, {"type": "closed", "reason": "Du bist in einem anderen Fenster dabei."})
    else:
        lobby.guests.append(seat)
    lobby.last_ms = now_ms()
    await _broadcast_lobby(lobby)
    return {"token": token}


# ---------- tournaments ----------


def standings(bracket: dict | None, entrants: list[dict]) -> list[dict]:
    """The tournament table: per entrant the matches played, won and lost, tournament points (one
    per match won; a bye is no match and gives none) and, kept apart, the game points of their
    games. Order: decided place (or else the best place still possible), then tournament points,
    then game points, then seed. A place is only shown once the bracket has decided it."""
    rows = {e["id"]: {"entrant": e["id"], "name": e["name"], "seed": e["seed"], "played": 0, "wins": 0, "losses": 0,
                      "points": 0, "gamePoints": 0, "best": None, "place": None, "alive": bracket is not None}
            for e in entrants}
    if not bracket:
        return sorted(rows.values(), key=lambda r: r["entrant"])
    decided = knockout.places(bracket)
    for m in bracket["matches"]:
        for g in m["games"]:
            for eid, total in zip(g["seats"], g["totals"]):
                row = rows.get(eid)
                if row is None:
                    continue
                row["gamePoints"] += total
                row["best"] = total if row["best"] is None else max(row["best"], total)
        if m["winner"] is not None:
            for eid in (m["a"], m["b"]):
                if eid in rows:
                    rows[eid]["played"] += 1
            if m["winner"] in rows:
                rows[m["winner"]]["wins"] += 1
                rows[m["winner"]]["points"] += 1
            if m["loser"] in rows:
                rows[m["loser"]]["losses"] += 1

    def best_possible(eid: int) -> int:
        if eid in decided:
            return decided[eid]
        open_ = [m for m in bracket["matches"] if m["winner"] is None and eid in (m["a"], m["b"])]
        return min((3 if m["id"] == "third" else 1) for m in open_) if open_ else len(entrants)

    for eid, row in rows.items():
        row["place"] = decided.get(eid)
        row["alive"] = eid not in decided and any(m["winner"] is None and eid in (m["a"], m["b"]) for m in bracket["matches"])
    order = sorted(rows.values(), key=lambda r: (best_possible(r["entrant"]), -r["points"], -r["gamePoints"], r["seed"] or 99))
    return order


def _tournament_view(tid: str, user_id: int | None) -> dict:
    t = paschdb.tournament(tid)
    if not t:
        raise ApiError(404, "Dieses Turnier gibt es nicht.")
    entrants = [dict(e) for e in paschdb.entrants(tid)]
    online = {uid for uid in watchers.get(tid, {}).values() if uid is not None}
    bracket = json.loads(t["bracket"]) if t["bracket"] else None
    mine = next((e for e in entrants if user_id is not None and e["user_id"] == user_id), None)
    game = None
    if mine and bracket:
        for m in bracket["matches"]:
            if m["playing"] and mine["id"] in m["playing"]["seats"]:
                game = m["playing"]["id"]
    return {
        "type": "tournament",
        "id": t["id"],
        "name": t["name"],
        "host": t["host_name"],
        "status": t["status"],
        "max": knockout.SIZES[1],
        "entrants": [
            {"id": e["id"], "name": e["name"], "seed": e["seed"], "place": e["place"], "online": e["user_id"] in online}
            for e in entrants
        ],
        "bracket": bracket,
        "standings": standings(bracket, entrants),
        "you": {"entrant": mine["id"] if mine else None, "host": user_id is not None and user_id == t["host_id"], "game": game}
        if user_id is not None else None,
    }


async def _broadcast_tournament(tid: str) -> None:
    sockets = watchers.get(tid, {})
    if not sockets:
        return
    if not paschdb.tournament(tid):
        for socket in list(sockets):
            await rooms.close(socket, {"type": "closed", "reason": "Der Host hat das Turnier abgesagt."})
        return
    for socket, user_id in list(sockets.items()):
        await rooms.send(socket, _tournament_view(tid, user_id))


def _start_games(tid: str, bracket: dict, now: int) -> None:
    """Creates the game of every match that can be played now and stores the bracket."""
    entrants = {e["id"]: e for e in paschdb.entrants(tid)}
    rng = random.SystemRandom()  # who starts, by lot
    for m in knockout.playable(bracket):
        seats = [m["a"], m["b"]]
        rng.shuffle(seats)
        players = [Player(entrants[e]["user_id"], entrants[e]["name"], gone_ms=now) for e in seats]
        game = Game(_new_id(8), "tournament", players, now, host=None, tournament=tid, slot=m["id"])
        paschdb.insert_game(game)
        games[game.id] = game
        m["playing"] = {"id": game.id, "seats": seats}
    paschdb.save_bracket(tid, bracket)


def _record(tid: str, bracket: dict, game: Game, now: int) -> None:
    """Adds a finished game to its match, moves the winner on and starts what can be played next
    (or ends the tournament). An aborted game is played again."""
    m = knockout.match(bracket, game.slot)
    if not m["playing"] or m["playing"]["id"] != game.id:
        return  # already recorded
    seats = m["playing"]["seats"]
    m["playing"] = None
    winner = game.winner() if game.status == "finished" else None
    if winner is not None:
        m["games"].append({
            "id": game.id, "seats": seats, "totals": [p.total for p in game.players], "winner": seats[winner],
            "reason": game.reason, "out": [p.out for p in game.players],
            "tiebreak": [[sum(t) if t else None for t in r] for r in game.tiebreak] if game.phase == "tiebreak" else None,
        })
        knockout.advance(bracket, game.slot, seats[winner])
    if knockout.done(bracket):
        paschdb.finish_tournament(tid, bracket, knockout.places(bracket), now)
    else:
        _start_games(tid, bracket, now)


async def _advance(game: Game) -> None:
    t = paschdb.tournament(game.tournament)
    if not t or t["status"] != "running":
        return
    _record(t["id"], json.loads(t["bracket"]), game, now_ms())
    await _broadcast_tournament(t["id"])


class TournamentBody(BaseModel):
    name: str = Field(max_length=60)


class KickBody(BaseModel):
    entrant: int


def _host_of(tid: str, request: Request):
    session = _require_account(request, "Bitte melde dich an.")
    t = paschdb.tournament(tid)
    if not t:
        raise ApiError(404, "Dieses Turnier gibt es nicht.")
    if t["host_id"] != session["id"]:
        raise ApiError(403, "Das darf nur der Host.")
    if t["status"] != "lobby":
        raise ApiError(409, "Das Turnier läuft schon.")
    return session, t


@router.post("/tournaments")
async def create_tournament(body: TournamentBody, request: Request):
    session = _require_account(request, "Für Turniere brauchst du ein Konto.")
    name = re.sub(r"\s+", " ", body.name).strip()
    if not TOURNAMENT_NAME.fullmatch(name):
        raise ApiError(400, "Der Turniername braucht 2 bis 40 Zeichen.", field="name")
    if paschdb.user_tournament(session["id"]):
        raise ApiError(409, "Du bist schon in einem Turnier angemeldet.")
    _hit(request, "create_ip")
    tid, now = _new_id(), now_ms()
    with db.transaction():
        paschdb.create_tournament(tid, name, session["id"], now)
        paschdb.add_entrant(tid, session["id"], now)
    return {"id": tid}


@router.get("/tournaments/{tid}")
async def get_tournament(tid: str, request: Request):
    return _tournament_view(tid, _session_id(request))


@router.post("/tournaments/{tid}/join")
async def join_tournament(tid: str, request: Request):
    session = _require_account(request, "Für Turniere brauchst du ein Konto.")
    _hit(request, "join_ip")
    with db.transaction():
        t = paschdb.tournament(tid)
        if not t:
            raise ApiError(404, "Dieses Turnier gibt es nicht.")
        if t["status"] != "lobby":
            raise ApiError(409, "Das Turnier läuft schon.")
        if paschdb.user_tournament(session["id"]):
            raise ApiError(409, "Du bist schon in einem Turnier angemeldet.")
        if len(paschdb.entrants(tid)) >= knockout.SIZES[1]:
            raise ApiError(409, "Das Turnier ist voll.")
        paschdb.add_entrant(tid, session["id"], now_ms())
    await _broadcast_tournament(tid)
    return _tournament_view(tid, session["id"])


@router.post("/tournaments/{tid}/leave")
async def leave_tournament(tid: str, request: Request):
    session = _require_account(request, "Bitte melde dich an.")
    t = paschdb.tournament(tid)
    if not t or t["status"] != "lobby":
        raise ApiError(409, "Aus einem laufenden Turnier kann man nicht mehr austreten.")
    if t["host_id"] == session["id"]:
        raise ApiError(409, "Als Host sagst du das Turnier ab.")
    paschdb.remove_entrant(tid, session["id"])
    await _broadcast_tournament(tid)
    return {"ok": True}


@router.post("/tournaments/{tid}/kick")
async def kick_entrant(tid: str, body: KickBody, request: Request):
    session, _t = _host_of(tid, request)
    entrant = next((e for e in paschdb.entrants(tid) if e["id"] == body.entrant), None)
    if not entrant or entrant["user_id"] == session["id"]:
        raise ApiError(404, "Diesen Teilnehmer gibt es nicht.")
    paschdb.remove_entrant_id(entrant["id"])
    await _broadcast_tournament(tid)
    return {"ok": True}


@router.post("/tournaments/{tid}/cancel")
async def cancel_tournament(tid: str, request: Request):
    _host_of(tid, request)
    paschdb.delete_tournament(tid)
    await _broadcast_tournament(tid)
    return {"ok": True}


@router.post("/tournaments/{tid}/start")
async def start_tournament(tid: str, request: Request):
    session, _t = _host_of(tid, request)
    entrants = paschdb.entrants(tid)
    if len(entrants) < knockout.SIZES[0]:
        raise ApiError(409, "Für ein Turnier braucht es mindestens 2 Teilnehmer.")
    for e in entrants:
        if e["user_id"] is not None and _playing_now(e["user_id"]):
            raise ApiError(409, f"{e['name']} spielt gerade noch ein Spiel.")
    # no rating in Pixel-Pasch: the whole seeding (and with it the bye) is drawn by lot
    seeded = knockout.seeds([{"id": e["id"]} for e in entrants], "random", random.Random(secrets.randbits(64)))
    bracket = knockout.build(seeded)
    now = now_ms()
    if not paschdb.start_tournament(tid, bracket, seeded, now):
        raise ApiError(409, "Das Turnier läuft schon.")
    _start_games(tid, bracket, now)
    await _broadcast_tournament(tid)
    return _tournament_view(tid, session["id"])


@router.websocket("/ws/tournament/{tid}")
async def tournament_socket(socket: WebSocket, tid: str):
    if not rooms.origin_ok(socket):
        await socket.close(code=1008)
        return
    await socket.accept()
    if not paschdb.tournament(tid):
        await rooms.close(socket, {"type": "closed", "reason": "Dieses Turnier gibt es nicht (mehr)."})
        return
    watchers.setdefault(tid, {})[socket] = _session_id(socket)
    try:
        await _broadcast_tournament(tid)

        async def handle(msg: dict) -> None:
            if msg.get("type") != "ping":
                raise ApiError(400, "Das darfst du hier nicht.")
            await rooms.send(socket, {"type": "pong"})

        await rooms.serve(socket, handle)
    except (WebSocketDisconnect, ValueError):
        pass
    finally:
        sockets = watchers.get(tid, {})
        sockets.pop(socket, None)
        if not sockets:
            watchers.pop(tid, None)
        elif paschdb.tournament(tid):
            await _broadcast_tournament(tid)


# ---------- overview and leaderboard ----------


@router.get("/me")
async def overview(request: Request):
    session = current_session(request)
    me = None
    if session:
        uid = session["id"]
        active = [
            {"id": g.id, "mode": g.mode, "players": [p.name for p in g.players]}
            for g in games.values() if g.status == "active" and any(p.user_id == uid and p.playing for p in g.players)
        ]
        lobby = next((l.id for l in lobbies.values() if l.host.user_id == uid), None)
        t = paschdb.user_tournament(uid)
        me = {
            "name": session["name"], **paschdb.stats(uid), "recent": paschdb.recent(uid),
            "active": active, "lobby": lobby, "tournament": t["id"] if t else None,
        }
    return {
        "playing": sum(1 for g in games.values() if g.status == "active"),
        "lobbies": sum(1 for l in lobbies.values() if l.public),
        "me": me,
    }


@router.get("/leaderboard")
async def leaderboard():
    return {"players": [dict(r) for r in paschdb.leaderboard()]}


# ---------- time, restart, housekeeping ----------


def restore() -> None:
    """Running games and tournaments from the database (at start): everybody counts as
    disconnected from now on and a running turn starts anew. A tournament game that ended right
    before the restart is recorded now."""
    now = now_ms()
    for row in paschdb.active_games():
        if row["id"] not in games:
            games[row["id"]] = paschdb.load(row, now)
    for t in paschdb.open_tournaments():
        bracket = json.loads(t["bracket"])
        for m in bracket["matches"]:
            row = paschdb.game(m["playing"]["id"]) if m["playing"] else None
            if row and row["status"] != "active":
                _record(t["id"], bracket, paschdb.load(row, now), now)
                bracket = json.loads(paschdb.tournament(t["id"])["bracket"])
    log.info("pasch: %d running games restored", len(games))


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
        paschdb.purge(now)


async def sweep(now: int) -> None:
    """Lobbies without action or whose host is gone close; a guest gone too long frees the seat;
    finished games leave memory after a while."""
    for lobby in list(lobbies.values()):
        if now - lobby.last_ms > LOBBY_IDLE_MS:
            await _close_lobby(lobby, "Die Lobby war zu lange ohne Aktion.")
        elif lobby.host.gone_ms is not None and now - lobby.host.gone_ms > SEAT_GRACE_MS:
            await _close_lobby(lobby, "Der Host ist gegangen.")
        else:
            gone = [g for g in lobby.guests if g.gone_ms is not None and now - g.gone_ms > SEAT_GRACE_MS]
            if gone:
                lobby.guests = [g for g in lobby.guests if g not in gone]
                await _broadcast_lobby(lobby)
    for game in list(games.values()):
        if game.status != "active" and now - (game.finished_ms or now) > KEEP_FINISHED_MS:
            games.pop(game.id, None)
            for socket in [*(p.socket for p in game.players), *game.watchers]:
                await rooms.close(socket, {"type": "closed", "finished": True, "reason": "Das Spiel ist vorbei."})


async def ticker() -> None:
    while True:
        await asyncio.sleep(TICK_SECONDS)
        try:
            await tick()
        except Exception as err:
            log.error("pasch ticker: %s", type(err).__name__)
