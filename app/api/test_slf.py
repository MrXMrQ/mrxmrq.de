"""Stadt, Land, Fluss: settings, categories, letters, comparing answers, the approval threshold,
scoring, a whole match with its deadlines and leavers, what each seat may see, and lobbies and
games over HTTP and WebSockets (SlfApiTest).

    cd app/api && .venv/bin/python -m unittest -v test_slf
"""

import contextlib
import json
import os
import random
import secrets
import tempfile
import unittest
from unittest import mock

os.environ.setdefault("ACCOUNTS_PEPPER", secrets.token_hex(32))
os.environ.setdefault("ACCOUNTS_DB", os.path.join(tempfile.mkdtemp(), "test.db"))
os.environ.setdefault("COOKIE_SECURE", "0")
os.environ.setdefault("QUIZ_MEDIA_DIR", os.path.join(tempfile.mkdtemp(), "quiz-media"))
os.environ.setdefault("GAMES_PREPARE", "0")

from fastapi.testclient import TestClient  # noqa: E402

import asyncio  # noqa: E402
import db  # noqa: E402
import main  # noqa: E402
import slfgame  # noqa: E402
import slfroutes  # noqa: E402
import slfrules  # noqa: E402
from errors import ApiError  # noqa: E402
from slfgame import OUT_GRACE_MS, RESULTS_MS, STOP_GRACE_MS, VOTE_GRACE_MS, Game, Player  # noqa: E402
from slfrules import (  # noqa: E402
    Settings, apply_settings, check_answers, check_categories, check_letters, compare_key, default_settings, draw_letter,
    places, required_votes, rule_of, score_round, starts_with,
)

PASSWORD = "gutesPasswort9"
CATS = ["Stadt", "Tier", "Beruf"]
T0 = 1_000_000


class FakeSocket:
    """Stands for an open connection: `Player.connected` only asks whether there is one."""


def seated(*names: str) -> list[Player]:
    return [Player(None, name, socket=FakeSocket()) for name in names]


def settings(**extra) -> Settings:
    return Settings(list(CATS), **{"approval": 66, **extra})


def match(*names: str, **extra) -> Game:
    """A running match, past the roll; the first letter is fixed to B."""
    game = Game("G1", seated(*(names or ("Anna", "Ben"))), settings(**extra), T0, random.Random(1))
    game.letter = "B"
    game.letters = ["B"]
    game.tick(game.deadline)
    game.deadline = T0 + game.settings.round_seconds * 1000
    return game


def play_answers(game: Game, *rows: list[str]) -> None:
    """Every seat's fields, then the clock runs out."""
    for seat, row in enumerate(rows):
        game.type_in(seat, game.round, row)
    game.tick(game.deadline)


def everyone_votes(game: Game, valid=True) -> None:
    for seat in game.voters:
        for owner, cat in list(game.votes):
            if owner != seat:
                game.vote(seat, game.round, owner, cat, valid)


def all_done(game: Game) -> None:
    for seat in game.voters:
        game.vote_rest(seat, game.round)
        game.finish_voting(seat, game.round, T0)


class ThresholdTest(unittest.TestCase):
    def test_the_table_of_the_rules(self):
        for voters, percent, required in [
            (2, 50, 1), (2, 66, 2), (3, 66, 2), (4, 66, 3), (5, 66, 4), (6, 66, 4), (4, 75, 3), (4, 100, 4),
            (3, 50, 2), (3, 75, 3), (3, 100, 3), (5, 50, 3), (7, 66, 5), (8, 66, 6), (8, 75, 6),
        ]:
            self.assertEqual(required_votes(voters, percent), required, (voters, percent))

    def test_never_rounded_down_and_exact_for_whole_results(self):
        """3 × 75 % is 2.25 → 3, and 4 × 75 % stays exactly 3 (floats could make it 3.0000001)."""
        self.assertEqual(required_votes(3, 75), 3)
        for voters in range(1, 9):
            for percent in slfrules.APPROVALS:
                required = required_votes(voters, percent)
                self.assertGreaterEqual(required * 100, voters * percent)
                self.assertLess((required - 1) * 100, voters * percent)

    def test_at_least_one(self):
        self.assertEqual(required_votes(0, 66), 1)


class CompareTest(unittest.TestCase):
    def test_same_answers(self):
        for a, b in [("Bär", "bär"), ("Bär", "BAER"), ("  Bad   Homburg ", "bad homburg"), ("St. Pauli", "St Pauli"), ("Straße", "Strasse"), ("Café", "Cafe"), ("Köln", "Koeln"), ("Mönchen-Gladbach", "Mönchengladbach")]:
            self.assertEqual(compare_key(a), compare_key(b), (a, b))

    def test_different_answers(self):
        for a, b in [("Bär", "Bar"), ("Bonn", "Bonbon"), ("Köln", "Koln")]:
            self.assertNotEqual(compare_key(a), compare_key(b), (a, b))

    def test_first_letter(self):
        for text, letter in [("Berlin", "B"), ("berlin", "B"), ("  berlin", "B"), ("Äpfel", "A"), ("Österreich", "O"), ("Überlingen", "U"), ("Éclair", "E"), ('"Bad" Homburg', "B")]:
            self.assertTrue(starts_with(slfrules.clean(text), letter), text)
        for text, letter in [("Hamburg", "B"), ("7 Zwerge", "S"), ("", "A"), ("???", "A")]:
            self.assertFalse(starts_with(text, letter), text)

    def test_rules(self):
        self.assertEqual(rule_of("Berlin", "B"), "ok")
        self.assertEqual(rule_of("", "B"), "empty")
        self.assertEqual(rule_of("   ", "B"), "empty")
        self.assertEqual(rule_of("...", "B"), "empty")
        self.assertEqual(rule_of("Hamburg", "B"), "letter")

    def test_fields_from_the_browser(self):
        self.assertEqual(check_answers(["  Bad \n  Ems\x00 ", "", "B"], 3), ["Bad Ems", "", "B"])
        self.assertEqual(len(check_answers(["B" * 100, "", ""], 3)[0]), slfrules.ANSWER_MAX)
        for raw in [None, "Berlin", ["a"], ["a", "b", 3], ["a", "b", "c", "d"], ["B" * 200, "", ""]]:
            with self.assertRaises(ApiError, msg=raw):
                check_answers(raw, 3)


class ScoringTest(unittest.TestCase):
    def setUp(self):
        self.answers = {0: ["Berlin", "Bär", "Baum"], 1: ["Bonn", "Bär", ""]}

    def score(self, votes, voters=2, percent=50, answers=None):
        return score_round(answers or self.answers, votes, voters, percent, "B")

    def yes(self, *pairs, voters=2):
        return {pair: {v: True for v in range(voters)} for pair in pairs}

    def test_unique_answer_gets_10(self):
        result = self.score(self.yes((0, 0), (1, 0)))["players"]
        self.assertEqual((result[0][0]["status"], result[0][0]["points"]), ("unique", 10))
        self.assertEqual((result[1][0]["status"], result[1][0]["points"]), ("unique", 10))

    def test_two_identical_answers_get_5_each(self):
        result = self.score(self.yes((0, 1), (1, 1)))["players"]
        self.assertEqual((result[0][1]["status"], result[0][1]["points"]), ("duplicate", 5))
        self.assertEqual((result[1][1]["status"], result[1][1]["points"]), ("duplicate", 5))

    def test_identical_after_normalising(self):
        answers = {0: ["Bär", "", ""], 1: ["  BAER ", "", ""]}
        result = score_round(answers, self.yes((0, 0), (1, 0)), 2, 50, "B")["players"]
        self.assertEqual([result[0][0]["points"], result[1][0]["points"]], [5, 5])

    def test_same_text_in_two_categories_is_no_duplicate(self):
        answers = {0: ["Bonn", "Bonn", ""], 1: ["", "", ""]}
        result = score_round(answers, self.yes((0, 0), (0, 1)), 2, 50, "B")["players"]
        self.assertEqual([result[0][0]["points"], result[0][1]["points"]], [10, 10])

    def test_empty_answer_gets_0(self):
        cell = self.score(self.yes((1, 2)))["players"][1][2]
        self.assertEqual((cell["status"], cell["points"], cell["missing"]), ("empty", 0, 0))

    def test_wrong_first_letter_gets_0_even_with_every_vote(self):
        answers = {0: ["Hamburg", "", ""], 1: ["", "", ""]}
        cell = score_round(answers, self.yes((0, 0)), 2, 50, "B")["players"][0][0]
        self.assertEqual((cell["status"], cell["points"], cell["yes"]), ("letter", 0, 0))

    def test_invalid_answer_gets_0(self):
        votes = {(0, 2): {0: False, 1: False}}
        cell = self.score(votes)["players"][0][2]
        self.assertEqual((cell["status"], cell["points"], cell["yes"], cell["no"]), ("rejected", 0, 0, 2))

    def test_below_the_threshold_gets_0(self):
        votes = {(0, 0): {0: True, 1: True}}
        cell = self.score(votes, voters=3, percent=75)["players"][0][0]
        self.assertEqual((cell["status"], cell["points"], cell["yes"], cell["missing"]), ("rejected", 0, 2, 1))

    def test_exactly_the_required_votes_are_enough(self):
        votes = {(0, 0): {0: True, 1: True, 2: False}}
        result = self.score(votes, voters=3, percent=66)
        self.assertEqual(result["required"], 2)
        self.assertEqual(result["players"][0][0]["points"], 10)

    def test_a_rejected_twin_costs_nobody_points(self):
        votes = {(0, 1): {0: True, 1: True}, (1, 1): {0: False, 1: False}}
        result = self.score(votes)["players"]
        self.assertEqual((result[0][1]["status"], result[0][1]["points"]), ("unique", 10))
        self.assertEqual((result[1][1]["status"], result[1][1]["points"]), ("rejected", 0))

    def test_two_voters_at_66_need_both(self):
        one = {(0, 0): {0: True, 1: False}}
        both = {(0, 0): {0: True, 1: True}}
        self.assertEqual(self.score(one, percent=66)["players"][0][0]["points"], 0)
        self.assertEqual(self.score(both, percent=66)["players"][0][0]["points"], 10)

    def test_two_voters_at_50_need_one_but_the_basic_rules_stay(self):
        one = {(0, 0): {0: False, 1: True}}
        self.assertEqual(self.score(one, percent=50)["players"][0][0]["points"], 10)
        answers = {0: ["Hamburg", "", ""], 1: ["", "", ""]}
        self.assertEqual(score_round(answers, {(0, 0): {1: True}}, 2, 50, "B")["players"][0][0]["points"], 0)

    def test_nothing_counts_without_a_vote(self):
        cell = self.score({(0, 0): {}}, voters=2, percent=66)["players"][0][0]
        self.assertEqual((cell["yes"], cell["missing"], cell["points"]), (0, 2, 0))

    def test_missing_votes_are_no_approvals_and_the_threshold_stays(self):
        votes = {(0, 0): {0: True}}
        result = self.score(votes, voters=2, percent=66)
        cell = result["players"][0][0]
        self.assertEqual((result["required"], cell["missing"], cell["points"]), (2, 1, 0))

    def test_deterministic(self):
        votes = self.yes((0, 0), (0, 1), (1, 1))
        self.assertEqual(self.score(votes), self.score(votes))

    def test_ties_share_a_place(self):
        self.assertEqual(places({0: 30, 1: 30, 2: 20, 3: 10}), {0: 1, 1: 1, 2: 3, 3: 4})
        self.assertEqual(places({0: 10, 1: 10}), {0: 1, 1: 1})


class SettingsTest(unittest.TestCase):
    def test_every_template_is_a_valid_list(self):
        self.assertEqual([t["id"] for t in slfrules.TEMPLATES], ["classic", "food", "pop", "gaming", "funny", "mixed"])
        for t in slfrules.TEMPLATES:
            self.assertEqual(check_categories(t["categories"]), t["categories"])
            self.assertEqual(check_categories(t["categoriesEn"]), t["categoriesEn"])

    def test_default_settings(self):
        s = default_settings()
        self.assertEqual((s.categories[:3], s.approval, s.rounds, s.stop_rule, s.repeat_letters), (["Stadt", "Land", "Fluss"], 66, 5, "stop", False))
        self.assertEqual(default_settings("en").categories[:3], ["City", "Country", "River"])

    def test_invalid_category_lists(self):
        for raw in [
            None, "Stadt", ["Stadt", "Land", 3], ["Stadt", "Land", "  "], ["Stadt", "Land", "???"],
            ["Stadt", "STADT ", "Land"], ["Bär", "Baer", "Land"], ["Stadt", "Land", "x" * 29], [f"K{i}" for i in range(13)],
        ]:
            with self.assertRaises(ApiError, msg=raw):
                check_categories(raw)
        self.assertEqual(check_categories(["  Ein   Tier", "b", "c"]), ["Ein Tier", "b", "c"])

    def test_a_list_may_be_short_while_the_host_works_on_it(self):
        self.assertEqual(check_categories([]), [])
        s = default_settings()
        apply_settings(s, {"categories": [], "template": None})
        self.assertEqual((s.categories, s.template), ([], None))
        for names, ready in [([], False), (["a", "b"], False), (["a", "b", "c"], True), ([f"K{i}" for i in range(12)], True)]:
            self.assertEqual(slfrules.categories_ready(names), ready, names)

    def test_letters(self):
        self.assertEqual(check_letters("cab"), ("A", "B", "C"))
        for raw in [None, "AB", "AAB", "AB1", "ABÄ", "ABß"]:
            with self.assertRaises(ApiError, msg=raw):
                check_letters(raw)

    def test_changes_only_from_the_lists(self):
        s = default_settings()
        apply_settings(s, {"rounds": 10, "roundSeconds": 180, "voteSeconds": 60, "approval": 75, "stopRule": "timer", "letters": "ABC", "repeatLetters": True})
        self.assertEqual((s.rounds, s.round_seconds, s.vote_seconds, s.approval, s.stop_rule, s.letters, s.repeat_letters), (10, 180, 60, 75, "timer", ("A", "B", "C"), True))
        for change in [{"rounds": 4}, {"rounds": "5"}, {"rounds": True}, {"approval": 67}, {"approval": 66.0}, {"stopRule": "x"}, {"roundSeconds": 1}, {"voteSeconds": 7}, {"repeatLetters": 1}]:
            with self.assertRaises(ApiError, msg=change):
                apply_settings(s, change)
        self.assertEqual(s.rounds, 10)

    def test_a_refused_change_changes_nothing(self):
        s = default_settings()
        with self.assertRaises(ApiError):
            apply_settings(s, {"rounds": 10, "approval": 1})
        self.assertEqual(s.rounds, 5)

    def test_template_id_only_with_categories(self):
        s = default_settings()
        apply_settings(s, {"categories": ["A", "B", "C"]})
        self.assertIsNone(s.template)
        apply_settings(s, {"categories": slfrules.template("food")["categories"], "template": "food"})
        self.assertEqual(s.template, "food")
        apply_settings(s, {"categories": ["A", "B", "C"], "template": "gibtsnicht"})
        self.assertIsNone(s.template)


class LetterTest(unittest.TestCase):
    def test_no_repeats_until_the_pool_is_used_up(self):
        used = []
        rng = random.Random(3)
        for _ in range(26):
            used.append(draw_letter(slfrules.LETTERS, used, False, rng))
        self.assertEqual(sorted(used), list(slfrules.LETTERS))

    def test_used_up_pool_starts_anew_without_breaking(self):
        pool, used = ("A", "B", "C"), []
        rng = random.Random(4)
        for _ in range(30):
            used.append(draw_letter(pool, used, False, rng))
        for i in range(1, 30):
            self.assertNotEqual(used[i], used[i - 1])
        for start in range(0, 30, 3):
            self.assertEqual(sorted(used[start:start + 3]), ["A", "B", "C"])

    def test_with_repeats_allowed_everything_stays_possible(self):
        rng = random.Random(5)
        drawn = {draw_letter(("A", "B", "C"), ["A", "B"], True, rng) for _ in range(50)}
        self.assertEqual(drawn, {"A", "B", "C"})

    def test_hard_letters_stay_but_come_less_often(self):
        rng = random.Random(6)
        counts = {c: 0 for c in slfrules.LETTERS}
        for _ in range(26_000):
            counts[draw_letter(slfrules.LETTERS, [], True, rng)] += 1
        self.assertTrue(all(counts[c] > 0 for c in "QXY"))
        self.assertLess(counts["Q"] * 2, counts["B"])

    def test_a_match_has_one_letter_per_round_and_a_new_match_a_full_pool(self):
        game = Game("G", seated("Anna", "Ben"), settings(rounds=15), T0, random.Random(7))
        seen = [game.letter]
        while game.round < 15:
            game.tick(game.deadline)  # the roll is over
            self.assertEqual(game.view(0, T0)["letter"], game.view(1, T0)["letter"])
            game.tick(game.deadline)  # to voting (nothing written: straight to results)
            game.tick(game.deadline)  # the next round
            seen.append(game.letter)
        self.assertEqual(len(set(seen)), 15)
        again = Game("G", seated("Anna", "Ben"), settings(rounds=15), T0, random.Random(7))
        self.assertEqual(again.letters, seen[:1])


class RollTest(unittest.TestCase):
    def rolling(self) -> Game:
        return Game("G", seated("Anna", "Ben"), settings(), T0, random.Random(1))

    def test_every_round_starts_with_the_roll(self):
        game = self.rolling()
        self.assertEqual((game.phase, game.round, game.deadline), ("roll", 1, T0 + slfgame.ROLL_MS))
        self.assertFalse(game.tick(game.deadline - 1))
        self.assertEqual(game.phase, "roll")
        self.assertTrue(game.tick(game.deadline))
        self.assertEqual((game.phase, game.deadline), ("play", T0 + slfgame.ROLL_MS + 120_000))

    def test_the_letter_stays_on_the_server_until_the_start(self):
        game = self.rolling()
        letter = game.letter
        for seat in (0, 1):
            view = game.view(seat, T0)
            self.assertEqual((view["letter"], view["letters"]), ("", []))
            self.assertNotIn(f'"{letter}"', json.dumps(view["letters"]))
        game.tick(game.deadline)
        self.assertEqual(game.view(0, T0)["letter"], letter)
        self.assertEqual(game.view(1, T0)["letters"], [letter])

    def test_played_letters_stay_visible_during_the_next_roll(self):
        game = self.rolling()
        first = game.letter
        game.tick(game.deadline)
        game.tick(game.deadline)
        game.tick(game.deadline)
        self.assertEqual((game.phase, game.round), ("roll", 2))
        view = game.view(0, T0)
        self.assertEqual((view["letter"], view["letters"]), ("", [first]))

    def test_nobody_writes_during_the_roll(self):
        game = self.rolling()
        game.type_in(0, 1, ["Bonn", "", ""])
        self.assertNotIn(0, game.drafts)
        with self.assertRaises(ApiError):
            game.stop(0, 1, ["Bonn", "Bär", "Bauer"], T0)

    def test_leaving_during_the_roll_ends_the_match_for_the_last_one(self):
        game = self.rolling()
        game.leave(1, "left", T0)
        self.assertEqual((game.phase, game.reason, game.history), ("end", "alone", []))

    def test_a_rematch_rolls_again_with_a_full_pool(self):
        game = self.rolling()
        self.assertEqual(game.letters, [game.letter])


class RoundTest(unittest.TestCase):
    def test_the_timer_locks_the_fields(self):
        game = match()
        game.type_in(0, 1, ["Berlin", "", ""])
        self.assertFalse(game.tick(game.deadline - 1))
        self.assertTrue(game.tick(game.deadline))
        self.assertEqual(game.phase, "voting")
        game.type_in(0, 1, ["Bonn", "", ""])  # too late: nothing happens, no error either
        self.assertEqual(game.answers[0], ["Berlin", "", ""])

    def test_nothing_after_the_lock_changes_an_answer(self):
        game = match(stop_rule="all")
        with self.assertRaises(ApiError):
            game.tick(game.deadline)
            game.submit(0, 1, ["Bonn", "", ""], T0)
        self.assertEqual(game.answers[0], ["", "", ""])

    def test_a_draft_for_another_round_is_ignored(self):
        game = match()
        game.type_in(0, 2, ["Bonn", "", ""])
        self.assertNotIn(0, game.drafts)

    def test_stop_needs_every_field_and_gives_a_moment(self):
        game = match()
        with self.assertRaises(ApiError):
            game.stop(0, 1, ["Berlin", "Bär", ""], T0 + 5000)
        with self.assertRaises(ApiError):
            game.stop(0, 1, ["Berlin", "Bär", "Hirte"], T0 + 5000)
        self.assertIsNone(game.stopped_by)
        self.assertTrue(game.stop(0, 1, ["Berlin", "Bär", "Bäcker"], T0 + 5000))
        self.assertEqual((game.stopped_by, game.deadline), (0, T0 + 5000 + STOP_GRACE_MS))
        self.assertFalse(game.stop(1, 1, ["Bonn", "Bock", "Bauer"], T0 + 5100))  # someone was faster
        self.assertEqual(game.stopped_by, 0)
        game.type_in(1, 1, ["Bonn", "", ""])  # the others finish their word
        game.type_in(0, 1, ["Bremen", "", ""])  # who stopped is done
        game.tick(game.deadline)
        self.assertEqual(game.phase, "voting")
        self.assertEqual((game.answers[0][0], game.answers[1][0]), ("Berlin", "Bonn"))

    def test_stop_near_the_end_does_not_give_extra_time(self):
        game = match()
        end = game.deadline
        game.stop(0, 1, ["Berlin", "Bär", "Bäcker"], end - 1000)
        self.assertEqual(game.deadline, end)

    def test_everyone_hands_in(self):
        game = match(stop_rule="all")
        self.assertTrue(game.submit(0, 1, ["Berlin", "", ""], T0))
        self.assertFalse(game.submit(0, 1, ["Bonn", "", ""], T0))  # a second time changes nothing
        game.type_in(0, 1, ["Bonn", "", ""])
        self.assertEqual(game.phase, "play")
        self.assertEqual(game.drafts[0][0], "Berlin")
        game.submit(1, 1, ["", "Bär", ""], T0)
        self.assertEqual(game.phase, "voting")

    def test_a_disconnected_player_does_not_hold_up_handing_in(self):
        game = match("Anna", "Ben", "Cleo", stop_rule="all")
        game.type_in(2, 1, ["Bonn", "", ""])
        game.players[2].socket = None
        game.players[2].gone_ms = T0
        game.submit(0, 1, ["Berlin", "", ""], T0)
        game.submit(1, 1, ["", "Bär", ""], T0)
        self.assertEqual(game.phase, "voting")
        self.assertEqual(game.answers[2][0], "Bonn")  # what stood there counts
        self.assertEqual(game.voters, [0, 1, 2])  # and they stay a voter

    def test_only_the_timer(self):
        game = match(stop_rule="timer")
        for call in (lambda: game.submit(0, 1, ["", "", ""], T0), lambda: game.stop(0, 1, ["Bonn", "Bär", "Bauer"], T0)):
            with self.assertRaises(ApiError):
                call()

    def test_no_answers_at_all_skips_the_vote(self):
        game = match()
        game.tick(game.deadline)
        self.assertEqual(game.phase, "results")
        self.assertEqual(game.history[0].points, {0: 0, 1: 0})


class VotingTest(unittest.TestCase):
    def voting(self, *names, **extra) -> Game:
        game = match(*(names or ("Anna", "Ben")), **extra)
        rows = [["Berlin", "Bär", ""], ["Bonn", "Bär", "Hirte"], ["Bochum", "", ""]]
        play_answers(game, *rows[: len(game.players)])
        return game

    def test_the_ballots_are_the_answers_that_can_count(self):
        game = self.voting()
        self.assertEqual(sorted(game.votes), [(0, 0), (0, 1), (1, 0), (1, 1)])
        with self.assertRaises(ApiError):
            game.vote(0, 1, 1, 2, True)  # wrong letter: no vote
        with self.assertRaises(ApiError):
            game.vote(0, 1, 0, 2, True)  # empty

    def test_a_vote_is_kept_once_per_voter(self):
        game = self.voting()
        game.vote(0, 1, 1, 0, True)
        game.vote(0, 1, 1, 0, True)
        self.assertEqual(game.votes[(1, 0)], {0: True})
        game.vote(0, 1, 1, 0, False)  # changing one's mind replaces it
        self.assertEqual(game.votes[(1, 0)], {0: False})

    def test_invalid_votes(self):
        game = self.voting()
        for args in [(1, 0, "ja"), (1, 0, 1), ("1", 0, True), (1, "0", True), (9, 0, True), (1, 9, True)]:
            with self.assertRaises(ApiError, msg=args):
                game.vote(0, 1, *args)
        with self.assertRaises(ApiError):
            game.vote(0, 2, 1, 0, True)  # the wrong round
        self.assertEqual(game.votes[(1, 0)], {})

    def test_the_voter_is_done_only_with_every_vote_cast(self):
        game = self.voting()
        with self.assertRaises(ApiError):
            game.finish_voting(0, 1, T0)
        game.vote_rest(0, 1)
        game.finish_voting(0, 1, T0)
        with self.assertRaises(ApiError):
            game.vote(0, 1, 1, 0, False)  # done is done
        self.assertEqual(game.phase, "voting")

    def test_rest_valid_keeps_earlier_votes(self):
        game = self.voting()
        game.vote(0, 1, 1, 0, False)
        game.vote_rest(0, 1)
        self.assertEqual(game.votes[(1, 0)], {0: False})
        self.assertEqual(game.votes[(1, 1)], {0: True})

    def test_all_done_ends_the_voting_at_once(self):
        game = self.voting()
        for seat in (0, 1):
            game.vote_rest(seat, 1)
            game.finish_voting(seat, 1, T0)
        self.assertEqual(game.phase, "results")
        self.assertEqual(game.history[0].points, {0: 15, 1: 15})

    def test_the_deadline_ends_it_and_missing_votes_count_as_no(self):
        game = self.voting("Anna", "Ben", "Cleo", approval=66)
        game.vote_rest(0, 1)
        game.vote_rest(1, 1)
        game.tick(game.deadline)
        self.assertEqual(game.phase, "results")
        self.assertEqual((game.history[0].voters, game.history[0].required), (2, 2))
        self.assertEqual(game.history[0].points[0], 0)  # Cleo didn't vote: one of two approvals
        self.assertGreater(game.history[0].points[2], 0)  # Anna and Ben approved Cleo's answers

    def test_nobody_votes_on_their_own_answers(self):
        game = self.voting()
        with self.assertRaises(ApiError):
            game.vote(0, 1, 0, 0, True)
        self.assertEqual(game.votes[(0, 0)], {})
        game.vote_rest(0, 1)
        self.assertEqual(game.votes[(0, 0)], {})
        self.assertEqual(game.votes[(1, 0)], {0: True})
        game.finish_voting(0, 1, T0)  # done with the others' answers
        self.assertIn(0, game.done)

    def test_the_view_counts_only_the_others_answers(self):
        game = self.voting()
        ballot = game.view(0, T0)["ballot"]
        self.assertEqual((ballot["total"], ballot["cast"]), (2, 0))

    def test_with_two_players_the_other_one_decides_at_any_percentage(self):
        for approval in slfrules.APPROVALS:
            game = self.voting(approval=approval)
            self.assertEqual((game.view(0, T0)["voters"], game.view(0, T0)["required"]), (1, 1))
            game.vote_rest(1, 1)  # only Ben votes: Anna's answers count, his own don't
            game.tick(game.deadline)
            self.assertEqual(game.history[0].required, 1)
            self.assertEqual(game.history[0].points, {0: 20, 1: 0})

    def test_the_threshold_counts_the_others(self):
        for names, approval, required in [(("Anna", "Ben", "Cleo"), 66, 2), (("Anna", "Ben", "Cleo"), 50, 1), (("Anna", "Ben", "Cleo", "Dora"), 66, 2), (("Anna", "Ben", "Cleo", "Dora"), 100, 3)]:
            game = match(*names, approval=approval)
            game.type_in(0, 1, ["Bonn", "", ""])
            game.tick(game.deadline)
            self.assertEqual((game.view(0, T0)["voters"], game.view(0, T0)["required"]), (len(names) - 1, required))

    def test_who_has_nothing_to_decide_is_done_at_once(self):
        game = match()
        play_answers(game, ["Berlin", "", ""], ["", "", ""])
        self.assertEqual((game.phase, game.done), ("voting", {0}))
        game.vote_rest(1, 1)
        game.finish_voting(1, 1, T0)
        self.assertEqual(game.phase, "results")
        self.assertEqual(game.history[0].points, {0: 10, 1: 0})

    def test_a_refusing_voter_blocks_nobody(self):
        game = self.voting("Anna", "Ben", "Cleo")
        for seat in (0, 1):
            game.vote_rest(seat, 1)
            game.finish_voting(seat, 1, T0)
        self.assertEqual(game.phase, "voting")  # Cleo is connected and may still vote
        game.tick(game.deadline)
        self.assertEqual(game.phase, "results")

    def test_a_disconnected_voter_is_waited_for_shortly(self):
        game = self.voting("Anna", "Ben", "Cleo")
        game.players[2].socket = None
        game.players[2].gone_ms = T0
        for seat in (0, 1):
            game.vote_rest(seat, 1)
            game.finish_voting(seat, 1, T0 + 1000)
        self.assertEqual(game.phase, "voting")
        self.assertEqual(game.deadline, T0 + 1000 + VOTE_GRACE_MS)
        game.tick(game.deadline)
        self.assertEqual(game.phase, "results")
        self.assertEqual(game.history[0].voters, 2)  # still counted: two may vote on each answer

    def test_coming_back_gives_the_voter_the_full_time_back(self):
        game = self.voting("Anna", "Ben", "Cleo")
        full = game.deadline
        game.players[2].socket = None
        game.players[2].gone_ms = T0
        for seat in (0, 1):
            game.vote_rest(seat, 1)
            game.finish_voting(seat, 1, T0 + 1000)
        game.players[2].socket = FakeSocket()
        game.connected(2)
        self.assertEqual(game.deadline, full)

    def test_leaving_during_the_vote_keeps_the_threshold(self):
        game = self.voting("Anna", "Ben", "Cleo", approval=100)
        game.vote_rest(0, 1)
        game.vote_rest(1, 1)
        game.leave(2, "left", T0)
        game.finish_voting(0, 1, T0)
        game.finish_voting(1, 1, T0)
        self.assertEqual(game.phase, "results")
        self.assertEqual((game.history[0].voters, game.history[0].required), (2, 2))
        self.assertEqual((game.history[0].points[0], game.history[0].points[1]), (0, 0))

    def test_votes_stay_hidden_until_the_end(self):
        game = self.voting()
        game.vote(1, 1, 0, 0, False)
        view = json.dumps(game.view(0, T0))
        ballot = game.view(0, T0)["ballot"]
        self.assertTrue(all(row["vote"] is None for row in ballot["answers"]))
        self.assertEqual(ballot["cast"], 0)
        self.assertNotIn('"yes"', view)
        self.assertNotIn('"no"', view)
        self.assertEqual(next(r for r in game.view(1, T0)["ballot"]["answers"] if r["seat"] == 0 and r["cat"] == 0)["vote"], False)

    def test_finished_votes_never_change(self):
        game = self.voting()
        for seat in (0, 1):
            game.vote_rest(seat, 1)
            game.finish_voting(seat, 1, T0)
        before = json.dumps(game.view(0, T0)["last"])
        for call in (lambda: game.vote(0, 1, 1, 0, False), lambda: game.vote_rest(0, 1), lambda: game.finish_voting(0, 1, T0)):
            with self.assertRaises(ApiError):
                call()
        self.assertEqual(json.dumps(game.view(0, T0)["last"]), before)


class MatchTest(unittest.TestCase):
    def test_nobody_sees_the_others_fields_while_they_play(self):
        game = match()
        game.type_in(1, 1, ["Geheimstadt", "", ""])
        view = json.dumps(game.view(0, T0))
        self.assertNotIn("Geheimstadt", view)
        self.assertEqual(game.view(1, T0)["mine"]["answers"][0], "Geheimstadt")

    def test_a_score_is_written_once_whatever_is_repeated(self):
        game = match(rounds=3)
        play_answers(game, ["Berlin", "", ""], ["", "Bär", ""])
        everyone_votes(game)
        for seat in (0, 1):
            game.finish_voting(seat, 1, T0) if game.phase == "voting" else None
        self.assertEqual(game.phase, "results")
        self.assertEqual((game.score(0), game.score(1)), (10, 10))
        for _ in range(3):
            game._check(T0)
            game.tick(game.deadline - 1)
            with self.assertRaises(ApiError):
                game.finish_voting(0, 1, T0)
        self.assertEqual(len(game.history), 1)
        self.assertEqual((game.score(0), game.score(1)), (10, 10))

    def test_a_round_moves_on_only_once(self):
        game = match(rounds=3)
        game.tick(game.deadline)
        self.assertTrue(game.go_on(0, 1, T0))
        self.assertFalse(game.go_on(0, 1, T0))
        self.assertEqual(game.round, 1)
        self.assertTrue(game.go_on(1, 1, T0))
        self.assertEqual((game.round, game.phase), (2, "roll"))
        with self.assertRaises(ApiError):
            game.go_on(0, 1, T0)  # the click for the old round
        self.assertEqual(game.round, 2)

    def test_the_results_wait_no_longer_than_their_time(self):
        game = match(rounds=3)
        now = game.deadline
        game.tick(now)
        game.go_on(0, 1, now)
        game.tick(now + RESULTS_MS - 1)
        self.assertEqual(game.phase, "results")
        game.tick(now + RESULTS_MS)
        self.assertEqual(game.phase, "roll")

    def test_a_whole_match_for_two(self):
        game = match(rounds=3, approval=66)
        letters = [game.letter]
        for r in range(3):
            if game.phase == "roll":
                game.tick(game.deadline)
            letter = game.letter
            play_answers(game, [f"{letter}erlin", "", ""], [f"{letter}onn", "", ""])
            for seat in (0, 1):
                game.vote_rest(seat, game.round)
                game.finish_voting(seat, game.round, T0)
            self.assertEqual(game.phase, "results")
            for seat in (0, 1):
                game.go_on(seat, game.round, T0)
            if r < 2:
                letters.append(game.letter)
        self.assertEqual(game.phase, "end")
        self.assertEqual(game.reason, "rounds")
        self.assertEqual(len(set(letters)), 3)
        self.assertEqual([(r["score"], r["place"], r["tied"], r["rounds"]) for r in game.results], [(30, 1, True, [10, 10, 10])] * 2)
        self.assertIsNone(game.tick(T0) or None)  # the end stays the end

    def test_places_with_a_tie_for_second(self):
        game = match("Anna", "Ben", "Cleo", "Dora", rounds=3, approval=50)
        play_answers(game, ["Bonn", "Bär", "Bäcker"], ["Berlin", "", ""], ["Bremen", "", ""], ["", "", ""])
        for seat in range(4):
            game.vote_rest(seat, 1)
            game.finish_voting(seat, 1, T0)
        game._end(T0, "rounds")
        self.assertEqual([(r["name"], r["place"], r["tied"]) for r in game.results], [
            ("Anna", 1, False), ("Ben", 2, True), ("Cleo", 2, True), ("Dora", 4, False),
        ])

    def test_leaving_during_play_takes_the_answers_along(self):
        game = match("Anna", "Ben", "Cleo")
        game.type_in(2, 1, ["Bonn", "", ""])
        game.leave(2, "left", T0)
        game.tick(game.deadline)
        self.assertEqual(game.voters, [0, 1])
        self.assertNotIn(2, game.answers)

    def test_one_player_left_ends_the_match(self):
        game = match(rounds=3)
        game.leave(1, "left", T0)
        self.assertEqual((game.phase, game.reason), ("end", "alone"))
        self.assertEqual([(r["name"], r["place"]) for r in game.results], [("Anna", 1), ("Ben", None)])

    def test_leaving_during_the_vote_still_scores_the_round(self):
        game = match(rounds=3)
        play_answers(game, ["Berlin", "", ""], ["Bonn", "", ""])
        game.vote_rest(0, 1)
        game.leave(1, "left", T0)
        self.assertEqual((game.phase, len(game.history)), ("end", 1))

    def test_who_is_gone_too_long_is_out_and_can_come_back(self):
        game = match("Anna", "Ben", "Cleo", rounds=5)
        game.players[2].socket = None
        game.players[2].gone_ms = T0
        game.tick(T0 + OUT_GRACE_MS - 1)
        self.assertIsNone(game.players[2].out)
        game.tick(T0 + OUT_GRACE_MS)
        self.assertEqual(game.players[2].out, "gone")
        game.players[2].socket = FakeSocket()
        game.players[2].gone_ms = None
        game.connected(2)
        self.assertIsNone(game.players[2].out)

    def test_everybody_gone_ends_the_match(self):
        game = match(rounds=15)
        for p in game.players:
            p.socket, p.gone_ms = None, T0
        game.tick(T0 + OUT_GRACE_MS)
        self.assertEqual(game.phase, "end")

    def test_the_host_role_passes_on(self):
        game = match("Anna", "Ben", "Cleo")
        game.leave(0, "left", T0)
        self.assertEqual(game.host, 1)

    def test_the_settings_of_a_running_match_are_its_own(self):
        rules = settings()
        game = Game("G", seated("Anna", "Ben"), rules, T0, random.Random(1))
        apply_settings(rules, {"categories": ["X", "Y", "Z"], "approval": 100})
        self.assertEqual((game.categories, game.settings.approval), (CATS, 66))

    def test_every_answer_can_finish_with_nobody_voting(self):
        """Nobody votes in any round: the clocks alone reach the end."""
        game = match(rounds=3)
        for _ in range(20):
            if game.phase == "play":
                game.type_in(0, game.round, [f"{game.letter}x", "", ""])
            if game.tick(game.deadline) and game.phase == "end":
                break
        self.assertEqual(game.phase, "end")
        self.assertEqual(game.score(0), 0)


class SlfApiTest(unittest.TestCase):
    def setUp(self):
        # `with TestClient(app)` runs the app's shutdown, which would close the database for later tests
        self.enterContext(mock.patch.object(db, "close"))
        for limiter in [*main.limits.values(), *slfroutes.limits.values()]:
            limiter._hits.clear()
        slfroutes.lobbies.clear()
        self.enterContext(mock.patch.object(slfgame, "ROLL_MS", 0))  # the ticker starts each round at once
        self.host = TestClient(main.app)
        res = self.host.post("/api/register", json={"name": "Spielleiter", "password": PASSWORD, "adult": True})
        self.assertEqual(res.status_code, 201)

    def tearDown(self):
        for user in db.list_users():
            db.delete_user(user["id"])

    def create(self, **body) -> dict:
        res = self.host.post("/api/slf/lobbies", json=body)
        self.assertEqual(res.status_code, 200, res.text)
        return res.json()

    def join(self, room: str, name: str) -> dict:
        res = TestClient(main.app).post(f"/api/slf/lobbies/{room}/join", json={"name": name})
        self.assertEqual(res.status_code, 200, res.text)
        return res.json()

    def seat(self, client, stack, room: str, token: str):
        ws = stack.enter_context(client.websocket_connect(f"/api/slf/ws/{room}"))
        ws.send_json({"token": token})
        return ws

    def until(self, ws, kind: str, check=lambda m: True, tries: int = 30) -> dict:
        for _ in range(tries):
            msg = ws.receive_json()
            if msg["type"] == kind and check(msg):
                return msg
        raise AssertionError(f"no {kind}")

    def phase(self, ws, phase: str, number: int | None = None) -> dict:
        """The next state of that phase (of that round: older ones may still be on their way)."""
        return self.until(ws, "state", lambda m: m["game"]["phase"] == phase and number in (None, m["game"]["round"]))["game"]

    def drain(self, ws) -> list[dict]:
        ws.send_json({"type": "ping"})
        out = []
        while (msg := ws.receive_json())["type"] != "pong":
            out.append(msg)
        return out

    def room(self, rid: str) -> slfroutes.Room:
        return slfroutes.lobbies[rid]

    def started(self, client, stack, *names: str, **rules):
        """A lobby with the host and guests, rules set, everyone ready and the game started."""
        lobby = self.create()
        tokens = [self.join(lobby["id"], name)["token"] for name in names]
        sockets = [self.seat(client, stack, lobby["id"], lobby["token"])]
        sockets += [self.seat(client, stack, lobby["id"], token) for token in tokens]
        if rules:
            sockets[0].send_json({"type": "settings", "settings": rules})
        for ws in sockets[1:]:
            ws.send_json({"type": "ready", "ready": True})
        self.until(sockets[0], "lobby", lambda m: m["startable"])
        sockets[0].send_json({"type": "start"})
        for ws in sockets:
            self.phase(ws, "play")
        return lobby, sockets

    def test_lobbies(self):
        guest = TestClient(main.app)
        self.assertEqual(guest.post("/api/slf/lobbies", json={}).status_code, 401)
        lobby = self.create(public=True)
        listed = guest.get("/api/slf/lobbies").json()["lobbies"]
        self.assertEqual([(l["id"], l["host"], l["count"], l["status"]) for l in listed], [(lobby["id"], "Spielleiter", 1, "open")])
        info = guest.get(f"/api/slf/lobbies/{lobby['id']}").json()
        self.assertEqual((info["status"], info["categories"][:2]), ("open", ["Stadt", "Land"]))
        self.join(lobby["id"], "Anna")
        self.assertEqual(TestClient(main.app).post(f"/api/slf/lobbies/{lobby['id']}/join", json={"name": "anna"}).status_code, 409)
        self.assertEqual(TestClient(main.app).post(f"/api/slf/lobbies/{lobby['id']}/join", json={"name": "!"}).status_code, 400)
        self.assertEqual(self.host.post(f"/api/slf/lobbies/{lobby['id']}/join", json={}).status_code, 409)
        for i in range(6):
            self.join(lobby["id"], f"Gast{i}")
        self.assertEqual(TestClient(main.app).post(f"/api/slf/lobbies/{lobby['id']}/join", json={"name": "Zuviel"}).status_code, 409)  # full (8)
        self.assertEqual(guest.get("/api/slf/lobbies").json()["lobbies"][0]["status"], "full")
        self.assertEqual(guest.get("/api/slf/lobbies/XXXXXX").status_code, 404)
        # a new lobby of the same host replaces the old one
        second = self.create()
        self.assertEqual(list(slfroutes.lobbies), [second["id"]])
        self.assertEqual(len(guest.get("/api/slf/templates").json()["templates"]), len(slfrules.TEMPLATES))
        self.assertIsNone(guest.get("/api/slf/me").json()["me"])
        self.assertEqual(self.host.get("/api/slf/me").json()["me"]["room"], {"id": second["id"], "started": False})

    def test_only_the_host_changes_the_rules_and_ready_starts_over(self):
        lobby = self.create()
        anna = self.join(lobby["id"], "Anna")
        with TestClient(main.app) as client, contextlib.ExitStack() as stack:
            host = self.seat(client, stack, lobby["id"], lobby["token"])
            a = self.seat(client, stack, lobby["id"], anna["token"])
            self.until(host, "lobby", lambda m: not m["startable"] and m["players"][1]["connected"])
            a.send_json({"type": "settings", "settings": {"approval": 50}})
            self.assertEqual(self.until(a, "error")["error"], "Das darfst du hier nicht.")
            self.assertEqual(self.room(lobby["id"]).settings.approval, 66)

            a.send_json({"type": "ready", "ready": True})
            self.until(host, "lobby", lambda m: m["startable"])
            host.send_json({"type": "settings", "settings": {"approval": 100, "rounds": 3}})
            view = self.until(a, "lobby", lambda m: m["settings"]["approval"] == 100)
            self.assertEqual((view["settings"]["rounds"], view["required"], view["startable"]), (3, 1, False))
            self.assertFalse(view["players"][1]["ready"])
            host.send_json({"type": "settings", "settings": {"approval": 7}})
            self.assertEqual(self.until(host, "error")["error"], "Diese Zustimmung gibt es nicht.")
            host.send_json({"type": "settings", "settings": {"categories": ["A", "a", "B"]}})
            self.assertIn("gibt es schon", self.until(host, "error")["error"])
            host.send_json({"type": "start"})
            self.assertEqual(self.until(host, "error")["error"], "Noch sind nicht alle bereit.")

    def test_one_player_cannot_start(self):
        lobby = self.create()
        with TestClient(main.app) as client, contextlib.ExitStack() as stack:
            host = self.seat(client, stack, lobby["id"], lobby["token"])
            self.until(host, "lobby")
            host.send_json({"type": "start"})
            self.assertEqual(self.until(host, "error")["error"], "Dafür braucht es mindestens zwei Spieler.")

    def test_an_own_list_starts_empty_and_blocks_the_start_until_it_is_full(self):
        lobby = self.create()
        anna = self.join(lobby["id"], "Anna")
        with TestClient(main.app) as client, contextlib.ExitStack() as stack:
            host = self.seat(client, stack, lobby["id"], lobby["token"])
            a = self.seat(client, stack, lobby["id"], anna["token"])
            a.send_json({"type": "ready", "ready": True})
            self.until(host, "lobby", lambda m: m["startable"])
            host.send_json({"type": "settings", "settings": {"categories": [], "template": None}})
            view = self.until(a, "lobby", lambda m: not m["settings"]["categories"])
            self.assertEqual((view["settings"]["template"], view["startable"]), (None, False))
            a.send_json({"type": "ready", "ready": True})
            self.until(host, "lobby", lambda m: m["players"][1]["ready"])
            host.send_json({"type": "start"})
            self.assertEqual(self.until(host, "error")["error"], "Es braucht 3 bis 12 Kategorien.")
            self.assertIsNone(self.room(lobby["id"]).game)
            host.send_json({"type": "settings", "settings": {"categories": ["Eins", "Zwei", "Drei"]}})
            self.until(a, "lobby", lambda m: len(m["settings"]["categories"]) == 3)
            a.send_json({"type": "ready", "ready": True})
            self.until(host, "lobby", lambda m: m["startable"])
            host.send_json({"type": "start"})
            self.assertEqual(self.phase(a, "play")["categories"], ["Eins", "Zwei", "Drei"])

    def test_settings_are_locked_once_the_game_runs(self):
        with TestClient(main.app) as client, contextlib.ExitStack() as stack:
            lobby, (host, a) = self.started(client, stack, "Anna")
            host.send_json({"type": "settings", "settings": {"approval": 50}})
            self.assertEqual(self.until(host, "error")["error"], "Das darfst du hier nicht.")
            self.assertEqual(self.room(lobby["id"]).game.settings.approval, 66)
            self.assertEqual(TestClient(main.app).post(f"/api/slf/lobbies/{lobby['id']}/join", json={"name": "Spät"}).status_code, 409)

    def test_a_whole_match_for_two_over_websockets(self):
        with TestClient(main.app) as client, contextlib.ExitStack() as stack:
            lobby, (host, a) = self.started(client, stack, "Anna", rounds=3, categories=["Stadt", "Tier", "Beruf"], template="mixed", approval=66)
            game = self.room(lobby["id"]).game
            self.assertEqual(game.settings.template, "mixed")
            for r in (1, 2, 3):
                letter = game.letter
                self.assertEqual(game.view(0, T0)["letter"], game.view(1, T0)["letter"])
                host.send_json({"type": "answers", "round": r, "answers": [f"{letter}erlin", "", ""]})
                a.send_json({"type": "stop", "round": r, "answers": [f"{letter}onn", f"{letter}ock", f"{letter}auer"]})
                state = self.until(host, "state", lambda m: m["game"]["stoppedBy"] == 1 and m["game"]["round"] == r and m["game"]["phase"] == "play")["game"]
                self.assertLessEqual(state["left"], STOP_GRACE_MS)
                game.deadline = 0  # the three seconds are over
                await_tick(client)
                voting = self.phase(host, "voting", r)
                self.assertEqual(voting["required"], 1)
                self.assertFalse(any(row["vote"] is not None for row in voting["ballot"]["answers"]))
                host.send_json({"type": "vote-rest", "round": r})
                self.until(host, "state", lambda m: m["game"].get("ballot", {}).get("cast") == 3 and m["game"]["round"] == r)
                host.send_json({"type": "vote", "round": r, "seat": 1, "cat": 1, "valid": False})
                self.until(host, "state", lambda m: any(row["vote"] is False for row in m["game"].get("ballot", {}).get("answers", [])) and m["game"]["round"] == r)
                host.send_json({"type": "vote-done", "round": r})
                a.send_json({"type": "vote", "round": r, "seat": 1, "cat": 0, "valid": True})  # one's own: refused
                self.assertEqual(self.until(a, "error")["error"], "Über deine eigenen Antworten stimmen die anderen ab.")
                a.send_json({"type": "vote-rest", "round": r})
                self.until(a, "state", lambda m: m["game"].get("ballot", {}).get("cast") == 1 and m["game"]["round"] == r)
                a.send_json({"type": "vote-done", "round": r})
                results = self.phase(a, "results", r)
                self.assertEqual(results["last"]["required"], 1)
                self.assertEqual(sorted(row["points"] for row in results["last"]["answers"] if row["seat"] == 1), [0, 10, 10])
                # a repeated "done" changes nothing
                host.send_json({"type": "vote-done", "round": r})
                self.until(host, "error")
                self.assertEqual(len(game.history), r)
                host.send_json({"type": "continue", "round": r})
                self.until(a, "state", lambda m: m["game"]["players"][0]["ready"] and m["game"]["round"] == r)
                host.send_json({"type": "continue", "round": r})  # twice: still one step
                a.send_json({"type": "continue", "round": r})
                if r < 3:
                    self.phase(a, "play", r + 1)
                    self.phase(host, "play", r + 1)
            final = self.phase(a, "end")
            self.assertEqual(game.round, 3)
            self.assertEqual([(row["name"], row["score"], row["place"]) for row in final["results"]], [("Anna", 60, 1), ("Spielleiter", 30, 2)])

            # the rematch: same room, same code, same rules, points gone
            a.send_json({"type": "rematch"})
            self.assertEqual(self.until(a, "error")["error"], "Das darf nur der Host.")
            host.send_json({"type": "rematch"})
            view = self.until(a, "lobby")
            self.assertEqual(view["id"], lobby["id"])
            self.assertEqual((view["settings"]["categories"], view["settings"]["template"], view["settings"]["rounds"]), (["Stadt", "Tier", "Beruf"], "mixed", 3))
            a.send_json({"type": "ready", "ready": True})
            self.until(host, "lobby", lambda m: m["startable"])
            host.send_json({"type": "start"})
            fresh = self.phase(a, "play")
            self.assertEqual((fresh["round"], fresh["players"][1]["score"], len(fresh["letters"])), (1, 0, 1))

    def test_a_refresh_keeps_the_seat_the_answers_and_the_score(self):
        with TestClient(main.app) as client, contextlib.ExitStack() as stack:
            lobby, (host, a) = self.started(client, stack, "Anna", rounds=3, stopRule="timer", categories=CATS)
            game = self.room(lobby["id"]).game
            anna = game.players[1]
            letter = game.letter
            a.send_json({"type": "answers", "round": 1, "answers": [f"{letter}x", "", ""]})
            self.drain(a)
            a.close()
            self.until(host, "state", lambda m: not m["game"]["players"][1]["connected"])
            self.assertIsNone(anna.socket)
            self.assertEqual(game.drafts[1][0], f"{letter}x")
            # back with the same seat: by its token (the HMAC only is kept, so a new one here)
            token = slfroutes.security.new_token()
            anna.token_hash = slfroutes.security.hash_secret(token)
            again = self.seat(client, stack, lobby["id"], token)
            view = self.until(again, "state")["game"]
            self.assertEqual((view["you"], view["round"], view["mine"]["answers"][0]), (1, 1, f"{letter}x"))
            game.history.append(slfgame.Round(1, letter, 2, 2, {}, {0: 10, 1: 5}))
            again.close()
            third = self.seat(client, stack, lobby["id"], token)
            view = self.until(third, "state")["game"]
            self.assertEqual([p["score"] for p in view["players"]], [10, 5])
            self.assertEqual(len(game.history), 1)

    def test_strangers_and_foreign_origins_get_no_seat(self):
        lobby = self.create()
        with TestClient(main.app) as client:
            with client.websocket_connect(f"/api/slf/ws/{lobby['id']}") as ws:
                ws.send_json({"token": "falsch"})
                self.assertEqual(ws.receive_json()["type"], "closed")
            with client.websocket_connect("/api/slf/ws/XXXXXX") as ws:
                ws.send_json({"token": lobby["token"]})
                self.assertEqual(ws.receive_json()["type"], "closed")
            with self.assertRaises(Exception):
                with client.websocket_connect(f"/api/slf/ws/{lobby['id']}", headers={"origin": "https://evil.example"}) as ws:
                    ws.receive_json()

    def test_a_vote_belongs_to_the_seat_of_its_socket(self):
        with TestClient(main.app) as client, contextlib.ExitStack() as stack:
            lobby, (host, a) = self.started(client, stack, "Anna", stopRule="timer", categories=CATS)
            game = self.room(lobby["id"]).game
            letter = game.letter
            host.send_json({"type": "answers", "round": 1, "answers": [f"{letter}x", "", ""]})
            self.drain(host)
            game.deadline = 0
            await_tick(client)
            self.phase(a, "voting")
            # a browser can't name another voter, a score or a result: they are ignored
            a.send_json({"type": "vote", "round": 1, "seat": 0, "cat": 0, "valid": True, "voter": 0, "score": 999, "points": 999})
            self.until(a, "state", lambda m: m["game"]["ballot"]["cast"] == 1)
            self.assertEqual(game.votes[(0, 0)], {1: True})
            self.assertEqual(game.score(1), 0)

    def test_a_browser_cannot_type_a_full_round_for_someone_else(self):
        """Fields of the wrong size are refused; the seat comes from the socket, never the message."""
        with TestClient(main.app) as client, contextlib.ExitStack() as stack:
            lobby, (host, a) = self.started(client, stack, "Anna", stopRule="timer", categories=CATS)
            game = self.room(lobby["id"]).game
            a.send_json({"type": "answers", "round": 1, "seat": 0, "answers": ["Ax", "", ""]})
            a.send_json({"type": "answers", "round": 1, "answers": ["nur eine"]})
            self.assertEqual(self.until(a, "error")["error"], "Ungültige Antworten.")
            self.assertEqual(list(game.drafts), [1])

    def test_the_host_removes_a_player_and_others_cannot(self):
        with TestClient(main.app) as client, contextlib.ExitStack() as stack:
            lobby, (host, a, b) = self.started(client, stack, "Anna", "Ben")
            a.send_json({"type": "remove", "seat": 2})
            self.assertEqual(self.until(a, "error")["error"], "Das darf nur der Host.")
            host.send_json({"type": "remove", "seat": 2})
            self.until(b, "kicked")
            view = self.until(a, "state", lambda m: m["game"]["players"][2]["out"] == "removed")["game"]
            self.assertEqual(view["phase"], "play")
            game = self.room(lobby["id"]).game
            self.assertIsNone(game.players[2].socket)

    def test_who_left_cannot_come_back_but_a_rematch_goes_on_without_them(self):
        with TestClient(main.app) as client, contextlib.ExitStack() as stack:
            lobby, (host, a, b) = self.started(client, stack, "Anna", "Ben")
            game = self.room(lobby["id"]).game
            ben = game.players[2]
            token = slfroutes.security.new_token()
            ben.token_hash = slfroutes.security.hash_secret(token)
            b.send_json({"type": "leave"})
            self.assertEqual(self.until(b, "closed")["gone"], True)
            with client.websocket_connect(f"/api/slf/ws/{lobby['id']}") as ws:
                ws.send_json({"token": token})
                self.assertEqual(ws.receive_json()["reason"], "Du bist nicht mehr dabei.")
            game._end(0, "rounds")
            host.send_json({"type": "rematch"})
            view = self.until(a, "lobby")
            self.assertEqual([p["name"] for p in view["players"]], ["Spielleiter", "Anna"])

    def test_housekeeping(self):
        lobby = self.create()
        rid = lobby["id"]
        room = self.room(rid)
        run = asyncio.run
        room.host.gone_ms = None
        run(slfroutes.sweep(room.last_ms + slfroutes.LOBBY_IDLE_MS - 1))
        self.assertIn(rid, slfroutes.lobbies)
        run(slfroutes.sweep(room.last_ms + slfroutes.LOBBY_IDLE_MS + 1))
        self.assertNotIn(rid, slfroutes.lobbies)

        lobby = self.create()
        room = self.room(lobby["id"])
        room.host.gone_ms = 0
        room.last_ms = slfroutes.SEAT_GRACE_MS + 1
        run(slfroutes.sweep(slfroutes.SEAT_GRACE_MS + 1))
        self.assertNotIn(room.id, slfroutes.lobbies)

        lobby = self.create()
        room = self.room(lobby["id"])
        room.game = Game(room.id, seated("Anna", "Ben"), room.settings, 0)
        room.last_ms = 0
        run(slfroutes.sweep(10 ** 10))
        self.assertIn(room.id, slfroutes.lobbies)  # a running game ends by its own clocks
        room.game._end(0, "rounds")
        run(slfroutes.sweep(slfroutes.KEEP_ENDED_MS + 1))
        self.assertNotIn(room.id, slfroutes.lobbies)


def await_tick(client) -> None:
    """Runs the ticker once on the client's event loop, as the real one does four times a second."""
    client.portal.call(slfroutes.tick)


if __name__ == "__main__":
    unittest.main()
