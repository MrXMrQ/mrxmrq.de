"""Giga-Slots: the Gamecenter's big machine, a 10 × 10 grid decided entirely on the server.

How a spin works (docs/gamecenter.md, "Giga-Slots"):
- Every cell is drawn on its own from WEIGHTS. Five or more equal symbols that touch (up, down,
  left, right) are a **cluster** and pay by size (PAYS). The totem is a joker that joins any
  cluster; skulls pay nothing and only stand in the way.
- **Patterns** inside a cluster multiply its win: five in a straight row or column (Linie ×2), a
  whole row or column (Volle Linie ×10), a full 3 × 3 square (Block ×3). They stack.
- **Tumble**: winning clusters vanish, everything above falls down, new cells drop in from the
  top, and whatever matches now pays again, until nothing does.
- **Orbs** carry a multiplier (×2 … ×100). If the tumble won anything, the orbs left on the grid
  add up and multiply the whole win.
- **Crowns**: four or more on the grid start **free spins** (10/12/15). There every orb adds to a
  multiplier that stays for the rest of the round; three crowns in a free spin give five more.
- One spin never pays more than CAP times the bet.

The point of this machine is the swing: most spins lose, some pay back a part of the bet, and very
rarely the orbs and free spins turn a spin into thousands of times the bet. `simulate()` measures
it (scripts/giga-sim.py): about 95 % of the bets come back, 38 % of spins win something (most of
them less than the bet), one in 450 starts free spins, one in 8000 pays 500 times the bet or more.
Coins are play money only (no money value in or out).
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

MIN_CLUSTER = 5
# cluster size from which a pay applies -> hundredths of the bet, per symbol (the last size
# that fits counts)
SIZES = (5, 6, 7, 8, 9, 10, 12, 15, 20, 25, 30)
PAYS = {
    "heart":   (25, 30, 40, 50, 75, 100, 175, 350, 900, 1800, 4500),
    "bell":    (30, 40, 60, 75, 100, 150, 250, 500, 1250, 2500, 7000),
    "star":    (40, 60, 80, 100, 150, 200, 350, 900, 1800, 4500, 10000),
    "emerald": (60, 100, 125, 175, 250, 350, 700, 1500, 3500, 9000, 22500),
    "diamond": (100, 150, 225, 350, 500, 900, 1750, 3500, 9000, 22500, 45000),
}
PATTERNS = {"line": 2, "fullline": 10, "block": 3}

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


def pays(symbol: str, size: int) -> int:
    """Hundredths of the bet a cluster of this size pays (before patterns)."""
    out = 0
    for at, p in zip(SIZES, PAYS[symbol]):
        if size >= at:
            out = p
    return out


def _neighbours(i: int):
    r, c = divmod(i, COLS)
    if r:
        yield i - COLS
    if r < ROWS - 1:
        yield i + COLS
    if c:
        yield i - 1
    if c < COLS - 1:
        yield i + 1


def patterns(cells: set[int]) -> list[dict]:
    """The patterns inside one cluster, each with the cells that make it (for the highlight)."""
    found: list[dict] = []
    # straight lines: the longest run per row and column
    best: tuple[int, list[int]] = (0, [])
    for r in range(ROWS):
        for line in (
            [r * COLS + c for c in range(COLS)],  # a row
            [c * COLS + r for c in range(ROWS)],  # a column (r used as the column here)
        ):
            run: list[int] = []
            for i in line:
                if i in cells:
                    run.append(i)
                    if len(run) > best[0]:
                        best = (len(run), list(run))
                else:
                    run = []
    if best[0] >= COLS:
        found.append({"id": "fullline", "cells": best[1]})
    elif best[0] >= 5:
        found.append({"id": "line", "cells": best[1]})
    for i in sorted(cells):
        r, c = divmod(i, COLS)
        if r > ROWS - 3 or c > COLS - 3:
            continue
        square = [i + dr * COLS + dc for dr in range(3) for dc in range(3)]
        if all(j in cells for j in square):
            found.append({"id": "block", "cells": square})
            break
    return found


def wins(grid: list[str]) -> list[dict]:
    """Every paying cluster on the grid: symbol, cells, size, patterns, hundredths of the bet."""
    out: list[dict] = []
    for symbol in PAYING:
        seen: set[int] = set()
        for start in range(CELLS):
            if grid[start] != symbol or start in seen:
                continue
            cluster = {start}
            todo = [start]
            while todo:
                i = todo.pop()
                for j in _neighbours(i):
                    if j not in cluster and (grid[j] == symbol or grid[j] == WILD):
                        cluster.add(j)
                        todo.append(j)
            seen |= {i for i in cluster if grid[i] == symbol}
            if len(cluster) < MIN_CLUSTER:
                continue
            found = patterns(cluster)
            factor = 1
            for p in found:
                factor *= PATTERNS[p["id"]]
            out.append({
                "symbol": symbol,
                "cells": sorted(cluster),
                "size": len(cluster),
                "patterns": found,
                "pays": pays(symbol, len(cluster)) * factor,
            })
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
    """The rarest pattern any cluster of the spin made."""
    found = {
        p["id"]
        for r in [result["base"], *(result["free"]["rounds"] if result["free"] else [])]
        for s in r["steps"] for w in s["wins"] for p in w["patterns"]
    }
    for pid in ("fullline", "block", "line"):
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
        "minCluster": MIN_CLUSTER,
        "sizes": list(SIZES),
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
FIGURES = {"rtp": 0.948, "hitRate": 0.381, "partRate": 0.265, "freeChance": 1 / 449, "bigChance": 1 / 190, "gigaChance": 1 / 8100}
