"""Pixel-Roulette: the rules of European roulette (one zero), everything decided on the server.

The browser sends where its chips lie; the number comes from SystemRandom here and every payout is
computed here (`settle`). Bets in this first version (docs/gamecenter.md, "Pixel-Roulette"):

| Spot | Covers | Pays |
|---|---|---|
| `n0` … `n36` | one number | 35:1 |
| `red`, `black`, `odd`, `even`, `low` (1–18), `high` (19–36) | 18 numbers | 1:1 |
| `d1`, `d2`, `d3` (1–12, 13–24, 25–36) | a dozen | 2:1 |
| `c1`, `c2`, `c3` (1, 4 … 34 / 2, 5 … 35 / 3, 6 … 36) | a column | 2:1 |

Zero makes every outside bet lose (no "la partage"). Every bet pays back 36/37 of what it costs in
the long run, so the house keeps 2.7 %. Coins are play money only, like the other casino games.
"""

import random

NUMBERS = range(37)
# the pockets of a European wheel, clockwise from zero
WHEEL = (0, 32, 15, 19, 4, 21, 2, 25, 17, 34, 6, 27, 13, 36, 11, 30, 8, 23, 10, 5, 24, 16, 33, 1,
         20, 14, 31, 9, 22, 18, 29, 7, 28, 12, 35, 3, 26)
RED = frozenset({1, 3, 5, 7, 9, 12, 14, 16, 18, 19, 21, 23, 25, 27, 30, 32, 34, 36})

STEP = 10  # every chip is a multiple of 10
MAX_TOTAL = 20_000  # all bets of one player in one round
CHIPS = (10, 20, 50, 100, 150, 200, 500, 1000, 1500)


def _spots() -> dict[str, frozenset[int]]:
    spots = {f"n{n}": frozenset({n}) for n in NUMBERS}
    inside = range(1, 37)
    spots |= {
        "red": RED,
        "black": frozenset(n for n in inside if n not in RED),
        "odd": frozenset(n for n in inside if n % 2),
        "even": frozenset(n for n in inside if not n % 2),
        "low": frozenset(range(1, 19)),
        "high": frozenset(range(19, 37)),
        "d1": frozenset(range(1, 13)),
        "d2": frozenset(range(13, 25)),
        "d3": frozenset(range(25, 37)),
        "c1": frozenset(range(1, 37, 3)),
        "c2": frozenset(range(2, 37, 3)),
        "c3": frozenset(range(3, 37, 3)),
    }
    return spots


SPOTS = _spots()


def pays(spot: str) -> int:
    """What a spot pays to one (35 for a number, 2 for a dozen or column, 1 for the even chances)."""
    return 36 // len(SPOTS[spot]) - 1


def color(n: int) -> str:
    return "green" if n == 0 else "red" if n in RED else "black"


def check(bets: object) -> dict[str, int]:
    """The bets as sent ({spot: amount}), cleaned; a ValueError says what is wrong."""
    if not isinstance(bets, dict) or len(bets) > len(SPOTS):
        raise ValueError("Ungültige Einsätze.")
    out: dict[str, int] = {}
    for spot, amount in bets.items():
        if spot not in SPOTS:
            raise ValueError("Dieses Feld gibt es nicht.")
        if type(amount) is not int or amount < 0 or amount % STEP:
            raise ValueError(f"Einsätze gehen in Schritten von {STEP}.")
        if amount:
            out[spot] = amount
    if sum(out.values()) > MAX_TOTAL:
        raise ValueError(f"Höchstens {MAX_TOTAL:,} Coins pro Runde.".replace(",", "."))
    return out


def settle(bets: dict[str, int], number: int) -> tuple[int, dict[str, int]]:
    """What comes back for these bets on this number (bet included), and per winning spot."""
    wins = {spot: amount * (pays(spot) + 1) for spot, amount in bets.items() if number in SPOTS[spot]}
    return sum(wins.values()), wins


_random = random.SystemRandom()


def spin(rng: random.Random = _random) -> int:
    return rng.randrange(37)


def rtp() -> float:
    """What a coin on any spot pays back on average (the same for every spot: 36/37)."""
    return sum(settle({"red": 10}, n)[0] for n in NUMBERS) / (10 * 37)


def table() -> dict:
    return {
        "chips": list(CHIPS), "step": STEP, "max": MAX_TOTAL, "wheel": list(WHEEL), "red": sorted(RED),
        "edge": round(1 - rtp(), 4),
    }
