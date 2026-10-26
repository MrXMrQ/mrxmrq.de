"""Knockout bracket for 2 to 4 entrants, shared by the tournaments of Schach and Pixel-Pasch (see
docs/games.md). Pure logic over a JSON-friendly dict, stored as it is in the tournament's
`bracket` column; each game decides how one game of a match is played and who won it.

- 4 entrants: semifinals 1 v 4 and 2 v 3, then the final and the match for third place.
- 3 entrants: seed 1 has a bye into the final (nobody plays them, no result is invented);
  2 v 3 is the semifinal, its loser is third.
- 2 entrants: the final only.

A match lists its finished `games` and the one `playing`; `advance()` sets its winner and loser
and moves them into the matches they feed.
"""

import random

SIZES = (2, 4)

LABELS = {"sf1": "Halbfinale 1", "sf2": "Halbfinale 2", "sf": "Halbfinale", "final": "Finale", "third": "Spiel um Platz 3"}


def seeds(entrants: list[dict], how: str, rng: random.Random) -> list[int]:
    """Entrant ids in seed order. `entrants`: {"id", "rating"}; "rating" orders by rating (equal
    ratings by lot), anything else draws the whole order by lot."""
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


def advance(bracket: dict, mid: str, winner: int) -> None:
    """Ends a match with its winner and moves winner and loser on to the matches they feed."""
    m = match(bracket, mid)
    if winner not in (m["a"], m["b"]):
        raise ValueError("the winner must play in the match")
    m["winner"] = winner
    m["loser"] = m["b"] if winner == m["a"] else m["a"]
    for other in bracket["matches"]:
        for slot, (kind, source) in other["feeds"].items():
            if source == mid:
                other[slot] = m[kind]


def done(bracket: dict) -> bool:
    return all(m["winner"] is not None for m in bracket["matches"])


def places(bracket: dict) -> dict[int, int]:
    """Places per entrant id that are decided already (all of them, 1 to n, once done())."""
    result = {}
    ids = {m["id"] for m in bracket["matches"]}
    final = match(bracket, "final")
    if final["winner"] is not None:
        result[final["winner"]] = 1
        result[final["loser"]] = 2
    if "third" in ids:
        third = match(bracket, "third")
        if third["winner"] is not None:
            result[third["winner"]] = 3
            result[third["loser"]] = 4
    elif "sf" in ids and match(bracket, "sf")["loser"] is not None:
        result[match(bracket, "sf")["loser"]] = 3
    return result
