"""Queries for Pixel-Pasch: games with their seats, tournaments, statistics (tables of migrations 4 and 5 in db.py).

A running game is stored after every roll and entry (`state`, JSON without names), so it goes on
after a restart of the api. Its end is stored exactly once: finish() ends it with
`UPDATE … WHERE status = 'active'` and writes the places in the same transaction, so a repeated
or concurrent finish changes nothing. Times are milliseconds since the epoch.
"""

import json
import sqlite3

import db
import gamify
import rewards
from db import _all, _one, _run
from paschgame import Game, Player
from paschrules import BOXES

GONE = "Gelöschtes Konto"
GUEST_DAYS = 7
DAY_MS = 24 * 3600 * 1000

_NAME = f"COALESCE(u.name, p.guest_name, '{GONE}') AS name, COALESCE(u.leaderboards, 0) AS public"


# ---------- games ----------


def insert_game(game: Game) -> None:
    """Stores a new game; with a stake every seat pays it in the same transaction (or nothing is stored)."""
    with db.transaction():
        gamify.take_stakes("pixel-pasch", game.id, [p.user_id for p in game.players], game.stake, game.created_ms, game.pledges)
        game.pot = gamify.pot_of("pixel-pasch", game.id)
        _run(
            """INSERT INTO pasch_games (id, mode, status, state, version, tournament_id, slot, created_ms)
               VALUES (?, ?, 'active', ?, ?, ?, ?, ?)""",
            game.id, game.mode, json.dumps(game.state()), game.version, game.tournament, game.slot, game.created_ms,
        )
        for seat, p in enumerate(game.players):
            _run(
                "INSERT INTO pasch_players (game_id, seat, user_id, guest_name, token_hash) VALUES (?, ?, ?, ?, ?)",
                game.id, seat, p.user_id, p.name if p.guest else None, p.token_hash,
            )


def save(game: Game) -> None:
    """The state after a roll, an entry or a forfeit of a game that goes on."""
    _run(
        "UPDATE pasch_games SET state = ?, version = ? WHERE id = ? AND status = 'active'",
        json.dumps(game.state()), game.version, game.id,
    )


def _reward_seats(game: Game) -> list[dict]:
    """Who gets coins: seats that stayed to the end and filled enough boxes; the winner is the
    one first place of a game with others."""
    seats = []
    for p in game.players:
        won = p.place == 1 and len(game.players) > 1 and game.winner() is not None
        seats.append({
            "user_id": p.user_id, "outcome": "win" if won else "loss",
            "eligible": p.out is None and len(p.sheet) >= rewards.MATCHES["pixel-pasch"]["min_filled"],
        })
    return seats


def finish(game: Game) -> bool:
    """Stores the end of the game with every seat's total and place. False if it had already
    been stored: then nothing changes."""
    with db.transaction():
        cur = _run(
            """UPDATE pasch_games SET status = ?, reason = ?, state = ?, version = ?, finished_ms = ?
               WHERE id = ? AND status = 'active'""",
            game.status, game.reason, json.dumps(game.state()), game.version, game.finished_ms, game.id,
        )
        if cur.rowcount != 1:
            return False
        for seat, p in enumerate(game.players):
            _run(
                "UPDATE pasch_players SET total = ?, place = ?, out = ?, filled = ?, five_kinds = ? WHERE game_id = ? AND seat = ?",
                p.total, p.place, p.out, len(p.sheet), p.five_kinds, game.id, seat,
            )
        if game.status == "finished":
            gamify.match_finished("pixel-pasch", game.id, game.mode, _reward_seats(game), game.finished_ms)
        winners = [p.user_id for p in game.players if game.status == "finished" and p.place == 1 and p.out is None]
        gamify.settle_stakes("pixel-pasch", game.id, winners, game.finished_ms or 0)
    game.stored = True
    return True


def game(game_id: str) -> sqlite3.Row | None:
    return _one("SELECT * FROM pasch_games WHERE id = ?", game_id)


def seats(game_id: str) -> list[sqlite3.Row]:
    return _all(
        f"""SELECT p.*, {_NAME} FROM pasch_players p LEFT JOIN users u ON u.id = p.user_id
            WHERE p.game_id = ? ORDER BY p.seat""",
        game_id,
    )


def load(row: sqlite3.Row, now: int) -> Game:
    """A stored game as a Game (after a restart, or to show a finished one). Everybody counts as
    disconnected from `now`, and a running turn starts anew, so a downtime is not charged."""
    players = [Player(s["user_id"], s["name"], s["token_hash"], gone_ms=now) for s in seats(row["id"])]
    game = Game(row["id"], row["mode"], players, row["created_ms"], tournament=row["tournament_id"], slot=row["slot"])
    game.load(json.loads(row["state"]))
    game.stake = gamify.staked("pixel-pasch", row["id"])
    game.pot = gamify.pot_of("pixel-pasch", row["id"])
    game.pledges = gamify.pledges_of("pixel-pasch", row["id"], [p.user_id for p in players])
    game.turn_ms = now
    if row["status"] != "active":
        game.status, game.reason, game.finished_ms, game.stored = row["status"], row["reason"], row["finished_ms"], True
    return game


def active_games() -> list[sqlite3.Row]:
    return _all("SELECT * FROM pasch_games WHERE status = 'active' ORDER BY created_ms")


# ---------- tournaments ----------


def create_tournament(tid: str, name: str, host_id: int, at_ms: int) -> None:
    _run("INSERT INTO pasch_tournaments (id, name, host_id, created_ms) VALUES (?, ?, ?, ?)", tid, name, host_id, at_ms)


def tournament(tid: str) -> sqlite3.Row | None:
    return _one(
        "SELECT t.*, COALESCE(u.name, ?) AS host_name FROM pasch_tournaments t LEFT JOIN users u ON u.id = t.host_id WHERE t.id = ?",
        GONE, tid,
    )


def open_tournaments() -> list[sqlite3.Row]:
    return _all("SELECT * FROM pasch_tournaments WHERE status = 'running'")


def entrants(tid: str) -> list[sqlite3.Row]:
    return _all(
        """SELECT e.*, COALESCE(u.name, ?) AS name FROM pasch_entrants e LEFT JOIN users u ON u.id = e.user_id
           WHERE e.tournament_id = ? ORDER BY e.joined_ms, e.id""",
        GONE, tid,
    )


def add_entrant(tid: str, user_id: int, at_ms: int) -> int:
    return _run("INSERT INTO pasch_entrants (tournament_id, user_id, joined_ms) VALUES (?, ?, ?)", tid, user_id, at_ms).lastrowid


def remove_entrant(tid: str, user_id: int) -> None:
    _run("DELETE FROM pasch_entrants WHERE tournament_id = ? AND user_id = ?", tid, user_id)


def remove_entrant_id(entrant_id: int) -> None:
    _run("DELETE FROM pasch_entrants WHERE id = ?", entrant_id)


def user_tournament(user_id: int) -> sqlite3.Row | None:
    """The account's tournament that is still open or running, if any."""
    return _one(
        """SELECT t.* FROM pasch_tournaments t JOIN pasch_entrants e ON e.tournament_id = t.id
           WHERE e.user_id = ? AND t.status IN ('lobby', 'running') LIMIT 1""",
        user_id,
    )


def start_tournament(tid: str, bracket: dict, seeds: list[int], at_ms: int) -> bool:
    with db.transaction():
        cur = _run(
            "UPDATE pasch_tournaments SET status = 'running', bracket = ?, started_ms = ? WHERE id = ? AND status = 'lobby'",
            json.dumps(bracket), at_ms, tid,
        )
        if cur.rowcount != 1:
            return False
        for i, entrant in enumerate(seeds, start=1):
            _run("UPDATE pasch_entrants SET seed = ? WHERE id = ?", i, entrant)
    return True


def save_bracket(tid: str, bracket: dict) -> None:
    _run("UPDATE pasch_tournaments SET bracket = ? WHERE id = ? AND status = 'running'", json.dumps(bracket), tid)


def finish_tournament(tid: str, bracket: dict, places: dict[int, int], at_ms: int) -> None:
    with db.transaction():
        cur = _run(
            "UPDATE pasch_tournaments SET status = 'finished', bracket = ?, finished_ms = ? WHERE id = ? AND status = 'running'",
            json.dumps(bracket), at_ms, tid,
        )
        if cur.rowcount != 1:
            return
        for entrant, place in places.items():
            _run("UPDATE pasch_entrants SET place = ? WHERE id = ?", place, entrant)
        users = {r["id"]: r["user_id"] for r in _all("SELECT id, user_id FROM pasch_entrants WHERE tournament_id = ?", tid)}
        gamify.tournament_finished("pasch", tid, [(users.get(e), p) for e, p in places.items()], at_ms)


def delete_tournament(tid: str) -> None:
    _run("DELETE FROM pasch_tournaments WHERE id = ? AND status = 'lobby'", tid)


# ---------- statistics and leaderboard ----------

# finished games where the sheet was full: only these count for best and average scores
_COMPLETE = f"g.status = 'finished' AND p.filled = {len(BOXES)}"


def stats(user_id: int) -> dict:
    row = _one(
        f"""SELECT COUNT(*) AS games,
                   SUM(p.place = 1 AND (SELECT COUNT(*) FROM pasch_players o WHERE o.game_id = g.id) > 1) AS wins,
                   SUM(CASE WHEN p.out IS NULL THEN 0 ELSE 1 END) AS forfeits,
                   MAX(CASE WHEN p.filled = {len(BOXES)} THEN p.total END) AS best,
                   AVG(CASE WHEN p.filled = {len(BOXES)} THEN p.total END) AS average,
                   SUM(p.five_kinds) AS fiveKinds
            FROM pasch_players p JOIN pasch_games g ON g.id = p.game_id
            WHERE p.user_id = ? AND g.status = 'finished'""",
        user_id,
    )
    medals = _all(
        """SELECT e.place, COUNT(*) AS n FROM pasch_entrants e JOIN pasch_tournaments t ON t.id = e.tournament_id
           WHERE e.user_id = ? AND t.status = 'finished' AND e.place <= 3 GROUP BY e.place""",
        user_id,
    )
    return {
        "games": row["games"] or 0,
        "wins": row["wins"] or 0,
        "forfeits": row["forfeits"] or 0,
        "best": row["best"],
        "average": round(row["average"], 1) if row["average"] is not None else None,
        "fiveKinds": row["fiveKinds"] or 0,
        "medals": {str(m["place"]): m["n"] for m in medals},
    }


def recent(user_id: int, limit: int = 10) -> list[dict]:
    """The account's latest finished games, newest first, with every seat's name, total and place."""
    games = _all(
        """SELECT g.id, g.mode, g.reason, g.finished_ms, g.tournament_id, p.seat FROM pasch_players p
           JOIN pasch_games g ON g.id = p.game_id WHERE p.user_id = ? AND g.status = 'finished'
           ORDER BY g.finished_ms DESC LIMIT ?""",
        user_id, limit,
    )
    result = []
    for g in games:
        players = [
            {"name": s["name"], "total": s["total"], "place": s["place"], "out": s["out"], "you": s["seat"] == g["seat"]}
            for s in seats(g["id"])
        ]
        result.append({"id": g["id"], "mode": g["mode"], "finishedMs": g["finished_ms"], "tournament": g["tournament_id"], "players": players})
    return result


def leaderboard(limit: int = 50) -> list[sqlite3.Row]:
    """The best complete game of every account that shows up on leaderboards; ties: whoever
    reached it first."""
    return _all(
        f"""SELECT name, total, five_kinds AS fiveKinds, finished_ms FROM (
                SELECT u.name, p.total, p.five_kinds, g.finished_ms,
                       ROW_NUMBER() OVER (PARTITION BY p.user_id ORDER BY p.total DESC, g.finished_ms) AS n
                FROM pasch_players p JOIN pasch_games g ON g.id = p.game_id JOIN users u ON u.id = p.user_id
                WHERE {_COMPLETE} AND u.leaderboards = 1)
            WHERE n = 1 ORDER BY total DESC, finished_ms, name COLLATE NOCASE LIMIT ?""",
        limit,
    )


# ---------- housekeeping and export ----------


def purge(now_ms: int) -> None:
    """Games with a guest go 7 days after their end, aborted games after a day, tournaments that
    never started after a day."""
    _run(
        """DELETE FROM pasch_games WHERE status != 'active' AND finished_ms < ?
           AND id IN (SELECT game_id FROM pasch_players WHERE guest_name IS NOT NULL)""",
        now_ms - GUEST_DAYS * DAY_MS,
    )
    _run("DELETE FROM pasch_games WHERE status = 'aborted' AND finished_ms < ?", now_ms - DAY_MS)
    _run("DELETE FROM pasch_tournaments WHERE status = 'lobby' AND created_ms < ?", now_ms - DAY_MS)


def export(user_id: int) -> dict:
    games = _all(
        """SELECT g.id, g.mode, g.status, g.reason, g.state, g.created_ms, g.finished_ms, g.tournament_id, p.seat
           FROM pasch_players p JOIN pasch_games g ON g.id = p.game_id WHERE p.user_id = ? ORDER BY g.created_ms""",
        user_id,
    )

    def entry(g: sqlite3.Row) -> dict:
        mine = json.loads(g["state"])["players"][g["seat"]]
        others = [{"name": s["name"], "punkte": s["total"], "platz": s["place"]} for s in seats(g["id"]) if s["seat"] != g["seat"]]
        own = next(s for s in seats(g["id"]) if s["seat"] == g["seat"])
        return {
            "id": g["id"], "modus": g["mode"], "status": g["status"], "ende": g["reason"], "turnier": g["tournament_id"],
            "punkte": own["total"], "platz": own["place"], "ausgeschieden": own["out"], "spielzettel": mine["sheet"],
            "fuenferpaschBoni": mine["bonuses"], "mitspieler": others, "gestartetMs": g["created_ms"], "beendetMs": g["finished_ms"],
        }

    tournaments = _all(
        """SELECT t.id, t.name, t.status, e.seed, e.place, e.joined_ms FROM pasch_entrants e
           JOIN pasch_tournaments t ON t.id = e.tournament_id WHERE e.user_id = ? ORDER BY e.joined_ms""",
        user_id,
    )
    return {"partien": [entry(g) for g in games], "turniere": [dict(t) for t in tournaments]}
