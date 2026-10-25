"""Knockout bracket of a chess tournament with 2 to 4 entrants (see docs/games.md#turniere).

Pure logic over a JSON-friendly dict, stored as it is in chess_tournaments.bracket.

- 4 entrants: semifinals 1 v 4 and 2 v 3, then the final and the match for third place.
- 3 entrants: seed 1 has a bye into the final (nobody plays them, no result is invented);
  2 v 3 is the semifinal, its loser is third.
- 2 entrants: the final only.

Seeds follow the rating (equal ratings by lot) or are drawn by lot. Colours of a first game are
drawn. A drawn game is followed by one Armageddon game with the colours swapped: White gets the
full time, Black 4/5 of it, and a draw sends Black through. Every match therefore ends with a
played, decisive result.
"""

import random

SIZES = (2, 4)
ARMAGEDDON_BLACK = 0.8

LABELS = {"sf1": "Halbfinale 1", "sf2": "Halbfinale 2", "sf": "Halbfinale", "final": "Finale", "third": "Spiel um Platz 3"}


def seeds(entrants: list[dict], how: str, rng: random.Random) -> list[int]:
    """Entrant ids in seed order. `entrants`: {"id", "rating"}."""
    order = list(entrants)
    rng.shuffle(order)
    if how == "rating":
        order.sort(key=lambda e: -e["rating"])  # stable: equal ratings keep the drawn order
    return [e["id"] for e in order]


def _match(mid: str, a=None, b=None, feeds=None) -> dict:
    return {"id": mid, "label": LABELS[mid], "a": a, "b": b, "feeds": feeds or {}, "games": [], "playing": None,
            "winner": None, "loser": None}


def build(seeded: list[int]) -> dict:
    n = len(seeded)
    if not SIZES[0] <= n <= SIZES[1]:
        raise ValueError("2 to 4 entrants")
    if n == 2:
        return {"seeds": seeded, "bye": None, "matches": [_match("final", *seeded)]}
    if n == 3:
        s1, s2, s3 = seeded
        return {"seeds": seeded, "bye": s1, "matches": [
            _match("sf", s2, s3),
            _match("final", s1, None, {"b": ["winner", "sf"]}),
        ]}
    s1, s2, s3, s4 = seeded
    return {"seeds": seeded, "bye": None, "matches": [
        _match("sf1", s1, s4),
        _match("sf2", s2, s3),
        _match("final", None, None, {"a": ["winner", "sf1"], "b": ["winner", "sf2"]}),
        _match("third", None, None, {"a": ["loser", "sf1"], "b": ["loser", "sf2"]}),
    ]}


def match(bracket: dict, mid: str) -> dict:
    return next(m for m in bracket["matches"] if m["id"] == mid)


def playable(bracket: dict) -> list[dict]:
    """Matches whose two players are known that have no winner and no game going."""
    return [m for m in bracket["matches"] if m["a"] is not None and m["b"] is not None and m["winner"] is None and m["playing"] is None]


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
    m["winner"] = winner
    m["loser"] = m["b"] if winner == m["a"] else m["a"]
    for other in bracket["matches"]:
        for slot, (kind, source) in other["feeds"].items():
            if source == mid:
                other[slot] = m[kind]


def done(bracket: dict) -> bool:
    return all(m["winner"] is not None for m in bracket["matches"])


def places(bracket: dict) -> dict[int, int]:
    """Final places per entrant id (1 to n) once the bracket is done."""
    final = match(bracket, "final")
    result = {final["winner"]: 1, final["loser"]: 2}
    ids = {m["id"] for m in bracket["matches"]}
    if "third" in ids:
        third = match(bracket, "third")
        result[third["winner"]] = 3
        result[third["loser"]] = 4
    elif "sf" in ids:
        result[match(bracket, "sf")["loser"]] = 3
    return result
