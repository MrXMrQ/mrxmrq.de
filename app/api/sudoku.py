"""Sudoku: generated puzzles with exactly one solution, rated by the techniques they need.

Grids are strings of 81 digits, row by row, 0 = empty. A full grid is filled at random by
backtracking; cells are then removed in symmetric pairs as long as the puzzle keeps a single
solution (`count_solutions` stops at two). The difficulty comes from `rate`, a solver that
only uses human techniques:

    level 1  naked and hidden singles
    level 2  pointing, box/line reduction, naked pairs
    level 3  hidden pairs, naked triples, X-Wing
    level 4  needs more than that (trial and error or advanced chains)
"""

import random
import re
import secrets

import daily
from errors import ApiError

ID = "sudoku"
MODES = ("daily", "free")
DIFFICULTIES = ("easy", "medium", "hard", "expert")
# Monday … Sunday
DAILY_LEVELS = ("easy", "medium", "medium", "hard", "hard", "expert", "medium")

ROWS = [[r * 9 + c for c in range(9)] for r in range(9)]
COLS = [[r * 9 + c for r in range(9)] for c in range(9)]
BOXES = [[(br * 3 + r) * 9 + bc * 3 + c for r in range(3) for c in range(3)] for br in range(3) for bc in range(3)]
UNITS = ROWS + COLS + BOXES
PEERS = [sorted({p for u in UNITS if i in u for p in u} - {i}) for i in range(81)]
ALL = 0x1FF  # candidates 1–9 as bits 0–8


def _bit(d: int) -> int:
    return 1 << (d - 1)


def _digits(mask: int) -> list[int]:
    return [d for d in range(1, 10) if mask & _bit(d)]


def _bits(mask: int) -> int:
    return bin(mask).count("1")


# ---------- brute force ----------


def count_solutions(grid: list[int], limit: int = 2) -> int:
    """Number of solutions, counting stops at `limit`."""
    cells = list(grid)
    for i, v in enumerate(cells):
        if v:
            for p in PEERS[i]:
                if cells[p] == v:
                    return 0
    found = 0

    def free(i: int) -> int:
        mask = ALL
        for p in PEERS[i]:
            if cells[p]:
                mask &= ~_bit(cells[p])
        return mask

    def search() -> bool:
        nonlocal found
        best, best_mask, best_n = -1, 0, 10
        for i in range(81):
            if not cells[i]:
                mask = free(i)
                n = _bits(mask)
                if n < best_n:
                    best, best_mask, best_n = i, mask, n
                    if n <= 1:
                        break
        if best < 0:
            found += 1
            return found >= limit
        for d in _digits(best_mask):
            cells[best] = d
            if search():
                return True
        cells[best] = 0
        return False

    search()
    return found


def solve(grid: list[int]) -> list[int] | None:
    """The first solution found, or None."""
    cells = list(grid)

    def search() -> bool:
        best, best_mask, best_n = -1, 0, 10
        for i in range(81):
            if not cells[i]:
                mask = ALL
                for p in PEERS[i]:
                    if cells[p]:
                        mask &= ~_bit(cells[p])
                n = _bits(mask)
                if n < best_n:
                    best, best_mask, best_n = i, mask, n
                    if n <= 1:
                        break
        if best < 0:
            return True
        for d in _digits(best_mask):
            cells[best] = d
            if search():
                return True
        cells[best] = 0
        return False

    return cells if search() else None


def full_grid(rng: random.Random) -> list[int]:
    cells = [0] * 81

    def fill(i: int) -> bool:
        if i == 81:
            return True
        digits = list(range(1, 10))
        rng.shuffle(digits)
        for d in digits:
            if all(cells[p] != d for p in PEERS[i]):
                cells[i] = d
                if fill(i + 1):
                    return True
        cells[i] = 0
        return False

    fill(0)
    return cells


# ---------- human techniques ----------


class _Board:
    def __init__(self, grid: list[int]):
        self.cells = [0] * 81
        self.cands = [ALL] * 81
        for i, v in enumerate(grid):
            if v:
                self.place(i, v)

    def place(self, i: int, d: int) -> None:
        self.cells[i] = d
        self.cands[i] = 0
        for p in PEERS[i]:
            self.cands[p] &= ~_bit(d)

    def eliminate(self, cells, mask: int) -> bool:
        changed = False
        for i in cells:
            if not self.cells[i] and self.cands[i] & mask:
                self.cands[i] &= ~mask
                changed = True
        return changed

    def solved(self) -> bool:
        return all(self.cells)

    def broken(self) -> bool:
        return any(not self.cells[i] and not self.cands[i] for i in range(81))

    # level 1
    def singles(self) -> bool:
        for i in range(81):
            if not self.cells[i] and _bits(self.cands[i]) == 1:
                self.place(i, self.cands[i].bit_length())
                return True
        for unit in UNITS:
            for d in range(1, 10):
                spots = [i for i in unit if not self.cells[i] and self.cands[i] & _bit(d)]
                if len(spots) == 1:
                    self.place(spots[0], d)
                    return True
        return False

    # level 2
    def pointing(self) -> bool:
        changed = False
        for box in BOXES:
            for d in range(1, 10):
                spots = [i for i in box if not self.cells[i] and self.cands[i] & _bit(d)]
                if len(spots) < 2:
                    continue
                for lines in (ROWS, COLS):
                    for line in lines:
                        if all(i in line for i in spots):
                            changed |= self.eliminate([i for i in line if i not in box], _bit(d))
        for lines in (ROWS, COLS):
            for line in lines:
                for d in range(1, 10):
                    spots = [i for i in line if not self.cells[i] and self.cands[i] & _bit(d)]
                    if len(spots) < 2:
                        continue
                    for box in BOXES:
                        if all(i in box for i in spots):
                            changed |= self.eliminate([i for i in box if i not in line], _bit(d))
        return changed

    def naked_pairs(self) -> bool:
        changed = False
        for unit in UNITS:
            pairs = [i for i in unit if not self.cells[i] and _bits(self.cands[i]) == 2]
            for a in range(len(pairs)):
                for b in range(a + 1, len(pairs)):
                    mask = self.cands[pairs[a]]
                    if self.cands[pairs[b]] == mask:
                        changed |= self.eliminate([i for i in unit if i not in (pairs[a], pairs[b])], mask)
        return changed

    # level 3
    def hidden_pairs(self) -> bool:
        changed = False
        for unit in UNITS:
            where = {d: [i for i in unit if not self.cells[i] and self.cands[i] & _bit(d)] for d in range(1, 10)}
            twos = [d for d, spots in where.items() if len(spots) == 2]
            for a in range(len(twos)):
                for b in range(a + 1, len(twos)):
                    if where[twos[a]] == where[twos[b]]:
                        keep = _bit(twos[a]) | _bit(twos[b])
                        for i in where[twos[a]]:
                            if self.cands[i] & ~keep:
                                self.cands[i] &= keep
                                changed = True
        return changed

    def naked_triples(self) -> bool:
        changed = False
        for unit in UNITS:
            small = [i for i in unit if not self.cells[i] and 2 <= _bits(self.cands[i]) <= 3]
            n = len(small)
            for a in range(n):
                for b in range(a + 1, n):
                    for c in range(b + 1, n):
                        mask = self.cands[small[a]] | self.cands[small[b]] | self.cands[small[c]]
                        if _bits(mask) == 3:
                            trio = (small[a], small[b], small[c])
                            changed |= self.eliminate([i for i in unit if i not in trio], mask)
        return changed

    def x_wing(self) -> bool:
        changed = False
        for lines, across in ((ROWS, COLS), (COLS, ROWS)):
            for d in range(1, 10):
                spots = []
                for line in lines:
                    pos = [k for k, i in enumerate(line) if not self.cells[i] and self.cands[i] & _bit(d)]
                    spots.append(pos)
                for a in range(9):
                    if len(spots[a]) != 2:
                        continue
                    for b in range(a + 1, 9):
                        if spots[b] == spots[a]:
                            for k in spots[a]:
                                others = [i for j, i in enumerate(across[k]) if j not in (a, b)]
                                changed |= self.eliminate(others, _bit(d))
        return changed


LEVELS = (
    (1, ("singles",)),
    (2, ("pointing", "naked_pairs")),
    (3, ("hidden_pairs", "naked_triples", "x_wing")),
)


def rate(grid: list[int]) -> int:
    """The hardest level of technique needed to solve the puzzle (4: more than these)."""
    board = _Board(grid)
    hardest = 1
    while not board.solved():
        if board.broken():
            return 4
        for level, steps in LEVELS:
            if any(getattr(board, step)() for step in steps):
                hardest = max(hardest, level)
                break
        else:
            return 4
    return hardest


# ---------- generating ----------

# (fewest givens, most givens, accepted levels) per difficulty
TARGETS = {
    "easy": (36, 40, (1,)),
    "medium": (29, 34, (1,)),
    "hard": (24, 30, (2, 3)),
    "expert": (20, 27, (3, 4)),
}


def _dig(solution: list[int], rng: random.Random, fewest: int) -> list[int]:
    """Removes cells in symmetric pairs while the solution stays unique, down to `fewest` givens."""
    grid = list(solution)
    order = list(range(41))  # cell i and its mirror 80 - i (40 is the centre)
    rng.shuffle(order)
    givens = 81
    for i in order:
        pair = {i, 80 - i}
        if givens - len(pair) < fewest:
            continue
        saved = [grid[j] for j in pair]
        for j in pair:
            grid[j] = 0
        if count_solutions(grid) == 1:
            givens -= len(pair)
        else:
            for j, v in zip(pair, saved):
                grid[j] = v
    return grid


def generate(difficulty: str, rng: random.Random, attempts: int = 400) -> dict:
    """A puzzle of the difficulty: givens, solution and its rating."""
    fewest, most, levels = TARGETS[difficulty]
    best = None
    for _ in range(attempts):
        solution = full_grid(rng)
        grid = _dig(solution, rng, fewest)
        givens = sum(1 for v in grid if v)
        # easy puzzles keep more givens: put back pairs of the solution until there are enough
        target = rng.randint(fewest, most)
        cells = [i for i in range(41) if not grid[i]]
        rng.shuffle(cells)
        while givens < target and cells:
            i = cells.pop()
            for j in {i, 80 - i}:
                if not grid[j]:
                    grid[j] = solution[j]
                    givens += 1
        if givens > most:
            continue
        level = rate(grid)
        if level in levels:
            return _puzzle(grid, solution, difficulty, level)
        best = best or (grid, solution, level)
    # practically never: take the last one that was unique
    grid, solution, level = best
    return _puzzle(grid, solution, difficulty, level)


def _puzzle(grid: list[int], solution: list[int], difficulty: str, level: int) -> dict:
    return {
        "givens": "".join(map(str, grid)),
        "solution": "".join(map(str, solution)),
        "difficulty": difficulty,
        "level": level,
    }


def daily_key(day: str) -> str:
    return f"{ID}:daily:{day}"


def daily_level(day: str) -> str:
    return DAILY_LEVELS[daily.weekday(day)]


def free_key() -> str:
    return f"{ID}:free:{secrets.token_hex(8)}"


def daily_puzzle(day: str) -> dict:
    return generate(daily_level(day), daily.rng(daily_key(day)))


def free_puzzle(difficulty: str) -> dict:
    return generate(difficulty, random.Random(secrets.randbits(64)))


# ---------- playing ----------


def _grid(text, givens: str) -> str:
    """A grid sent by the browser: 81 digits that keep every given."""
    text = str(text)
    if len(text) != 81 or not text.isascii() or not text.isdigit():
        raise ApiError(400, "Ungültiges Gitter.")
    if any(g != "0" and t != g for g, t in zip(givens, text)):
        raise ApiError(400, "Vorgegebene Zahlen lassen sich nicht ändern.")
    return text


def _notes(notes) -> list[int]:
    if not isinstance(notes, list) or len(notes) != 81 or not all(isinstance(n, int) and 0 <= n <= ALL for n in notes):
        raise ApiError(400, "Ungültige Notizen.")
    return notes


# Hearts: every Sudoku starts with HEARTS. "Check" costs one for every wrong cell it finds; a cell
# that still holds the same wrong digit it was caught with costs nothing a second time. When the last
# one is gone the Sudoku is lost. The server counts them in the run's state (`heartsLost`, and
# `flagged`: the wrong digit per cell that was already paid for), never the browser.
HEARTS = 3
SERVER_KEYS = ("heartsLost", "flagged")


def hearts_left(state: dict) -> int:
    return max(0, HEARTS - state.get("heartsLost", 0))


def charge(state: dict, wrong: list[int]) -> int:
    """Books the hearts a check costs into the state; returns how many it took."""
    flagged = list(state.get("flagged") or "0" * 81)
    entries = state["entries"]
    new = [i for i in wrong if flagged[i] != entries[i]]
    for i in wrong:
        flagged[i] = entries[i]
    taken = min(len(new), hearts_left(state))
    state["flagged"] = "".join(flagged)
    state["heartsLost"] = state.get("heartsLost", 0) + taken
    return taken


def initial_state(data: dict) -> dict:
    return {"entries": data["givens"], "notes": [0] * 81, "heartsLost": 0}


def clean_state(state: dict, data: dict) -> dict:
    """Progress the browser saves (entries and notes): checked for shape, never for correctness."""
    if not isinstance(state, dict):
        raise ApiError(400, "Ungültiger Spielstand.")
    return {"entries": _grid(state.get("entries"), data["givens"]), "notes": _notes(state.get("notes", [0] * 81))}


def wrong_cells(entries: str, data: dict) -> list[int]:
    """Filled cells that differ from the solution (the check button)."""
    return [i for i, (e, s) in enumerate(zip(entries, data["solution"])) if e != "0" and e != s]


def view(state: dict, data: dict, finished: bool, day: str) -> dict:
    return {
        "givens": data["givens"],
        "difficulty": data["difficulty"],
        "entries": state["entries"],
        "notes": state["notes"],
        "solution": data["solution"] if finished else None,
        "hearts": {"max": HEARTS, "left": hearts_left(state)},
    }


# ---------- replays ----------
#
# The browser logs what the player does, one item per action: "<tenths of a second since the last
# action in base 36><op>…", comma-separated. Ops: p<cell><digit> places a digit (0 clears),
# n<cell><digit> toggles a note, u / r undo / redo, c the check button, s a reload (the browser's
# undo history starts again). Cells are two base-36 characters. The rules are the browser's
# (src/lib/games/sudoku/logic.ts and replay.ts): placing a digit takes it out of the notes of every
# cell that sees it, undo keeps at most 500 steps. A solved run's log must end on the solution.

MAX_MOVES = 6000
# the browser's clock may run a little ahead of the server's end of the run
MOVES_SLACK_TENTHS = 100
_MOVE = re.compile(r"([0-9a-z]{1,5})(?:([pn])([0-9a-z]{2})([0-9])|([urcs]))")
_PEERS = [
    sorted({j for j in range(81) if j != i and (j // 9 == i // 9 or j % 9 == i % 9 or (j // 27 == i // 27 and j % 9 // 3 == i % 9 // 3))})
    for i in range(81)
]
HISTORY = 500


def parse_moves(text: str) -> list[tuple[int, str, int, int]] | None:
    """(tenths since the start, op, cell, digit) per action, or None if the log is malformed."""
    if not isinstance(text, str) or not text:
        return None
    parts = text.split(",")
    if len(parts) > MAX_MOVES:
        return None
    moves, t = [], 0
    for part in parts:
        m = _MOVE.fullmatch(part)
        if not m:
            return None
        t += int(m.group(1), 36)
        if m.group(2):
            cell = int(m.group(3), 36)
            if cell > 80 or (m.group(2) == "n" and m.group(4) == "0"):
                return None
            moves.append((t, m.group(2), cell, int(m.group(4))))
        else:
            moves.append((t, m.group(5), -1, 0))
    return moves


def play_moves(givens: str, moves: list[tuple[int, str, int, int]]) -> tuple[str, list[int]] | None:
    """The grid (entries, notes) after the moves, or None if one touches a given."""
    entries, notes = list(givens), [0] * 81
    past: list[tuple[list[str], list[int]]] = []
    future: list[tuple[list[str], list[int]]] = []
    for _, op, cell, digit in moves:
        if op in "pn":
            if givens[cell] != "0":
                return None
            past.append((entries[:], notes[:]))
            if len(past) > HISTORY:
                past.pop(0)
            future = []
            if op == "p":
                entries[cell] = str(digit)
                notes[cell] = 0
                if digit:
                    for peer in _PEERS[cell]:
                        notes[peer] &= ~(1 << (digit - 1))
            else:
                notes[cell] ^= 1 << (digit - 1)
        elif op == "u" and past:
            future.append((entries, notes))
            entries, notes = past.pop()
        elif op == "r" and future:
            past.append((entries, notes))
            entries, notes = future.pop()
        elif op == "s":
            past, future = [], []
    return "".join(entries), notes


def clean_moves(text, data: dict, duration_ms: int, solved: bool) -> dict | None:
    """What a finished run keeps for its replay: the log and its number of moves (entries, notes, undo
    and redo),
    if it is well-formed, fits the run's time, never touches a given and, for a solved run, ends on
    the solution. Otherwise nothing: the result counts all the same."""
    moves = parse_moves(text)
    if not moves or moves[-1][0] > duration_ms // 100 + MOVES_SLACK_TENTHS:
        return None
    grid = play_moves(data["givens"], moves)
    if not grid or (solved and grid[0] != data["solution"]):
        return None
    return {"moves": text, "moveCount": sum(1 for m in moves if m[1] in "pnur")}
