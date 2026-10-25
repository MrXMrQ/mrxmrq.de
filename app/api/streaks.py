"""Daily streaks, derived from solved daily puzzles only (never from anything the browser sends).

Rules:
- solving today's puzzle continues the streak if yesterday's was solved too, otherwise starts at 1
- a day without a solved puzzle breaks the streak (it shows as 0 from the day after the gap)
- solving the same day twice changes nothing; failed and abandoned games never count
"""

from dataclasses import dataclass

import daily
import gamedb


@dataclass(frozen=True)
class Streak:
    current: int = 0
    best: int = 0
    total: int = 0
    last_day: str | None = None


def advance(streak: Streak, day: str) -> Streak:
    """The streak after solving the daily puzzle of `day`."""
    if streak.last_day is not None and day <= streak.last_day:
        return streak  # already counted (or an older day: never rewrites history)
    current = streak.current + 1 if streak.last_day == daily.shift(day, -1) else 1
    return Streak(current, max(streak.best, current), streak.total + 1, day)


def derive(days: list[str]) -> Streak:
    """The streak from the full list of solved days (oldest first); same result as advancing."""
    streak = Streak()
    for day in days:
        streak = advance(streak, day)
    return streak


def shown(streak: Streak, today: str) -> int:
    """Current streak as of today: still alive while yesterday or today was solved."""
    if streak.last_day is None or streak.last_day < daily.shift(today, -1):
        return 0
    return streak.current


def load(user_id: int, game: str) -> Streak:
    row = gamedb.streak(user_id, game)
    return Streak(row["current"], row["best"], row["total"], row["last_day"]) if row else Streak()


def record(user_id: int, game: str, day: str) -> Streak:
    """Counts a solved daily puzzle; call inside the transaction that finishes the run."""
    streak = advance(load(user_id, game), day)
    gamedb.set_streak(user_id, game, streak.current, streak.best, streak.total, streak.last_day)
    return streak


def public(streak: Streak, today: str) -> dict:
    return {
        "current": shown(streak, today),
        "best": streak.best,
        "total": streak.total,
        "lastDay": streak.last_day,
        "today": streak.last_day == today,
    }
