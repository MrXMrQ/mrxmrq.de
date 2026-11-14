"""How many coins a game is worth: one table and one calculation for every game (docs/gamecenter.md).

The amounts were tripled on 2026-11-14 (one game should be worth about one slot spin); the
casino, the permanent quests and the level curve stayed as they were.

Nothing here touches the database. gamify.py hands in a finished run or match (as the server
stored it, never figures from the browser) and books what `for_run` / `for_match` return.

A reward is a list of lines that add up, so the result card can show where the coins come from:
`base` for the game (the daily puzzle pays more than free play, harder levels pay more), `speed`
for a fast solve (linear between a fast and a slow time per level), a bonus for a clean game
(`clean`, `tries`, `best`), and `limit` when free play is over the day's full-reward count.
"""

from dataclasses import dataclass, field

# harder levels pay more: base × factor
LEVELS = {"easy": 1.0, "medium": 1.5, "hard": 2.2, "expert": 3.0, "malte": 4.0}
SWEEPER_LEVELS = {"easy": 1.0, "medium": 1.5, "hard": 2.5}

# free play and multiplayer: this many rewarded games per game and day pay fully, then LATE_RATE
FULL_PER_DAY = 10
LATE_RATE = 0.2

# Pixel-Pasch: rolling five of a kind (a "Pixel-Pasch") pays at once, like the rest FULL_PER_DAY
# times a day in full, then LATE_RATE
PASCH_COINS = 1500

# Daily Coins: claimed once a day; the first day DAILY_START, every day in a row DAILY_STEP more,
# at most DAILY_MAX; a day without claiming starts again at DAILY_START
DAILY_START = 150
DAILY_STEP = 30
DAILY_MAX = 20_000


def daily_coins(streak: int) -> int:
    """What the `streak`-th day in a row pays (1: the first)."""
    return min(DAILY_MAX, DAILY_START + DAILY_STEP * (max(1, streak) - 1))


# a lost daily puzzle that was played to its end (not given up within seconds)
LOSS_COINS = 9
LOSS_MIN_MS = 60_000


@dataclass(frozen=True)
class RunRule:
    base: int
    levels: dict[str, float] | None = None
    # (fast, slow) solve times in ms per level ("" without levels): the full speed bonus at
    # `fast` or quicker, nothing at `slow` or slower
    pace: dict[str, tuple[int, int]] = field(default_factory=dict)
    speed: float = 0.5  # the speed bonus at most, as a share of the base
    clean: float = 0.25  # bonus share for a clean game (no mistakes, no help)
    daily: bool = False  # once a day: no daily limit, lost games give LOSS_COINS


RUNS: dict[tuple[str, str], RunRule] = {
    ("wordle", "daily"): RunRule(36, daily=True, speed=0, clean=0),
    # the daily Sudoku is never the Malte mode (16 × 16, free games only)
    ("sudoku", "daily"): RunRule(
        45, {k: v for k, v in LEVELS.items() if k != "malte"}, daily=True,
        pace={"easy": (180_000, 900_000), "medium": (300_000, 1_500_000), "hard": (480_000, 2_400_000), "expert": (720_000, 3_600_000)},
    ),
    ("sudoku", "free"): RunRule(
        24, LEVELS,
        pace={"easy": (180_000, 900_000), "medium": (300_000, 1_500_000), "hard": (480_000, 2_400_000), "expert": (720_000, 3_600_000),
              "malte": (1_200_000, 5_400_000)},
    ),
    ("puzzles", "daily"): RunRule(36, daily=True, pace={"": (60_000, 600_000)}),
    ("pixelsweeper", "daily"): RunRule(
        36, SWEEPER_LEVELS, daily=True, clean=0,
        pace={"easy": (30_000, 180_000), "medium": (120_000, 600_000), "hard": (420_000, 1_800_000)},
    ),
    ("pixelsweeper", "free"): RunRule(
        15, SWEEPER_LEVELS, clean=0,
        pace={"easy": (30_000, 180_000), "medium": (120_000, 600_000), "hard": (420_000, 1_800_000)},
    ),
}

# Wordle: per try left over when solved
WORDLE_TRY = 9
WORDLE_TRIES = 6

# Snake: SNAKE_COINS coins per SNAKE_PER points, at most SNAKE_MAX, and a bonus for a new personal best
SNAKE_COINS = 3
SNAKE_PER = 2
SNAKE_MAX = 120
SNAKE_BEST = 30
SNAKE_BEST_MIN = 10  # a "personal best" of 3 points is not worth a bonus

# Multiplayer: playing a match to its end, and winning it; ranked and tournament games pay more
MATCHES = {
    "chess": {"play": 18, "win": 36, "draw": 18, "min_plies": 10},
    "pixel-pasch": {"play": 18, "win": 36, "min_filled": 6},
    "pixel-ships": {"play": 18, "win": 36, "min_turns": 10},
}
MATCH_MODES = {"ranked": 1.5, "tournament": 1.5}
TOURNAMENT = {1: 180, 2: 75}


def _round(x: float) -> int:
    return int(x + 0.5)


def _late(lines: list[dict], late: bool) -> list[dict]:
    if late:
        total = sum(line["coins"] for line in lines)
        lines.append({"id": "limit", "coins": -(total - int(total * LATE_RATE))})
    return lines


def total(lines: list[dict]) -> int:
    return max(0, sum(line["coins"] for line in lines))


def speed_share(rule: RunRule, level: str | None, duration_ms: int | None) -> float:
    pace = rule.pace.get(level or "")
    if not pace or duration_ms is None:
        return 0.0
    fast, slow = pace
    return max(0.0, min(1.0, (slow - duration_ms) / (slow - fast)))


def for_run(run: dict, late: bool = False, best_before: int | None = None) -> list[dict]:
    """The lines of a finished run (a row of `runs` as a dict). `late`: free play over the day's
    full count; `best_before`: Snake's best score before this round."""
    game, mode, status = run["game"], run["mode"], run["status"]
    if game == "snake":
        if status != "done":
            return []
        score = run["score"] or 0
        lines = [{"id": "score", "coins": min(SNAKE_MAX, score // SNAKE_PER * SNAKE_COINS)}]
        if best_before is not None and score > best_before and score >= SNAKE_BEST_MIN:
            lines.append({"id": "best", "coins": SNAKE_BEST})
        return _late([line for line in lines if line["coins"]], late)
    rule = RUNS.get((game, mode))
    if not rule:
        return []
    if status == "lost":
        long_enough = (run["duration_ms"] or 0) >= LOSS_MIN_MS or game == "wordle"
        return [{"id": "played", "coins": LOSS_COINS}] if rule.daily and long_enough else []
    if status != "won":
        return []
    level = run["difficulty"]
    factor = (rule.levels or {}).get(level, 1.0)
    base = _round(rule.base * factor)
    lines = [{"id": "base", "coins": base}]
    if rule.speed:
        if bonus := _round(base * rule.speed * speed_share(rule, level, run["duration_ms"])):
            lines.append({"id": "speed", "coins": bonus})
    if game == "wordle":
        if bonus := WORDLE_TRY * (WORDLE_TRIES - (run["attempts"] or WORDLE_TRIES)):
            lines.append({"id": "tries", "coins": bonus})
    elif rule.clean and not run["mistakes"] and not run["hints"]:
        if bonus := _round(base * rule.clean):
            lines.append({"id": "clean", "coins": bonus})
    return _late(lines, late and not rule.daily)


def for_match(game: str, mode: str, outcome: str, late: bool = False) -> list[dict]:
    """A finished match: `outcome` is win, draw or loss (gamify.py checks it was really played)."""
    rule = MATCHES[game]
    factor = MATCH_MODES.get(mode, 1.0)
    lines = [{"id": "match", "coins": _round(rule["play"] * factor)}]
    if outcome == "win":
        lines.append({"id": "win", "coins": _round(rule["win"] * factor)})
    elif outcome == "draw" and rule.get("draw"):
        lines.append({"id": "draw", "coins": _round(rule["draw"] * factor)})
    return _late(lines, late)


def for_tournament(place: int) -> list[dict]:
    coins = TOURNAMENT.get(place, 0)
    return [{"id": f"place{place}", "coins": coins}] if coins else []


# ---------- what the games show before they start ----------


def _span(rule: RunRule, game: str, factor: float) -> dict:
    """The fewest and the most coins a solve at one level brings."""
    base = _round(rule.base * factor)
    extra = WORDLE_TRY * (WORDLE_TRIES - 1) if game == "wordle" else _round(base * rule.speed) + _round(base * rule.clean)
    return {"min": base, "max": base + extra}


def _range(rule: RunRule, game: str) -> dict:
    spans = {level: _span(rule, game, f) for level, f in (rule.levels or {"": 1.0}).items()}
    out = {"min": min(s["min"] for s in spans.values()), "max": max(s["max"] for s in spans.values())}
    if rule.levels:
        out["levels"] = spans
    return out


def catalog() -> dict:
    """Per game and mode the coins it can bring, and the rules behind them, for the pages."""
    games: dict[str, dict] = {}
    for (game, mode), rule in RUNS.items():
        games.setdefault(game, {})[mode] = {
            **_range(rule, game),
            "speed": rule.speed > 0 and bool(rule.pace),
            "clean": rule.clean > 0 and game != "wordle",
            "tries": WORDLE_TRY if game == "wordle" else 0,
            "loss": LOSS_COINS if rule.daily else 0,
            "limit": None if rule.daily else FULL_PER_DAY,
        }
    games["snake"] = {"endless": {"min": 0, "max": SNAKE_MAX + SNAKE_BEST, "per": SNAKE_PER, "coins": SNAKE_COINS, "best": SNAKE_BEST, "limit": FULL_PER_DAY}}
    for game, rule in MATCHES.items():
        high = max(MATCH_MODES.values())
        games[game] = {
            "match": {
                "min": rule["play"], "max": _round((rule["play"] + rule["win"]) * high),
                "play": rule["play"], "win": rule["win"], "draw": rule.get("draw", 0),
                "modes": MATCH_MODES, "limit": FULL_PER_DAY, "tournament": TOURNAMENT,
            }
        }
    return {"games": games, "lateRate": LATE_RATE, "fullPerDay": FULL_PER_DAY}
