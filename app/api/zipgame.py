"""Zip, the daily logic puzzle (game id "puzzles"): draw one path through every cell of the grid
that visits the numbers in order, starting at 1 and ending on the highest number. Walls between
cells cannot be crossed.

Generating: a random Hamiltonian path (a snake through all cells, shuffled with backbite moves)
and numbers on some of its cells. A solver counts the paths that fit (stopping at two); while
there is another one, a wall blocks one of its edges that the intended path does not use (up to
a budget), after that a number goes in the middle of where it leaves the intended path. So every
puzzle has exactly one solution and the server knows it.
"""

import random

import daily
from errors import ApiError

ID = "puzzles"
FORMAT = "zip"
MODES = ("daily",)
# Zip #1
FIRST_DAY = "2026-10-25"

# Monday … Sunday: (size, numbers, most walls); few walls mean more numbers
DAILY_SHAPES = ((6, 8, 10), (6, 6, 14), (7, 10, 12), (7, 7, 16), (8, 12, 14), (8, 8, 20), (7, 9, 12))
# searches that may hit NODE_LIMIT before a new path is tried
SLOW_SEARCHES = 3
# give up on a count after this many search steps (then add a number and try again)
NODE_LIMIT = 300_000


def _neighbours(size: int, i: int) -> list[int]:
    r, c = divmod(i, size)
    out = []
    if r > 0:
        out.append(i - size)
    if r < size - 1:
        out.append(i + size)
    if c > 0:
        out.append(i - 1)
    if c < size - 1:
        out.append(i + 1)
    return out


def _edge(a: int, b: int) -> tuple[int, int]:
    return (a, b) if a < b else (b, a)


def random_path(size: int, rng: random.Random) -> list[int]:
    """A random path through all cells: a serpentine, shuffled with backbite moves."""
    path = []
    for r in range(size):
        row = [r * size + c for c in range(size)]
        path.extend(row if r % 2 == 0 else row[::-1])
    for _ in range(size**3 * 8):
        if rng.random() < 0.5:
            path.reverse()
        head = path[-1]
        nb = rng.choice(_neighbours(size, head))
        if nb == path[-2]:
            continue
        j = path.index(nb)
        path[j + 1 :] = path[j + 1 :][::-1]
    if rng.random() < 0.5:
        path.reverse()
    return path


def _links(size: int, walls: set[tuple[int, int]]) -> list[list[int]]:
    return [[n for n in _neighbours(size, i) if _edge(i, n) not in walls] for i in range(size * size)]


def _moves(size: int, walls: set[tuple[int, int]]) -> tuple[int, int, int, int]:
    """Bit masks of the cells that may step right, left, down and up (for flood fills)."""
    right = left = down = up = 0
    for i in range(size * size):
        r, c = divmod(i, size)
        if c < size - 1 and _edge(i, i + 1) not in walls:
            right |= 1 << i
        if c > 0 and _edge(i, i - 1) not in walls:
            left |= 1 << i
        if r < size - 1 and _edge(i, i + size) not in walls:
            down |= 1 << i
        if r > 0 and _edge(i, i - size) not in walls:
            up |= 1 << i
    return right, left, down, up


def solutions(size: int, numbers: dict[int, int], walls: set[tuple[int, int]], limit: int = 2) -> tuple[list[list[int]], bool]:
    """Up to `limit` paths that solve the puzzle, and whether the search was complete."""
    cells = size * size
    full = (1 << cells) - 1
    links = _links(size, walls)
    right, left, down, up = _moves(size, walls)
    by_label = {label: cell for cell, label in numbers.items()}
    last = max(by_label)
    start, end = by_label[1], by_label[last]
    found: list[list[int]] = []
    path = [start]
    seen = 1 << start
    steps = 0
    complete = True

    def connected(free: int) -> bool:
        reach = free & -free
        while True:
            grown = reach | ((reach & right) << 1) | ((reach & left) >> 1) | ((reach & down) << size) | ((reach & up) >> size)
            grown &= free
            if grown == reach:
                return reach == free
            reach = grown

    def dead_end(old: int, head: int) -> bool:
        # every free cell needs a way in and out (the end only a way in); only the neighbours of
        # the old head lost a way, so only they can have become stuck
        for u in links[old]:
            if seen >> u & 1:
                continue
            degree = sum(1 for n in links[u] if not seen >> n & 1 or n == head)
            if degree < (1 if u == end else 2):
                return True
        return not connected(full & ~seen)

    def search(head: int, want: int) -> bool:
        nonlocal seen, steps, complete
        steps += 1
        if steps > NODE_LIMIT:
            complete = False
            return True
        if len(path) == cells:
            if head == end:
                found.append(list(path))
            return len(found) >= limit
        for n in links[head]:
            if seen >> n & 1:
                continue
            label = numbers.get(n)
            if label is not None and label != want:
                continue
            if n == end and len(path) + 1 != cells:
                continue
            seen |= 1 << n
            path.append(n)
            if len(path) == cells or not dead_end(head, n):
                if search(n, want + 1 if label is not None else want):
                    return True
            path.pop()
            seen &= ~(1 << n)
        return False

    search(start, 2)
    return found, complete


def _numbers(path: list[int], spots: set[int]) -> dict[int, int]:
    """Numbers 1…K on the path positions in `spots` (cell -> label)."""
    return {path[p]: k + 1 for k, p in enumerate(sorted(spots))}


def generate(size: int, count: int, wall_budget: int, rng: random.Random) -> dict:
    while True:
        puzzle = _attempt(size, count, wall_budget, rng)
        if puzzle:
            return puzzle


def _attempt(size: int, count: int, wall_budget: int, rng: random.Random) -> dict | None:
    """One path made unique, or None if the solver keeps taking too long on it."""
    path = random_path(size, rng)
    cells = size * size
    slow = 0
    used = {_edge(a, b) for a, b in zip(path, path[1:])}
    walls: set[tuple[int, int]] = set()
    spots = {0, cells - 1, *rng.sample(range(1, cells - 1), max(0, count - 2))}
    while True:
        numbers = _numbers(path, spots)
        found, complete = solutions(size, numbers, walls)
        others = [p for p in found if p != path]
        if complete and not others:
            break
        if others:
            # where another solution leaves ours: a wall on one of its own edges, or a number
            other = others[0]
            start = next(k for k in range(cells) if other[k] != path[k])
            stop = next((k for k in range(start, cells) if other[k] == path[k]), cells)
            edges = [_edge(a, b) for a, b in zip(other[start - 1 :], other[start:])]
            blockable = [e for e in edges if e not in used and e not in walls]
            if len(walls) < wall_budget and blockable:
                walls.add(rng.choice(blockable))
            else:
                free = [k for k in range(start, stop) if k not in spots] or [k for k in range(cells) if k not in spots]
                spots.add(free[len(free) // 2])
        else:
            slow += 1
            if slow > SLOW_SEARCHES:
                return None
            # search too long: one more number in the longest gap between two numbers
            ordered = sorted(spots)
            a, b = max(zip(ordered, ordered[1:]), key=lambda ab: ab[1] - ab[0])
            spots.add((a + b) // 2)
    return {
        "format": FORMAT,
        "size": size,
        "numbers": sorted([cell, label] for cell, label in numbers.items()),
        "walls": sorted([a, b] for a, b in walls),
        "path": path,
    }


def daily_key(day: str) -> str:
    return f"{ID}:{day}"


def new_puzzle(mode: str, day: str, difficulty: str | None) -> tuple[str, str | None, dict]:
    size, count, wall_budget = DAILY_SHAPES[daily.weekday(day)]
    return daily_key(day), None, generate(size, count, wall_budget, daily.rng(daily_key(day)))


# ---------- playing ----------


def _path(value, size: int) -> list[int]:
    if not isinstance(value, list) or len(value) > size * size or not all(isinstance(i, int) and 0 <= i < size * size for i in value):
        raise ApiError(400, "Ungültiger Pfad.")
    return value


def problem(path: list[int], data: dict) -> str | None:
    """Why a full path does not solve the puzzle, or None if it does."""
    size = data["size"]
    numbers = {cell: label for cell, label in data["numbers"]}
    walls = {(a, b) for a, b in data["walls"]}
    last = max(numbers.values())
    if len(path) != size * size or len(set(path)) != len(path):
        return "Der Pfad muss jedes Feld genau einmal besuchen."
    for a, b in zip(path, path[1:]):
        if b not in _neighbours(size, a):
            return "Der Pfad springt."
        if _edge(a, b) in walls:
            return "Der Pfad geht durch eine Wand."
    labels = [numbers[i] for i in path if i in numbers]
    if labels != list(range(1, last + 1)):
        return "Die Zahlen müssen der Reihe nach besucht werden."
    if numbers.get(path[0]) != 1 or numbers.get(path[-1]) != last:
        return f"Der Pfad beginnt bei 1 und endet bei {last}."
    return None


def hint(path: list[int], data: dict) -> tuple[int, list[int]]:
    """How much of the drawn path is right, and the next cells (up to the next number, at most 4)."""
    solution = data["path"]
    keep = 0
    while keep < len(path) and keep < len(solution) and path[keep] == solution[keep]:
        keep += 1
    numbers = {cell for cell, _label in data["numbers"]}
    nxt = []
    for cell in solution[max(keep, 1) :]:
        nxt.append(cell)
        if cell in numbers or len(nxt) == 4:
            break
    if keep == 0:
        nxt = [solution[0], *nxt][:4]
    return keep, nxt


def initial_state(data: dict) -> dict:
    return {"path": []}


def clean_state(state: dict, data: dict) -> dict:
    if not isinstance(state, dict):
        raise ApiError(400, "Ungültiger Spielstand.")
    return {"path": _path(state.get("path", []), data["size"])}


def view(state: dict, data: dict, finished: bool, day: str) -> dict:
    return {
        "format": data["format"],
        "number": daily.number(day, FIRST_DAY),
        "size": data["size"],
        "numbers": data["numbers"],
        "walls": data["walls"],
        "path": state["path"],
        "solution": data["path"] if finished else None,
    }
