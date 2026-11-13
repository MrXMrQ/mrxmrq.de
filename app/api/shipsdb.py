"""Queries for Pixel-Ships: games with their seats, statistics, the leaderboard (tables of migration 7 in db.py).

A running game is stored after every action (`state`, JSON with fleets and shots, never sent to a
browser as it is), so it goes on after a restart of the api. Its end is stored exactly once:
finish() ends it with `UPDATE … WHERE status = 'active'` and writes every seat's figures in the
same transaction, so a repeated or concurrent finish changes nothing. Times are milliseconds
since the epoch.
"""

import json
import sqlite3

import db
import gamify
import rewards
from db import _all, _one, _run
from shipsgame import Game, Player
from shipsrules import CHARACTERS, FLEET, MODES

GONE = "Gelöschtes Konto"
GUEST_DAYS = 7
DAY_MS = 24 * 3600 * 1000

_NAME = f"COALESCE(u.name, p.guest_name, '{GONE}') AS name"


# ---------- games ----------


def insert_game(game: Game) -> None:
    """Stores a new game; with a stake both seats pay it in the same transaction (or nothing is stored)."""
    with db.transaction():
        gamify.take_stakes("pixel-ships", game.id, [p.user_id for p in game.players], game.stake, game.created_ms, game.pledges)
        game.pot = gamify.pot_of("pixel-ships", game.id)
        _run(
            "INSERT INTO ships_games (id, mode, status, state, version, created_ms) VALUES (?, ?, 'active', ?, ?, ?)",
            game.id, game.mode, json.dumps(game.state()), game.version, game.created_ms,
        )
        for seat, p in enumerate(game.players):
            _run(
                "INSERT INTO ships_players (game_id, seat, user_id, guest_name, token_hash, character) VALUES (?, ?, ?, ?, ?, ?)",
                game.id, seat, p.user_id, p.name if p.guest else None, p.token_hash, p.character,
            )


def save(game: Game) -> None:
    """The state after an action of a game that goes on."""
    _run(
        "UPDATE ships_games SET state = ?, version = ?, turns = ? WHERE id = ? AND status = 'active'",
        json.dumps(game.state()), game.version, game.turns, game.id,
    )


def finish(game: Game) -> bool:
    """Stores the end of the game with every seat's place and figures. False if it had already
    been stored: then nothing changes."""
    with db.transaction():
        cur = _run(
            """UPDATE ships_games SET status = ?, reason = ?, state = ?, version = ?, turns = ?, finished_ms = ?
               WHERE id = ? AND status = 'active'""",
            game.status, game.reason, json.dumps(game.state()), game.version, game.turns, game.finished_ms, game.id,
        )
        if cur.rowcount != 1:
            return False
        for seat, p in enumerate(game.players):
            sunk = len(Game.sunk(game.players[1 - seat].fleet, p.shots))
            _run(
                """UPDATE ships_players SET place = ?, out = ?, shots = ?, hits = ?, sunk = ?, abilities = ?
                   WHERE game_id = ? AND seat = ?""",
                p.place, p.out, len(p.shots), p.hits, sunk, p.abilities, game.id, seat,
            )
        if game.status == "finished":
            enough = game.turns >= rewards.MATCHES["pixel-ships"]["min_turns"]
            seats = [{"user_id": p.user_id, "outcome": "win" if p.place == 1 else "loss", "eligible": enough and p.out is None}
                     for p in game.players]
            gamify.match_finished("pixel-ships", game.id, game.mode, seats, game.finished_ms)
        winners = [p.user_id for p in game.players if game.status == "finished" and p.place == 1]
        gamify.settle_stakes("pixel-ships", game.id, winners, game.finished_ms or 0)
    game.stored = True
    return True


def game(game_id: str) -> sqlite3.Row | None:
    return _one("SELECT * FROM ships_games WHERE id = ?", game_id)


def seats(game_id: str) -> list[sqlite3.Row]:
    return _all(
        f"""SELECT p.*, {_NAME} FROM ships_players p LEFT JOIN users u ON u.id = p.user_id
            WHERE p.game_id = ? ORDER BY p.seat""",
        game_id,
    )


def load(row: sqlite3.Row, now: int) -> Game:
    """A stored game as a Game (after a restart, or to show a finished one). Both count as
    disconnected from `now`, and the running turn starts anew, so a downtime is not charged."""
    players = [Player(s["user_id"], s["name"], s["token_hash"], gone_ms=now) for s in seats(row["id"])]
    game = Game(row["id"], row["mode"], players, row["created_ms"])
    game.load(json.loads(row["state"]))
    game.stake = gamify.staked("pixel-ships", row["id"])
    game.pot = gamify.pot_of("pixel-ships", row["id"])
    game.pledges = gamify.pledges_of("pixel-ships", row["id"], [p.user_id for p in game.players])
    game.turn_ms = now
    if row["status"] != "active":
        game.status, game.reason, game.finished_ms, game.stored = row["status"], row["reason"], row["finished_ms"], True
    return game


def active_games() -> list[sqlite3.Row]:
    return _all("SELECT * FROM ships_games WHERE status = 'active' ORDER BY created_ms")


# ---------- statistics and leaderboard ----------


def stats(user_id: int) -> dict:
    """Figures of the account's finished games: overall, per mode and per commander."""
    rows = _all(
        """SELECT g.mode, p.character, p.place, p.out, p.shots, p.hits, p.sunk, p.abilities
           FROM ships_players p JOIN ships_games g ON g.id = p.game_id
           WHERE p.user_id = ? AND g.status = 'finished'""",
        user_id,
    )
    modes = {m: {"games": 0, "wins": 0} for m in MODES}
    characters = {c: {"games": 0, "wins": 0} for c in CHARACTERS}
    for r in rows:
        modes[r["mode"]]["games"] += 1
        modes[r["mode"]]["wins"] += r["place"] == 1
        if r["mode"] == "tactics" and r["character"] in characters:
            characters[r["character"]]["games"] += 1
            characters[r["character"]]["wins"] += r["place"] == 1
    shots = sum(r["shots"] for r in rows)
    hits = sum(r["hits"] for r in rows)
    wins = sum(1 for r in rows if r["place"] == 1)
    return {
        "games": len(rows),
        "wins": wins,
        "losses": len(rows) - wins,
        "forfeits": sum(1 for r in rows if r["out"]),
        "shots": shots,
        "hits": hits,
        "misses": shots - hits,
        "accuracy": round(100 * hits / shots, 1) if shots else None,
        "sunk": sum(r["sunk"] for r in rows),
        "abilities": sum(r["abilities"] for r in rows),
        "modes": modes,
        "characters": characters,
    }


def recent(user_id: int, limit: int = 10) -> list[dict]:
    """The account's latest finished games, newest first."""
    games = _all(
        """SELECT g.id, g.mode, g.reason, g.turns, g.finished_ms, p.seat FROM ships_players p
           JOIN ships_games g ON g.id = p.game_id WHERE p.user_id = ? AND g.status = 'finished'
           ORDER BY g.finished_ms DESC LIMIT ?""",
        user_id, limit,
    )
    result = []
    for g in games:
        both = seats(g["id"])
        mine, other = both[g["seat"]], both[1 - g["seat"]]
        result.append({
            "id": g["id"], "mode": g["mode"], "reason": g["reason"], "finishedMs": g["finished_ms"],
            "won": mine["place"] == 1, "character": mine["character"], "opponent": other["name"],
            "opponentCharacter": other["character"], "shots": mine["shots"], "hits": mine["hits"], "sunk": mine["sunk"],
        })
    return result


def leaderboard(limit: int = 50) -> list[sqlite3.Row]:
    """Accounts that show up on leaderboards, by games won; ties: the better win rate, then the
    better accuracy, then whoever won first."""
    return _all(
        """SELECT u.name, COUNT(*) AS games, SUM(p.place = 1) AS wins,
                  SUM(p.shots) AS shots, SUM(p.hits) AS hits, SUM(p.sunk) AS sunk,
                  MIN(CASE WHEN p.place = 1 THEN g.finished_ms END) AS first_win
           FROM ships_players p JOIN ships_games g ON g.id = p.game_id JOIN users u ON u.id = p.user_id
           WHERE g.status = 'finished' AND u.leaderboards = 1
           GROUP BY p.user_id HAVING wins > 0
           ORDER BY wins DESC, 1.0 * wins / games DESC, 1.0 * SUM(p.hits) / MAX(SUM(p.shots), 1) DESC,
                    first_win, u.name COLLATE NOCASE
           LIMIT ?""",
        limit,
    )


# ---------- housekeeping and export ----------


def purge(now_ms: int) -> None:
    """Games with a guest go 7 days after their end, aborted games after a day."""
    _run(
        """DELETE FROM ships_games WHERE status != 'active' AND finished_ms < ?
           AND id IN (SELECT game_id FROM ships_players WHERE guest_name IS NOT NULL)""",
        now_ms - GUEST_DAYS * DAY_MS,
    )
    _run("DELETE FROM ships_games WHERE status = 'aborted' AND finished_ms < ?", now_ms - DAY_MS)


def export(user_id: int) -> dict:
    games = _all(
        """SELECT g.id, g.mode, g.status, g.reason, g.state, g.turns, g.created_ms, g.finished_ms, p.seat
           FROM ships_players p JOIN ships_games g ON g.id = p.game_id WHERE p.user_id = ? ORDER BY g.created_ms""",
        user_id,
    )

    def entry(g: sqlite3.Row) -> dict:
        state = json.loads(g["state"])["players"][g["seat"]]
        both = seats(g["id"])
        own, other = both[g["seat"]], both[1 - g["seat"]]
        return {
            "id": g["id"], "modus": g["mode"], "status": g["status"], "ende": g["reason"], "zuege": g["turns"],
            "kommandant": own["character"], "platz": own["place"], "ausgeschieden": own["out"],
            "flotte": {FLEET[k][0]: cells for k, cells in enumerate(state["fleet"])},
            "schuesse": own["shots"], "treffer": own["hits"], "versenkt": own["sunk"], "faehigkeiten": state["used"],
            "gegner": other["name"], "gestartetMs": g["created_ms"], "beendetMs": g["finished_ms"],
        }

    return {"partien": [entry(g) for g in games]}
