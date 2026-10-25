"""Elo ratings for ranked chess, with FIDE's development coefficients.

Everybody starts at 1200. Each player's change uses their own K: 40 for the first 30 rated games
(the rating finds its level quickly), then 20, and 10 from 2400 on. Ratings never drop below
100. Changes are whole points, rounded half away from zero, so a win and a loss of equal players
move both by the same amount.
"""

import math

START = 1200
FLOOR = 100
PROVISIONAL = 30


def expected(rating: int, opponent: int) -> float:
    """The score `rating` is expected to make against `opponent` (0 … 1)."""
    return 1 / (1 + 10 ** ((opponent - rating) / 400))


def k_factor(rating: int, games: int) -> int:
    if games < PROVISIONAL:
        return 40
    return 10 if rating >= 2400 else 20


def _round(x: float) -> int:
    return int(math.copysign(math.floor(abs(x) + 0.5), x))


def change(rating: int, opponent: int, score: float, games: int) -> int:
    """Points `rating` wins (or loses, negative) by scoring `score` (1, ½, 0) against `opponent`
    after `games` earlier rated games."""
    delta = _round(k_factor(rating, games) * (score - expected(rating, opponent)))
    return max(FLOOR, rating + delta) - rating
