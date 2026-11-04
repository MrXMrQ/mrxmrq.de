"""Queries for the browser games: generated puzzles, runs (one per game played) and streaks.

Uses the connection and helpers of db.py. Times of runs are milliseconds since the epoch
(durations are computed from them); the day of a run is its game day (daily.py).
"""

import json
import sqlite3

import db
from db import _all, _one, _run

# ---------- puzzles ----------


def puzzle(key: str) -> dict | None:
    row = _one("SELECT data FROM puzzles WHERE key = ?", key)
    return json.loads(row["data"]) if row else None


def save_puzzle(key: str, game: str, difficulty: str | None, data: dict, taken: bool = True) -> dict:
    """Stores a puzzle unless the key exists already; returns the stored one (first one wins)."""
    _run(
        "INSERT OR IGNORE INTO puzzles (key, game, difficulty, data, created_at, taken) VALUES (?, ?, ?, ?, ?, ?)",
        key, game, difficulty, json.dumps(data, separators=(",", ":")), db.now(), 1 if taken else 0,
    )
    return puzzle(key)


def take_from_pool(game: str, difficulty: str) -> tuple[str, dict] | None:
    """A generated, never played puzzle of the pool, now marked as taken."""
    with db.transaction():
        row = _one("SELECT key, data FROM puzzles WHERE game = ? AND difficulty = ? AND taken = 0 LIMIT 1", game, difficulty)
        if not row:
            return None
        _run("UPDATE puzzles SET taken = 1 WHERE key = ?", row["key"])
    return row["key"], json.loads(row["data"])


def pool_size(game: str, difficulty: str) -> int:
    return _one("SELECT COUNT(*) FROM puzzles WHERE game = ? AND difficulty = ? AND taken = 0", game, difficulty)[0]


# ---------- runs ----------


def create_run(
    run_id: str, token_hash: str, game: str, mode: str, puzzle_key: str, difficulty: str | None, day: str,
    user_id: int | None, guest_name: str | None, at_ms: int, state: dict,
) -> sqlite3.Row:
    _run(
        """INSERT INTO runs (id, token_hash, game, mode, puzzle_key, difficulty, day, user_id, guest_name,
                             started_ms, seen_ms, state)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
        run_id, token_hash, game, mode, puzzle_key, difficulty, day, user_id, guest_name, at_ms, at_ms,
        json.dumps(state, separators=(",", ":")),
    )
    return run(run_id)


def run(run_id: str) -> sqlite3.Row | None:
    return _one("SELECT * FROM runs WHERE id = ?", run_id)


def daily_run(user_id: int, puzzle_key: str) -> sqlite3.Row | None:
    return _one("SELECT * FROM runs WHERE user_id = ? AND puzzle_key = ? AND mode = 'daily'", user_id, puzzle_key)


def open_run(user_id: int, game: str, mode: str, difficulty: str | None) -> sqlite3.Row | None:
    """The newest unfinished non-daily run of a user (resume across devices)."""
    return _one(
        """SELECT * FROM runs WHERE user_id = ? AND game = ? AND mode = ? AND difficulty IS ? AND status = 'playing'
           ORDER BY started_ms DESC LIMIT 1""",
        user_id, game, mode, difficulty,
    )


def save_state(run_id: str, state: dict, seen_ms: int, **counters) -> None:
    """New state of a run still being played; `counters` are columns like attempts or mistakes."""
    sets = "".join(f", {column} = ?" for column in counters)
    _run(
        f"UPDATE runs SET state = ?, seen_ms = ?{sets} WHERE id = ? AND status = 'playing'",
        json.dumps(state, separators=(",", ":")), seen_ms, *counters.values(), run_id,
    )


def touch(run_id: str, seen_ms: int) -> None:
    _run("UPDATE runs SET seen_ms = ? WHERE id = ? AND status = 'playing'", seen_ms, run_id)


def finish(run_id: str, status: str, finished_ms: int, state: dict, **metrics) -> bool:
    """Ends a run once; False if it had ended already (a repeated submission changes nothing)."""
    sets = "".join(f", {column} = ?" for column in metrics)
    cur = _run(
        f"""UPDATE runs SET status = ?, finished_ms = ?, seen_ms = ?, state = ?{sets}
            WHERE id = ? AND status = 'playing'""",
        status, finished_ms, finished_ms, json.dumps(state, separators=(",", ":")), *metrics.values(), run_id,
    )
    return cur.rowcount == 1


def user_runs(user_id: int, game: str | None = None, limit: int = 1000) -> list[sqlite3.Row]:
    if game:
        return _all("SELECT * FROM runs WHERE user_id = ? AND game = ? ORDER BY started_ms DESC LIMIT ?", user_id, game, limit)
    return _all("SELECT * FROM runs WHERE user_id = ? ORDER BY started_ms DESC LIMIT ?", user_id, limit)


def run_totals(user_id: int, game: str) -> list[sqlite3.Row]:
    """Finished runs of a user summed up per mode, level and result (for statistics over all games,
    without loading every run)."""
    return _all(
        """SELECT mode, difficulty, status, COUNT(*) AS games, SUM(duration_ms) AS total_ms, MIN(duration_ms) AS best_ms,
                  SUM(score) AS found, SUM(mistakes) AS exploded
           FROM runs WHERE user_id = ? AND game = ? AND status != 'playing' GROUP BY mode, difficulty, status""",
        user_id, game,
    )


def won_days(user_id: int, game: str) -> list[str]:
    """Days on which the user solved the daily puzzle of a game, oldest first."""
    rows = _all(
        "SELECT DISTINCT day FROM runs WHERE user_id = ? AND game = ? AND mode = 'daily' AND status = 'won' ORDER BY day",
        user_id, game,
    )
    return [r["day"] for r in rows]


def active_runs(puzzle_key: str, since_ms: int) -> list[sqlite3.Row]:
    """Runs of a daily puzzle seen since `since_ms` or finished today, with the player's name."""
    return _all(
        """SELECT r.*, u.name AS user_name, u.leaderboards AS listed FROM runs r LEFT JOIN users u ON u.id = r.user_id
           WHERE r.puzzle_key = ? AND r.mode = 'daily' AND (r.status != 'playing' OR r.seen_ms >= ?)""",
        puzzle_key, since_ms,
    )


# ---------- streaks ----------


def streak(user_id: int, game: str) -> sqlite3.Row | None:
    return _one("SELECT * FROM streaks WHERE user_id = ? AND game = ?", user_id, game)


def user_streaks(user_id: int) -> list[sqlite3.Row]:
    return _all("SELECT * FROM streaks WHERE user_id = ? ORDER BY game", user_id)


def set_streak(user_id: int, game: str, current: int, best: int, total: int, last_day: str) -> None:
    _run(
        """INSERT INTO streaks (user_id, game, current, best, total, last_day) VALUES (?, ?, ?, ?, ?, ?)
           ON CONFLICT (user_id, game) DO UPDATE SET current = excluded.current, best = excluded.best,
               total = excluded.total, last_day = excluded.last_day""",
        user_id, game, current, best, total, last_day,
    )


# ---------- housekeeping ----------


def abandon_stale(today: str, endless_before_ms: int, free_before_ms: int) -> int:
    """Unfinished runs count as abandoned: daily ones once their day is over, endless ones (Snake)
    and free puzzles when nobody has played them for a while."""
    cur = _run(
        """UPDATE runs SET status = 'abandoned'
           WHERE status = 'playing' AND ((mode = 'daily' AND day < ?)
               OR (mode = 'endless' AND seen_ms < ?) OR (mode = 'free' AND seen_ms < ?))""",
        today, endless_before_ms, free_before_ms,
    )
    return cur.rowcount


def purge_guests(before_ms: int) -> int:
    """Guest runs are kept only for a few days (they exist for the daily guest boards)."""
    return _run("DELETE FROM runs WHERE user_id IS NULL AND started_ms < ?", before_ms).rowcount


# ---------- Sudoku replays ----------

# finished Sudokus with a replay: of accounts on the leaderboards that share their replays, and
# always the viewer's own
_REPLAYS = """
    SELECT r.id, r.user_id, u.name, r.mode, r.day, r.difficulty, r.status, r.duration_ms, r.mistakes, r.hints,
           json_extract(r.state, '$.moveCount') AS move_count
    FROM runs r JOIN users u ON u.id = r.user_id
    WHERE r.game = 'sudoku' AND r.status IN ('won', 'lost')
      AND ((u.leaderboards = 1 AND u.replays = 1) OR r.user_id IS ?)
      AND json_extract(r.state, '$.moves') IS NOT NULL AND {where}
"""


def sudoku_replays_daily(puzzle_key: str, viewer: int | None) -> list[sqlite3.Row]:
    """A day's daily Sudoku: solved ones fastest first, then the given-up ones."""
    return _all(_REPLAYS.format(where="r.puzzle_key = ? AND r.mode = 'daily'")
                + " ORDER BY r.status = 'won' DESC, r.duration_ms, r.finished_ms, r.id LIMIT 100", viewer, puzzle_key)


def sudoku_replays_free(level: str | None, viewer: int | None, limit: int = 50) -> list[sqlite3.Row]:
    """The latest replays of free Sudokus (newest first)."""
    where, args = ("r.mode = 'free' AND r.difficulty = ?", [level]) if level else ("r.mode = 'free'", [])
    return _all(_REPLAYS.format(where=where) + " ORDER BY r.finished_ms DESC, r.id LIMIT ?", viewer, *args, limit)
