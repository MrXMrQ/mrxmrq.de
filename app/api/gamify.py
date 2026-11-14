"""The Gamecenter's service: rewards for games, quests and badges, notifications, profiles.

The games never call anything here but the hooks (docs/gamecenter.md):
- `run_finished` from games.finish(), in the transaction that ends a run (once per run)
- `match_finished` from chessdb/paschdb/shipsdb.finish(), in the transaction that stores a result
- `tournament_finished` from chessdb/paschdb.finish_tournament()

A hook runs in a savepoint: if anything here fails, the game's own result is stored all the
same and the error is logged. Quest progress is never counted along: `metrics()` reads it from
the stored runs, matches and bookings each time, and `evaluate()` completes what is reached.
"""

import json
import logging
import math
import sqlite3
from collections import defaultdict

import daily
import db
import quests
import rewards
import wallet
from db import _all, _one, _run
from errors import ApiError
from quests import Quest

log = logging.getLogger("uvicorn.error")

SOLO_GAMES = ("wordle", "sudoku", "puzzles", "pixelsweeper", "snake")
MATCH_GAMES = ("chess", "pixel-pasch", "pixel-ships")
DAILY_GAMES = ("wordle", "sudoku", "puzzles", "pixelsweeper")


# ---------- levels ----------


def level(earned: int) -> dict:
    """Level L is reached with 25 × (L − 1)² coins earned (games, quests, tournaments, the profit of slot wins)."""
    n = int(math.isqrt(max(0, earned) // 25)) + 1
    while 25 * n * n <= earned:  # isqrt of the floored quotient can be one short
        n += 1
    start, end = 25 * (n - 1) ** 2, 25 * n * n
    return {"level": n, "from": start, "to": end, "progress": round((earned - start) / (end - start), 3)}


# ---------- what a player has done (read from the stored results) ----------


def _window(day: str) -> tuple[int, int]:
    return daily.start_ms(day), daily.start_ms(daily.shift(day, 1))


def _today(ms: int | None, window: tuple[int, int]) -> bool:
    return ms is not None and window[0] <= ms < window[1]


def metrics(user_id: int, day: str) -> dict[str, int]:
    """Every figure a quest can ask for, all time and `day`."""
    m: dict[str, int] = defaultdict(int)
    window = _window(day)
    played: set[str] = set()
    dailies_today: set[str] = set()

    rows = _all(
        """SELECT game, mode, difficulty, status, duration_ms, attempts, mistakes, hints, score, finished_ms,
                  CASE WHEN game = 'snake' THEN json_extract(state, '$.supers') END AS supers
           FROM runs WHERE user_id = ? AND status IN ('won', 'lost', 'done')""",
        user_id,
    )
    for r in rows:
        game, status, ms, level_ = r["game"], r["status"], r["duration_ms"], r["difficulty"]
        played.add(game)
        today = _today(r["finished_ms"], window)
        if game == "snake":
            m["snake.rounds"] += 1
            m["snake.best"] = max(m["snake.best"], r["score"] or 0)
            m["snake.supers"] = max(m["snake.supers"], r["supers"] or 0)
            if today:
                m["today.snake.rounds"] += 1
                m["today.snake.best"] = max(m["today.snake.best"], r["score"] or 0)
            continue
        if status != "won":
            continue
        clean = not r["mistakes"] and not r["hints"]
        m[f"won.{game}"] += 1
        if level_ in ("hard", "expert", "malte"):
            m[f"won.{game}.hard"] += 1
        if level_ in ("expert", "malte"):
            m[f"won.{game}.{level_}"] += 1
        if game == "sudoku":
            m["sudoku.under5"] += ms is not None and ms < 300_000
            m["sudoku.clean"] += clean
            if today and clean:
                m["today.sudoku.clean"] += 1
        elif game == "wordle":
            m["wordle.two"] += (r["attempts"] or 9) <= 2
        elif game == "puzzles":
            m["puzzles.clean"] += not r["hints"]
        elif game == "pixelsweeper" and ms is not None:
            m["sweeper.easy60"] += level_ == "easy" and ms < 60_000
            m["sweeper.medium120"] += level_ == "medium" and ms < 120_000
            m["sweeper.hard480"] += level_ == "hard" and ms < 480_000
        if today:
            m[f"today.{r['mode']}.{game}"] += 1
            if r["mode"] == "daily":
                dailies_today.add(game)
    m["today.dailies"] = len(dailies_today)

    rivals: set[int] = set()

    def match(game: str, won: bool, at_ms: int | None) -> None:
        played.add(game)
        m["mp.played"] += 1
        m["mp.won"] += won
        if won:
            m[f"won.{game}"] += 1
        if _today(at_ms, window):
            m["today.mp.played"] += 1
            m["today.mp.won"] += won

    for g in _all(
        """SELECT white_id, black_id, result, reason, finished_ms FROM chess_games
           WHERE status = 'finished' AND (white_id = ? OR black_id = ?)""",
        user_id, user_id,
    ):
        color = "white" if g["white_id"] == user_id else "black"
        points = 0.5 if g["result"] == "1/2-1/2" else 1.0 if g["result"] == ("1-0" if color == "white" else "0-1") else 0.0
        if points == 0 and g["reason"] in ("abandoned", "noshow"):
            continue  # left the game: not played to its end
        other = g["black_id"] if color == "white" else g["white_id"]
        if other is not None:
            rivals.add(other)
        match("chess", points == 1, g["finished_ms"])

    for g in _all(
        """SELECT p.game_id, p.place, p.out, p.five_kinds, g.finished_ms,
                  (SELECT COUNT(*) FROM pasch_players q WHERE q.game_id = p.game_id) AS seats
           FROM pasch_players p JOIN pasch_games g ON g.id = p.game_id
           WHERE p.user_id = ? AND g.status = 'finished'""",
        user_id,
    ):
        m["pasch.five"] += g["five_kinds"] or 0
        if g["out"] is None:
            match("pixel-pasch", g["place"] == 1 and g["seats"] >= 2, g["finished_ms"])

    for g in _all(
        """SELECT p.place, p.out, p.shots, p.hits, g.finished_ms FROM ships_players p JOIN ships_games g ON g.id = p.game_id
           WHERE p.user_id = ? AND g.status = 'finished'""",
        user_id,
    ):
        if g["out"] is None:
            won = g["place"] == 1
            match("pixel-ships", won, g["finished_ms"])
            if won and g["shots"] and g["hits"] / g["shots"] >= 0.6:
                m["ships.sharp"] += 1

    for table in ("pasch_players", "ships_players"):
        rivals.update(
            r[0] for r in _all(
                f"""SELECT DISTINCT q.user_id FROM {table} p JOIN {table} q ON q.game_id = p.game_id AND q.seat != p.seat
                    JOIN {table.split('_')[0]}_games g ON g.id = p.game_id
                    WHERE p.user_id = ? AND g.status = 'finished' AND q.user_id IS NOT NULL""",
                user_id,
            )
        )
    rivals.discard(user_id)
    m["mp.rivals"] = len(rivals)
    m["mp.tournaments"] = sum(
        _one(
            f"""SELECT COUNT(*) FROM {game}_entrants e JOIN {game}_tournaments t ON t.id = e.tournament_id
                WHERE e.user_id = ? AND t.status = 'finished' AND e.place = 1""",
            user_id,
        )[0]
        for game in ("chess", "pasch")
    )

    m["games.played"] = len(played & set(SOLO_GAMES + MATCH_GAMES))
    m["streak.best"] = _one("SELECT COALESCE(MAX(best), 0) FROM streaks WHERE user_id = ?", user_id)[0]
    m["active.best"], m["active.current"] = active_streak(user_id, day)
    m["quests.daily"] = _one(
        "SELECT COUNT(*) FROM quests_done WHERE user_id = ? AND period != '' AND quest != ?", user_id, quests.DAILY_ALL.id,
    )[0]
    m["today.quests"] = _one(
        "SELECT COUNT(*) FROM quests_done WHERE user_id = ? AND period = ? AND quest != ?", user_id, day, quests.DAILY_ALL.id,
    )[0]
    m["badges"] = _one("SELECT COUNT(*) FROM badges WHERE user_id = ?", user_id)[0]
    m["coins.earned"] = (wallet.get(user_id) or {"earned": 0})["earned"]
    m["slots.jackpots"] = _one("SELECT COUNT(*) FROM slot_spins WHERE user_id = ? AND line = 'jackpot'", user_id)[0]
    m["giga.free"] = _one("SELECT COUNT(*) FROM giga_spins WHERE user_id = ? AND free > 0", user_id)[0]
    m["giga.giga"] = _one("SELECT COUNT(*) FROM giga_spins WHERE user_id = ? AND label = 'giga'", user_id)[0]
    m["bj.naturals"] = _one("SELECT COUNT(*) FROM bj_hands WHERE user_id = ? AND label = 'blackjack'", user_id)[0]
    m["rl.straight"] = _one("SELECT COUNT(*) FROM rl_rounds WHERE user_id = ? AND straight = 1", user_id)[0]
    m["rl.shared"] = _one("SELECT COUNT(*) FROM rl_rounds WHERE user_id = ? AND players > 1", user_id)[0]
    m["bj.wins"] = _one("SELECT COUNT(*) FROM bj_hands WHERE user_id = ? AND label IN ('win', 'blackjack')", user_id)[0]
    return dict(m)


# ---------- days played ----------


def mark_active(user_id: int, day: str) -> None:
    _run("INSERT OR IGNORE INTO active_days (user_id, day) VALUES (?, ?)", user_id, day)


def _backfill_days(user_id: int) -> None:
    """The days someone played before the Gamecenter existed (finished runs and matches)."""
    _run(
        """INSERT OR IGNORE INTO active_days (user_id, day)
           SELECT DISTINCT user_id, day FROM runs WHERE user_id = ? AND status IN ('won', 'lost', 'done')""",
        user_id,
    )
    for row in _all(
        """SELECT finished_ms FROM chess_games WHERE status = 'finished' AND (white_id = ? OR black_id = ?)
           UNION ALL SELECT g.finished_ms FROM pasch_players p JOIN pasch_games g ON g.id = p.game_id
               WHERE p.user_id = ? AND g.status = 'finished'
           UNION ALL SELECT g.finished_ms FROM ships_players p JOIN ships_games g ON g.id = p.game_id
               WHERE p.user_id = ? AND g.status = 'finished'""",
        user_id, user_id, user_id, user_id,
    ):
        if row[0]:
            mark_active(user_id, daily.day_of(row[0]))


def active_streak(user_id: int, day: str) -> tuple[int, int]:
    """The longest run of days in a row with a finished game, and the one going (today or up to yesterday)."""
    days = [r[0] for r in _all("SELECT day FROM active_days WHERE user_id = ? ORDER BY day", user_id)]
    best = run_ = 0
    prev = None
    for d in days:
        run_ = run_ + 1 if prev and daily.shift(prev, 1) == d else 1
        best = max(best, run_)
        prev = d
    current = run_ if prev in (day, daily.shift(day, -1)) else 0
    return best, current


# ---------- quests ----------


def _notify(user_id: int, kind: str, data: dict, now: int) -> None:
    _run(
        "INSERT INTO notifications (user_id, kind, data, at_ms) VALUES (?, ?, ?, ?)",
        user_id, kind, json.dumps(data, separators=(",", ":")), now,
    )


def _complete(user_id: int, quest: Quest, period: str, now: int, silent: bool) -> dict | None:
    cur = _run(
        "INSERT OR IGNORE INTO quests_done (user_id, quest, period, reward, at_ms) VALUES (?, ?, ?, ?, ?)",
        user_id, quest.id, period, quest.coins, now,
    )
    if cur.rowcount != 1:
        return None
    if quest.rarity:
        _run("INSERT OR IGNORE INTO badges (user_id, badge, at_ms) VALUES (?, ?, ?)", user_id, quest.id, now)
    ref = f"{quest.id}:{period}" if period else quest.id
    wallet.book(user_id, quest.coins, "quest", ref, {"quest": quest.id, "daily": bool(period)}, now)
    done = {**quest.public(), "daily": bool(period)}
    if not silent:
        _notify(user_id, "quest", done, now)
    return done


def evaluate(user_id: int, now: int | None = None) -> list[dict]:
    """Completes every quest the player has reached (pays it, gives the badge, notifies) and
    returns those. The first time for an account it catches up silently on everything played
    before and leaves one notification that sums it up."""
    now = now if now is not None else daily.now_ms()
    day = daily.day_of(now)
    with db.transaction():
        wallet.ensure(user_id, now)
        fresh = not wallet.get(user_id)["ready"]
        if fresh:
            _backfill_days(user_id)
            _run("UPDATE wallets SET ready = 1 WHERE user_id = ?", user_id)
        done = {r[0] for r in _all("SELECT quest FROM quests_done WHERE user_id = ? AND period = ''", user_id)}
        today = {r[0] for r in _all("SELECT quest FROM quests_done WHERE user_id = ? AND period = ?", user_id, day)}
        new: list[dict] = []
        todays = [*quests.daily_quests(day), quests.DAILY_ALL]
        for _ in range(4):  # badges, coins and daily counts are quests about quests: until nothing changes
            m = metrics(user_id, day)
            before = len(new)
            for quest in quests.PERMANENT:
                if quest.id not in done and m.get(quest.metric, 0) >= quest.goal:
                    if result := _complete(user_id, quest, "", now, fresh):
                        new.append(result)
                    done.add(quest.id)
            for quest in todays:
                if quest.id not in today and m.get(quest.metric, 0) >= quest.goal:
                    if result := _complete(user_id, quest, day, now, fresh):
                        new.append(result)
                    today.add(quest.id)
            if len(new) == before:
                break
        if fresh and new:
            _notify(user_id, "welcome", {
                "badges": sum(1 for q in new if q.get("rarity")),
                "quests": len(new),
                "coins": sum(q["coins"] for q in new),
            }, now)
    return new


def catch_up() -> None:
    """Evaluates every account that hasn't been yet (after the Gamecenter went live), so the
    directory shows everyone's badges, not only of those who came by since."""
    for row in _all(
        "SELECT u.id FROM users u LEFT JOIN wallets w ON w.user_id = u.id WHERE w.ready IS NULL OR w.ready = 0 LIMIT 200"
    ):
        try:
            evaluate(row[0])
        except Exception:
            log.exception("gamify catch-up failed")


def quest_board(user_id: int | None, now: int | None = None) -> dict:
    """Today's quests and the permanent ones, with the player's progress (None for guests)."""
    now = now if now is not None else daily.now_ms()
    day = daily.day_of(now)
    m = metrics(user_id, day) if user_id is not None else {}
    done: dict[tuple[str, str], int] = {}
    if user_id is not None:
        done = {(r["quest"], r["period"]): r["at_ms"] for r in _all(
            "SELECT quest, period, at_ms FROM quests_done WHERE user_id = ? AND (period = '' OR period = ?)", user_id, day,
        )}

    def entry(quest: Quest, period: str) -> dict:
        at = done.get((quest.id, period))
        out = {**quest.public(), "doneAt": at}
        if user_id is not None:
            out["progress"] = min(quest.goal, m.get(quest.metric, 0))
            if quest.after and (quest.after, "") not in done and at is None:
                out["locked"] = True
        return out

    return {
        "day": day,
        "nextAt": daily.start_ms(daily.shift(day, 1)),
        "daily": [entry(q, day) for q in quests.daily_quests(day)],
        "bonus": entry(quests.DAILY_ALL, day),
        "permanent": [entry(q, "") for q in quests.PERMANENT],
        "rarities": quests.RARITY_COINS,
    }


# ---------- hooks of the games ----------


def _guarded(name: str, fn, *args) -> None:
    """Runs a hook inside the game's transaction without ever spoiling the game's result."""
    try:
        with db.transaction(), db.savepoint("gamify"):
            fn(*args)
    except Exception:
        log.exception("gamify %s failed", name)


def _reward_run(run: sqlite3.Row) -> None:
    user_id = run["user_id"]
    if run["status"] == "abandoned":
        return
    now = run["finished_ms"] or daily.now_ms()
    day = daily.day_of(now)
    mark_active(user_id, day)
    kind = f"play:{run['game']}"
    late = wallet.count_since(user_id, kind, daily.start_ms(day)) >= rewards.FULL_PER_DAY
    best = None
    if run["game"] == "snake":
        best = _one(
            "SELECT MAX(score) FROM runs WHERE user_id = ? AND game = 'snake' AND status = 'done' AND id != ?",
            user_id, run["id"],
        )[0]
    lines = rewards.for_run(dict(run), late=late, best_before=best)
    if lines:
        detail = {"game": run["game"], "mode": run["mode"], "difficulty": run["difficulty"], "lines": lines}
        wallet.book(user_id, rewards.total(lines), kind, run["id"], detail, now)
    evaluate(user_id, now)


def run_finished(run: sqlite3.Row) -> None:
    """A run of an account has ended (won, lost, done or abandoned), exactly once."""
    if run["user_id"] is not None:
        _guarded("run", _reward_run, run)


def run_reward(run: sqlite3.Row) -> dict | None:
    """The coins a finished run brought, for its result card."""
    if run["user_id"] is None or run["status"] == "playing":
        return None
    row = wallet.booking(run["user_id"], f"play:{run['game']}", run["id"])
    if not row:
        return {"coins": 0, "lines": []}
    detail = json.loads(row["detail"])
    return {"coins": row["amount"], "lines": detail.get("lines", []), "balance": row["balance"]}


def _reward_match(game: str, match_id: str, mode: str, seats: list[dict], now: int) -> None:
    day = daily.day_of(now)
    for seat in seats:
        user_id = seat["user_id"]
        if user_id is None or not db.user_by_id(user_id):
            continue
        mark_active(user_id, day)
        if seat["eligible"]:
            kind = f"play:{game}"
            late = wallet.count_since(user_id, kind, daily.start_ms(day)) >= rewards.FULL_PER_DAY
            lines = rewards.for_match(game, mode, seat["outcome"], late)
            coins = rewards.total(lines)
            detail = {"game": game, "mode": mode, "outcome": seat["outcome"], "lines": lines}
            if wallet.book(user_id, coins, kind, match_id, detail, now) and coins:
                _notify(user_id, "reward", {"game": game, "outcome": seat["outcome"], "coins": coins, "lines": lines}, now)
        evaluate(user_id, now)


def match_finished(game: str, match_id: str, mode: str, seats: list[dict], now: int) -> None:
    """A match has been stored as finished (once). `seats`: user_id, outcome (win, draw, loss)
    and eligible (played long enough and not left: the store functions decide that)."""
    _guarded("match", _reward_match, game, match_id, mode, seats, now)


def _reward_tournament(game: str, tid: str, places: list[tuple[int | None, int]], now: int) -> None:
    for user_id, place in places:
        if user_id is None or not db.user_by_id(user_id):
            continue
        lines = rewards.for_tournament(place)
        if lines:
            coins = rewards.total(lines)
            if wallet.book(user_id, coins, "tournament", f"{game}:{tid}", {"game": game, "place": place, "lines": lines}, now):
                _notify(user_id, "reward", {"game": game, "tournament": True, "place": place, "coins": coins, "lines": lines}, now)
        evaluate(user_id, now)


def _reward_pasch(user_id: int, ref: str, now: int) -> None:
    if not db.user_by_id(user_id):
        return
    late = wallet.count_since(user_id, "pasch-roll", daily.start_ms(daily.day_of(now))) >= rewards.FULL_PER_DAY
    coins = round(rewards.PASCH_COINS * (rewards.LATE_RATE if late else 1))
    if wallet.book(user_id, coins, "pasch-roll", ref, {"game": "pixel-pasch", "late": late}, now):
        _notify(user_id, "reward", {"game": "pixel-pasch", "pasch": True, "coins": coins}, now)
    evaluate(user_id, now)


def pasch_rolled(user_id: int | None, game_id: str, version: int, now: int) -> None:
    """A Pixel-Pasch (five of a kind) was just rolled in a game: its coins, once per roll."""
    if user_id is not None:
        _guarded("pasch", _reward_pasch, user_id, f"{game_id}:{version}", now)


# ---------- Daily Coins ----------


def daily_view(user_id: int, now: int | None = None) -> dict:
    """Today's Daily Coins: claimed already or not, what they pay, the streak, the next claim."""
    now = now if now is not None else daily.now_ms()
    day = daily.day_of(now)
    w = wallet.get(user_id)
    last, streak = (w["daily_day"], w["daily_streak"]) if w else (None, 0)
    claimed = last == day
    going = claimed or last == daily.shift(day, -1)
    # the streak that today's claim makes (or made)
    today = streak if claimed else (streak + 1 if going else 1)
    return {
        "claimed": claimed,
        # the day in a row that today's claim makes (or made): 1 after a gap
        "streak": today,
        "amount": rewards.daily_coins(today),
        "next": rewards.daily_coins(today + 1),
        "max": rewards.DAILY_MAX,
        "nextAt": daily.start_ms(daily.shift(day, 1)),
    }


def claim_daily(user_id: int, now: int | None = None) -> dict:
    """Claims today's Daily Coins (409 if done today): a day after the last claim continues the
    streak (+DAILY_STEP), a gap starts it again at DAILY_START."""
    now = now if now is not None else daily.now_ms()
    day = daily.day_of(now)
    with db.transaction():
        wallet.ensure(user_id, now)
        view = daily_view(user_id, now)
        if view["claimed"]:
            raise ApiError(409, "Die Daily Coins von heute hast du schon abgeholt.")
        streak = view["streak"]
        wallet.book(user_id, view["amount"], "daily", day, {"streak": streak}, now)
        _run("UPDATE wallets SET daily_day = ?, daily_streak = ? WHERE user_id = ?", day, streak, user_id)
        new = evaluate(user_id, now)
    return {**daily_view(user_id, now), "coins": view["amount"], "balance": wallet.balance(user_id), "quests": new}


def tournament_finished(game: str, tid: str, places: list[tuple[int | None, int]], now: int) -> None:
    _guarded("tournament", _reward_tournament, game, tid, places, now)


# ---------- stakes of multiplayer lobbies ----------

# coins every seat puts in at the start (0: none); the winner takes the pot. CUSTOM: every
# player enters their own amount in the lobby (a "custom pot", 0 to PLEDGE_MAX)
CUSTOM = -1
STAKES = (0, 10, 25, 50, 100, 250, 500, CUSTOM)
PLEDGE_MAX = 1_000_000


def check_stake(stake) -> int:
    if type(stake) is not int or stake not in STAKES:
        raise ApiError(400, "Diesen Einsatz gibt es nicht.")
    return stake


def check_pledge(stake: int, user_id: int | None, amount) -> int:
    """An amount a player puts into a custom pot (lobby message "pledge")."""
    if stake != CUSTOM:
        raise ApiError(409, "Hier gibt es keinen eigenen Pot.")
    if user_id is None:
        raise ApiError(409, "Um Coins spielen nur Konten.")
    if type(amount) is not int or not 0 <= amount <= PLEDGE_MAX:
        raise ApiError(400, f"Dein Einsatz muss zwischen 0 und {PLEDGE_MAX:,} Coins liegen.".replace(",", "."))
    return amount


def take_stakes(game: str, game_id: str, user_ids: list[int | None], stake: int, now: int, pledges: list[int] | None = None) -> None:
    """Every seat pays its stake, in the transaction that stores the new game (all or nobody):
    the same for all, or with CUSTOM each their own `pledges` (aligned with `user_ids`).
    ApiError 409 if a guest sits there or someone has too few coins (named)."""
    if stake == CUSTOM:
        amounts = [(pledges or [])[i] if i < len(pledges or []) else 0 for i in range(len(user_ids))]
    else:
        amounts = [stake] * len(user_ids)
    if not any(amounts):
        return
    if any(u is None for u in user_ids):
        raise ApiError(409, "Um Coins spielen nur Konten.")
    with db.transaction():
        short = [db.user_by_id(u)["name"] for u, a in zip(user_ids, amounts) if a and wallet.balance(u) < a]
        if short:
            raise ApiError(409, f"Für den Einsatz fehlen Coins: {', '.join(short)}.")
        for u, a in zip(user_ids, amounts):
            if a:
                wallet.book(u, -a, "stake", f"{game}:{game_id}", {"game": game, "stake": a, "custom": stake == CUSTOM}, now)


def staked(game: str, game_id: str) -> int:
    """The stake of a game as it was booked: per seat, CUSTOM for a custom pot, 0 for none."""
    rows = _all("SELECT amount, detail FROM coin_tx WHERE kind = 'stake' AND ref = ?", f"{game}:{game_id}")
    if not rows:
        return 0
    if any(json.loads(r["detail"]).get("custom") for r in rows):
        return CUSTOM
    return max(-r["amount"] for r in rows)


def pledges_of(game: str, game_id: str, user_ids: list[int | None]) -> list[int]:
    """What each seat put in, as booked (for a custom pot after a restart: its rematch)."""
    paid = {r["user_id"]: -r["amount"] for r in _all("SELECT user_id, amount FROM coin_tx WHERE kind = 'stake' AND ref = ?", f"{game}:{game_id}")}
    return [paid.get(u, 0) if u is not None else 0 for u in user_ids]


def pot_of(game: str, game_id: str) -> int:
    """All the stakes of a game put together, as booked."""
    return _one("SELECT COALESCE(SUM(-amount), 0) FROM coin_tx WHERE kind = 'stake' AND ref = ?", f"{game}:{game_id}")[0]


def _settle(game: str, game_id: str, winners: list[int | None], now: int) -> None:
    ref = f"{game}:{game_id}"
    paid = _all("SELECT user_id, -amount AS amount FROM coin_tx WHERE kind = 'stake' AND ref = ? ORDER BY id", ref)
    if not paid:
        return
    pot = sum(r["amount"] for r in paid)
    alive = [w for w in dict.fromkeys(winners) if w is not None and db.user_by_id(w)]
    if alive:  # the pot to the winner, shared on a tie (the first ones get the odd coins)
        share, odd = divmod(pot, len(alive))
        for i, user_id in enumerate(alive):
            coins = share + (1 if i < odd else 0)
            if wallet.book(user_id, coins, "pot", ref, {"game": game, "pot": pot, "winners": len(alive)}, now):
                _notify(user_id, "reward", {"game": game, "pot": True, "coins": coins}, now)
        return
    for r in paid:  # a draw or no result: everyone gets their stake back
        if db.user_by_id(r["user_id"]):
            wallet.book(r["user_id"], r["amount"], "stake-back", ref, {"game": game}, now)


def settle_stakes(game: str, game_id: str, winners: list[int | None], now: int) -> None:
    """The end of a game with stakes (finished or aborted, once): the pot to the winners, or the
    stakes back without one. Works from the bookings, so a restart in between changes nothing."""
    _guarded("stakes", _settle, game, game_id, winners, now)


# ---------- notifications ----------


def _public_note(row: sqlite3.Row) -> dict:
    return {"id": row["id"], "kind": row["kind"], "data": json.loads(row["data"]), "at": row["at_ms"], "seen": bool(row["seen"])}


def notifications(user_id: int, after: int = 0, limit: int = 30) -> list[dict]:
    if after:
        rows = _all("SELECT * FROM notifications WHERE user_id = ? AND id > ? ORDER BY id LIMIT ?", user_id, after, limit)
    else:
        rows = list(reversed(_all("SELECT * FROM notifications WHERE user_id = ? ORDER BY id DESC LIMIT ?", user_id, limit)))
    return [_public_note(r) for r in rows]


def unseen(user_id: int) -> int:
    return _one("SELECT COUNT(*) FROM notifications WHERE user_id = ? AND seen = 0", user_id)[0]


def mark_seen(user_id: int, up_to: int) -> None:
    _run("UPDATE notifications SET seen = 1 WHERE user_id = ? AND id <= ? AND seen = 0", user_id, up_to)


NOTIFICATIONS_KEEP = 200


def purge_notifications(user_id: int) -> None:
    """Keeps the newest NOTIFICATIONS_KEEP per account (the history is a convenience, the
    bookings are the record)."""
    _run(
        """DELETE FROM notifications WHERE user_id = ? AND id <= (
               SELECT id FROM notifications WHERE user_id = ? ORDER BY id DESC LIMIT 1 OFFSET ?)""",
        user_id, user_id, NOTIFICATIONS_KEEP,
    )


# ---------- players and profiles ----------


def wallet_view(user_id: int) -> dict:
    w = wallet.get(user_id)
    earned = w["earned"] if w else 0
    return {"balance": w["balance"] if w else 0, "earned": earned, "level": level(earned)}


def directory(query: str | None = None, limit: int = 300) -> list[dict]:
    """Accounts that show their name on leaderboards, with their key figures (best first)."""
    like = f"%{query.strip()}%" if query and query.strip() else "%"
    rows = _all(
        """SELECT u.id, u.name, u.created_at, COALESCE(w.earned, 0) AS earned,
                  (SELECT COUNT(*) FROM badges b WHERE b.user_id = u.id) AS badges,
                  (SELECT COUNT(*) FROM quests_done q WHERE q.user_id = u.id) AS quests
           FROM users u LEFT JOIN wallets w ON w.user_id = u.id
           WHERE u.leaderboards = 1 AND u.name LIKE ?
           ORDER BY earned DESC, badges DESC, u.name COLLATE NOCASE LIMIT ?""",
        like, limit,
    )
    rank = {q.id: i for i, q in enumerate(quests.PERMANENT)}
    order = {r: i for i, r in enumerate(reversed(quests.RARITIES))}
    showcase: dict[int, list[str]] = defaultdict(list)
    if rows:
        ids = [r["id"] for r in rows]
        found = _all(f"SELECT user_id, badge FROM badges WHERE user_id IN ({','.join('?' * len(ids))})", *ids)
        for b in found:
            if b["badge"] in quests.BY_ID:
                showcase[b["user_id"]].append(b["badge"])
    out = []
    for r in rows:
        top = sorted(showcase[r["id"]], key=lambda b: (order[quests.BY_ID[b].rarity], -rank[b]))[:3]
        out.append({
            "name": r["name"], "since": r["created_at"][:10], "earned": r["earned"], "level": level(r["earned"])["level"],
            "badges": r["badges"], "quests": r["quests"], "showcase": top,
        })
    return out


def profile(user: sqlite3.Row, mine: bool) -> dict:
    user_id = user["id"]
    now = daily.now_ms()
    day = daily.day_of(now)
    view = wallet_view(user_id)
    m = metrics(user_id, day)
    badges = {r["badge"]: r["at_ms"] for r in _all("SELECT badge, at_ms FROM badges WHERE user_id = ?", user_id)}
    permanent = []
    for q in quests.PERMANENT:
        entry = {**q.public(), "progress": min(q.goal, m.get(q.metric, 0)), "doneAt": badges.get(q.id)}
        if q.after and q.after not in badges and q.id not in badges:
            entry["locked"] = True
        permanent.append(entry)
    rating = _one("SELECT rating, peak, games FROM chess_ratings WHERE user_id = ?", user_id)
    stats = {
        "wordle": {"won": m.get("won.wordle", 0)},
        "sudoku": {"won": m.get("won.sudoku", 0), "hard": m.get("won.sudoku.hard", 0), "clean": m.get("sudoku.clean", 0)},
        "puzzles": {"won": m.get("won.puzzles", 0)},
        "pixelsweeper": {"won": m.get("won.pixelsweeper", 0), "hard": m.get("won.pixelsweeper.hard", 0)},
        "snake": {"rounds": m.get("snake.rounds", 0), "best": m.get("snake.best", 0)},
        "chess": {"won": m.get("won.chess", 0), "rating": rating["rating"] if rating and rating["games"] else None},
        "pixel-pasch": {"won": m.get("won.pixel-pasch", 0), "five": m.get("pasch.five", 0)},
        "pixel-ships": {"won": m.get("won.pixel-ships", 0)},
    }
    return {
        "name": user["name"],
        "since": user["created_at"][:10],
        "me": mine,
        **({"balance": view["balance"]} if mine else {}),
        "earned": view["earned"],
        "level": view["level"],
        "badges": len(badges),
        "questsDone": len(badges) + m.get("quests.daily", 0),
        "dailyDone": m.get("quests.daily", 0),
        "matches": {"played": m.get("mp.played", 0), "won": m.get("mp.won", 0), "rivals": m.get("mp.rivals", 0)},
        "active": {"best": m.get("active.best", 0), "current": m.get("active.current", 0)},
        "streakBest": m.get("streak.best", 0),
        "gamesPlayed": m.get("games.played", 0),
        "stats": stats,
        "permanent": permanent,
    }


# ---------- export ----------


def export(user_id: int) -> dict:
    w = wallet.get(user_id)
    return {
        "coins": {"stand": w["balance"] if w else 0, "verdient": w["earned"] if w else 0},
        "buchungen": [
            {"betrag": r["amount"], "standDanach": r["balance"], "art": r["kind"], "bezug": r["ref"],
             "details": json.loads(r["detail"]), "amMs": r["at_ms"]}
            for r in _all("SELECT * FROM coin_tx WHERE user_id = ? ORDER BY id", user_id)
        ],
        "quests": [
            {"quest": r["quest"], "tag": r["period"] or None, "coins": r["reward"], "amMs": r["at_ms"]}
            for r in _all("SELECT * FROM quests_done WHERE user_id = ? ORDER BY at_ms", user_id)
        ],
        "abzeichen": [{"abzeichen": r["badge"], "amMs": r["at_ms"]} for r in _all("SELECT * FROM badges WHERE user_id = ?", user_id)],
        "spieltage": [r[0] for r in _all("SELECT day FROM active_days WHERE user_id = ? ORDER BY day", user_id)],
        "spielautomat": [
            {"einsatz": r["bet"], "gewinn": r["payout"], "walzen": r["reels"].split(","), "amMs": r["at_ms"]}
            for r in _all("SELECT * FROM slot_spins WHERE user_id = ? ORDER BY id", user_id)
        ],
        "gigaAutomat": [
            {"einsatz": r["bet"], "gewinn": r["win"], "nachRisiko": r["payout"], "risikoRunden": r["gamble"],
             "freispiele": r["free"], "amMs": r["at_ms"]}
            for r in _all("SELECT * FROM giga_spins WHERE user_id = ? ORDER BY id", user_id)
        ],
        "blackjack": [
            {"einsatz": r["bet"], "gesetzt": r["staked"], "zurueck": r["payout"], "ergebnis": r["label"],
             "karten": {"bank": st["dealer"], "haende": [h["cards"] for h in st["hands"]]} if r["done_ms"] else None,
             "amMs": r["at_ms"]}
            for r in _all("SELECT * FROM bj_hands WHERE user_id = ? ORDER BY id", user_id)
            for st in [json.loads(r["state"])]
        ],
        "roulette": [
            {"tisch": r["table_id"], "zahl": r["number"], "gesetzt": r["staked"], "zurueck": r["payout"],
             "einsaetze": json.loads(r["bets"]), "spieler": r["players"], "amMs": r["at_ms"]}
            for r in _all("SELECT * FROM rl_rounds WHERE user_id = ? ORDER BY id", user_id)
        ],
        "benachrichtigungen": [
            {"art": r["kind"], "daten": json.loads(r["data"]), "amMs": r["at_ms"], "gesehen": bool(r["seen"])}
            for r in _all("SELECT * FROM notifications WHERE user_id = ? ORDER BY id", user_id)
        ],
    }
