"""Giga-Slots: the Gamecenter's big machine, a 10 × 10 grid decided entirely on the server.

How a spin works (docs/gamecenter.md, "Giga-Slots"):
- Every cell is drawn on its own from WEIGHTS: ten reels of ten. Four or more equal symbols in a
  row, a column or a diagonal are a winning **line** and pay by length (PAYS). The totem is a joker
  in any line; skulls pay nothing and only stand in the way.
- **Patterns** multiply a line: crossing another winning line (Kreuz ×2), three or more lines
  through one cell (Stern ×4), all ten cells (Volle Linie ×5). They stack.
- **Tumble**: winning lines vanish, everything above falls down, new cells drop in from the top,
  and whatever lines up now pays again, until nothing does.
- **Orbs** carry a multiplier (×2 … ×100). If the tumble won anything, the orbs left on the grid
  add up and multiply the whole win.
- **Crowns**: four or more on the grid start **free spins** (10/12/15). There every orb adds to a
  multiplier that stays for the rest of the round; three crowns in a free spin give five more.
- One spin never pays more than CAP times the bet.

The point of this machine is the swing: most spins lose, some pay back a part of the bet, and very
rarely the orbs and free spins turn a spin into thousands of times the bet. `simulate()` measures
it (scripts/giga-sim.py): about 93 % of the bets come back, a third of the spins win something
(most of them less than the bet), one in 470 starts free spins, one in 8000 pays 500 times the bet
or more. Coins are play money only (no money value in or out).
"""

import random

COLS = ROWS = 10
CELLS = COLS * ROWS

PAYING = ("heart", "bell", "star", "emerald", "diamond")  # low to high
WILD = "totem"
CROWN = "crown"
SKULL = "skull"
ORB = "orb"  # on the grid as "orb:<value>"

# how often each kind of cell comes up (relative)
WEIGHTS = {
    SKULL: 380,
    "heart": 160,
    "bell": 140,
    "star": 115,
    "emerald": 85,
    "diamond": 55,
    WILD: 8,
    CROWN: 5,
    ORB: 3,
}
# in free spins: fewer skulls, more orbs and jokers (crowns stay as rare)
FREE_WEIGHTS = {**WEIGHTS, SKULL: 300, WILD: 10, ORB: 10}
ORB_VALUES = {2: 400, 3: 250, 5: 160, 10: 90, 25: 40, 50: 12, 100: 4}

MIN_RUN = 4
# length of a line from LENGTHS[0] on -> hundredths of the bet, per symbol
LENGTHS = (4, 5, 6, 7, 8, 9, 10)
PAYS = {
    "heart":   (30, 65, 140, 325, 800, 2200, 6500),
    "bell":    (35, 80, 200, 500, 1100, 2750, 10000),
    "star":    (50, 140, 275, 650, 1650, 4000, 13500),
    "emerald": (80, 200, 500, 1100, 2750, 6500, 27500),
    "diamond": (125, 325, 800, 2200, 5500, 13500, 65000),
}
# two winning lines through one cell (Kreuz), three or more (Stern), all ten in a line
PATTERNS = {"cross": 2, "star": 4, "fullline": 5}

FREE_SPINS = {4: 10, 5: 12, 6: 15}  # crowns -> free spins (6 or more: 15)
RETRIGGER = (3, 5)  # crowns in a free spin -> more spins
MAX_FREE = 50
CAP = 5000  # times the bet, at most, for one spin with everything in it
MAX_STEPS = 40  # a tumble never goes on longer (it practically never gets near)

BETS = (10, 50, 100, 250, 500, 1000, 2500, 5000, 10000, 20000)
GAP_MS = 1200  # a spin takes at least this long on screen; faster requests are refused
GAMBLE_MAX = 5  # "double or nothing" at most this often on one win
GAMBLE_MS = 10 * 60 * 1000  # and only within these ten minutes

_random = random.SystemRandom()
_ORBS = tuple(ORB_VALUES)
_ORB_W = tuple(ORB_VALUES.values())


def draw(rng: random.Random, n: int, weights: dict[str, int]) -> list[str]:
    cells = rng.choices(tuple(weights), tuple(weights.values()), k=n)
    return [f"orb:{rng.choices(_ORBS, _ORB_W)[0]}" if c == ORB else c for c in cells]


def pays(symbol: str, length: int) -> int:
    """Hundredths of the bet a line of this length pays (before patterns)."""
    return PAYS[symbol][min(length, LENGTHS[-1]) - LENGTHS[0]] if length >= MIN_RUN else 0


def _lines() -> list[list[int]]:
    """Every straight line through the grid with room for a win: rows, columns, both diagonals."""
    out: list[list[int]] = []
    for dr, dc in ((0, 1), (1, 0), (1, 1), (1, -1)):
        for r0 in range(ROWS):
            for c0 in range(COLS):
                # only from the cell where the line enters the grid
                if 0 <= r0 - dr < ROWS and 0 <= c0 - dc < COLS:
                    continue
                line = []
                r, c = r0, c0
                while 0 <= r < ROWS and 0 <= c < COLS:
                    line.append(r * COLS + c)
                    r, c = r + dr, c + dc
                if len(line) >= MIN_RUN:
                    out.append(line)
    return out


LINES = _lines()


def wins(grid: list[str]) -> list[dict]:
    """Every winning line: MIN_RUN or more of one symbol in a row (jokers count as any), in a row,
    a column or a diagonal; with its cells in order, patterns and hundredths of the bet."""
    out: list[dict] = []
    for line in LINES:
        for symbol in {grid[i] for i in line} & set(PAYING):
            run: list[int] = []
            for i in [*line, -1]:
                if i >= 0 and grid[i] in (symbol, WILD):
                    run.append(i)
                    continue
                if len(run) >= MIN_RUN and any(grid[j] == symbol for j in run):
                    out.append({"symbol": symbol, "cells": run, "size": len(run)})
                run = []
    # cells that two or more winning lines share make the patterns
    count: dict[int, int] = {}
    for w in out:
        for i in w["cells"]:
            count[i] = count.get(i, 0) + 1
    for w in out:
        found: list[dict] = []
        shared = [i for i in w["cells"] if count[i] > 1]
        if shared:
            pid = "star" if any(count[i] > 2 for i in shared) else "cross"
            found.append({"id": pid, "cells": shared})
        if w["size"] >= COLS:
            found.append({"id": "fullline", "cells": list(w["cells"])})
        factor = 1
        for p in found:
            factor *= PATTERNS[p["id"]]
        w["patterns"] = found
        w["pays"] = pays(w["symbol"], w["size"]) * factor
    return out


def fall(grid: list[str], gone: set[int], rng: random.Random, weights: dict[str, int]) -> list[str]:
    """The cells in `gone` vanish; per column the rest falls down and new cells fill the top."""
    out = list(grid)
    for c in range(COLS):
        keep = [grid[r * COLS + c] for r in range(ROWS) if r * COLS + c not in gone]
        column = draw(rng, ROWS - len(keep), weights) + keep
        for r in range(ROWS):
            out[r * COLS + c] = column[r]
    return out


def orbs(grid: list[str]) -> list[dict]:
    return [{"cell": i, "value": int(s[4:])} for i, s in enumerate(grid) if s.startswith("orb:")]


def tumble(rng: random.Random, weights: dict[str, int] = WEIGHTS) -> dict:
    """One grid and its whole tumble: the steps, the orbs and crowns left at the end, the
    hundredths of the bet won before orbs."""
    grid = draw(rng, CELLS, weights)
    first = grid
    steps: list[dict] = []
    won = 0
    while len(steps) < MAX_STEPS:
        found = wins(grid)
        if not found:
            break
        gone = {i for w in found for i in w["cells"]}
        grid = fall(grid, gone, rng, weights)
        step_pays = sum(w["pays"] for w in found)
        won += step_pays
        steps.append({"wins": found, "pays": step_pays, "grid": grid})
    return {
        "grid": first,
        "steps": steps,
        "base": won,
        "orbs": orbs(grid),
        "crowns": sum(1 for s in grid if s == CROWN),
    }


def spin(rng: random.Random = _random) -> dict:
    """A whole spin with its free spins. Amounts in hundredths of the bet ("c"); the route turns
    them into coins with the real bet."""
    cap = CAP * 100
    base = tumble(rng)
    orb_sum = sum(o["value"] for o in base["orbs"])
    base["multi"] = orb_sum if base["base"] and orb_sum else 1
    base["pays"] = base["base"] * base["multi"]
    total = min(base["pays"], cap)

    free = None
    crowns = base["crowns"]
    if crowns >= min(FREE_SPINS):
        count = FREE_SPINS[min(crowns, max(FREE_SPINS))]
        rounds: list[dict] = []
        multi = 0
        extra = 0
        while len(rounds) < count and total < cap:
            r = tumble(rng, FREE_WEIGHTS)
            multi += sum(o["value"] for o in r["orbs"])
            r["multi"] = max(1, multi) if r["base"] else 1
            r["pays"] = r["base"] * r["multi"]
            r["more"] = 0
            if r["crowns"] >= RETRIGGER[0] and count < MAX_FREE:
                r["more"] = min(RETRIGGER[1], MAX_FREE - count)
                count += r["more"]
                extra += r["more"]
            total = min(total + r["pays"], cap)
            rounds.append(r)
        free = {"count": count, "extra": extra, "rounds": rounds, "multi": multi,
                "pays": sum(r["pays"] for r in rounds)}
    return {"base": base, "free": free, "total": total, "capped": total >= cap}


def label(result: dict) -> str | None:
    """What the spin was, for the list and the quests: giga (≥ 500×), mega (≥ 100×), big (≥ 20×),
    win, part (paid back less than the bet), or None."""
    t = result["total"]
    if not t:
        return None
    if t >= 50000:
        return "giga"
    if t >= 10000:
        return "mega"
    if t >= 2000:
        return "big"
    return "win" if t >= 100 else "part"


def best_pattern(result: dict) -> str | None:
    """The rarest pattern any line of the spin made."""
    found = {
        p["id"]
        for r in [result["base"], *(result["free"]["rounds"] if result["free"] else [])]
        for s in r["steps"] for w in s["wins"] for p in w["patterns"]
    }
    for pid in ("fullline", "star", "cross"):
        if pid in found:
            return pid
    return None


def flip(rng: random.Random = _random) -> str:
    """Double or nothing: a fair coin with a diamond and a skull."""
    return rng.choice(("diamond", "skull"))


def coins(bet: int, hundredths: int) -> int:
    return bet * hundredths // 100


def simulate(n: int, seed: int = 1) -> dict:
    """The machine's figures over n spins (for the tests and for tuning)."""
    rng = random.Random(seed)
    total = hits = part = free = big = mega = giga = capped = 0
    top = 0
    for _ in range(n):
        res = spin(rng)
        t = res["total"]
        total += t
        top = max(top, t)
        hits += t > 0
        part += 0 < t < 100
        free += res["free"] is not None
        big += t >= 2000
        mega += t >= 10000
        giga += t >= 50000
        capped += res["capped"]
    return {
        "spins": n, "rtp": total / 100 / n, "hit": hits / n, "part": part / n, "free": free / n,
        "big": big / n, "mega": mega / n, "giga": giga / n, "capped": capped / n, "top": top / 100,
    }


def table() -> dict:
    """What the page shows: bets, pay table, patterns, specials and the measured figures."""
    return {
        "bets": list(BETS),
        "cols": COLS,
        "rows": ROWS,
        "symbols": list(PAYING),
        "minRun": MIN_RUN,
        "lengths": list(LENGTHS),
        "pays": {s: [p / 100 for p in PAYS[s]] for s in PAYING},
        "patterns": dict(PATTERNS),
        "orbs": list(ORB_VALUES),
        "freeSpins": {str(k): v for k, v in FREE_SPINS.items()},
        "retrigger": list(RETRIGGER),
        "cap": CAP,
        "gambleMax": GAMBLE_MAX,
        "gapMs": GAP_MS,
        **FIGURES,
    }


# measured with scripts/giga-sim.py (7.2 million spins) after the last change of the numbers
# above; the page shows them, the tests check that a fresh simulation stays near the payout
FIGURES = {"rtp": 0.934, "hitRate": 0.327, "partRate": 0.213, "freeChance": 1 / 470, "bigChance": 1 / 191, "gigaChance": 1 / 7950}
