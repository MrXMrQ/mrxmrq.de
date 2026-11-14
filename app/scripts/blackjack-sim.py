"""Measures Blackjack (api/blackjack.py) with basic strategy over many hands, on every core.

    api/.venv/bin/python scripts/blackjack-sim.py [hands per core, default 200000] [first seed]

Plays the real engine (deal, actions, apply) with the basic strategy for six decks, dealer stands
on soft 17, double after split, no insurance. Run it after changing the rules and copy the house
edge into blackjack.EDGE (the page shows it). Two runs of a few million hands differ by about a
tenth of a percent.
"""

import os
import random
import sys
import time
from multiprocessing import Pool

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "api"))
import blackjack as bj  # noqa: E402

N = int(sys.argv[1]) if len(sys.argv) > 1 else 200_000
SEED = int(sys.argv[2]) if len(sys.argv) > 2 else 1

# pair splitting against the dealer's up card (2..11), double after split allowed
SPLIT = {
    11: range(2, 12), 8: range(2, 12), 9: (2, 3, 4, 5, 6, 8, 9), 7: range(2, 8), 6: range(2, 7),
    4: (5, 6), 3: range(2, 8), 2: range(2, 8),
}


def move(hand: list[str], up: int, allowed: list[str]) -> str:
    total, soft = bj.total(hand)
    can_double = "double" in allowed
    if "split" in allowed and up in SPLIT.get(bj.points(hand[0]), ()):
        return "split"
    if soft:
        if total >= 19:
            return "stand"
        if total == 18:
            if up in (3, 4, 5, 6) and can_double:
                return "double"
            return "stand" if up in (2, 7, 8) else "hit"
        doubles = {17: (3, 4, 5, 6), 16: (4, 5, 6), 15: (4, 5, 6), 14: (5, 6), 13: (5, 6)}.get(total, ())
        return "double" if up in doubles and can_double else "hit"
    if total >= 17:
        return "stand"
    if total >= 13:
        return "stand" if up <= 6 else "hit"
    if total == 12:
        return "stand" if up in (4, 5, 6) else "hit"
    if total == 11:
        return "double" if up <= 10 and can_double else "hit"
    if total == 10:
        return "double" if up <= 9 and can_double else "hit"
    if total == 9:
        return "double" if up in (3, 4, 5, 6) and can_double else "hit"
    return "hit"


def run(seed: int) -> dict:
    rng = random.Random(seed)
    staked = paid = 0
    counts = {"blackjack": 0, "win": 0, "push": 0, "lose": 0}
    for _ in range(N):
        s = bj.deal(10, rng)
        while s["phase"] != "done":
            allowed = bj.actions(s, 10**9)
            if s["phase"] == "insurance":
                bj.apply(s, "no-insure")
                continue
            up = bj.points(s["dealer"][0])
            bj.apply(s, move(s["hands"][s["active"]]["cards"], up, allowed))
        staked += bj.staked(s)
        paid += bj.payout(s)
        counts[bj.label(s)] += 1
    return {"staked": staked, "paid": paid, "hands": N, **counts}


if __name__ == "__main__":
    cores = os.cpu_count() or 1
    started = time.time()
    with Pool(cores) as pool:
        parts = pool.map(run, range(SEED, SEED + cores))
    sums = {k: sum(p[k] for p in parts) for k in parts[0]}
    hands = sums["hands"]
    # the edge per initial bet (10 per hand), the usual way to state it
    edge = (sums["staked"] - sums["paid"]) / (hands * 10)
    print(f"{hands:,} hands in {time.time() - started:.0f} s")
    print(f"house edge per hand: {edge * 100:.3f} %  (payout {sums['paid'] / sums['staked'] * 100:.2f} % of all coins staked)")
    for k in ("blackjack", "win", "push", "lose"):
        print(f"  {k:9} {sums[k] / hands * 100:6.2f} %")
