"""The Gamecenter's slot machine: three reels, one line, everything decided on the server.

The browser only asks for a spin with a bet; the symbols come from SystemRandom here, the payout
from PAYS_3 and PAYS_2. The expected payout is about 93 % of the bet (`rtp()`, checked by the tests), so coins flow out
of the economy over time while small and rare big wins stay possible. The coins are virtual: they
can't be bought, sold or paid out (docs/gamecenter.md).
"""

import random
from itertools import product

# symbol -> weight on every reel (the same strip three times)
REEL = {
    "skull": 5,
    "heart": 8,
    "bell": 6,
    "star": 4,
    "emerald": 3,
    "diamond": 2,
}
SYMBOLS = tuple(REEL)

# three of a kind on the line: times the bet ("skull" pays nothing: You Died)
PAYS_3 = {"diamond": 150, "emerald": 40, "star": 20, "bell": 12, "heart": 8}
# the first two reels the same, the third not: times the bet
PAYS_2 = {"diamond": 8, "emerald": 5, "star": 3, "bell": 2, "heart": 2}
# a diamond on the first reel alone (no pair): twice the bet
DIAMOND_FIRST = 2

BETS = (5, 10, 25, 50, 100)
GAP_MS = 900  # a spin takes about this long on screen; faster requests are refused


def outcome(reels: tuple[str, str, str]) -> tuple[int, str | None]:
    """Times the bet a line pays, and what won ("jackpot", "three", "pair", "first") or None."""
    a, b, c = reels
    if a == b == c:
        pays = PAYS_3.get(a, 0)
        if not pays:
            return 0, "died"
        return pays, "jackpot" if a == "diamond" else "three"
    if a == b and a in PAYS_2:
        return PAYS_2[a], "pair"
    if a == "diamond":
        return DIAMOND_FIRST, "first"
    return 0, None


_random = random.SystemRandom()


def spin(rng: random.Random = _random) -> tuple[str, str, str]:
    weights = list(REEL.values())
    return tuple(rng.choices(SYMBOLS, weights)[0] for _ in range(3))  # type: ignore[return-value]


def odds() -> dict[tuple[str, str, str], float]:
    total = sum(REEL.values())
    return {r: (REEL[r[0]] * REEL[r[1]] * REEL[r[2]]) / total**3 for r in product(SYMBOLS, repeat=3)}


def rtp() -> float:
    """Expected payout per coin bet (exact, over every combination)."""
    return sum(p * outcome(r)[0] for r, p in odds().items())


def chances() -> dict[str, float]:
    """How likely each kind of result is, for the paytable on the page."""
    out: dict[str, float] = {}
    for r, p in odds().items():
        _, line = outcome(r)
        out[line or "none"] = out.get(line or "none", 0) + p
    return out


def table() -> dict:
    """What the page shows: bets, the paytable and the odds (rounded)."""
    return {
        "bets": list(BETS),
        "symbols": list(SYMBOLS),
        "three": [{"symbol": s, "pays": PAYS_3[s], "chance": round(odds()[(s, s, s)], 6)} for s in PAYS_3],
        "pair": [{"symbol": s, "pays": PAYS_2[s]} for s in PAYS_2],
        "diamondFirst": DIAMOND_FIRST,
        "rtp": round(rtp(), 4),
        "hitRate": round(1 - chances().get("none", 0) - chances().get("died", 0), 4),
        "gapMs": GAP_MS,
    }
