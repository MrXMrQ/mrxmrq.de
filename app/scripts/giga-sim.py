"""Measures the Giga-Slots (api/giga.py) over many spins, on every core.

    api/.venv/bin/python scripts/giga-sim.py [spins per core, default 100000] [first seed]

Run it after changing WEIGHTS, PAYS, ORB_VALUES or the free spins, and copy the figures into
giga.FIGURES (the page shows them). The payout swings a lot (free spins of thousands of times the
bet), so trust only millions of spins: two runs of 3.6 million differ by about half a percent.
"""

import os
import sys
import time
from multiprocessing import Pool

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "api"))
import giga  # noqa: E402

N = int(sys.argv[1]) if len(sys.argv) > 1 else 100_000
SEED = int(sys.argv[2]) if len(sys.argv) > 2 else 1


def run(seed: int) -> dict:
    return giga.simulate(N, seed)


if __name__ == "__main__":
    cores = os.cpu_count() or 1
    started = time.time()
    with Pool(cores) as pool:
        parts = pool.map(run, range(SEED, SEED + cores))
    n = sum(p["spins"] for p in parts)
    avg = {k: sum(p[k] * p["spins"] for p in parts) / n for k in parts[0] if k not in ("spins", "top")}
    print(f"{n:,} spins in {time.time() - started:.0f} s")
    print(f"payout {avg['rtp']:.2%} (per core: {', '.join(f'{p['rtp']:.1%}' for p in parts)})")
    print(f"some win {avg['hit']:.1%}, of it less than the bet {avg['part']:.1%}")
    for key, name in (("free", "free spins"), ("big", ">= 20x"), ("mega", ">= 100x"), ("giga", ">= 500x"), ("capped", "the cap")):
        print(f"{name}: 1 in {1 / avg[key]:,.0f}" if avg[key] else f"{name}: never")
    print(f"highest: {max(p['top'] for p in parts):,.0f}x")
