"""Rules of Pixel-Ships (naval battle on a 10 × 10 sea, see docs/games.md#pixel-ships): the fleet,
its placement, and the commanders' abilities with what they cover. Pure functions; shipsgame.py
applies them to a game.

Cells are numbered 0 … 99 row by row (cell = y * 10 + x); the browser shows columns A–J and rows
1–10. A fleet is sent as one entry per ship of FLEET, in that order: {"cell": first cell (top or
left end), "dir": "h" (to the right) or "v" (downwards)}. Ships may touch, never overlap or stick
out of the sea.

Modes:
- **classic**: shots only. A hit keeps the turn, a miss ends it.
- **tactics** (shown as "Pixel-Ships"): each player commands one of three commanders. An action
  is a shot or one ability of the own commander; an action that hits keeps the turn, a miss or a
  scan ends it. Energy pays for abilities: +1 for every own turn, +2 for a turn that hit at least
  one ship segment (once per turn, however many actions hit), at most ENERGY_MAX, paid when the
  turn ends. Light abilities cost 2, mid ones 4, ultimates 8.

Abilities either attack (cells are shot like normal shots: hits, sinking, the hit bonus) or
scout (never damage, never a hit bonus). Scans show what the attacker may know: whether cells
hold a ship segment ("gesichtet"), never which ship. Area shapes are clipped at the edge of the
sea; an attack needs at least one cell that was not shot yet, a scan at least one cell whose
state the attacker doesn't know yet, so a misclick never burns energy for nothing.
"""

import random
from dataclasses import dataclass
from typing import Any

from errors import ApiError

SIZE = 10
CELLS = SIZE * SIZE
# id, length (the classic fleet: 17 segments)
FLEET = (("carrier", 5), ("battleship", 4), ("cruiser", 3), ("submarine", 3), ("destroyer", 2))
SEGMENTS = sum(length for _, length in FLEET)
MODES = ("classic", "tactics")

ENERGY_TURN = 1
ENERGY_HIT = 2
ENERGY_MAX = 10
COSTS = {"light": 2, "mid": 4, "ultimate": 8}


@dataclass(frozen=True)
class Ability:
    id: str
    character: str
    tier: str  # light, mid, ultimate
    # attack: shoots the cells; reveal: shows which cells hold ship segments; ray: water up to
    # the first segment along a row or column, seen from its edges (and those segments); chart:
    # segments per row and per column of the whole sea
    effect: str
    # what the browser sends: cell (an area around a cell, or the row and column of a cell),
    # pair (two cells), line (a line from a cell to the right or downwards; for a ray the row or
    # column of the cell), none
    target: str
    shape: str = ""  # cross, square3, square5 (areas around a cell)
    length: int = 0  # line
    # usable once per game (its answer never changes: the ships don't move)
    once: bool = False

    @property
    def cost(self) -> int:
        return COSTS[self.tier]

    @property
    def attack(self) -> bool:
        return self.effect == "attack"


ABILITIES: dict[str, Ability] = {
    a.id: a
    for a in (
        # Möwe, the scout: exact sightings in compact areas
        Ability("spyglass", "scout", "light", "reveal", "cell", shape="cross"),
        Ability("sector", "scout", "mid", "reveal", "cell", shape="square3"),
        Ability("recon", "scout", "ultimate", "reveal", "cell", shape="square5"),
        # Donner, the gunner: more shots in one turn
        Ability("double", "gunner", "light", "attack", "pair"),
        Ability("salvo", "gunner", "mid", "attack", "line", length=4),
        Ability("barrage", "gunner", "ultimate", "attack", "cell", shape="square3"),
        # Kompass, the navigator: bearings along rows and columns, numbers to reason with
        Ability("bearing", "navigator", "light", "ray", "line"),
        Ability("crossbearing", "navigator", "mid", "ray", "cell"),
        Ability("chart", "navigator", "ultimate", "chart", "none", once=True),
    )
}
CHARACTERS = {
    "scout": ("spyglass", "sector", "recon"),
    "gunner": ("double", "salvo", "barrage"),
    "navigator": ("bearing", "crossbearing", "chart"),
}
RAY_DIRECTIONS = ("right", "left", "down", "up")


def xy(cell: int) -> tuple[int, int]:
    return cell % SIZE, cell // SIZE


def _cell(raw: Any) -> int:
    if type(raw) is not int or not 0 <= raw < CELLS:
        raise ApiError(400, "Dieses Feld gibt es nicht.")
    return raw


# ---------- the fleet ----------


def ship_cells(cell: int, horizontal: bool, length: int) -> list[int] | None:
    """The cells of a ship from its first cell, None if it sticks out of the sea."""
    x, y = xy(cell)
    if (x + length if horizontal else y + length) > SIZE:
        return None
    step = 1 if horizontal else SIZE
    return [cell + i * step for i in range(length)]


def parse_fleet(raw: Any) -> list[list[int]]:
    """The cells of every ship of a fleet sent by the browser; ApiError if it isn't complete and valid."""
    if not isinstance(raw, list) or len(raw) != len(FLEET):
        raise ApiError(400, "Stell erst alle fünf Schiffe auf.")
    taken: set[int] = set()
    fleet = []
    for (_, length), ship in zip(FLEET, raw):
        if not isinstance(ship, dict) or ship.get("dir") not in ("h", "v"):
            raise ApiError(400, "Ungültige Aufstellung.")
        cells = ship_cells(_cell(ship.get("cell")), ship["dir"] == "h", length)
        if cells is None:
            raise ApiError(400, "Ein Schiff ragt über den Rand.")
        if taken & set(cells):
            raise ApiError(400, "Zwei Schiffe liegen übereinander.")
        taken.update(cells)
        fleet.append(cells)
    return fleet


def fleet_layout(fleet: list[list[int]]) -> list[dict]:
    """A fleet as the browser sends it (to show the own setup again after a reload)."""
    return [{"cell": cells[0], "dir": "h" if len(cells) < 2 or cells[1] == cells[0] + 1 else "v"} for cells in fleet]


def random_fleet(rng: random.Random) -> list[dict]:
    """A random valid fleet (the browser's "Zufällig" does the same on its side; used by tests)."""
    while True:
        layout, taken = [], set()
        for _, length in FLEET:
            for _attempt in range(200):
                horizontal = rng.random() < 0.5
                cell = rng.randrange(CELLS)
                cells = ship_cells(cell, horizontal, length)
                if cells and not taken & set(cells):
                    taken.update(cells)
                    layout.append({"cell": cell, "dir": "h" if horizontal else "v"})
                    break
            else:
                break
        if len(layout) == len(FLEET):
            return layout


# ---------- what an ability covers ----------


def area(shape: str, center: int) -> list[int]:
    """An area around a cell, clipped at the edge of the sea, row by row."""
    cx, cy = xy(center)
    if shape == "cross":
        offsets = [(0, -1), (-1, 0), (0, 0), (1, 0), (0, 1)]
    else:
        r = {"square3": 1, "square5": 2}[shape]
        offsets = [(dx, dy) for dy in range(-r, r + 1) for dx in range(-r, r + 1)]
    cells = [(cx + dx, cy + dy) for dx, dy in offsets]
    return sorted(y * SIZE + x for x, y in cells if 0 <= x < SIZE and 0 <= y < SIZE)


def ray(cell: int, direction: str) -> list[int]:
    """The row (right, left) or column (down, up) of a cell, in the order the ray travels."""
    x, y = xy(cell)
    if direction in ("right", "left"):
        cells = [y * SIZE + i for i in range(SIZE)]
    else:
        cells = [i * SIZE + x for i in range(SIZE)]
    return cells if direction in ("right", "down") else cells[::-1]


def rays(ability: Ability, target: Any) -> list[list[int]]:
    """The bearings of a ray ability: the row ("h") or column ("v") of a cell from both of its
    edges (bearing), or its row and its column from all four edges (crossbearing)."""
    if not isinstance(target, dict):
        target = {}
    cell = _cell(target.get("cell"))
    if ability.target == "cell":
        return [ray(cell, direction) for direction in RAY_DIRECTIONS]
    direction = target.get("dir")
    if direction not in ("h", "v"):
        raise ApiError(400, "Ungültige Richtung.")
    return [ray(cell, d) for d in (("right", "left") if direction == "h" else ("down", "up"))]


def cells_of(ability: Ability, target: Any) -> list[int]:
    """The cells an ability covers with the target the browser sent."""
    if ability.effect == "ray":
        return sorted({c for line in rays(ability, target) for c in line})
    if not isinstance(target, dict):
        target = {}
    if ability.target == "none":
        return list(range(CELLS))
    if ability.target == "pair":
        cells = target.get("cells")
        if not isinstance(cells, list) or len(cells) != 2:
            raise ApiError(400, "Wähle zwei Felder.")
        a, b = _cell(cells[0]), _cell(cells[1])
        if a == b:
            raise ApiError(400, "Wähle zwei verschiedene Felder.")
        return [a, b]
    cell = _cell(target.get("cell"))
    if ability.target == "cell":
        return area(ability.shape, cell)
    direction = target.get("dir")
    if direction not in ("h", "v"):
        raise ApiError(400, "Ungültige Richtung.")
    x, y = xy(cell)
    free = SIZE - (x if direction == "h" else y)
    return ship_cells(cell, direction == "h", min(ability.length, free)) or []


def chart(ships: set[int]) -> dict:
    """Ship segments per row and per column (static: the ships never move)."""
    return {
        "rows": [sum(1 for x in range(SIZE) if y * SIZE + x in ships) for y in range(SIZE)],
        "cols": [sum(1 for y in range(SIZE) if y * SIZE + x in ships) for x in range(SIZE)],
    }
