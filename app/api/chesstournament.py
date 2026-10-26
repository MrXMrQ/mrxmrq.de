"""Knockout bracket of a chess tournament with 2 to 4 entrants (see docs/games.md#turniere).

The bracket itself (sizes, byes, the match for third place, places) is knockout.py, shared with
Pixel-Pasch; this module adds how chess plays one match. Seeds follow the rating (equal ratings by
lot) or are drawn by lot. Colours of a first game are drawn. A drawn game is followed by one
Armageddon game with the colours swapped: White gets the full time, Black 4/5 of it, and a draw
sends Black through. Every match therefore ends with a played, decisive result.
"""

import random

import knockout
from knockout import LABELS, SIZES, build, done, match, places, playable, seeds  # noqa: F401  (the bracket API of chess)

ARMAGEDDON_BLACK = 0.8


def next_game(m: dict, rng: random.Random) -> tuple[int, int, bool]:
    """(white, black, armageddon) of the next game of a match."""
    if not m["games"]:
        a, b = m["a"], m["b"]
        return (a, b, False) if rng.random() < 0.5 else (b, a, False)
    last = m["games"][-1]
    return last["black"], last["white"], True


def record(bracket: dict, mid: str, game: dict) -> None:
    """Adds a finished game {"id", "white", "black", "result", "armageddon"} to its match and
    moves the winner (and loser) on. A normal draw leaves the match open for its Armageddon."""
    m = match(bracket, mid)
    m["games"].append(game)
    m["playing"] = None
    result = game["result"]
    if result == "1-0":
        winner = game["white"]
    elif result == "0-1" or game["armageddon"]:  # Armageddon: a draw counts for Black
        winner = game["black"]
    else:
        return
    knockout.advance(bracket, mid, winner)
