"""Pixel-Pasch scoring: the 13 boxes of the score sheet, the upper bonus, the Fünferpasch bonus and the
joker rule (see docs/games.md#pixel-pasch). Pure functions over five dice (1 to 6) and a sheet
({box: points} of the boxes already used); paschgame.py applies them, the browser only shows
what the server computed.

- Upper section: Einser to Sechser count the dice of that number. 63 or more give 35 extra.
- Dreierpasch / Viererpasch: three / four of a kind, the sum of all dice.
- Full House 25 (three and two of a kind), Kleine Straße 30 (four in a row), Große Straße 40
  (five in a row), Fünferpasch 50 (five of a kind), Chance: the sum of all dice.
- Fünferpasch bonus: every further Fünferpasch after one scored with 50 gives 50 extra.
- Joker: a further Fünferpasch (its box is used, with 50 or 0) must go to its upper box if
  that is free; otherwise to any free lower box, where Full House and both straights count in
  full; if those are all used too, to a free upper box with 0.
"""

from collections import Counter

UPPER = ("ones", "twos", "threes", "fours", "fives", "sixes")
LOWER = ("three_kind", "four_kind", "full_house", "small_straight", "large_straight", "five_kind", "chance")
BOXES = UPPER + LOWER

UPPER_BONUS_AT = 63
UPPER_BONUS = 35
FIVE_KIND_BONUS = 50
FIXED = {"full_house": 25, "small_straight": 30, "large_straight": 40, "five_kind": 50}

_SMALL = ({1, 2, 3, 4}, {2, 3, 4, 5}, {3, 4, 5, 6})
_LARGE = ({1, 2, 3, 4, 5}, {2, 3, 4, 5, 6})


def valid_dice(dice) -> bool:
    return isinstance(dice, (list, tuple)) and len(dice) == 5 and all(type(d) is int and 1 <= d <= 6 for d in dice)


def is_five_kind(dice) -> bool:
    return len(set(dice)) == 1


def score(box: str, dice, joker: bool = False) -> int:
    """Points of the dice in one box. `joker`: a further Fünferpasch used as a joker, so Full House
    and the straights count in full."""
    counts = Counter(dice)
    most = max(counts.values())
    faces = set(dice)
    if box in UPPER:
        face = UPPER.index(box) + 1
        return face * counts[face]
    if box == "three_kind":
        return sum(dice) if most >= 3 else 0
    if box == "four_kind":
        return sum(dice) if most >= 4 else 0
    if box == "full_house":
        return 25 if joker or sorted(counts.values()) == [2, 3] else 0
    if box == "small_straight":
        return 30 if joker or any(s <= faces for s in _SMALL) else 0
    if box == "large_straight":
        return 40 if joker or any(s == faces for s in _LARGE) else 0
    if box == "five_kind":
        return 50 if most == 5 else 0
    if box == "chance":
        return sum(dice)
    raise ValueError(f"unknown box {box}")


def options(sheet: dict[str, int], dice) -> dict[str, int]:
    """The boxes the dice may go into now, with their points (the joker rule decides for a further
    Fünferpasch). Every free box otherwise, also with 0 points (striking a box)."""
    free = [box for box in BOXES if box not in sheet]
    if not is_five_kind(dice) or "five_kind" not in sheet:
        return {box: score(box, dice) for box in free}
    upper = UPPER[dice[0] - 1]
    if upper in free:
        return {upper: score(upper, dice)}
    lower = [box for box in LOWER if box in free]
    if lower:
        return {box: score(box, dice, joker=True) for box in lower}
    return {box: 0 for box in free}


def bonus_earned(sheet: dict[str, int], dice) -> bool:
    """A further Fünferpasch after one scored with 50 earns the Fünferpasch bonus."""
    return is_five_kind(dice) and sheet.get("five_kind") == 50


def totals(sheet: dict[str, int], bonuses: int = 0) -> dict[str, int]:
    """Sums of a sheet; `bonuses` is the number of Fünferpasch bonuses."""
    upper = sum(sheet.get(box, 0) for box in UPPER)
    lower = sum(sheet.get(box, 0) for box in LOWER)
    bonus = UPPER_BONUS if upper >= UPPER_BONUS_AT else 0
    extra = FIVE_KIND_BONUS * bonuses
    return {"upper": upper, "bonus": bonus, "lower": lower, "fiveKindBonus": extra, "total": upper + bonus + lower + extra}
