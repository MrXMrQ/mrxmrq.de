"""Pixelsweeper, the site's Minesweeper (own name, like Pixel-Pasch): open every cell without a mine; a number tells how many of the eight neighbours
hide one. Flags mark suspected mines, a click on a number whose flags are complete opens the rest of
its neighbours (chord).

The server keeps the mines; the browser only learns what is opened (and every mine once the game is
over). Moves arrive in small batches (`r<cell>` open, `f<cell>` flag on/off, `c<cell>` chord) and
are applied in order; the game ends on the move that opens a mine or the last safe cell.

- **Daily**: the same board for everyone, drawn from `daily.rng` and the weekday's level. It starts
  with an opening already uncovered (the biggest empty region), and a solver checks that the rest
  follows by logic alone: no guess is ever needed, so the fastest time is skill, not luck.
- **Free**: the board is drawn on the first click, with that cell and its neighbours free of mines,
  so the first click always opens a region; it needs no guess either (if the solver finds no such
  board quickly, a classic one is taken, which may need one).

Cells are numbered row by row (`row * width + column`). A board's mines are a bit mask in hex.
"""

import random
import re
import secrets

import daily
from errors import ApiError

ID = "pixelsweeper"
MODES = ("daily", "free")
# (width, height, mines): the classic easy and medium; hard is square like them, with the classic
# 99 mines at the classic density (22 × 22 instead of 30 × 16)
LEVELS = {"easy": (9, 9, 10), "medium": (16, 16, 40), "hard": (22, 22, 99)}
DIFFICULTIES = tuple(LEVELS)
# Monday … Sunday: easy at the start of the week, hard towards its end
DAILY_LEVELS = ("easy", "medium", "medium", "medium", "hard", "hard", "medium")
# Pixelsweeper #1
FIRST_DAY = "2026-11-04"
# boards drawn for a daily before giving up (a hard one needs a few dozen)
DAILY_ATTEMPTS = 5000
# boards drawn around a first click before a classic one is taken (a request waits for them)
FREE_ATTEMPTS = 300
# moves in one request; the browser sends what piled up while the last one was on its way
MOVES_MAX = 300

# what the state keeps per cell
HIDDEN, FLAG, OPEN, BOOM = ".", "f", "o", "x"
_MOVE = re.compile(r"^([rfc])(\d{1,3})$")

_neighbours_cache: dict[tuple[int, int], list[list[int]]] = {}


def neighbours(width: int, height: int) -> list[list[int]]:
    """The up to eight neighbours of every cell."""
    key = (width, height)
    if key not in _neighbours_cache:
        out = []
        for i in range(width * height):
            r, c = divmod(i, width)
            out.append([
                (r + dr) * width + c + dc
                for dr in (-1, 0, 1) for dc in (-1, 0, 1)
                if (dr or dc) and 0 <= r + dr < height and 0 <= c + dc < width
            ])
        _neighbours_cache[key] = out
    return _neighbours_cache[key]


def encode(mines: set[int]) -> str:
    return format(sum(1 << i for i in mines), "x")


def decode(text: str) -> set[int]:
    mask = int(text, 16)
    return {i for i in range(mask.bit_length()) if mask >> i & 1}


def numbers(width: int, height: int, mines: set[int]) -> list[int]:
    """Mines around every cell (a mine's own number is never shown)."""
    nb = neighbours(width, height)
    return [sum(1 for n in nb[i] if n in mines) for i in range(width * height)]


def _region(nb: list[list[int]], nums: list[int], start: int) -> set[int]:
    """What opening `start` uncovers: empty cells spread to their neighbours."""
    seen = {start}
    todo = [start]
    while todo:
        c = todo.pop()
        if nums[c] == 0:
            for n in nb[c]:
                if n not in seen:
                    seen.add(n)
                    todo.append(n)
    return seen


def bbbv(width: int, height: int, mines: set[int]) -> int:
    """Bechtel's Board Benchmark Value: the fewest clicks that open the board without flags
    (one per empty region, one per number that no empty region opens)."""
    nb = neighbours(width, height)
    nums = numbers(width, height, mines)
    covered: set[int] = set()
    clicks = 0
    for i in range(width * height):
        if i not in mines and nums[i] == 0 and i not in covered:
            clicks += 1
            covered |= _region(nb, nums, i)
    return clicks + sum(1 for i in range(width * height) if i not in mines and i not in covered)


# ---------- the no-guess check ----------


def solvable(width: int, height: int, mines: set[int], start: int) -> bool:
    """Whether a player who sees the opening around `start` can open the whole board by logic.

    Reasoning like a person: a number with all its mines found makes its other neighbours safe, a
    number with as many hidden neighbours as missing mines makes them all mines; two overlapping
    numbers compare how many of their mines can sit in the shared cells; at the end the count of
    mines left decides. If none of that tells anything new, a guess would be needed.
    """
    n = width * height
    nb = neighbours(width, height)
    nums = numbers(width, height, mines)
    UNKNOWN, OPENED, MINE = 0, 1, 2
    state = [UNKNOWN] * n
    safe_left = n - len(mines)
    known_mines = 0

    def uncover(i: int) -> None:
        nonlocal safe_left
        todo = [i]
        while todo:
            c = todo.pop()
            if state[c] != UNKNOWN:
                continue
            state[c] = OPENED
            safe_left -= 1
            if nums[c] == 0:
                todo.extend(x for x in nb[c] if state[x] == UNKNOWN)

    uncover(start)
    while safe_left:
        constraints: dict[frozenset[int], int] = {}
        for c in range(n):
            if state[c] == OPENED and nums[c]:
                hidden = frozenset(x for x in nb[c] if state[x] == UNKNOWN)
                if hidden:
                    constraints[hidden] = nums[c] - sum(1 for x in nb[c] if state[x] == MINE)
        safe: set[int] = set()
        found: set[int] = set()
        for cells, left in constraints.items():
            if left == 0:
                safe |= cells
            elif left == len(cells):
                found |= cells
        if not safe and not found:
            listed = list(constraints.items())
            by_cell: dict[int, list[int]] = {}
            for k, (cells, _left) in enumerate(listed):
                for c in cells:
                    by_cell.setdefault(c, []).append(k)
            for a, (cells_a, left_a) in enumerate(listed):
                for b in {k for c in cells_a for k in by_cell[c] if k > a}:
                    cells_b, left_b = listed[b]
                    shared = cells_a & cells_b
                    only_a, only_b = cells_a - shared, cells_b - shared
                    most = min(len(shared), left_a, left_b)
                    least = max(0, left_a - len(only_a), left_b - len(only_b))
                    for only, left in ((only_a, left_a), (only_b, left_b)):
                        if not only:
                            continue
                        if left - most == len(only):
                            found |= only
                        elif left - least == 0:
                            safe |= only
        if not safe and not found:
            hidden = [c for c in range(n) if state[c] == UNKNOWN]
            if known_mines == len(mines):
                safe = set(hidden)
            elif len(mines) - known_mines == len(hidden):
                found = set(hidden)
            else:
                return False
        if any(c not in mines for c in found) or any(c in mines for c in safe):
            raise AssertionError("the solver concluded something wrong")
        for c in found:
            if state[c] == UNKNOWN:
                state[c] = MINE
                known_mines += 1
        for c in safe:
            uncover(c)
    return True


# ---------- boards ----------


def _board(level: str, mines: set[int], start: int | None) -> dict:
    width, height, _count = LEVELS[level]
    return {
        "difficulty": level, "width": width, "height": height, "count": len(mines), "mines": encode(mines),
        "start": start, "bbbv": bbbv(width, height, mines),
    }


def daily_board(level: str, rng: random.Random) -> dict:
    """A board that needs no guess, with the opening it starts from."""
    width, height, count = LEVELS[level]
    nb = neighbours(width, height)
    for _ in range(DAILY_ATTEMPTS):
        mines = set(rng.sample(range(width * height), count))
        nums = numbers(width, height, mines)
        # the biggest empty region is the opening: everyone starts there
        best: set[int] = set()
        start = None
        covered: set[int] = set()
        for i in range(width * height):
            if i not in mines and nums[i] == 0 and i not in covered:
                region = _region(nb, nums, i)
                covered |= region
                if len(region) > len(best):
                    best, start = region, i
        if start is not None and solvable(width, height, mines, start):
            return _board(level, mines, start)
    raise RuntimeError(f"no daily Pixelsweeper board ({level})")


def free_board(level: str, first: int, rng: random.Random | None = None) -> dict:
    """A board drawn on the first click: no mine on it or around it, and no guess needed from there."""
    width, height, count = LEVELS[level]
    rng = rng or secrets.SystemRandom()
    keep = {first, *neighbours(width, height)[first]}
    free = [i for i in range(width * height) if i not in keep]
    for _ in range(FREE_ATTEMPTS):
        mines = set(rng.sample(free, count))
        if solvable(width, height, mines, first):
            return _board(level, mines, None)
    return _board(level, mines, None)


def daily_key(day: str) -> str:
    return f"{ID}:{day}"


def daily_level(day: str) -> str:
    return DAILY_LEVELS[daily.weekday(day)]


def new_puzzle(mode: str, day: str, difficulty: str | None) -> tuple[str, str | None, dict]:
    level = daily_level(day)
    return daily_key(day), level, daily_board(level, daily.rng(daily_key(day)))


# ---------- playing ----------


def check_cell(level: str, cell) -> int:
    width, height, _count = LEVELS[level]
    if not isinstance(cell, int) or isinstance(cell, bool) or not 0 <= cell < width * height:
        raise ApiError(400, "Dieses Feld gibt es auf dem Minenfeld nicht.")
    return cell


def parse_moves(moves: list[str], board: dict) -> list[tuple[str, int]]:
    if len(moves) > MOVES_MAX:
        raise ApiError(400, "Zu viele Züge auf einmal.")
    out = []
    for move in moves:
        m = _MOVE.match(move) if isinstance(move, str) else None
        if not m or int(m[2]) >= board["width"] * board["height"]:
            raise ApiError(400, "Ungültiger Zug.")
        out.append((m[1], int(m[2])))
    return out


def board_of(state: dict, data: dict | None) -> dict:
    """The daily board comes from the puzzles table, a free one lives in its run."""
    return data or state["board"]


def _open(cells: list[str], nb: list[list[int]], nums: list[int], mines: set[int], i: int) -> None:
    if i in mines:
        cells[i] = BOOM
        return
    todo = [i]
    while todo:
        c = todo.pop()
        if cells[c] != HIDDEN:
            continue
        cells[c] = OPEN
        if nums[c] == 0:
            todo.extend(x for x in nb[c] if cells[x] == HIDDEN)


def outcome(state: dict, data: dict | None) -> str | None:
    """'lost' once a mine is open, 'won' once every other cell is, else None."""
    board = board_of(state, data)
    cells = state["cells"]
    if BOOM in cells:
        return "lost"
    if cells.count(OPEN) == board["width"] * board["height"] - board["count"]:
        return "won"
    return None


def play(state: dict, data: dict | None, moves: list[tuple[str, int]]) -> tuple[dict, int]:
    """Applies moves in order until the game is over; returns the new state and the clicks that
    changed something (a click on an open cell or a chord that can't open anything isn't one)."""
    board = board_of(state, data)
    width, height = board["width"], board["height"]
    nb = neighbours(width, height)
    mines = decode(board["mines"])
    nums = numbers(width, height, mines)
    cells = list(state["cells"])
    clicks = 0
    for op, i in moves:
        if outcome({**state, "cells": cells}, data):
            break
        if op == "f":
            if cells[i] not in (HIDDEN, FLAG):
                continue
            cells[i] = FLAG if cells[i] == HIDDEN else HIDDEN
        elif op == "r":
            if cells[i] != HIDDEN:
                continue
            _open(cells, nb, nums, mines, i)
        else:
            around = nb[i]
            hidden = [x for x in around if cells[x] == HIDDEN]
            if cells[i] != OPEN or not hidden or sum(1 for x in around if cells[x] == FLAG) != nums[i]:
                continue
            # a wrong flag makes a chord open a mine; every mine it opens counts
            for x in hidden:
                _open(cells, nb, nums, mines, x)
        clicks += 1
    return {**state, "cells": "".join(cells)}, clicks


def figures(state: dict, data: dict | None) -> tuple[int, int]:
    """Mines flagged right (a flag on a safe cell never counts) and mines that went off."""
    mines = decode(board_of(state, data)["mines"])
    cells = state["cells"]
    return sum(1 for i in mines if cells[i] == FLAG), cells.count(BOOM)


def initial_state(data: dict) -> dict:
    """A daily run: the opening is uncovered from the start (it is no click of the player)."""
    width, height = data["width"], data["height"]
    mines = decode(data["mines"])
    cells = [HIDDEN] * (width * height)
    _open(cells, neighbours(width, height), numbers(width, height, mines), mines, data["start"])
    return {"cells": "".join(cells)}


def free_state(level: str, first: int) -> dict:
    """A free run, started by its first click: the board is drawn around it, then it opens."""
    board = free_board(level, first)
    state = {"board": board, "cells": HIDDEN * (board["width"] * board["height"])}
    state, _clicks = play(state, None, [("r", first)])
    return state


def blank(level: str) -> dict:
    """The covered board of a level, before the first click (nothing to hide yet)."""
    width, height, count = LEVELS[level]
    return {"difficulty": level, "width": width, "height": height, "mines": count, "number": None, "start": None,
            "cells": HIDDEN * (width * height), "bbbv": None, "found": None, "exploded": None}


def view(state: dict, data: dict | None, finished: bool, day: str) -> dict:
    """The board as the browser sees it, one character per cell: `.` covered, `F` a flag, `0`–`8`
    open; once it is over also `*` a mine, `X` one that went off, `W` a flag on a safe cell."""
    board = board_of(state, data)
    mines = decode(board["mines"]) if finished else set()
    nums = numbers(board["width"], board["height"], decode(board["mines"]))
    shown = []
    for i, c in enumerate(state["cells"]):
        if c == OPEN:
            shown.append(str(nums[i]))
        elif c == BOOM:
            shown.append("X")
        elif c == FLAG:
            shown.append("W" if finished and i not in mines else "F")
        else:
            shown.append("*" if i in mines else ".")
    found, exploded = figures(state, data) if finished else (None, None)
    return {
        "difficulty": board["difficulty"],
        "width": board["width"],
        "height": board["height"],
        "mines": board["count"],
        "number": daily.number(day, FIRST_DAY) if data else None,
        "start": board["start"],
        "cells": "".join(shown),
        "bbbv": board["bbbv"] if finished else None,
        "found": found,
        "exploded": exploded,
    }


def exported(state: dict, finished: bool) -> dict:
    """The data export: a game still going keeps its mines to itself."""
    return state if finished else {k: v for k, v in state.items() if k != "board"}
