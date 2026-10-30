"""Pixel-Pasch: scoring and the joker rule, turns and their checks, forfeits and time rules, the
Stechen, storing a result once, tournament standings, and lobbies, games and tournaments over
HTTP and WebSockets (PaschApiTest).

    cd app/api && .venv/bin/python -m unittest -v test_pasch
"""

import asyncio
import os
import random
import secrets
import tempfile
import threading
import time
import unittest
from unittest import mock

os.environ.setdefault("ACCOUNTS_PEPPER", secrets.token_hex(32))
os.environ.setdefault("ACCOUNTS_DB", os.path.join(tempfile.mkdtemp(), "test.db"))
os.environ.setdefault("COOKIE_SECURE", "0")
os.environ.setdefault("QUIZ_MEDIA_DIR", os.path.join(tempfile.mkdtemp(), "quiz-media"))
os.environ.setdefault("GAMES_PREPARE", "0")

from fastapi.testclient import TestClient  # noqa: E402

import daily  # noqa: E402
import db  # noqa: E402
import paschdb  # noqa: E402
import paschroutes  # noqa: E402
import knockout  # noqa: E402
import main  # noqa: E402
from errors import ApiError  # noqa: E402
from paschgame import CASUAL_TURN_MS, GRACE_MS, IDLE_MS, ROLL_GAP_MS, TURN_MS, Game, Player  # noqa: E402
from paschrules import BOXES, LOWER, UPPER, bonus_earned, options, score, totals  # noqa: E402

PASSWORD = "gutesPasswort9"
NONE_HELD = [False] * 5


class Dice:
    """Stands in for a game's random generator: hands out the given numbers in order."""

    def __init__(self, *values: int):
        self.values = list(values)

    def randint(self, a: int, b: int) -> int:
        return self.values.pop(0)


def players(*names: str) -> list[Player]:
    return [Player(None, name) for name in names]


def full_sheet(**points) -> dict:
    """A sheet with every box used (0 points unless given)."""
    return {box: points.get(box, 0) for box in BOXES}


class RulesTest(unittest.TestCase):
    def test_upper_section(self):
        dice = [1, 3, 3, 6, 3]
        self.assertEqual([score(box, dice) for box in UPPER], [1, 0, 9, 0, 0, 6])

    def test_of_a_kind(self):
        self.assertEqual(score("three_kind", [2, 2, 2, 5, 6]), 17)
        self.assertEqual(score("three_kind", [2, 2, 3, 5, 6]), 0)
        self.assertEqual(score("four_kind", [4, 4, 4, 4, 1]), 17)
        self.assertEqual(score("four_kind", [4, 4, 4, 1, 1]), 0)
        self.assertEqual(score("four_kind", [5, 5, 5, 5, 5]), 25)  # five of a kind are four of a kind too

    def test_full_house(self):
        self.assertEqual(score("full_house", [2, 3, 2, 3, 2]), 25)
        self.assertEqual(score("full_house", [2, 2, 2, 2, 3]), 0)
        self.assertEqual(score("full_house", [6, 6, 6, 6, 6]), 0)  # five of a kind only as a joker
        self.assertEqual(score("full_house", [6, 6, 6, 6, 6], joker=True), 25)

    def test_straights(self):
        for dice in ([1, 2, 3, 4, 6], [6, 5, 4, 3, 3], [2, 3, 4, 5, 5], [1, 2, 3, 4, 5]):
            with self.subTest(dice=dice):
                self.assertEqual(score("small_straight", dice), 30)
        self.assertEqual(score("small_straight", [1, 2, 3, 5, 6]), 0)
        self.assertEqual(score("large_straight", [5, 1, 3, 2, 4]), 40)
        self.assertEqual(score("large_straight", [2, 3, 4, 5, 6]), 40)
        self.assertEqual(score("large_straight", [1, 2, 3, 4, 6]), 0)

    def test_pasch_and_chance(self):
        self.assertEqual(score("five_kind", [3, 3, 3, 3, 3]), 50)
        self.assertEqual(score("five_kind", [3, 3, 3, 3, 2]), 0)
        self.assertEqual(score("chance", [1, 2, 3, 4, 6]), 16)

    def test_totals_and_upper_bonus(self):
        # three of each number in the upper section: exactly 63
        sheet = {"ones": 3, "twos": 6, "threes": 9, "fours": 12, "fives": 15, "sixes": 18, "chance": 20}
        self.assertEqual(totals(sheet), {"upper": 63, "bonus": 35, "lower": 20, "fiveKindBonus": 0, "total": 118})
        sheet["sixes"] = 12
        self.assertEqual(totals(sheet)["bonus"], 0)  # 57: no bonus
        self.assertEqual(totals({"five_kind": 50}, bonuses=2)["total"], 150)

    def test_free_boxes_may_be_struck(self):
        allowed = options({"chance": 20}, [1, 1, 2, 2, 4])
        self.assertNotIn("chance", allowed)
        self.assertEqual(len(allowed), 12)
        self.assertEqual((allowed["ones"], allowed["five_kind"], allowed["full_house"]), (2, 0, 0))

    def test_first_pasch_follows_the_normal_rules(self):
        allowed = options({}, [4, 4, 4, 4, 4])
        self.assertEqual((allowed["five_kind"], allowed["fours"], allowed["full_house"]), (50, 20, 0))
        self.assertFalse(bonus_earned({}, [4, 4, 4, 4, 4]))

    def test_joker_must_use_its_upper_box(self):
        self.assertEqual(options({"five_kind": 50}, [4, 4, 4, 4, 4]), {"fours": 20})
        self.assertTrue(bonus_earned({"five_kind": 50}, [4, 4, 4, 4, 4]))
        self.assertFalse(bonus_earned({"five_kind": 0}, [4, 4, 4, 4, 4]))  # struck: joker, but no bonus
        self.assertEqual(options({"five_kind": 0}, [4, 4, 4, 4, 4]), {"fours": 20})

    def test_joker_in_the_lower_section(self):
        allowed = options({"five_kind": 50, "fours": 12, "chance": 9}, [4, 4, 4, 4, 4])
        self.assertEqual(allowed, {"three_kind": 20, "four_kind": 20, "full_house": 25, "small_straight": 30, "large_straight": 40})

    def test_joker_strikes_upper_boxes_last(self):
        sheet = {box: 1 for box in LOWER} | {"fours": 8, "sixes": 18}
        self.assertEqual(options(sheet, [4, 4, 4, 4, 4]), {"ones": 0, "twos": 0, "threes": 0, "fives": 0})


class GameTest(unittest.TestCase):
    def game(self, *names: str, mode="casual", dice=()) -> Game:
        game = Game("G1", mode, players(*(names or ("Anna", "Ben"))), 1000, host=0 if mode == "casual" else None)
        game.rng = Dice(*dice)
        return game

    def test_a_turn(self):
        g = self.game(dice=[1, 2, 3, 4, 5, 6, 6])
        with self.assertRaises(ApiError):
            g.score(0, "chance", 0, 1)  # roll first
        g.roll(0, [True] * 5, 0, 1)  # the first roll throws all five, whatever is held
        self.assertEqual((g.dice, g.rolls, g.version), ([1, 2, 3, 4, 5], 1, 1))
        g.hold(0, [False, True, True, True, True])
        g.roll(0, [True, True, True, True, False], 1, 1001)  # the roll names the held dice itself
        self.assertEqual(g.dice, [1, 2, 3, 4, 6])
        g.roll(0, [False, True, True, True, True], 2, 2001)
        self.assertEqual((g.dice, g.rolls), ([6, 2, 3, 4, 6], 3))
        with self.assertRaises(ApiError) as caught:
            g.roll(0, NONE_HELD, 3, 3001)
        self.assertIn("dreimal", caught.exception.message)
        self.assertEqual(g.score(0, "sixes", 3, 3002), 12)
        self.assertEqual((g.turn, g.rolls, g.dice, g.players[0].sheet), (1, 0, [0] * 5, {"sixes": 12}))
        self.assertEqual(g.last, {"seat": 0, "box": "sixes", "points": 12, "bonus": False, "dice": [6, 2, 3, 4, 6]})

    def test_rolls_need_a_moment(self):
        """Clicking or scripting faster than the dice tumble doesn't use up the rolls unseen."""
        g = self.game(dice=[1, 2, 3, 4, 5] * 3)
        g.roll(0, NONE_HELD, 0, 1000)
        with self.assertRaises(ApiError) as caught:
            g.roll(0, NONE_HELD, 1, 1000 + ROLL_GAP_MS - 1)  # a fresh version, but too soon
        self.assertIn("Nicht so schnell", caught.exception.message)
        self.assertEqual((g.rolls, g.version), (1, 1))
        g.roll(0, NONE_HELD, 1, 1000 + ROLL_GAP_MS)
        self.assertEqual(g.rolls, 2)
        # a new turn starts without waiting: the gap only counts within one turn
        g.score(0, "chance", 2, 1000 + ROLL_GAP_MS + 1)
        g.roll(1, NONE_HELD, 3, 1000 + ROLL_GAP_MS + 2)
        self.assertEqual((g.turn, g.rolls), (1, 1))

    def test_refused_actions_change_nothing(self):
        g = self.game(dice=[2, 2, 2, 5, 5])
        for seat, version in ((1, 0), (None, 0), (0, 1), (0, "0"), (0, None)):
            with self.subTest(seat=seat, version=version), self.assertRaises(ApiError):
                g.roll(seat, NONE_HELD, version, 1)
        self.assertEqual((g.rolls, g.version), (0, 0))
        g.roll(0, NONE_HELD, 0, 1)
        with self.assertRaises(ApiError):
            g.roll(0, NONE_HELD, 0, 1)  # the same roll again (a double click): refused
        with self.assertRaises(ApiError):
            g.roll(0, [True] * 5, 1, 1)  # everything held
        for bad in ([True], "yes", [1, 0, 0, 0, 0], None):
            with self.subTest(held=bad), self.assertRaises(ApiError):
                g.roll(0, bad, 1, 1)
        with self.assertRaises(ApiError):
            g.hold(1, NONE_HELD)  # not Ben's turn
        with self.assertRaises(ApiError):
            g.score(0, "unknown", 1, 2)
        self.assertEqual(g.score(0, "full_house", 1, 2), 25)
        with self.assertRaises(ApiError):
            g.score(0, "chance", 1, 2)  # a second entry of the same turn
        self.assertEqual((g.turn, g.version, len(g.players[0].sheet)), (1, 2, 1))

    def test_used_box_and_joker_are_refused(self):
        g = self.game("Anna", dice=[3] * 10)
        g.players[0].sheet = {"five_kind": 50, "chance": 10}
        g.roll(0, NONE_HELD, 0, 1)
        with self.assertRaises(ApiError) as caught:
            g.score(0, "chance", 1, 2)
        self.assertIn("belegt", caught.exception.message)
        with self.assertRaises(ApiError) as caught:
            g.score(0, "full_house", 1, 2)
        self.assertIn("Joker", caught.exception.message)
        self.assertEqual(g.score(0, "threes", 1, 2), 15)
        self.assertEqual((g.players[0].bonuses, g.players[0].five_kinds, g.players[0].total), (1, 1, 125))

    def test_three_players_play_a_whole_game(self):
        g = self.game("Anna", "Ben", "Cleo")
        g.rng = random.Random(7)
        turns = 0
        while g.status == "active":
            seat = g.turn
            g.roll(seat, NONE_HELD, g.version, turns)
            g.score(seat, next(iter(options(g.players[seat].sheet, g.dice))), g.version, turns)
            turns += 1
        self.assertEqual((turns, g.status, g.reason), (39, "finished", "complete"))
        self.assertTrue(all(p.done for p in g.players))
        by_total = sorted(g.players, key=lambda p: -p.total)
        self.assertEqual(by_total[0].place, 1)
        for p in g.players:
            self.assertEqual(p.place, 1 + sum(q.total > p.total for q in g.players))
        with self.assertRaises(ApiError):
            g.roll(g.turn, NONE_HELD, g.version, turns)  # finished games stay as they are

    def test_solo_game(self):
        g = self.game("Anna")
        g.rng = random.Random(1)
        for i in range(13):
            self.assertEqual(g.view(0, i)["round"], i + 1)
            g.roll(0, NONE_HELD, g.version, i)
            g.score(0, next(iter(options(g.players[0].sheet, g.dice))), g.version, i)
        self.assertEqual((g.status, g.players[0].place), ("finished", 1))

    def test_equal_totals_share_a_place(self):
        g = self.game("Anna", "Ben", "Cleo")
        g.players[0].sheet = full_sheet(chance=20)
        g.players[1].sheet = full_sheet(chance=20)
        g.players[2].sheet = full_sheet(chance=10)
        g.finish("complete", 5)
        self.assertEqual([p.place for p in g.players], [1, 1, 3])
        self.assertIsNone(g.winner())

    def test_leaving_players(self):
        g = self.game("Anna", "Ben", "Cleo", "Dora", dice=[6] * 5)
        g.roll(0, NONE_HELD, 0, 1)
        g.remove(0, 2, 2)  # the host takes Cleo out; it stays Anna's turn
        self.assertEqual((g.turn, g.rolls, g.players[2].out), (0, 1, "removed"))
        g.forfeit(0, "left", 3)  # on her turn: the turn moves on
        self.assertEqual((g.turn, g.rolls, g.status), (1, 0, "active"))
        with self.assertRaises(ApiError):
            g.roll(0, NONE_HELD, g.version, 3)
        with self.assertRaises(ApiError):
            g.remove(0, 3, 4)  # a host who left has no say any more
        g.players[1].sheet = {"chance": 12}
        g.forfeit(3, "left", 5)  # one is left of four: the game ends
        self.assertEqual((g.status, g.reason), ("finished", "forfeit"))
        self.assertEqual([p.place for p in g.players], [2, 1, 2, 2])  # Ben stayed; the others behind him

    def test_only_the_host_removes(self):
        g = self.game("Anna", "Ben", "Cleo")
        with self.assertRaises(ApiError):
            g.remove(1, 2, 1)
        with self.assertRaises(ApiError):
            g.remove(0, 0, 1)  # not oneself: that is leaving
        with self.assertRaises(ApiError):
            g.remove(0, 7, 1)
        t = self.game("Anna", "Ben", mode="tournament")
        with self.assertRaises(ApiError):
            t.remove(0, 1, 1)

    def test_solo_leave_aborts(self):
        g = self.game("Anna")
        g.forfeit(0, "left", 1)
        self.assertEqual((g.status, g.players[0].place), ("aborted", None))

    def test_disconnected_player_to_move(self):
        g = self.game("Anna", "Ben", "Cleo")
        g.players[1].socket = g.players[2].socket = object()
        g.players[0].gone_ms = 1000
        self.assertFalse(g.tick(1000 + GRACE_MS))
        self.assertEqual(g.view(1, 1000 + GRACE_MS - 500)["grace"], 500)
        self.assertTrue(g.tick(1000 + GRACE_MS + 1))
        self.assertEqual((g.players[0].out, g.turn, g.status), ("abandoned", 1, "active"))
        # Cleo is gone too, but it isn't her turn: nothing happens to her yet
        g.players[2].socket, g.players[2].gone_ms = None, 2000
        self.assertFalse(g.tick(2000 + GRACE_MS + 10))

    def test_nobody_waiting_means_no_forfeit(self):
        g = self.game("Anna", "Ben")
        g.players[0].gone_ms = g.players[1].gone_ms = 1000
        self.assertFalse(g.tick(1000 + 10 * GRACE_MS))
        self.assertTrue(g.tick(1000 + IDLE_MS + 1))
        self.assertEqual(g.status, "aborted")

    def test_tournament_turn_limit(self):
        g = self.game("Anna", "Ben", mode="tournament")
        g.players[0].socket = g.players[1].socket = object()
        self.assertFalse(g.tick(1000 + TURN_MS))
        self.assertEqual(g.view(0, 1000 + TURN_MS - 1000)["turnLeft"], 1000)
        self.assertTrue(g.tick(1000 + TURN_MS + 1))
        self.assertEqual((g.status, g.reason, g.players[0].out, g.winner()), ("finished", "forfeit", "timeout", 1))

    def test_casual_turn_limit(self):
        g = self.game("Anna", "Ben")
        g.players[0].socket = g.players[1].socket = object()
        self.assertFalse(g.tick(1000 + CASUAL_TURN_MS))
        self.assertEqual(g.view(0, 1000 + CASUAL_TURN_MS - 1000)["turnLeft"], 1000)
        self.assertTrue(g.tick(1000 + CASUAL_TURN_MS + 1))
        self.assertEqual((g.status, g.reason, g.players[0].out, g.winner()), ("finished", "forfeit", "timeout", 1))

    def test_casual_turn_limit_needs_someone_waiting(self):
        g = self.game("Anna", "Ben")
        g.players[0].socket = object()
        self.assertFalse(g.tick(1000 + CASUAL_TURN_MS + 1))

    def test_tiebreak_decides_a_tied_tournament_game(self):
        g = self.game("Anna", "Ben", mode="tournament", dice=[1, 1, 1, 1, 1, 1, 1, 1, 1, 1] + [2, 2, 2, 2, 2, 1, 2, 2, 2, 2] + [6, 6, 6, 6, 6, 1, 1, 1, 1, 1])
        for p in g.players:
            p.sheet = {box: 0 for box in BOXES if box != "chance"}
        for seat in (0, 1):
            g.roll(seat, NONE_HELD, g.version, 1)
            g.score(seat, "chance", g.version, 2)
        self.assertEqual((g.phase, g.status, g.turn), ("tiebreak", "active", 0))
        with self.assertRaises(ApiError):
            g.roll(0, NONE_HELD, g.version, 3)  # no normal rolls in the Stechen
        with self.assertRaises(ApiError):
            g.tiebreak_roll(1, g.version, 3)  # Anna throws first
        g.tiebreak_roll(0, g.version, 3)
        g.tiebreak_roll(1, g.version, 4)  # 10 v 9: Anna wins
        self.assertEqual((g.status, g.winner(), [p.place for p in g.players]), ("finished", 0, [1, 2]))
        self.assertEqual(g.tiebreak, [[[2, 2, 2, 2, 2], [1, 2, 2, 2, 2]]])

    def test_tiebreak_again_after_another_tie(self):
        g = self.game("Anna", "Ben", mode="tournament", dice=[3] * 10 + [6] * 5 + [1] * 5)
        for p in g.players:
            p.sheet = full_sheet()
        g._end_of_sheets(1)
        g.tiebreak_roll(0, g.version, 2)
        g.tiebreak_roll(1, g.version, 3)  # 15 v 15: another round
        self.assertEqual((g.status, len(g.tiebreak), g.turn), ("active", 2, 0))
        g.tiebreak_roll(0, g.version, 4)
        g.tiebreak_roll(1, g.version, 5)
        self.assertEqual(g.winner(), 0)

    def test_casual_ties_need_no_tiebreak(self):
        g = self.game("Anna", "Ben")
        for p in g.players:
            p.sheet = full_sheet()
        g._end_of_sheets(1)
        self.assertEqual((g.status, [p.place for p in g.players]), ("finished", [1, 1]))

    def test_state_round_trip(self):
        g = self.game("Anna", "Ben", dice=[5, 5, 5, 2, 1])
        g.roll(0, NONE_HELD, 0, 1)
        g.hold(0, [True, True, True, False, False])
        copy = Game("G1", "casual", players("Anna", "Ben"), 1000)
        copy.load(g.state())
        self.assertEqual((copy.dice, copy.held, copy.rolls, copy.version, copy.turn), ([5, 5, 5, 2, 1], [True, True, True, False, False], 1, 1, 0))
        self.assertEqual(copy.view(0, 5)["options"], g.view(0, 5)["options"])


class StandingsTest(unittest.TestCase):
    @staticmethod
    def entrants(n: int) -> list[dict]:
        return [{"id": i, "name": f"E{i}", "seed": i} for i in range(1, n + 1)]

    @staticmethod
    def play(bracket: dict, mid: str, winner: int, totals: tuple[int, int]) -> None:
        m = knockout.match(bracket, mid)
        m["games"].append({"seats": [m["a"], m["b"]], "totals": list(totals), "winner": winner})
        knockout.advance(bracket, mid, winner)

    def test_bye_gives_no_points(self):
        b = knockout.build([1, 2, 3])
        rows = paschroutes.standings(b, self.entrants(3))
        self.assertEqual([(r["entrant"], r["points"], r["played"]) for r in rows], [(1, 0, 0), (2, 0, 0), (3, 0, 0)])
        self.play(b, "sf", 3, (180, 210))
        rows = paschroutes.standings(b, self.entrants(3))
        self.assertEqual([(r["entrant"], r["place"], r["alive"]) for r in rows], [(3, None, True), (1, None, True), (2, 3, False)])
        self.play(b, "final", 1, (250, 190))
        rows = paschroutes.standings(b, self.entrants(3))
        self.assertEqual([(r["name"], r["place"], r["points"], r["played"], r["gamePoints"]) for r in rows],
                         [("E1", 1, 1, 1, 250), ("E3", 2, 1, 2, 400), ("E2", 3, 0, 1, 180)])

    def test_four_players_with_third_place(self):
        b = knockout.build([1, 2, 3, 4])
        self.play(b, "sf1", 4, (150, 200))
        self.play(b, "sf2", 2, (230, 220))
        self.play(b, "final", 4, (180, 190))
        self.play(b, "third", 3, (170, 260))
        rows = paschroutes.standings(b, self.entrants(4))
        self.assertEqual([(r["name"], r["place"], r["wins"], r["losses"]) for r in rows],
                         [("E4", 1, 2, 0), ("E2", 2, 1, 1), ("E3", 3, 1, 1), ("E1", 4, 0, 2)])

    def test_ties_in_the_table_are_ordered_by_pasch_points_then_seed(self):
        b = knockout.build([1, 2, 3, 4])
        self.play(b, "sf1", 1, (200, 150))
        self.play(b, "sf2", 3, (180, 220))
        rows = paschroutes.standings(b, self.entrants(4))
        # all four can still reach a place; same points: game points decide the order
        self.assertEqual([r["entrant"] for r in rows], [3, 1, 2, 4])


class StoreTest(unittest.TestCase):
    def tearDown(self):
        db._run("DELETE FROM pasch_games")

    def finished(self) -> Game:
        g = Game("S1", "casual", players("Anna", "Ben"), 1)
        paschdb.insert_game(g)
        for p in g.players:
            p.sheet = full_sheet(chance=20)
        g.players[1].sheet["sixes"] = 30
        g.finish("complete", 9)
        return g

    def test_stored_once(self):
        g = self.finished()
        self.assertTrue(paschdb.finish(g))
        self.assertFalse(paschdb.finish(g))
        seats = paschdb.seats("S1")
        self.assertEqual([(s["name"], s["total"], s["place"], s["filled"]) for s in seats], [("Anna", 20, 2, 13), ("Ben", 50, 1, 13)])

    def test_simultaneous_finishes(self):
        g = self.finished()
        results = []
        threads = [threading.Thread(target=lambda: results.append(paschdb.finish(g))) for _ in range(8)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()
        self.assertEqual(sorted(results), [False] * 7 + [True])

    def test_finished_games_are_not_overwritten(self):
        g = self.finished()
        paschdb.finish(g)
        g.players[0].sheet["chance"] = 99
        paschdb.save(g)  # a late save of an old copy changes nothing
        self.assertEqual(paschdb.load(paschdb.game("S1"), 10).players[0].sheet["chance"], 20)

    def test_load_after_restart(self):
        g = Game("S2", "casual", players("Anna", "Ben"), 1)
        g.rng = Dice(4, 4, 4, 1, 2)
        paschdb.insert_game(g)
        g.roll(0, NONE_HELD, 0, 5)
        paschdb.save(g)
        back = paschdb.load(paschdb.game("S2"), 1000)
        self.assertEqual((back.dice, back.rolls, back.version, back.turn_ms), ([4, 4, 4, 1, 2], 1, 1, 1000))
        self.assertTrue(all(p.gone_ms == 1000 for p in back.players))


def receive(ws, kind: str, until=lambda msg: True, limit: int = 2000) -> dict:
    """The next message of a type (that fits `until`), skipping the others."""
    for _ in range(limit):
        msg = ws.receive_json()
        if msg["type"] == kind and until(msg):
            return msg
    raise AssertionError(f"no {kind} message")


def gone(player: Player, timeout: float = 10) -> None:
    """Waits until the server noticed that a seat closed its WebSocket. (TestClient may cancel the
    server's handler when a test leaves `websocket_connect`, so the broadcast about it can be
    missing; the seat itself is always marked.)"""
    end = time.monotonic() + timeout
    while player.connected or player.gone_ms is None:
        if time.monotonic() > end:
            raise AssertionError(f"{player.name} still connected")
        time.sleep(0.01)


def at(version: int):
    return lambda m: m["game"]["version"] == version


class PaschApiTest(unittest.TestCase):
    def setUp(self):
        self.enterContext(mock.patch.object(db, "close"))
        for limiter in [*main.limits.values(), *paschroutes.limits.values()]:
            limiter._hits.clear()
        paschroutes.lobbies.clear()
        paschroutes.games.clear()
        paschroutes.watchers.clear()
        daily.offset_ms = 0

    def tearDown(self):
        daily.offset_ms = 0
        db._run("DELETE FROM pasch_games")
        db._run("DELETE FROM pasch_tournaments")
        for user in db.list_users():
            db.delete_user(user["id"])

    def account(self, name: str) -> TestClient:
        client = TestClient(main.app)
        res = client.post("/api/register", json={"name": name, "password": PASSWORD, "adult": True})
        self.assertEqual(res.status_code, 201, res.text)
        return client

    @staticmethod
    def cookie(client: TestClient) -> dict:
        return {"cookie": f"session={client.cookies.get('session')}"}

    def lobby(self, host: TestClient, public=False) -> str:
        res = host.post("/api/pasch/lobbies", json={"public": public})
        self.assertEqual(res.status_code, 200, res.text)
        return res.json()["id"]

    def join(self, gid: str, name: str) -> str:
        res = TestClient(main.app).post(f"/api/pasch/lobbies/{gid}/join", json={"name": name})
        self.assertEqual(res.status_code, 200, res.text)
        return res.json()["token"]

    @staticmethod
    def turn(sockets: dict, state: dict) -> dict:
        """The player to move rolls once and takes the first box offered."""
        ws, v = sockets[state["players"][state["turn"]]["name"]], state["version"]
        ws.send_json({"type": "roll", "v": v, "held": NONE_HELD})
        state = receive(ws, "state", at(v + 1))["game"]
        ws.send_json({"type": "score", "v": v + 1, "box": next(iter(state["options"]))})
        return receive(ws, "state", at(v + 2))["game"]

    def test_a_lobby_survives_a_deleted_account(self):
        host, guest = self.account("Host1"), self.account("Gast1")
        gid = self.lobby(host)
        self.assertEqual(guest.post(f"/api/pasch/lobbies/{gid}/join", json={}).status_code, 200)
        room = paschroutes.lobbies[gid]
        self.assertEqual(guest.post("/api/delete", json={"password": PASSWORD}).status_code, 200)
        asyncio.run(paschroutes._start_lobby(room))
        self.assertIn(gid, paschroutes.lobbies)
        self.assertEqual(room.guests, [])
        self.assertEqual(len(paschroutes.games), 0)

    def test_lobby_rules(self):
        anna = self.account("Anna")
        self.assertEqual(TestClient(main.app).post("/api/pasch/lobbies", json={}).status_code, 401)
        gid = self.lobby(anna, public=True)
        guest = TestClient(main.app)
        listed = guest.get("/api/pasch/lobbies").json()["lobbies"]
        self.assertEqual([(l["id"], l["host"], l["count"]) for l in listed], [(gid, "Anna", 1)])
        self.assertEqual(guest.post(f"/api/pasch/lobbies/{gid}/join", json={"name": "anna"}).status_code, 409)  # the host's name
        self.assertEqual(guest.post(f"/api/pasch/lobbies/{gid}/join", json={"name": "!"}).status_code, 400)
        self.assertEqual(anna.post(f"/api/pasch/lobbies/{gid}/join", json={}).status_code, 409)  # own lobby
        tokens = {name: self.join(gid, name) for name in ("Ben", "Cleo", "Dora")}
        self.assertEqual(guest.post(f"/api/pasch/lobbies/{gid}/join", json={"name": "Emil"}).status_code, 409)  # four at most
        self.assertEqual(guest.get(f"/api/pasch/lobbies/{gid}").json()["status"], "full")

        with TestClient(main.app) as client:
            url = f"/api/pasch/ws/game/{gid}"
            with client.websocket_connect(url, headers=self.cookie(anna)) as h, client.websocket_connect(url) as b, \
                    client.websocket_connect(url) as c:
                h.send_json({})
                self.assertEqual(receive(h, "lobby")["you"], 0)
                b.send_json({"token": tokens["Ben"]})
                c.send_json({"token": tokens["Cleo"]})
                receive(h, "lobby", lambda m: sum(p["connected"] for p in m["players"]) == 3)
                b.send_json({"type": "start"})  # only the host starts
                receive(b, "error")
                h.send_json({"type": "start"})
                self.assertIn("bereit", receive(h, "error")["error"])
                h.send_json({"type": "kick", "name": "dora"})  # Dora never came: the host takes her seat back
                lobby = receive(h, "lobby", lambda m: len(m["players"]) == 3)
                self.assertFalse(lobby["startable"])
                for ws in (b, c):
                    ws.send_json({"type": "ready", "ready": True})
                receive(h, "lobby", lambda m: m["startable"])
                c.send_json({"type": "leave"})
                self.assertIn("verlassen", receive(c, "closed")["reason"])
                receive(h, "lobby", lambda m: len(m["players"]) == 2)
                h.send_json({"type": "public", "public": False})
                receive(h, "lobby", lambda m: not m["public"])
                self.assertEqual(guest.get("/api/pasch/lobbies").json()["lobbies"], [])
                h.send_json({"type": "start"})
                state = receive(b, "state")["game"]
                self.assertEqual(({p["name"] for p in state["players"]}, state["mode"]), ({"Anna", "Ben"}, "casual"))
        self.assertEqual(guest.post(f"/api/pasch/lobbies/{gid}/join", json={"name": "Emil"}).status_code, 409)  # started
        self.assertEqual(guest.get(f"/api/pasch/lobbies/{gid}").json()["status"], "started")

    def test_closing_a_lobby(self):
        anna = self.account("Anna")
        gid = self.lobby(anna, public=True)
        ben, cleo = self.join(gid, "Ben"), self.join(gid, "Cleo")
        guest = TestClient(main.app)
        with TestClient(main.app) as client:
            url = f"/api/pasch/ws/game/{gid}"
            with client.websocket_connect(url, headers=self.cookie(anna)) as h, client.websocket_connect(url) as b, \
                    client.websocket_connect(url) as c:
                h.send_json({})
                b.send_json({"token": ben})
                c.send_json({"token": cleo})
                receive(h, "lobby", lambda m: sum(p["connected"] for p in m["players"]) == 3)
                b.send_json({"type": "close"})  # only the host closes
                self.assertEqual(receive(b, "error")["error"], "Das darfst du hier nicht.")
                self.assertIn(gid, paschroutes.lobbies)
                h.send_json({"type": "close"})
                self.assertEqual(receive(h, "closed"), {"type": "closed", "gone": True, "reason": "Du hast die Lobby geschlossen."})
                for ws in (b, c):
                    self.assertEqual(receive(ws, "closed"), {"type": "closed", "gone": True, "reason": "Der Host hat die Lobby geschlossen."})
            self.assertNotIn(gid, paschroutes.lobbies)
            self.assertEqual(guest.get("/api/pasch/lobbies").json()["lobbies"], [])
            self.assertEqual(guest.get(f"/api/pasch/lobbies/{gid}").status_code, 404)
            self.assertEqual(guest.post(f"/api/pasch/lobbies/{gid}/join", json={"name": "Dora"}).status_code, 404)
            # an old link or a reload with the old seat: nothing comes back
            for hello, headers in (({"token": ben}, {}), ({}, self.cookie(anna))):
                with client.websocket_connect(url, headers=headers) as ws:
                    ws.send_json(hello)
                    closed = receive(ws, "closed")
                    self.assertNotIn("gone", closed)
                    self.assertIn("gibt es nicht", closed["reason"])

    def test_a_game_with_three_players(self):
        anna = self.account("Anna")
        gid = self.lobby(anna)
        tokens = {name: self.join(gid, name) for name in ("Ben", "Cleo")}
        with TestClient(main.app) as client:
            url = f"/api/pasch/ws/game/{gid}"
            with client.websocket_connect(url, headers=self.cookie(anna)) as h, client.websocket_connect(url) as b, \
                    client.websocket_connect(url) as c:
                h.send_json({})
                b.send_json({"token": tokens["Ben"]})
                c.send_json({"token": tokens["Cleo"]})
                for ws in (b, c):
                    ws.send_json({"type": "ready", "ready": True})
                receive(h, "lobby", lambda m: m["startable"])
                h.send_json({"type": "start"})
                sockets = {"Anna": h, "Ben": b, "Cleo": c}
                state = receive(h, "state")["game"]
                mover = state["players"][state["turn"]]["name"]
                other = next(n for n in sockets if n != mover)

                # nobody plays for somebody else, nothing twice, no points from the browser
                sockets[other].send_json({"type": "roll", "v": 0, "held": NONE_HELD})
                self.assertIn("am Zug", receive(sockets[other], "error")["error"])
                sockets[mover].send_json({"type": "roll", "v": 0, "held": NONE_HELD})
                sockets[mover].send_json({"type": "roll", "v": 0, "held": NONE_HELD})  # double click
                rolled = receive(sockets[mover], "state", at(1))["game"]
                self.assertIn("geändert", receive(sockets[mover], "error")["error"])
                self.assertEqual(rolled["rolls"], 1)
                sockets[mover].send_json({"type": "score", "v": 1, "box": "chance", "points": 99})
                state = receive(sockets[mover], "state", at(2))["game"]
                me = next(p for p in state["players"] if p["name"] == mover)
                self.assertEqual(me["sheet"], {"chance": sum(rolled["dice"])})

                while state["status"] == "active":
                    state = self.turn(sockets, state)
                end = state
                self.assertEqual(end["reason"], "complete")
                self.assertTrue(all(p["filled"] == 13 for p in end["players"]))
                h.send_json({"type": "score", "v": end["version"], "box": "chance"})
                self.assertIn("vorbei", receive(h, "error")["error"])

                # the next round: the host opens it, everyone keeps their seat
                b.send_json({"type": "rematch"})
                receive(b, "error")
                h.send_json({"type": "rematch"})
                new = receive(c, "rematch")["game"]
            with client.websocket_connect(f"/api/pasch/ws/game/{new}") as c:
                c.send_json({"token": tokens["Cleo"]})
                self.assertEqual(len(receive(c, "lobby")["players"]), 3)

        seats = paschdb.seats(gid)
        self.assertEqual(sorted(s["place"] for s in seats)[0], 1)
        me = anna.get("/api/pasch/me").json()["me"]
        self.assertEqual((me["games"], len(me["recent"]), len(me["recent"][0]["players"])), (1, 1, 3))
        self.assertEqual(anna.get("/api/pasch/leaderboard").json()["players"][0]["name"], "Anna")
        self.assertEqual(len(anna.get("/api/export").json()["pixelPasch"]["partien"][0]["spielzettel"]), 13)
        res = TestClient(main.app).get(f"/api/pasch/games/{gid}", headers={"x-pasch-token": tokens["Ben"]})
        self.assertEqual(res.json()["game"]["players"][res.json()["game"]["you"]]["name"], "Ben")
        self.assertEqual(TestClient(main.app).get(f"/api/pasch/games/{gid}").status_code, 403)

    def test_reconnect_disconnect_and_restart(self):
        anna = self.account("Anna")
        gid = self.lobby(anna)
        ben, cleo = self.join(gid, "Ben"), self.join(gid, "Cleo")
        url = f"/api/pasch/ws/game/{gid}"
        with TestClient(main.app) as client:
            with client.websocket_connect(url) as ws:
                ws.send_json({"token": "falsch"})
                self.assertEqual(ws.receive_json()["type"], "closed")
            stranger = self.account("Mallory")
            with client.websocket_connect(url, headers=self.cookie(stranger)) as ws:
                ws.send_json({})
                self.assertEqual(ws.receive_json()["type"], "closed")
            with self.assertRaises(Exception):
                with client.websocket_connect(url, headers={"origin": "https://evil.example"}) as ws:
                    ws.receive_json()
            with client.websocket_connect(url, headers=self.cookie(anna)) as h, client.websocket_connect(url) as c:
                h.send_json({})
                c.send_json({"token": cleo})
                with client.websocket_connect(url) as b:
                    b.send_json({"token": ben})
                    for ws in (b, c):
                        ws.send_json({"type": "ready", "ready": True})
                    receive(h, "lobby", lambda m: m["startable"])
                    h.send_json({"type": "start"})
                    receive(b, "state")
                game = paschroutes.games[gid]
                seat = next(i for i, p in enumerate(game.players) if p.name == "Ben")
                gone(game.players[seat])
                # Ben dropped; a refresh brings the same seat back, and the others see him again
                with client.websocket_connect(url) as b:
                    b.send_json({"token": ben})
                    back = receive(b, "state")["game"]
                    self.assertEqual(back["you"], seat)
                    receive(h, "state", lambda m: m["game"]["players"][seat]["connected"])
                    with client.websocket_connect(url) as b2:  # a second window takes over
                        b2.send_json({"token": ben})
                        self.assertIn("anderen Fenster", receive(b, "closed")["reason"])
                        state = receive(h, "state", lambda m: m["game"]["players"][seat]["connected"])["game"]
                gone(game.players[seat])
                sockets = {"Anna": h, "Cleo": c}
                # play until it is Ben's turn, then he is away too long
                while state["players"][state["turn"]]["name"] != "Ben":
                    state = self.turn(sockets, state)
                paschroutes.games[gid].turn_ms = daily.now_ms()
                daily.offset_ms = GRACE_MS + 1000
                out = receive(h, "state", lambda m: next(p for p in m["game"]["players"] if p["name"] == "Ben")["out"])["game"]
                self.assertEqual(out["status"], "active")  # two are left: the game goes on
                self.assertNotEqual(out["players"][out["turn"]]["name"], "Ben")
                daily.offset_ms = 0
                state = self.turn(sockets, out)

        paschroutes.games.clear()  # the api restarts
        with TestClient(main.app) as client:
            restored = paschroutes.games[gid]
            self.assertEqual(restored.version, state["version"])
            with client.websocket_connect(url) as c:
                c.send_json({"token": cleo})
                again = receive(c, "state")["game"]
                self.assertEqual([p["sheet"] for p in again["players"]], [p["sheet"] for p in state["players"]])
                self.assertEqual(next(p for p in again["players"] if p["name"] == "Ben")["out"], "abandoned")

    def play_match(self, game_id: str, clients: dict, loser: str | None = None) -> dict:
        """Plays a tournament game to its end (or `loser` leaves at once)."""
        game = paschroutes.games[game_id]
        names = [p.name for p in game.players]
        with TestClient(main.app) as client:
            url = f"/api/pasch/ws/game/{game_id}"
            with client.websocket_connect(url, headers=self.cookie(clients[names[0]])) as a, \
                    client.websocket_connect(url, headers=self.cookie(clients[names[1]])) as b:
                a.send_json({})
                b.send_json({})
                sockets = {names[0]: a, names[1]: b}
                state = receive(b, "state", lambda m: all(p["connected"] for p in m["game"]["players"]))["game"]
                if loser:
                    sockets[loser].send_json({"type": "leave"})
                    return receive(a, "state", lambda m: m["game"]["status"] == "finished")["game"]
                while state["status"] == "active":
                    if state["phase"] == "tiebreak":
                        ws = sockets[state["players"][state["turn"]]["name"]]
                        ws.send_json({"type": "tiebreak", "v": state["version"]})
                        state = receive(ws, "state", at(state["version"] + 1))["game"]
                    else:
                        state = self.turn(sockets, state)
                return state

    def test_tournament_with_three_players(self):
        clients = {name: self.account(name) for name in ("Anna", "Ben", "Cleo", "Dora")}
        anna = clients["Anna"]
        self.assertEqual(TestClient(main.app).post("/api/pasch/tournaments", json={"name": "Cup"}).status_code, 401)
        self.assertEqual(anna.post("/api/pasch/tournaments", json={"name": "x"}).status_code, 400)
        tid = anna.post("/api/pasch/tournaments", json={"name": "Würfel-Cup"}).json()["id"]
        self.assertEqual(anna.post("/api/pasch/tournaments", json={"name": "Noch einer"}).status_code, 409)
        self.assertEqual(anna.post(f"/api/pasch/tournaments/{tid}/start").status_code, 409)  # alone
        for name in ("Ben", "Cleo"):
            self.assertEqual(clients[name].post(f"/api/pasch/tournaments/{tid}/join").status_code, 200)
        self.assertEqual(clients["Ben"].post(f"/api/pasch/tournaments/{tid}/join").status_code, 409)  # twice
        self.assertEqual(clients["Ben"].post(f"/api/pasch/tournaments/{tid}/start").status_code, 403)  # not the host
        view = anna.post(f"/api/pasch/tournaments/{tid}/start").json()
        self.assertEqual(clients["Dora"].post(f"/api/pasch/tournaments/{tid}/join").status_code, 409)  # running
        self.assertEqual(clients["Ben"].post(f"/api/pasch/tournaments/{tid}/leave").status_code, 409)
        names = {e["id"]: e["name"] for e in view["entrants"]}
        bye = names[view["bracket"]["bye"]]
        sf = knockout.match(view["bracket"], "sf")
        self.assertEqual(sf["games"], [])
        self.assertEqual(knockout.match(view["bracket"], "final")["games"], [])  # the bye is no game
        self.assertTrue(all(r["points"] == 0 for r in view["standings"]))

        # the player with the bye may watch the semifinal, others may not
        with TestClient(main.app) as client:
            url = f"/api/pasch/ws/game/{sf['playing']['id']}"
            with client.websocket_connect(url, headers=self.cookie(clients["Dora"])) as ws:
                ws.send_json({})
                self.assertEqual(ws.receive_json()["type"], "closed")
            with client.websocket_connect(url, headers=self.cookie(clients[bye])) as ws:
                ws.send_json({})
                self.assertIsNone(receive(ws, "state")["game"]["you"])
                ws.send_json({"type": "roll", "v": 0, "held": NONE_HELD})
                self.assertIn("zu", receive(ws, "error")["error"])

        semi = self.play_match(sf["playing"]["id"], clients)
        self.assertEqual(semi["reason"], "complete")
        view = anna.get(f"/api/pasch/tournaments/{tid}").json()
        final = knockout.match(view["bracket"], "final")
        third = next(r for r in view["standings"] if r["place"] == 3)
        self.assertEqual(third["losses"], 1)
        self.play_match(final["playing"]["id"], clients)
        view = clients["Ben"].get(f"/api/pasch/tournaments/{tid}").json()
        self.assertEqual(view["status"], "finished")
        self.assertEqual(sorted(e["place"] for e in view["entrants"]), [1, 2, 3])
        champion = next(e["name"] for e in view["entrants"] if e["place"] == 1)
        self.assertEqual([r["place"] for r in view["standings"]], [1, 2, 3])
        # the results are kept: a reload shows the same, nothing can change them any more
        self.assertEqual(anna.get(f"/api/pasch/tournaments/{tid}").json()["standings"], view["standings"])
        self.assertEqual(anna.post(f"/api/pasch/tournaments/{tid}/start").status_code, 409)
        self.assertEqual(clients[champion].get("/api/pasch/me").json()["me"]["medals"], {"1": 1})
        self.assertEqual(len(anna.get("/api/export").json()["pixelPasch"]["turniere"]), 1)

    def test_tournament_with_four_players_and_a_forfeit(self):
        clients = {name: self.account(name) for name in ("Anna", "Ben", "Cleo", "Dora")}
        tid = clients["Anna"].post("/api/pasch/tournaments", json={"name": "Vierer"}).json()["id"]
        for name in ("Ben", "Cleo", "Dora"):
            clients[name].post(f"/api/pasch/tournaments/{tid}/join")
        view = clients["Anna"].post(f"/api/pasch/tournaments/{tid}/start").json()
        self.assertIsNone(view["bracket"]["bye"])
        playing = [m for m in view["bracket"]["matches"] if m["playing"]]
        self.assertEqual([m["id"] for m in playing], ["sf1", "sf2"])
        names = {e["id"]: e["name"] for e in view["entrants"]}
        for m in playing:
            leaver = names[m["playing"]["seats"][0]]
            end = self.play_match(m["playing"]["id"], clients, loser=leaver)
            self.assertEqual((end["reason"], next(p for p in end["players"] if p["name"] == leaver)["out"]), ("forfeit", "left"))
        view = clients["Anna"].get(f"/api/pasch/tournaments/{tid}").json()
        self.assertEqual(sorted(m["id"] for m in view["bracket"]["matches"] if m["playing"]), ["final", "third"])
        for m in view["bracket"]["matches"]:
            if m["playing"]:
                self.play_match(m["playing"]["id"], clients)
        view = clients["Anna"].get(f"/api/pasch/tournaments/{tid}").json()
        self.assertEqual([r["place"] for r in view["standings"]], [1, 2, 3, 4])
        self.assertEqual(sum(r["points"] for r in view["standings"]), 4)  # one per match won
        self.assertEqual([r["played"] for r in view["standings"]], [2, 2, 2, 2])

    def test_tied_tournament_game_goes_to_a_tiebreak(self):
        clients = {name: self.account(name) for name in ("Anna", "Ben")}
        tid = clients["Anna"].post("/api/pasch/tournaments", json={"name": "Duell"}).json()["id"]
        clients["Ben"].post(f"/api/pasch/tournaments/{tid}/join")
        view = clients["Anna"].post(f"/api/pasch/tournaments/{tid}/start").json()
        gid = knockout.match(view["bracket"], "final")["playing"]["id"]
        game = paschroutes.games[gid]
        for p in game.players:  # one box left each; both will roll the same
            p.sheet = {box: 0 for box in BOXES if box != "chance"}
        game.rng = Dice(*([2] * 10 + [3] * 5 + [1] * 5))
        end = self.play_match(gid, clients)
        self.assertEqual((end["status"], end["phase"], len(end["tiebreak"])), ("finished", "tiebreak", 1))
        view = clients["Ben"].get(f"/api/pasch/tournaments/{tid}").json()
        final = knockout.match(view["bracket"], "final")
        self.assertEqual(final["games"][0]["tiebreak"], [[15, 5]])
        self.assertEqual(final["games"][0]["totals"], [10, 10])  # the game points stay as played
        self.assertEqual(final["winner"], final["games"][0]["seats"][0])

    def test_tournament_lobby_rules(self):
        anna, ben = self.account("Anna"), self.account("Ben")
        tid = anna.post("/api/pasch/tournaments", json={"name": "Cup"}).json()["id"]
        ben.post(f"/api/pasch/tournaments/{tid}/join")
        with TestClient(main.app) as client:
            with client.websocket_connect(f"/api/pasch/ws/tournament/{tid}", headers=self.cookie(ben)) as b:
                seen = receive(b, "tournament")
                self.assertTrue(next(e for e in seen["entrants"] if e["name"] == "Ben")["online"])
                self.assertEqual(ben.post(f"/api/pasch/tournaments/{tid}/leave").status_code, 200)
                self.assertIsNone(receive(b, "tournament", lambda m: len(m["entrants"]) == 1)["you"]["entrant"])
                ben.post(f"/api/pasch/tournaments/{tid}/join")
                entrant = next(e["id"] for e in receive(b, "tournament", lambda m: len(m["entrants"]) == 2)["entrants"] if e["name"] == "Ben")
                self.assertEqual(ben.post(f"/api/pasch/tournaments/{tid}/kick", json={"entrant": entrant}).status_code, 403)
                self.assertEqual(anna.post(f"/api/pasch/tournaments/{tid}/kick", json={"entrant": entrant}).status_code, 200)
                receive(b, "tournament", lambda m: len(m["entrants"]) == 1)
                self.assertEqual(anna.post(f"/api/pasch/tournaments/{tid}/cancel").status_code, 200)
                self.assertIn("abgesagt", receive(b, "closed")["reason"])
        self.assertEqual(anna.get(f"/api/pasch/tournaments/{tid}").status_code, 404)


if __name__ == "__main__":
    unittest.main()
