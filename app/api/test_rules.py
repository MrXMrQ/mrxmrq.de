"""Rules of the games without the web layer: days, streaks, Wordle, Sudoku, Zip, Minesweeper and Snake.

    cd app/api && .venv/bin/python -m unittest -v test_rules
"""

import json
import os
import random
import secrets
import tempfile
import unittest

os.environ.setdefault("ACCOUNTS_PEPPER", secrets.token_hex(32))
os.environ.setdefault("ACCOUNTS_DB", os.path.join(tempfile.mkdtemp(), "test.db"))
os.environ.setdefault("COOKIE_SECURE", "0")

import daily  # noqa: E402
import minesweeper  # noqa: E402
import snake  # noqa: E402
import streaks  # noqa: E402
import sudoku  # noqa: E402
import wordle  # noqa: E402
import zipgame  # noqa: E402
from errors import ApiError  # noqa: E402
from streaks import Streak  # noqa: E402

VECTORS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "fixtures", "snake-vectors.json")


def ms(iso: str) -> int:
    from datetime import datetime

    return int(datetime.fromisoformat(iso).timestamp() * 1000)


class DayTest(unittest.TestCase):
    def test_boundary_is_midnight_in_berlin(self):
        # winter (UTC+1) and summer time (UTC+2)
        self.assertEqual(daily.day_of(ms("2026-11-02T22:59:59.999+00:00")), "2026-11-02")
        self.assertEqual(daily.day_of(ms("2026-11-02T23:00:00+00:00")), "2026-11-03")
        self.assertEqual(daily.day_of(ms("2026-07-01T21:59:59.999+00:00")), "2026-07-01")
        self.assertEqual(daily.day_of(ms("2026-07-01T22:00:00+00:00")), "2026-07-02")

    def test_start_of_day(self):
        self.assertEqual(daily.start_ms("2026-11-03"), ms("2026-11-02T23:00:00+00:00"))
        # the night the clocks go back has 25 hours
        self.assertEqual(daily.start_ms("2026-10-26") - daily.start_ms("2026-10-25"), 25 * 3600_000)
        self.assertEqual(daily.day_of(daily.start_ms("2026-10-26") - 1), "2026-10-25")

    def test_same_key_same_numbers(self):
        self.assertEqual(daily.rng("x:2026-11-02").random(), daily.rng("x:2026-11-02").random())
        self.assertNotEqual(daily.rng("x:2026-11-02").random(), daily.rng("x:2026-11-03").random())


class StreakTest(unittest.TestCase):
    def test_rules(self):
        s = streaks.advance(Streak(), "2026-11-02")
        self.assertEqual(s, Streak(1, 1, 1, "2026-11-02"))  # first one starts a streak
        s = streaks.advance(s, "2026-11-03")
        self.assertEqual((s.current, s.best, s.total), (2, 2, 2))  # yesterday solved: continues
        self.assertEqual(streaks.advance(s, "2026-11-03"), s)  # same day again: nothing
        self.assertEqual(streaks.advance(s, "2026-11-01"), s)  # an older day never rewrites it
        s = streaks.advance(s, "2026-11-05")
        self.assertEqual((s.current, s.best, s.total), (1, 2, 3))  # a day missed: starts again

    def test_shown_streak_breaks_after_a_missed_day(self):
        s = Streak(4, 4, 4, "2026-11-02")
        self.assertEqual(streaks.shown(s, "2026-11-02"), 4)
        self.assertEqual(streaks.shown(s, "2026-11-03"), 4)  # today not played yet: still alive
        self.assertEqual(streaks.shown(s, "2026-11-04"), 0)
        self.assertEqual(streaks.shown(Streak(), "2026-11-04"), 0)

    def test_derive_matches_advancing(self):
        rng = random.Random(5)
        for _ in range(50):
            days = sorted({daily.shift("2026-01-01", rng.randrange(60)) for _ in range(rng.randrange(1, 30))})
            s = Streak()
            for day in days:
                s = streaks.advance(s, day)
            self.assertEqual(streaks.derive(days + days[:3]), s)
            # longest run of consecutive days
            longest = run = 1
            for a, b in zip(days, days[1:]):
                run = run + 1 if daily.shift(a, 1) == b else 1
                longest = max(longest, run)
            self.assertEqual(s.best, longest)
            self.assertEqual(s.total, len(days))


class WordleTest(unittest.TestCase):
    def test_feedback(self):
        self.assertEqual(wordle.feedback("crane", "crane"), "ggggg")
        self.assertEqual(wordle.feedback("eerie", "crane"), "bbybg")
        # repeated letters: yellow only as often as left over after the greens
        self.assertEqual(wordle.feedback("kebab", "abbey"), "bygyy")
        self.assertEqual(wordle.feedback("lllll", "hello"), "bbggb")
        self.assertEqual(wordle.feedback("geese", "those"), "bbbgg")
        self.assertEqual(wordle.feedback("alley", "label"), "yyygb")
        self.assertEqual(wordle.feedback("speed", "abide"), "bbyby")

    def test_play(self):
        data = {"answer": "crane"}
        state = wordle.initial_state(data)
        with self.assertRaises(ApiError):
            wordle.play(state, data, "abc")
        with self.assertRaises(ApiError) as err:
            wordle.play(state, data, "qqqqq")
        self.assertEqual(err.exception.status, 422)
        for i in range(5):
            state, outcome = wordle.play(state, data, "eerie")
            self.assertIsNone(outcome)
        state, outcome = wordle.play(state, data, "eerie")
        self.assertEqual(outcome, "lost")
        self.assertEqual(len(state["marks"]), 6)
        with self.assertRaises(ApiError):
            wordle.play(state, data, "crane")
        state, outcome = wordle.play(wordle.initial_state(data), data, "CRANE ")
        self.assertEqual(outcome, "won")

    def test_answers(self):
        self.assertGreater(len(wordle.ANSWERS), 1500)
        self.assertTrue(set(wordle.ANSWERS) <= wordle.ALLOWED)
        days = [daily.shift("2026-11-01", i) for i in range(400)]
        words = [wordle.answer(d) for d in days]
        self.assertEqual(words, [wordle.answer(d) for d in days])  # stable
        self.assertEqual(len(set(words)), len(words))  # no repeats before the list is used up

    def test_view_hides_the_answer(self):
        data = {"answer": "crane"}
        view = wordle.view(wordle.initial_state(data), data, False, "2026-11-02")
        self.assertIsNone(view["answer"])
        self.assertNotIn("crane", json.dumps(view))
        self.assertEqual(wordle.view(wordle.initial_state(data), data, True, "2026-11-02")["answer"], "crane")


class SudokuTest(unittest.TestCase):
    def valid(self, grid: str) -> bool:
        shape = sudoku.shape_of(grid)
        return all(sorted(grid[i] for i in unit) == sorted(sudoku.SYMBOLS[1 : shape.n + 1]) for unit in shape.units)

    def unique(self, givens: list[int]) -> bool:
        """9 × 9 by counting; 16 × 16 (counting takes minutes) by the human solver, whose every step
        is forced: if it finishes, there is only one solution."""
        if len(givens) == 81:
            return sudoku.count_solutions(givens) == 1
        return sudoku.rate(givens) <= 3

    def test_generated_puzzles(self):
        for difficulty in sudoku.DIFFICULTIES:
            with self.subTest(difficulty=difficulty):
                p = sudoku.generate(difficulty, random.Random(difficulty))
                givens = [sudoku.SYMBOLS.index(c) for c in p["givens"]]
                self.assertEqual(len(givens), sudoku.SIZE.get(difficulty, 9) ** 2)
                self.assertTrue(self.unique(givens))
                self.assertTrue(self.valid(p["solution"]))
                self.assertTrue(all(g in ("0", s) for g, s in zip(p["givens"], p["solution"])))
                fewest, most, levels = sudoku.TARGETS[difficulty]
                self.assertTrue(fewest <= sum(c != "0" for c in p["givens"]) <= most)
                self.assertIn(sudoku.rate(givens), levels)

    def test_daily_puzzle_is_the_same_for_everyone(self):
        self.assertEqual(sudoku.daily_puzzle("2026-11-02"), sudoku.daily_puzzle("2026-11-02"))
        self.assertEqual(sudoku.daily_level("2026-11-02"), "easy")  # Monday
        self.assertEqual(sudoku.daily_level("2026-11-07"), "expert")  # Saturday

    def test_counting(self):
        p = sudoku.generate("easy", random.Random(1))
        self.assertEqual(sudoku.count_solutions([int(c) for c in p["solution"]]), 1)
        self.assertEqual(sudoku.count_solutions([0] * 81), 2)  # stops counting at two
        broken = [int(c) for c in p["solution"]]
        broken[0], broken[1] = broken[1], broken[0]
        self.assertEqual(sudoku.count_solutions(broken), 0)

    def test_checks(self):
        p = sudoku.generate("easy", random.Random(2))
        entries = list(p["givens"])
        free = [i for i, c in enumerate(entries) if c == "0"]
        entries[free[0]] = p["solution"][free[0]]
        entries[free[1]] = str(int(p["solution"][free[1]]) % 9 + 1)
        self.assertEqual(sudoku.wrong_cells("".join(entries), p), [free[1]])
        changed = list(p["givens"])
        given = next(i for i, c in enumerate(changed) if c != "0")
        changed[given] = str(int(changed[given]) % 9 + 1)
        with self.assertRaises(ApiError):
            sudoku.clean_state({"entries": "".join(changed)}, p)
        with self.assertRaises(ApiError):
            sudoku.clean_state({"entries": "x" * 81}, p)
        self.assertNotIn(p["solution"], json.dumps(sudoku.view(sudoku.initial_state(p), p, False, "2026-11-02")))

    def test_malte_mode(self):
        p = sudoku.generate("malte", random.Random(5))
        self.assertEqual((len(p["givens"]), p["difficulty"]), (256, "malte"))
        self.assertTrue(set("ABCDEFG") <= set(p["solution"]))
        # the human solver finds exactly the stored solution
        board = sudoku._Board([sudoku.SYMBOLS.index(c) for c in p["givens"]])
        while not board.solved():
            self.assertTrue(any(getattr(board, step)() for _, steps in sudoku.LEVELS for step in steps))
        self.assertEqual("".join(sudoku.SYMBOLS[v] for v in board.cells), p["solution"])
        # playing: letters are entries, a wrong letter is found, nothing outside 1–G is allowed
        state = sudoku.initial_state(p)
        self.assertEqual(len(state["notes"]), 256)
        free = [i for i, c in enumerate(p["givens"]) if c == "0"]
        entries = list(p["givens"])
        entries[free[0]] = p["solution"][free[0]]
        entries[free[1]] = "G" if p["solution"][free[1]] != "G" else "A"
        clean = sudoku.clean_state({"entries": "".join(entries), "notes": [0xFFFF] + [0] * 255}, p)
        self.assertEqual(sudoku.wrong_cells(clean["entries"], p), [free[1]])
        for bad in ("H" + "".join(entries[1:]), "".join(entries)[:81]):
            with self.assertRaises(ApiError):
                sudoku.clean_state({"entries": bad}, p)
        with self.assertRaises(ApiError):
            sudoku.clean_state({"entries": "".join(entries), "notes": [0x10000] + [0] * 255}, p)
        # replays: letters as base-36 digits (g = 16), cells up to 255; a 9 × 9 can't take them
        cell = free[0]
        enc = lambda c: (sudoku.SYMBOLS.index(c) and format(sudoku.SYMBOLS.index(c), "x")) or "0"  # noqa: E731
        b36 = lambda n: "0123456789abcdefghijklmnopqrstuvwxyz"[n // 36] + "0123456789abcdefghijklmnopqrstuvwxyz"[n % 36]  # noqa: E731
        moves = sudoku.parse_moves(f"5p{b36(cell)}{enc(p['solution'][cell])},3n{b36(free[2])}g")
        played = sudoku.play_moves(p["givens"], moves)
        self.assertEqual(played[0][cell], p["solution"][cell])
        self.assertEqual(played[1][free[2]], 1 << 15)
        nine = sudoku.generate("easy", random.Random(1))
        self.assertIsNone(sudoku.play_moves(nine["givens"], sudoku.parse_moves("5p00g")))


class ZipTest(unittest.TestCase):
    def puzzle(self, seed=3, shape=(6, 6, 14)):
        return zipgame.generate(*shape, random.Random(seed))

    def test_unique_solution(self):
        for shape in zipgame.DAILY_SHAPES[:4]:
            p = self.puzzle(shape=shape)
            numbers = {c: n for c, n in p["numbers"]}
            found, complete = zipgame.solutions(p["size"], numbers, {tuple(w) for w in p["walls"]})
            self.assertTrue(complete)
            self.assertEqual(found, [p["path"]])
            self.assertIsNone(zipgame.problem(p["path"], p))

    def test_wrong_paths(self):
        p = self.puzzle()
        path = p["path"]
        self.assertIsNotNone(zipgame.problem(path[:-1], p))  # not every cell
        self.assertIsNotNone(zipgame.problem(path[::-1], p))  # numbers backwards
        self.assertIsNotNone(zipgame.problem([path[0], *path[2:], path[1]], p))  # jumps
        self.assertIsNotNone(zipgame.problem([*path[:-1], path[0]], p))  # a cell twice
        walled = {**p, "walls": [*p["walls"], sorted(path[:2])]}
        self.assertIn("Wand", zipgame.problem(path, walled))

    def test_hint(self):
        p = self.puzzle()
        keep, nxt = zipgame.hint([], p)
        self.assertEqual(keep, 0)
        self.assertEqual(nxt[0], p["path"][0])
        keep, nxt = zipgame.hint(p["path"][:5] + [p["path"][9]], p)
        self.assertEqual(keep, 5)
        self.assertEqual(nxt[0], p["path"][5])
        self.assertLessEqual(len(nxt), 4)

    def test_daily_is_stable(self):
        a = zipgame.new_puzzle("daily", "2026-11-02", None)
        self.assertEqual(a, zipgame.new_puzzle("daily", "2026-11-02", None))
        self.assertEqual(a[2]["size"], 6)  # Monday


class SudokuReplayTest(unittest.TestCase):
    def test_same_board_as_the_browser(self):
        """fixtures/sudoku-replay.json: notes, a digit clearing them in its peers, undo, redo and a
        reload; src/lib/games/sudoku/replay.test.ts plays the same log."""
        with open(os.path.join(os.path.dirname(VECTORS), "sudoku-replay.json")) as f:
            case = json.load(f)
        self.assertEqual(sudoku.play_moves(case["givens"], sudoku.parse_moves(case["moves"])), (case["entries"], case["notes"]))

    def test_a_time_that_looks_like_a_move(self):
        self.assertEqual(sudoku.parse_moves("1p0u3"), [(1, "p", 30, 3)])
        self.assertEqual(sudoku.parse_moves("pn0a1,1u"), [(25, "n", 10, 1), (26, "u", -1, 0)])

    def test_undo_keeps_500_steps(self):
        givens = "0" * 81
        moves = sudoku.parse_moves(",".join(["1n001"] * 502 + ["1u"] * 502))
        # the first two toggles fell out of the history: undo stops after 500 of them
        self.assertEqual(sudoku.play_moves(givens, moves)[1][0], 0)
        moves = sudoku.parse_moves(",".join(["1n001"] * 501 + ["1u"] * 502))
        self.assertEqual(sudoku.play_moves(givens, moves)[1][0], 1)


class MinesweeperTest(unittest.TestCase):
    # 3 × 2, a mine in the top left corner:   * 1 0
    #                                          1 1 0
    SMALL = (3, 2, {0})

    def board(self, width: int, height: int, mines: set[int], start: int | None = None) -> dict:
        return {"difficulty": "easy", "width": width, "height": height, "count": len(mines),
                "mines": minesweeper.encode(mines), "start": start, "bbbv": minesweeper.bbbv(width, height, mines)}

    def state(self, board: dict) -> dict:
        return {"cells": minesweeper.HIDDEN * (board["width"] * board["height"])}

    def test_numbers_and_neighbours(self):
        width, height, mines = self.SMALL
        self.assertEqual(minesweeper.numbers(width, height, mines), [0, 1, 0, 1, 1, 0])
        self.assertEqual(sorted(minesweeper.neighbours(3, 3)[4]), [0, 1, 2, 3, 5, 6, 7, 8])
        self.assertEqual(sorted(minesweeper.neighbours(3, 3)[0]), [1, 3, 4])
        for cells in (set(), {0}, {5, 63, 479}):
            self.assertEqual(minesweeper.decode(minesweeper.encode(cells)), cells)

    def test_bbbv(self):
        # one empty region opens 2, 5, 1, 4; the 1 at cell 3 needs a click of its own
        self.assertEqual(minesweeper.bbbv(*self.SMALL), 2)
        # no empty cell at all: every number is a click
        self.assertEqual(minesweeper.bbbv(2, 1, {0}), 1)

    def test_opening_spreads_through_empty_cells(self):
        board = self.board(*self.SMALL)
        state, clicks = minesweeper.play(self.state(board), board, [("r", 2)])
        self.assertEqual(state["cells"], ".oo.oo")
        self.assertEqual(clicks, 1)
        # a number opens only itself
        state, _ = minesweeper.play(state, board, [("r", 3)])
        self.assertEqual(state["cells"], ".ooooo")
        self.assertEqual(minesweeper.outcome(state, board), "won")

    def test_flags_and_chords(self):
        board = self.board(*self.SMALL)
        state, clicks = minesweeper.play(self.state(board), board, [("r", 2), ("f", 3), ("f", 3), ("f", 0)])
        self.assertEqual(state["cells"], "foo.oo")
        self.assertEqual(clicks, 4)
        # a flag can't be opened, an open cell can't be flagged: neither is a click
        state, clicks = minesweeper.play(state, board, [("r", 0), ("f", 1), ("r", 1)])
        self.assertEqual((state["cells"], clicks), ("foo.oo", 0))
        # the 1 at cell 4 has its flag: the chord opens the rest
        state, clicks = minesweeper.play(state, board, [("c", 4)])
        self.assertEqual((state["cells"], clicks), ("fooooo", 1))
        self.assertEqual(minesweeper.outcome(state, board), "won")
        self.assertEqual(minesweeper.figures(state, board), (1, 0))

    def test_a_chord_with_too_few_flags_does_nothing(self):
        board = self.board(*self.SMALL)
        state, _ = minesweeper.play(self.state(board), board, [("r", 2)])
        self.assertEqual(minesweeper.play(state, board, [("c", 4), ("c", 2)]), (state, 0))

    def test_a_wrong_flag_lets_a_chord_explode(self):
        # 3 × 3, mines in both top corners: the top middle cell is a 2
        board = self.board(3, 3, {0, 2})
        # it is open, two wrong flags beside it make it look done: its chord opens both mines
        state, clicks = minesweeper.play({"cells": ".o.ff...."}, board, [("c", 1)])
        self.assertEqual((state["cells"], clicks), ("xoxffo...", 1))
        self.assertEqual(minesweeper.outcome(state, board), "lost")
        # both went off, neither flag sits on a mine
        self.assertEqual(minesweeper.figures(state, board), (0, 2))

    def test_the_game_ends_on_the_move_that_decides(self):
        board = self.board(*self.SMALL)
        state, clicks = minesweeper.play(self.state(board), board, [("r", 0), ("r", 2), ("f", 3)])
        self.assertEqual((state["cells"], clicks), ("x.....", 1))
        self.assertEqual(minesweeper.outcome(state, board), "lost")
        self.assertEqual(minesweeper.figures(state, board), (0, 1))

    def test_view_hides_the_mines_until_the_end(self):
        board = self.board(*self.SMALL)
        state, _ = minesweeper.play(self.state(board), board, [("r", 5), ("f", 3)])
        self.assertEqual(minesweeper.view(state, board, False, "2026-11-04")["cells"], ".10F10")
        shown = minesweeper.view(state, board, True, "2026-11-04")
        self.assertEqual(shown["cells"], "*10W10")
        self.assertEqual((shown["found"], shown["exploded"], shown["bbbv"]), (0, 0, 2))
        self.assertIsNone(minesweeper.view(state, board, False, "2026-11-04")["bbbv"])

    def test_solver(self):
        # one number tells where the mine is
        self.assertTrue(minesweeper.solvable(4, 1, {0}, 3))
        # the small board seen from the right: the mine is at 0 or at 3, a coin toss
        self.assertFalse(minesweeper.solvable(*self.SMALL, 2))
        # the 1-2 pattern along a wall needs two numbers together:  1 2 1 on top of three hidden cells
        self.assertTrue(minesweeper.solvable(3, 3, {6, 8}, 1))

    def test_the_solver_never_concludes_wrong(self):
        rng = random.Random(7)
        solved = 0
        for _ in range(300):
            mines = set(rng.sample(range(81), 12))
            nums = minesweeper.numbers(9, 9, mines)
            empty = [i for i in range(81) if i not in mines and nums[i] == 0]
            if empty:
                solved += minesweeper.solvable(9, 9, mines, rng.choice(empty))  # raises if a step is wrong
        self.assertGreater(solved, 100)

    def test_daily_boards(self):
        for level, (width, height, count) in minesweeper.LEVELS.items():
            board = minesweeper.daily_board(level, daily.rng(f"test:{level}"))
            mines = minesweeper.decode(board["mines"])
            self.assertEqual((board["width"], board["height"], board["count"], len(mines)), (width, height, count, count))
            # it starts on an empty cell, and from there no guess is needed
            self.assertNotIn(board["start"], mines)
            self.assertEqual(minesweeper.numbers(width, height, mines)[board["start"]], 0)
            self.assertTrue(minesweeper.solvable(width, height, mines, board["start"]))
            state = minesweeper.initial_state(board)
            self.assertNotIn(minesweeper.BOOM, state["cells"])
            self.assertGreater(state["cells"].count(minesweeper.OPEN), 1)

    def test_daily_is_the_same_for_everyone(self):
        self.assertEqual(minesweeper.new_puzzle("daily", "2026-11-06", None), minesweeper.new_puzzle("daily", "2026-11-06", None))
        self.assertNotEqual(minesweeper.new_puzzle("daily", "2026-11-06", None)[2], minesweeper.new_puzzle("daily", "2026-11-13", None)[2])
        # the level follows the weekday
        self.assertEqual(minesweeper.daily_level("2026-11-02"), "easy")
        self.assertEqual(minesweeper.daily_level("2026-11-06"), "hard")
        self.assertEqual(minesweeper.new_puzzle("daily", "2026-11-06", None)[1], "hard")

    def test_the_first_click_is_never_a_mine(self):
        rng = random.Random(11)
        for level, (width, height, _count) in minesweeper.LEVELS.items():
            for first in (0, width - 1, width * height - 1, rng.randrange(width * height)):
                board = minesweeper.free_board(level, first, rng)
                mines = minesweeper.decode(board["mines"])
                self.assertFalse({first, *minesweeper.neighbours(width, height)[first]} & mines)
                self.assertTrue(minesweeper.solvable(width, height, mines, first))
            state = minesweeper.free_state(level, 0)
            self.assertNotEqual(minesweeper.outcome(state, None), "lost")
            self.assertEqual(state["cells"][0], minesweeper.OPEN)

    def test_moves_are_checked(self):
        board = self.board(*self.SMALL)
        self.assertEqual(minesweeper.parse_moves(["r0", "f5", "c4"], board), [("r", 0), ("f", 5), ("c", 4)])
        for bad in (["r6"], ["x1"], ["r-1"], ["r"], [5], ["r1 "]):
            with self.assertRaises(ApiError):
                minesweeper.parse_moves(bad, board)
        with self.assertRaises(ApiError):
            minesweeper.parse_moves(["r0"] * (minesweeper.MOVES_MAX + 1), board)
        with self.assertRaises(ApiError):
            minesweeper.check_cell("easy", 81)
        self.assertEqual(minesweeper.check_cell("hard", 483), 483)
        with self.assertRaises(ApiError):
            minesweeper.check_cell("hard", 484)

    def test_export_keeps_a_running_board_secret(self):
        state = minesweeper.free_state("easy", 40)
        self.assertNotIn("board", minesweeper.exported(state, False))
        self.assertIn("board", minesweeper.exported(state, True))


class SnakeTest(unittest.TestCase):
    def test_vectors(self):
        """The same games as the browser engine (src/lib/games/snake/engine.test.ts)."""
        with open(VECTORS) as f:
            vectors = json.load(f)
        self.assertGreater(len(vectors), 3)
        for v in vectors:
            with self.subTest(name=v["name"]):
                self.assertEqual(snake.simulate(v["seed"], snake.parse(v["inputs"]), v["ticks"]), v["result"])

    def test_wall_and_turning_back(self):
        # straight right from x=4: the wall is hit on the 16th move
        result = snake.simulate(1, [], 100)
        self.assertEqual((result["alive"], result["ticks"]), (False, 16))
        # turning back is ignored: same as going straight
        self.assertEqual(snake.simulate(1, snake.parse("0l"), 100), result)

    def test_replay_checks(self):
        result = snake.simulate(7, [], 100)
        ticks, duration = result["ticks"], result["durationMs"]
        self.assertEqual(snake.replay(7, "", ticks, duration), result)
        with self.assertRaises(ApiError):
            snake.replay(7, "", ticks + 5, duration)  # claims a longer game than possible
        with open(VECTORS) as f:
            long = max(json.load(f), key=lambda v: v["result"]["durationMs"])
        played = long["result"]["durationMs"]
        self.assertEqual(snake.replay(long["seed"], long["inputs"], long["ticks"], played)["score"], long["result"]["score"])
        with self.assertRaises(ApiError):
            snake.replay(long["seed"], long["inputs"], long["ticks"], played // 3)  # faster than real time
        with self.assertRaises(ApiError):
            snake.replay(7, "3u,0d", ticks, duration)  # two inputs on one tick
        with self.assertRaises(ApiError):
            snake.replay(7, "3x", ticks, duration)
        with self.assertRaises(ApiError):
            snake.replay(7, "", 0, duration)

    @staticmethod
    def game() -> snake.Game:
        """A snake in the top row, heading right."""
        game = snake.Game(3)
        game.snake = [(2, 0), (1, 0), (0, 0)]
        game.body = set(game.snake)
        return game

    @staticmethod
    def feed(game: snake.Game) -> None:
        """Puts the apple right in front of the head and eats it."""
        x, y = game.snake[0]
        game.apple = (x + 1, y)
        game.step()

    def test_super_apple_after_a_quick_combo(self):
        game = self.game()
        self.feed(game)
        game.apple_tick -= snake.COMBO_TICKS  # the next apple took one move too long
        self.feed(game)
        self.assertEqual(game.combo, 1)
        self.feed(game)
        self.assertIsNone(game.super)
        self.feed(game)
        self.assertIsNotNone(game.super)
        self.assertEqual((game.combo, game.super_left), (0, snake.SUPER_TICKS))
        self.assertNotIn(game.super, game.body)
        self.assertNotEqual(game.super, game.apple)

        # eaten: five points and one cell longer, but not faster
        length, ms = len(game.snake), snake.tick_ms(game.apples)
        x, y = game.snake[0]
        game.apple, game.super = (0, 14), (x + 1, y)
        self.assertTrue(game.step())
        self.assertEqual((game.score, game.apples, game.supers), (4 + snake.SUPER_POINTS, 4, 1))
        self.assertEqual(len(game.snake), length + 1)
        self.assertEqual(snake.tick_ms(game.apples), ms)
        self.assertIsNone(game.super)

    def test_super_apple_runs_out(self):
        game = self.game()
        for _ in range(snake.COMBO_APPLES):
            self.feed(game)
        game.super, game.apple = (10, 7), (10, 8)
        turns = {"r": "d", "d": "l", "l": "u", "u": "r"}
        for i in range(snake.SUPER_TICKS):
            self.assertIsNotNone(game.super, i)
            # round and round along the walls
            x, y = game.snake[0]
            dx, dy = snake.DIRECTIONS[game.direction]
            turn = turns[game.direction] if not (0 <= x + dx < snake.WIDTH and 0 <= y + dy < snake.HEIGHT) else None
            self.assertTrue(game.step(turn))
        self.assertIsNone(game.super)
        self.assertEqual((game.supers, game.score), (0, 3))

    def test_speeds_up(self):
        self.assertEqual(snake.tick_ms(0), 140)
        self.assertEqual(snake.tick_ms(10), 100)
        self.assertEqual(snake.tick_ms(50), 60)


if __name__ == "__main__":
    unittest.main()
