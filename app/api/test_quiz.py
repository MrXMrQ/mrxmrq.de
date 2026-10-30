"""Pixel-Quiz: board import, presets, game rules; the lobby API and WebSocket in QuizApiTest.

    cd app/api && .venv/bin/python -m unittest -v test_quiz
"""

import asyncio
import contextlib
import io
import json
import os
import secrets
import tempfile
import unittest
from unittest import mock
import zipfile

os.environ.setdefault("ACCOUNTS_PEPPER", secrets.token_hex(32))
os.environ.setdefault("ACCOUNTS_DB", os.path.join(tempfile.mkdtemp(), "test.db"))
os.environ.setdefault("COOKIE_SECURE", "0")
os.environ.setdefault("QUIZ_MEDIA_DIR", os.path.join(tempfile.mkdtemp(), "quiz-media"))
os.environ.setdefault("GAMES_PREPARE", "0")

import quizboard  # noqa: E402
import rooms  # noqa: E402
import quizgame  # noqa: E402
from errors import ApiError  # noqa: E402
from fastapi import WebSocketDisconnect  # noqa: E402
from quizgame import Game, Player  # noqa: E402

PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 40
JPEG = b"\xff\xd8\xff\xe0" + b"\x00" * 40


def category(name: str, n: int = 4, **extra) -> dict:
    return {"name": name, "questions": [{"type": "text", "text": f"{name} Frage {i}", "answer": f"A{i}", **extra} for i in range(1, n + 1)]}


def board(rounds: int = 2, cats: int = 6, n: int = 4) -> dict:
    return {"board_name": "Test", "rounds": [{"categories": [category(f"K{r}{c}", n) for c in range(cats)]} for r in range(rounds)]}


def zipped(files: dict[str, bytes]) -> bytes:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as z:
        for name, data in files.items():
            z.writestr(name, data)
    return buffer.getvalue()


class BoardTest(unittest.TestCase):
    def test_original_format(self):
        """The format of the Jeopardy-X-Quizduell repo: one round, 5 questions, ids and values."""
        data = {
            "board_name": "Das ultimative Quiz-Duell",
            "categories": [
                {"name": "Weltall", "questions": [{"id": f"q{i}", "value": 100 * i, "type": "text", "text": f"F{i}", "answer": f"A{i}"} for i in range(1, 6)]},
                {"name": "Essen", "questions": [{"id": f"q{i}", "value": 100 * i, "type": "text", "text": f"F{i}", "answer": f"A{i}"} for i in range(6, 11)]},
            ],
        }
        b, media = quizboard.parse(data)
        self.assertEqual(len(b["rounds"]), 1)
        self.assertEqual([q["value"] for q in b["rounds"][0]["categories"][0]["questions"]], [100, 200, 300, 400, 500])
        self.assertEqual(media, [])

    def test_rounds_and_default_values(self):
        b, _ = quizboard.parse(board())
        self.assertEqual(len(b["rounds"]), 2)
        self.assertEqual([q["value"] for q in b["rounds"][1]["categories"][0]["questions"]], [100, 200, 300, 400])

    def test_limits(self):
        for bad in (board(cats=1), board(cats=7), board(n=2), board(n=6), board(rounds=3),
                    {"board_name": "x", "rounds": []}, [], {"categories": "nope"}):
            with self.subTest(bad=str(bad)[:60]), self.assertRaises(ApiError):
                quizboard.parse(bad)
        long = board()
        long["rounds"][0]["categories"][0]["questions"][0]["text"] = "x" * 301
        with self.assertRaises(ApiError):
            quizboard.parse(long)
        no_answer = board()
        del no_answer["rounds"][0]["categories"][0]["questions"][0]["answer"]
        with self.assertRaises(ApiError):
            quizboard.parse(no_answer)

    def test_images_in_a_zip(self):
        data = board(rounds=1)
        q = data["rounds"][0]["categories"][0]["questions"]
        q[0].update(type="image", image_main="/images/example/bird.png")
        q[1].update(type="mix", image_main="lion.JPG", hints=["bird.png", "lion.jpg"])
        body = zipped({"quiz/board.json": json.dumps(data).encode(), "quiz/images/bird.png": PNG, "lion.jpg": JPEG,
                       "__MACOSX/._bird.png": b"junk", ".DS_Store": b"junk"})
        b, media = quizboard.read_upload(body, "application/zip")
        self.assertEqual(len(media), 2)  # each file once, however often it is used
        names = {m["name"] for m in media}
        first = b["rounds"][0]["categories"][0]["questions"]
        self.assertIn(first[0]["image"], names)
        self.assertEqual(first[1]["hints"][0], first[0]["image"])
        self.assertTrue(all(n.endswith((".png", ".jpg")) for n in names))
        self.assertNotIn("bird", json.dumps(b))  # original names are gone

    def test_bad_images(self):
        data = board(rounds=1)
        data["rounds"][0]["categories"][0]["questions"][0].update(type="image", image_main="x.png")
        with self.assertRaises(ApiError):  # missing
            quizboard.read_upload(json.dumps(data).encode(), "application/json")
        with self.assertRaises(ApiError):  # not an image
            quizboard.read_upload(zipped({"b.json": json.dumps(data).encode(), "x.png": b"<svg>evil</svg>"}), "application/zip")
        with self.assertRaises(ApiError):  # too big
            quizboard.read_upload(zipped({"b.json": json.dumps(data).encode(), "x.png": PNG + b"\x00" * quizboard.IMAGE_MAX}), "application/zip")

    def test_zip_bomb_and_broken_files(self):
        bomb = io.BytesIO()
        with zipfile.ZipFile(bomb, "w", zipfile.ZIP_DEFLATED) as z:
            z.writestr("b.json", json.dumps(board()))
            z.writestr("big.png", PNG + b"\x00" * (40 * 1024 * 1024))
        self.assertLess(len(bomb.getvalue()), 1024 * 1024)
        with self.assertRaises(ApiError) as err:
            quizboard.read_upload(bomb.getvalue(), "application/zip")
        self.assertEqual(err.exception.status, 413)
        for body in (b"PK\x03\x04broken", b"{not json", "ä".encode("latin-1")):
            with self.assertRaises(ApiError):
                quizboard.read_upload(body, "application/json")
        with self.assertRaises(ApiError):  # two boards
            quizboard.read_upload(zipped({"a.json": b"{}", "b.json": b"{}"}), "application/zip")

    def test_presets(self):
        presets = quizboard.presets()
        self.assertEqual(len(presets), 3)
        for p in presets:
            self.assertEqual([len(r) for r in p["rounds"]], [6, 6])
            self.assertTrue(all(c["questions"] == 4 for r in p["rounds"] for c in r))
            self.assertNotIn("answer", json.dumps(p))
        with self.assertRaises(ApiError):
            quizboard.preset("nope")

    def test_media_store(self):
        _, media = quizboard.parse({"board_name": "x", "categories": [
            {"name": "a", "questions": [{"type": "image", "text": "t", "answer": "a", "image_main": "a.png"}] * 3},
            category("b", 3)]}, {"a.png": PNG})
        quizboard.store("LOBBY1", media)
        path = quizboard.media_path("LOBBY1", media[0]["name"])
        self.assertTrue(path and os.path.isfile(path))
        self.assertIsNone(quizboard.media_path("LOBBY1", "../../etc/passwd"))
        self.assertIsNone(quizboard.media_path("../x", media[0]["name"]))
        quizboard.remove("LOBBY1")
        self.assertIsNone(quizboard.media_path("LOBBY1", media[0]["name"]))


class Clock:
    """A clock the tests move on by hand (Game.clock)."""

    def __init__(self):
        self.now = 1000.0

    def __call__(self) -> float:
        return self.now


def game(players: int = 3, rounds: int = 2, clock=None) -> Game:
    b, _ = quizboard.parse(board(rounds=rounds))
    g = Game(b, clock or Clock())
    for i in range(players):
        g.add(Player(f"p{i}", f"Spieler{i}", guest=True, connected=True))
    return g


class GameTest(unittest.TestCase):
    def play(self, g: Game, c: int, q: int, buzzer: str, correct: bool = True):
        """One question: the picker answers it, or passes it on and `buzzer` buzzes first."""
        g.pick(c, q)
        g.reveal()
        if g.question.answering != buzzer:
            if g.question.mode == "picker":
                g.release()
            self.assertTrue(g.buzz(buzzer))
        return g.judge(correct)

    def test_picking_goes_round_clockwise(self):
        g = game()
        with self.assertRaises(ApiError):
            g.pick(0, 0)  # not started
        g.start()
        turns = []
        for i in range(4):
            turns.append(g.view(False, str)["turn"])
            self.play(g, i, 0, "p1")
        self.assertEqual(turns, ["p0", "p1", "p2", "p0"])
        with self.assertRaises(ApiError):
            g.pick(0, 0)  # played already

    def test_blur_and_buzzer_order(self):
        g = game()
        g.start()
        g.pick(2, 3)
        view = g.view(False, str)["question"]
        self.assertIsNone(view["text"])  # players only see it blurred
        self.assertIsNone(view["answer"])
        self.assertEqual(g.view(True, str)["question"]["answer"], "A4")
        with self.assertRaises(ApiError):
            g.release()  # reveal first
        self.assertFalse(g.buzz("p0"))  # too early
        g.reveal()
        self.assertEqual(g.view(False, str)["question"]["text"], "K02 Frage 4")
        g.release()  # p0 picked and passes it on
        self.assertTrue(g.buzz("p2"))
        self.assertFalse(g.buzz("p0"))  # only the first one counts
        self.assertEqual(g.view(False, str)["question"]["answering"], "p2")

    def test_wrong_answer_costs_half_and_reopens(self):
        g = game()
        g.start()
        result = self.play(g, 0, 3, "p0", correct=False)  # 400
        self.assertEqual(result, {"result": "wrong", "player": "p0", "delta": -200})
        self.assertEqual(g.player("p0").score, -200)
        q = g.view(False, str)["question"]
        self.assertTrue(q["armed"])
        self.assertEqual(q["locked"], ["p0"])
        self.assertFalse(g.buzz("p0"))  # locked out
        self.assertTrue(g.buzz("p1"))
        self.assertEqual(g.judge(True)["delta"], 400)
        self.assertEqual(g.player("p1").score, 400)
        self.assertEqual(g.phase, "board")

    def test_everyone_wrong_or_closed_gives_nothing(self):
        g = game(players=2)
        g.start()
        self.play(g, 0, 0, "p0", correct=False)
        self.assertTrue(g.buzz("p1"))
        g.judge(False)
        # nobody left to buzz: the question stays open for the solution until the host moves on
        q = g.view(False, str)["question"]
        self.assertFalse(q["armed"])
        self.assertEqual(q["locked"], ["p0", "p1"])
        self.assertFalse(g.buzz("p0"))
        g.close()
        self.assertEqual([p.score for p in g.players], [-50, -50])
        g.pick(1, 0)
        g.close()
        self.assertEqual([p.score for p in g.players], [-50, -50])
        self.assertEqual(g.phase, "board")

    def test_rounds_double_and_end(self):
        g = game(players=2)
        g.start()
        for c in range(6):
            for q in range(4):
                self.play(g, c, q, "p0")
        self.assertEqual(g.phase, "round-end")
        self.assertEqual(g.player("p0").score, 6 * 1000)
        g.next_round()
        self.assertEqual((g.phase, g.multiplier()), ("board", 2))
        self.assertEqual([q["value"] for q in g.view(False, str)["board"]["categories"][0]["questions"]], [200, 400, 600, 800])
        self.play(g, 0, 3, "p1")
        self.assertEqual(g.player("p1").score, 800)
        g.end()
        self.assertEqual(g.phase, "end")

    def test_hints_and_images_stay_hidden(self):
        data = board(rounds=1)
        data["rounds"][0]["categories"][0]["questions"][0].update(type="mix", image_main="m.png", hints=["a.png", "b.png"])
        b, _ = quizboard.parse(data, {"m.png": PNG, "a.png": PNG, "b.png": PNG})
        g = Game(b)
        g.add(Player("p0", "A", guest=True))
        g.start()
        g.pick(0, 0)
        url = lambda name: f"/media/{name}"  # noqa: E731
        self.assertIsNone(g.view(False, url)["question"]["image"])
        self.assertEqual(g.view(False, url)["question"]["hints"], [])
        self.assertEqual(len(g.view(True, url)["question"]["hints"]), 2)
        with self.assertRaises(ApiError):
            g.hint()  # not revealed yet
        g.reveal()
        self.assertTrue(g.view(False, url)["question"]["image"].startswith("/media/"))
        g.hint()
        self.assertEqual(len(g.view(False, url)["question"]["hints"]), 1)
        g.hint()
        with self.assertRaises(ApiError):
            g.hint()

    def test_leaving_players(self):
        g = game()
        g.start()
        self.play(g, 0, 0, "p0")  # p1 picks next
        g.remove("p0")
        self.assertEqual(g.view(False, str)["turn"], "p1")
        g.pick(1, 0)
        g.reveal()
        g.release()
        g.buzz("p2")
        g.remove("p2")  # leaves while answering: the buzzer is free again
        q = g.view(False, str)["question"]
        self.assertIsNone(q["answering"])
        self.assertTrue(q["armed"])

    # ---------- who may answer ----------

    def test_the_picker_answers_first(self):
        g = game()
        g.start()
        g.pick(0, 1)  # p0 picks
        self.assertEqual(g.view(False, str)["question"]["picker"], "p0")
        g.reveal()
        q = g.view(False, str)["question"]
        self.assertEqual((q["mode"], q["answering"], q["armed"]), ("picker", "p0", False))
        self.assertFalse(g.buzz("p1"))  # only p0 may answer
        self.assertFalse(g.buzz("p0"))  # already answering, no second buzz needed
        self.assertEqual(g.judge(True), {"result": "correct", "player": "p0", "delta": 200})
        self.assertEqual(g.view(False, str)["turn"], "p1")

    def test_the_picker_passes_it_on(self):
        g = game()
        g.start()
        g.pick(0, 0)
        g.reveal()
        g.release()
        q = g.view(False, str)["question"]
        self.assertEqual((q["mode"], q["answering"], q["armed"]), ("open", None, True))
        with self.assertRaises(ApiError):
            g.release()  # free already
        self.assertTrue(g.buzz("p2"))
        self.assertFalse(g.buzz("p1"))

    def test_a_wrong_picker_opens_the_buzzer(self):
        g = game()
        g.start()
        g.pick(0, 0)
        g.reveal()
        g.judge(False)
        q = g.view(False, str)["question"]
        self.assertEqual((q["mode"], q["armed"], q["locked"]), ("open", True, ["p0"]))
        self.assertFalse(g.buzz("p0"))
        self.assertTrue(g.buzz("p1"))

    def test_open_mode_buzzer_right_after_the_reveal(self):
        g = game()
        g.start()
        g.pick(0, 0)
        g.set_mode("open")
        self.assertFalse(g.buzz("p1"))  # still blurred
        g.reveal()
        self.assertTrue(g.view(False, str)["question"]["armed"])  # no extra step
        self.assertTrue(g.buzz("p1"))
        g.judge(True)
        g.pick(1, 0)
        self.assertEqual(g.view(False, str)["question"]["mode"], "open")  # kept for the next question
        g.reveal()
        with self.assertRaises(ApiError):
            g.set_mode("picker")  # revealed already
        with self.assertRaises(ApiError):
            g.set_mode("chaos")
        self.assertFalse(g.reveal())  # a second click changes nothing

    def test_the_picker_is_offline(self):
        g = game()
        g.start()
        g.player("p0").connected = False
        g.pick(0, 0)
        g.reveal()  # not there: the buzzer is free for all at once
        self.assertEqual(g.view(False, str)["question"]["mode"], "open")
        self.assertTrue(g.buzz("p1"))
        self.assertFalse(g.disconnected("p1"))  # who buzzed keeps answering, the host judges
        self.assertEqual(g.question.answering, "p1")

    def test_the_picker_drops_while_answering(self):
        g = game()
        g.start()
        g.pick(0, 0)
        g.reveal()
        self.assertFalse(g.disconnected("p1"))
        self.assertTrue(g.disconnected("p0"))
        q = g.view(False, str)["question"]
        self.assertEqual((q["mode"], q["answering"], q["armed"]), ("open", None, True))
        self.assertFalse(g.disconnected("p0"))  # only once

    def test_simultaneous_buzzes_and_a_finished_question(self):
        g = game()
        g.start()
        g.pick(0, 0)
        g.set_mode("open")
        g.reveal()
        results = [g.buzz(p) for p in ("p2", "p1", "p0")]
        self.assertEqual(results, [True, False, False])  # the first to arrive answers
        g.judge(True)
        self.assertIsNone(g.question)
        self.assertFalse(g.buzz("p1"))  # done: nobody answers any more
        for late in (g.release, g.solve, g.reveal, lambda: g.judge(True), lambda: g.countdown("pause", 1)):
            with self.assertRaises(ApiError):
                late()

    # ---------- the solution ----------

    def test_showing_the_solution(self):
        data = board(rounds=1)
        data["rounds"][0]["categories"][0]["questions"][0].update(type="mix", image_main="m.png", hints=["a.png", "b.png"])
        b, _ = quizboard.parse(data, {"m.png": PNG, "a.png": PNG, "b.png": PNG})
        g = Game(b, Clock())
        for i in range(2):
            g.add(Player(f"p{i}", f"S{i}", guest=True, connected=True))
        g.start()
        g.pick(0, 0)
        with self.assertRaises(ApiError):
            g.solve()  # still blurred
        g.reveal()
        g.judge(False)
        self.assertTrue(g.buzz("p1"))
        self.assertIsNone(g.view(False, str)["question"]["answer"])
        # the host closes the question while S1 answers: S1 stops (no points), the buzzer goes off
        self.assertTrue(g.solve())
        q = g.view(False, str)["question"]
        self.assertEqual((q["answer"], q["solved"], q["armed"], q["answering"], q["timer"]), ("A1", True, False, None, None))
        with self.assertRaises(ApiError):
            g.judge(True)  # nobody to judge any more
        self.assertEqual(len(q["hints"]), 2)  # everything is out now
        self.assertFalse(g.buzz("p1"))
        self.assertFalse(g.solve())  # a second click changes nothing
        with self.assertRaises(ApiError):
            g.release()
        with self.assertRaises(ApiError):
            g.countdown("start", g.timers)  # nobody answers: no countdown
        g.close()
        self.assertEqual([p.score for p in g.players], [-50, 0])  # showing it gives no points

    # ---------- the countdown ----------

    def timer(self, g: Game) -> dict | None:
        return g.view(True, str)["question"]["timer"]

    def assert_untouched(self, g: Game, answering: str | None, mode: str, armed: bool) -> None:
        """Only the clock moved: who answers, the buzzer, the points and the turn are as before."""
        q = g.view(True, str)["question"]
        self.assertEqual((q["answering"], q["mode"], q["armed"], q["locked"], q["solved"]), (answering, mode, armed, [], False))
        self.assertEqual(([p.score for p in g.players], g.phase, g.turn), ([0] * len(g.players), "question", 0))

    def test_the_lobby_chooses_the_times(self):
        self.assertEqual(game().times, {"answer": 30, "buzzer": 10})  # nothing chosen: the defaults
        self.assertEqual(quizgame.check_times(120, 15), {"answer": 120, "buzzer": 15})
        for answer, buzzer in ((15, 10), (30, 60), ("30", 10), (30.0, 10), (True, 10), (None, 10), (30, None)):
            with self.subTest(answer=answer, buzzer=buzzer), self.assertRaises(ApiError):
                quizgame.check_times(answer, buzzer)
        b, _ = quizboard.parse(board(rounds=1))
        g = Game(b, Clock(), times={"answer": 60, "buzzer": 5})
        g.add(Player("p0", "S0", guest=True, connected=True))
        self.assertEqual(g.view(False, str)["times"], {"answer": 60, "buzzer": 5})
        g.start()
        g.pick(0, 0)
        g.reveal()
        self.assertEqual(self.timer(g)["seconds"], 60)
        g.end()
        g.again()
        self.assertEqual(g.times, {"answer": 60, "buzzer": 5})  # the same lobby: the same times

    def test_the_picker_s_countdown_starts_on_the_reveal(self):
        clock = Clock()
        g = game(clock=clock)
        g.start()
        g.pick(0, 0)
        self.assertIsNone(self.timer(g))  # picking alone starts nothing
        clock.now += 50
        g.reveal()
        t = self.timer(g)
        self.assertEqual((t["kind"], t["player"], t["seconds"], t["status"], t["remaining"]), ("answer", "p0", 30, "running", 30000))
        self.assertEqual(g.view(False, str)["question"]["timer"], t)  # the players see the same
        self.assertFalse(g.reveal())  # a second click: still the one countdown
        self.assertEqual(self.timer(g)["id"], t["id"])
        self.assertEqual(g.timers, 1)

    def test_pause_resume_reset_and_cancel(self):
        clock = Clock()
        g = game(clock=clock)
        g.start()
        g.pick(0, 0)
        g.reveal()
        tid = self.timer(g)["id"]
        state = lambda: (self.timer(g)["status"], self.timer(g)["remaining"])  # noqa: E731
        clock.now += 10
        self.assertTrue(g.countdown("pause", tid))
        self.assertEqual(state(), ("paused", 20000))
        clock.now += 100
        self.assertEqual(state(), ("paused", 20000))  # paused: the time stands still
        self.assertFalse(g.countdown("pause", tid))  # a second click changes nothing
        self.assertTrue(g.countdown("start", tid))  # resume: from where it stopped
        self.assertFalse(g.countdown("start", tid))  # no second start
        clock.now += 5
        self.assertEqual(state(), ("running", 15000))
        self.assertTrue(g.countdown("reset", tid))  # running: starts again from the full time
        self.assertEqual(state(), ("running", 30000))
        clock.now += 3
        g.countdown("pause", tid)
        self.assertTrue(g.countdown("reset", tid))  # paused: the full time, still paused
        self.assertEqual(state(), ("paused", 30000))
        self.assertFalse(g.countdown("reset", tid))
        self.assertTrue(g.countdown("cancel", tid))
        self.assertEqual(state(), ("cancelled", 0))
        self.assertFalse(g.countdown("cancel", tid))
        self.assert_untouched(g, "p0", "picker", False)  # cancelled: the answer is still open
        self.assertTrue(g.countdown("start", tid))  # started again by hand: the full time
        self.assertEqual(state(), ("running", 30000))
        self.assertTrue(g.countdown("cancel", tid))
        self.assertTrue(g.countdown("reset", tid))  # cancelled, then reset: ready, not running
        self.assertEqual(state(), ("ready", 30000))
        clock.now += 50
        self.assertEqual(state(), ("ready", 30000))
        for op, timer in (("stop", tid), ("start", tid + 1), ("start", str(tid)), ("start", None), ("start", True)):
            with self.subTest(op=op, timer=timer), self.assertRaises(ApiError):
                g.countdown(op, timer)
        self.assertEqual(state(), ("ready", 30000))
        g.judge(True)
        self.assertEqual(g.player("p0").score, 100)  # judging works as always

    def test_running_out_changes_nothing_for_the_picker(self):
        clock = Clock()
        g = game(clock=clock)
        g.start()
        g.pick(0, 0)
        g.reveal()
        tid = self.timer(g)["id"]
        clock.now += 29
        self.assertFalse(g.expire())  # not yet
        clock.now += 1
        self.assertEqual(self.timer(g)["status"], "expired")  # the state says so before the timer task ran
        self.assertTrue(g.expire())
        self.assertFalse(g.expire())  # only once
        self.assertEqual((self.timer(g)["status"], self.timer(g)["remaining"]), ("expired", 0))
        self.assert_untouched(g, "p0", "picker", False)  # Anna may still answer, nobody may buzz
        self.assertFalse(g.buzz("p1"))
        self.assertFalse(g.countdown("pause", tid))
        with self.assertRaises(ApiError):
            g.countdown("start", tid)  # reset first
        self.assertTrue(g.countdown("reset", tid))
        self.assertEqual((self.timer(g)["status"], self.timer(g)["remaining"]), ("ready", 30000))
        self.assertTrue(g.countdown("start", tid))
        self.assertEqual(self.timer(g)["status"], "running")
        clock.now += 30
        g.expire()
        self.assertEqual(g.judge(False)["delta"], -50)  # the host still judges

    def test_running_out_changes_nothing_after_a_buzz(self):
        clock = Clock()
        g = game(clock=clock)
        g.start()
        g.pick(0, 0)
        g.set_mode("open")
        g.reveal()
        self.assertIsNone(self.timer(g))  # the buzzer is open: no countdown yet
        clock.now += 100
        self.assertFalse(g.expire())
        self.assertIsNone(self.timer(g))  # nobody buzzed: none runs
        self.assertTrue(g.buzz("p1"))
        t = self.timer(g)
        self.assertEqual((t["kind"], t["player"], t["seconds"], t["status"], t["remaining"]), ("buzzer", "p1", 10, "running", 10000))
        clock.now += 10
        self.assertTrue(g.expire())
        q = g.view(True, str)["question"]
        self.assertEqual((q["answering"], q["armed"], q["locked"], q["mode"]), ("p1", False, [], "open"))
        self.assertFalse(g.buzz("p2"))  # the buzzer doesn't open again by itself
        self.assertEqual([p.score for p in g.players], [0, 0, 0])
        self.assertTrue(g.countdown("reset", t["id"]))  # the buzzer's time, not the picker's
        self.assertEqual(self.timer(g)["remaining"], 10000)

    def test_one_countdown_per_buzz(self):
        clock = Clock()
        g = game(clock=clock)
        g.start()
        g.pick(0, 0)
        g.set_mode("open")
        g.reveal()
        self.assertEqual([g.buzz(p) for p in ("p2", "p1", "p0", "p2")], [True, False, False, False])
        first = self.timer(g)
        self.assertEqual((first["player"], g.timers), ("p2", 1))  # one countdown, for the first
        clock.now += 4
        g.judge(False)
        self.assertIsNone(self.timer(g))  # wrong: the buzzer is open again, without a countdown
        self.assertTrue(g.buzz("p0"))
        second = self.timer(g)
        self.assertEqual((second["player"], second["id"], second["remaining"]), ("p0", first["id"] + 1, 10000))
        with self.assertRaises(ApiError):
            g.countdown("cancel", first["id"])  # meant for the old one: changes nothing
        self.assertEqual(self.timer(g)["status"], "running")

    def test_the_countdown_goes_with_the_right_to_answer(self):
        clock = Clock()
        g = game(clock=clock)
        g.start()
        g.pick(0, 0)
        g.reveal()
        g.release()  # the picker passes it on: the buzzer for all, no countdown
        self.assertIsNone(self.timer(g))
        self.assertTrue(g.buzz("p1"))
        g.remove("p1")  # the one answering leaves
        self.assertIsNone(self.timer(g))
        g.close()
        g.pick(0, 1)  # Spieler2 picks (p1 left)
        g.reveal()
        self.assertTrue(g.disconnected("p2"))  # the picker drops: their countdown goes too
        self.assertIsNone(self.timer(g))
        self.assertTrue(g.buzz("p0"))
        old = self.timer(g)["id"]
        g.close()  # the question ends: its countdown with it
        clock.now += 60
        self.assertFalse(g.expire())
        g.pick(0, 2)
        g.reveal()
        with self.assertRaises(ApiError):
            g.countdown("pause", old)  # a click from the last question
        self.assertEqual(self.timer(g)["status"], "running")
        g.end()
        self.assertFalse(g.expire())

    def test_judging_the_player_the_host_meant(self):
        g = game()
        g.start()
        g.pick(0, 0)
        g.reveal()
        g.judge(False, "p0")
        self.assertTrue(g.buzz("p1"))
        with self.assertRaises(ApiError):
            g.judge(False, "p0")  # a second click on "Falsch" after Ben buzzed
        self.assertEqual((g.question.answering, g.player("p1").score), ("p1", 0))
        self.assertEqual(g.judge(True, "p1")["delta"], 100)

    # ---------- results ----------

    def scores(self, g: Game, points: dict[str, int]) -> None:
        for pid, value in points.items():
            g.player(pid).score = value
            g.player(pid).by_round[g.round] = value

    def test_ranking_with_ties(self):
        g = game(players=5)
        g.start()
        self.scores(g, {"p0": 300, "p1": 500, "p2": 500, "p3": -100, "p4": 300})
        g.end()
        places = [(r["name"], r["place"], r["tied"]) for r in g.view(False, str)["results"]]
        self.assertEqual(places, [
            ("Spieler1", 1, True), ("Spieler2", 1, True),  # same points, same place, by name
            ("Spieler0", 3, True), ("Spieler4", 3, True),  # no second place is made up
            ("Spieler3", 5, False),
        ])

    def test_fewer_than_three_players(self):
        g = game(players=2)
        g.start()
        self.play(g, 0, 0, "p1")  # p0 passes on, p1 gets it
        g.end()
        results = g.view(False, str)["results"]
        self.assertEqual([(r["id"], r["place"], r["score"]) for r in results], [("p1", 1, 100), ("p0", 2, 0)])
        g = game(players=1)
        g.start()
        g.end()
        self.assertEqual([r["place"] for r in g.view(False, str)["results"]], [1])

    def test_results_per_round_are_fixed_once(self):
        g = game(players=3)
        g.start()
        for c in range(6):
            for q in range(4):
                self.play(g, c, q, "p1" if c < 3 else "p2")
        g.next_round()
        self.play(g, 0, 3, "p0")  # 800 in round 2
        self.play(g, 1, 0, "p0", correct=False)  # p1 picks, passes on, p0 wrong: -100
        g.end()
        results = g.view(False, str)["results"]
        rows = [(r["name"], r["place"], r["score"], r["rounds"]) for r in results]
        self.assertEqual(rows, [("Spieler1", 1, 3000, [3000, 0]), ("Spieler2", 1, 3000, [3000, 0]), ("Spieler0", 3, 700, [0, 700])])
        # whoever leaves now, the results stay
        g.remove("p1")
        self.assertEqual(g.view(False, str)["results"], results)
        with self.assertRaises(ApiError):
            g.end()  # ending twice doesn't count twice
        with self.assertRaises(ApiError):
            g.next_round()

    def test_results_only_at_the_end(self):
        g = game()
        g.start()
        self.assertIsNone(g.view(False, str)["results"])
        for c in range(6):
            for q in range(4):
                self.play(g, c, q, "p0")
        self.assertEqual(g.phase, "round-end")
        self.assertIsNone(g.view(False, str)["results"])  # only an interim ranking
        self.assertEqual(g.view(False, str)["players"][0]["rounds"], [6000])
        g.next_round()
        self.assertEqual(g.phase, "board")
        self.assertIsNone(g.view(False, str)["results"])

    def test_playing_again(self):
        g = game()
        with self.assertRaises(ApiError):
            g.again()  # only after the end
        g.start()
        self.play(g, 0, 0, "p0")
        g.end()
        g.again()
        view = g.view(False, str)
        self.assertEqual((view["phase"], view["results"], view["round"]), ("lobby", None, 0))
        self.assertEqual([(p["score"], p["rounds"]) for p in view["players"]], [(0, [0])] * 3)
        g.start()
        self.assertFalse(g.view(False, str)["board"]["categories"][0]["questions"][0]["used"])
        g.pick(0, 0)  # played before, free again


from fastapi.testclient import TestClient  # noqa: E402

import db  # noqa: E402
import main  # noqa: E402
import quizroutes  # noqa: E402

PASSWORD = "gutesPasswort9"


def receive(ws, kind: str, until=lambda msg: True, limit: int = 40) -> dict:
    """The next message of a type (that fits `until`), skipping the others."""
    for _ in range(limit):
        msg = ws.receive_json()
        if msg["type"] == kind and until(msg):
            return msg
    raise AssertionError(f"no {kind} message")


class QuizApiTest(unittest.TestCase):
    def setUp(self):
        # `with TestClient(app)` (one event loop for several WebSockets) runs the app's shutdown,
        # which would close the database for every later test
        self.enterContext(mock.patch.object(db, "close"))
        for limiter in [*main.limits.values(), *quizroutes.limits.values()]:
            limiter._hits.clear()
        quizroutes.lobbies.clear()
        self.host = TestClient(main.app)
        res = self.host.post("/api/register", json={"name": "Quizmaster", "password": PASSWORD, "adult": True})
        self.assertEqual(res.status_code, 201)

    def tearDown(self):
        for user in db.list_users():
            db.delete_user(user["id"])

    def create(self, client=None, **body) -> dict:
        res = (client or self.host).post("/api/quiz/lobbies", json={"name": "Quizabend", "preset": "allgemeinwissen", "maxPlayers": 3, **body})
        self.assertEqual(res.status_code, 200, res.text)
        return res.json()

    def join(self, lobby: str, name: str, password: str | None = None):
        return TestClient(main.app).post(f"/api/quiz/lobbies/{lobby}/join", json={"name": name, "password": password})

    def test_lobbies(self):
        guest = TestClient(main.app)
        self.assertEqual(guest.post("/api/quiz/lobbies", json={"name": "x", "preset": "allgemeinwissen"}).status_code, 401)
        self.assertEqual(len(guest.get("/api/quiz/presets").json()["presets"]), 3)
        lobby = self.create(password="geheim")
        listed = guest.get("/api/quiz/lobbies").json()["lobbies"]
        self.assertEqual([(l["id"], l["locked"], l["players"], l["status"]) for l in listed], [(lobby["id"], True, 0, "waiting")])
        self.assertNotIn("geheim", json.dumps(listed))
        self.assertEqual(self.join(lobby["id"], "Anna", "falsch").status_code, 403)
        self.assertEqual(self.join(lobby["id"], "Anna", "geheim").status_code, 200)
        self.assertEqual(self.join(lobby["id"], "anna", "geheim").status_code, 409)  # name taken
        self.assertEqual(self.join(lobby["id"], "!", "geheim").status_code, 400)
        self.assertEqual(self.join(lobby["id"], "Ben", "geheim").status_code, 200)
        self.assertEqual(self.join(lobby["id"], "Cleo", "geheim").status_code, 200)
        self.assertEqual(self.join(lobby["id"], "Dora", "geheim").status_code, 409)  # full (3)
        self.assertEqual(self.host.post(f"/api/quiz/lobbies/{lobby['id']}/join", json={"password": "geheim"}).status_code, 409)
        # a new lobby of the same host replaces the old one
        second = self.create()
        self.assertEqual([l["id"] for l in guest.get("/api/quiz/lobbies").json()["lobbies"]], [second["id"]])

    def test_board_upload(self):
        lobby = self.create()
        url = f"/api/quiz/lobbies/{lobby['id']}/board"
        data = board(rounds=1)
        data["rounds"][0]["categories"][0]["questions"][0].update(type="image", image_main="bild.png")
        body = zipped({"board.json": json.dumps(data).encode(), "bild.png": PNG})
        self.assertEqual(TestClient(main.app).post(url, content=body).status_code, 403)  # not the host
        res = self.host.post(url, content=body, headers={"x-quiz-token": lobby["token"], "content-type": "application/zip"})
        self.assertEqual(res.status_code, 200, res.text)
        self.assertEqual(res.json()["board"]["images"], 1)
        name = quizroutes.lobbies[lobby["id"]].game.board["rounds"][0]["categories"][0]["questions"][0]["image"]
        image = TestClient(main.app).get(f"/api/quiz/media/{lobby['id']}/{name}")
        self.assertEqual((image.status_code, image.headers["content-type"]), (200, "image/png"))
        res = self.host.post(url + "?preset=welt-wissen", headers={"x-quiz-token": lobby["token"]})
        self.assertEqual(res.json()["board"]["name"], "Welt & Wissen")
        self.assertEqual(TestClient(main.app).get(f"/api/quiz/media/{lobby['id']}/{name}").status_code, 404)

    def test_a_game_over_websockets(self):
        lobby = self.create()
        anna = self.join(lobby["id"], "Anna").json()
        ben = self.join(lobby["id"], "Ben").json()
        with TestClient(main.app) as client:
            ws_url = f"/api/quiz/ws/{lobby['id']}"
            with client.websocket_connect(ws_url) as host, client.websocket_connect(ws_url) as a, client.websocket_connect(ws_url) as b:
                host.send_json({"token": lobby["token"]})
                self.assertEqual(receive(host, "state")["role"], "host")
                a.send_json({"token": anna["token"]})
                b.send_json({"token": ben["token"]})
                state = receive(b, "state")
                self.assertEqual(state["role"], "player")

                a.send_json({"type": "action", "action": "start"})
                self.assertEqual(receive(a, "error")["error"], "Das darfst du hier nicht.")  # players can't steer
                host.send_json({"type": "action", "action": "start"})
                receive(a, "state", lambda m: m["game"]["phase"] == "board")
                host.send_json({"type": "action", "action": "pick", "cat": 0, "q": 3})
                seen = receive(a, "state", lambda m: m["game"]["question"])["game"]["question"]
                self.assertIsNone(seen["text"])  # blurred: not even sent
                self.assertIsNone(seen["answer"])
                self.assertIsNotNone(receive(host, "state", lambda m: m["game"]["question"])["game"]["question"]["answer"])
                host.send_json({"type": "action", "action": "reveal"})
                host.send_json({"type": "action", "action": "release"})
                for ws in (a, b):
                    receive(ws, "state", lambda m: (m["game"]["question"] or {}).get("armed"))
                a.send_json({"type": "buzz"})
                b.send_json({"type": "buzz"})
                self.assertEqual(receive(host, "event", lambda m: m["event"] == "buzz")["player"], anna["id"])
                host.send_json({"type": "action", "action": "judge", "correct": False})
                event = receive(host, "event", lambda m: m["event"] == "judge")
                self.assertEqual((event["result"], event["delta"]), ("wrong", -200))
                b.send_json({"type": "buzz"})
                receive(host, "event", lambda m: m["event"] == "buzz" and m["player"] == ben["id"])
                host.send_json({"type": "action", "action": "judge", "correct": True})
                final = receive(b, "state", lambda m: m["game"]["phase"] == "board" and m["game"]["players"][1]["score"])
                scores = {p["name"]: p["score"] for p in final["game"]["players"]}
                self.assertEqual(scores, {"Anna": -200, "Ben": 400})
                self.assertEqual(final["game"]["turn"], ben["id"])  # Anna picked, Ben is next

                # camera handshake: nothing passes until both sides agreed (it shows their IP addresses)
                def nothing_relayed():
                    a.send_json({"type": "ping"})
                    receive(a, "pong")
                    host.send_json({"type": "ping"})
                    while (msg := host.receive_json())["type"] != "pong":
                        self.assertNotEqual(msg["type"], "signal")

                a.send_json({"type": "signal", "to": "host", "data": {"sdp": "x"}})
                nothing_relayed()
                a.send_json({"type": "camera", "on": True})
                receive(host, "state", lambda m: m["game"]["players"][0]["watching"])
                a.send_json({"type": "signal", "to": "host", "data": {"sdp": "x"}})
                nothing_relayed()

                host.send_json({"type": "watch", "on": True})
                state = receive(a, "state", lambda m: m["lobby"]["hostSeat"]["watching"])
                self.assertFalse(state["lobby"]["hostSeat"]["camera"])
                a.send_json({"type": "signal", "to": "host", "data": {"sdp": "x"}})
                relayed = receive(host, "signal")  # to exactly the addressed seat
                self.assertEqual((relayed["from"], relayed["data"]), (anna["id"], {"sdp": "x"}))

                host.send_json({"type": "watch", "on": False})
                receive(a, "state", lambda m: not m["lobby"]["hostSeat"]["watching"])
                a.send_json({"type": "signal", "to": "host", "data": {"sdp": "x"}})
                nothing_relayed()

    def seats(self, client, stack, lobby: dict, *players: dict) -> list:
        """Host and players connected (each past its first state)."""
        out = []
        for token in (lobby["token"], *(p["token"] for p in players)):
            ws = stack.enter_context(client.websocket_connect(f"/api/quiz/ws/{lobby['id']}"))
            ws.send_json({"token": token})
            receive(ws, "state")
            out.append(ws)
        return out

    def act(self, ws, action: str, **extra) -> None:
        ws.send_json({"type": "action", "action": action, **extra})

    def drain(self, ws) -> list[dict]:
        """Everything on its way to this socket so far (up to the answer to a ping)."""
        ws.send_json({"type": "ping"})
        out = []
        while (msg := ws.receive_json())["type"] != "pong":
            out.append(msg)
        return out

    def test_moderator_controls_over_websockets(self):
        lobby = self.create()
        anna = self.join(lobby["id"], "Anna").json()
        ben = self.join(lobby["id"], "Ben").json()
        with TestClient(main.app) as client, contextlib.ExitStack() as stack:
            host, a, b = self.seats(client, stack, lobby, anna, ben)
            # the jingle only plays: the game doesn't start
            self.act(host, "jingle")
            for ws in (host, a, b):
                self.assertEqual(receive(ws, "event")["event"], "jingle")
            self.act(host, "jingle")
            self.assertEqual(receive(host, "error")["error"], "Der Jingle läuft noch.")
            self.assertEqual(quizroutes.lobbies[lobby["id"]].game.phase, "lobby")
            # once it is over (2.1 s; the server waits JINGLE_GAP) it plays again right away
            self.assertLess(quizroutes.JINGLE_GAP, 2.1)
            quizroutes.lobbies[lobby["id"]].jingle_at -= quizroutes.JINGLE_GAP
            self.act(host, "jingle")
            self.assertEqual(receive(a, "event", lambda m: m["event"] == "jingle")["id"], 2)
            for action in ("jingle", "solve", "countdown", "mode", "again", "reveal"):
                self.act(a, action, op="start", timer=1, mode="open")
                self.assertEqual(receive(a, "error")["error"], "Das darfst du hier nicht.", action)

            self.act(host, "start")
            self.act(host, "pick", cat=0, q=0)  # Anna picks
            self.act(host, "reveal")
            q = receive(b, "state", lambda m: (m["game"]["question"] or {}).get("revealed"))["game"]["question"]
            self.assertEqual((q["picker"], q["answering"], q["armed"]), (anna["id"], anna["id"], False))
            b.send_json({"type": "buzz"})
            # only the host opens the buzzer: neither the picker nor anyone else
            for ws in (a, b):
                self.act(ws, "release")
                self.assertEqual(receive(ws, "error")["error"], "Das darfst du hier nicht.")
            self.assertEqual(quizroutes.lobbies[lobby["id"]].game.question.answering, anna["id"])
            self.act(host, "release")
            self.assertEqual(receive(b, "event", lambda m: m["event"] != "buzz")["event"], "release")
            b.send_json({"type": "buzz"})
            self.assertEqual(receive(host, "event", lambda m: m["event"] == "buzz")["player"], ben["id"])
            # closing (step 1) while Ben answers: buzzer off, solution for everyone, no points
            self.drain(host)
            self.act(host, "solve")
            self.act(host, "solve")  # a second click: no second state, no second sound
            self.assertEqual([m.get("event", m["type"]) for m in self.drain(host)], ["state", "solve"])
            seen = receive(a, "state", lambda m: (m["game"]["question"] or {}).get("solved"))["game"]["question"]
            self.assertEqual(seen["answer"], quizroutes.lobbies[lobby["id"]].game.board["rounds"][0]["categories"][0]["questions"][0]["answer"])
            self.assertEqual((seen["answering"], seen["armed"], seen["timer"]), (None, False, None))
            self.drain(a)
            a.send_json({"type": "buzz"})
            self.assertEqual(self.drain(a), [])  # closed: the buzz counts nothing
            self.assertIsNone(quizroutes.lobbies[lobby["id"]].timer)
            self.act(host, "close")  # step 2: for good
            final = receive(a, "state", lambda m: m["game"]["phase"] == "board")["game"]
            self.assertEqual({p["name"]: p["score"] for p in final["players"]}, {"Anna": 0, "Ben": 0})

    def test_countdown_times_with_the_lobby(self):
        for body in ({"answerTime": 15}, {"buzzerTime": 60}, {"answerTime": 0}):
            res = self.host.post("/api/quiz/lobbies", json={"name": "Quizabend", "preset": "allgemeinwissen", **body})
            self.assertEqual(res.status_code, 400, body)
        lobby = self.create()  # an older page sends no times: the defaults
        self.assertEqual(quizroutes.lobbies[lobby["id"]].game.times, {"answer": 30, "buzzer": 10})
        lobby = self.create(answerTime=120, buzzerTime=5)
        res = self.host.post(f"/api/quiz/lobbies/{lobby['id']}/board?preset=welt-wissen", headers={"x-quiz-token": lobby["token"]})
        self.assertEqual(res.status_code, 200)
        self.assertEqual(quizroutes.lobbies[lobby["id"]].game.times, {"answer": 120, "buzzer": 5})  # another board, the same times
        anna = self.join(lobby["id"], "Anna").json()
        with TestClient(main.app) as client, contextlib.ExitStack() as stack:
            host, a = self.seats(client, stack, lobby, anna)
            self.act(host, "start")
            self.assertEqual(receive(a, "state", lambda m: m["game"]["phase"] == "board")["game"]["times"], {"answer": 120, "buzzer": 5})

    def test_countdown_over_websockets(self):
        self.enterContext(mock.patch.object(quizgame, "ANSWER_TIMES", (1, 30)))
        self.enterContext(mock.patch.object(quizgame, "BUZZER_TIMES", (1, 10)))
        lobby = self.create(answerTime=1, buzzerTime=1)
        anna = self.join(lobby["id"], "Anna").json()
        ben = self.join(lobby["id"], "Ben").json()
        game = quizroutes.lobbies[lobby["id"]].game
        timer = lambda m: (m["game"]["question"] or {}).get("timer") or {}  # noqa: E731
        with TestClient(main.app) as client, contextlib.ExitStack() as stack:
            host, a, b = self.seats(client, stack, lobby, anna, ben)
            self.act(host, "start")
            self.act(host, "pick", cat=0, q=0)
            self.assertIsNone(receive(b, "state", lambda m: m["game"]["question"])["game"]["question"]["timer"])
            self.act(host, "reveal")  # Anna's own countdown starts with it
            t = timer(receive(b, "state", lambda m: timer(m)))
            self.assertEqual((t["kind"], t["player"], t["status"]), ("answer", anna["id"], "running"))
            self.assertTrue(0 < t["remaining"] <= 1000)
            # players can't steer it, also not by sending the message themselves
            for ws in (a, b):
                self.act(ws, "countdown", op="pause", timer=t["id"])
                self.assertEqual(receive(ws, "error")["error"], "Das darfst du hier nicht.")
            self.assertEqual(receive(b, "event", lambda m: m["event"] == "timeout")["event"], "timeout")  # from the server's timer
            q = receive(host, "state", lambda m: timer(m).get("status") == "expired")["game"]["question"]
            self.assertEqual((q["answering"], q["armed"], q["mode"]), (anna["id"], False, "picker"))  # nothing else happened
            self.assertEqual([p.score for p in game.players], [0, 0])

            self.act(host, "countdown", op="reset", timer=t["id"])
            self.assertEqual(timer(receive(b, "state", lambda m: timer(m).get("status") == "ready"))["remaining"], 1000)
            self.act(host, "countdown", op="start", timer=t["id"])
            receive(b, "state", lambda m: timer(m).get("status") == "running")
            self.act(host, "countdown", op="pause", timer=t["id"])
            receive(b, "state", lambda m: timer(m).get("status") == "paused")
            # Ben reloads: the same paused countdown
            again = stack.enter_context(client.websocket_connect(f"/api/quiz/ws/{lobby['id']}"))
            again.send_json({"token": ben["token"]})
            self.assertEqual(timer(receive(again, "state"))["status"], "paused")
            self.assertIsNone(quizroutes.lobbies[lobby["id"]].timer)  # paused: no timer task
            self.drain(host)
            self.act(host, "countdown", op="pause", timer=t["id"])  # a second click: nothing
            self.assertEqual(self.drain(host), [])
            self.act(host, "countdown", op="cancel", timer=t["id"])
            self.assertEqual(timer(receive(again, "state", lambda m: timer(m).get("status") == "cancelled"))["player"], anna["id"])

            self.act(host, "judge", correct=False, player=anna["id"])
            q = receive(again, "state", lambda m: (m["game"]["question"] or {}).get("armed"))["game"]["question"]
            self.assertIsNone(q["timer"])  # the buzzer is open: no countdown until someone buzzes
            again.send_json({"type": "buzz"})
            b2 = timer(receive(host, "state", lambda m: timer(m).get("kind") == "buzzer"))
            self.assertEqual((b2["player"], b2["status"]), (ben["id"], "running"))
            self.act(host, "countdown", op="pause", timer=t["id"])  # meant for Anna's countdown
            self.assertEqual(receive(host, "error")["error"], "Dieser Countdown ist schon vorbei.")
            self.act(host, "judge", correct=True, player=anna["id"])  # a late click meant for Anna
            self.assertEqual(receive(host, "error")["error"], "Inzwischen antwortet jemand anderes.")
            receive(host, "event", lambda m: m["event"] == "timeout")
            self.assertEqual((game.question.answering, game.question.timer.status), (ben["id"], "expired"))
            self.act(host, "close")
            receive(host, "state", lambda m: m["game"]["phase"] == "board")
            self.assertIsNone(quizroutes.lobbies[lobby["id"]].timer)
            self.assertEqual([p.score for p in game.players], [-50, 0])

    def test_the_timer_task_follows_the_game(self):
        lobby = self.create()
        anna = self.join(lobby["id"], "Anna").json()
        with TestClient(main.app) as client, contextlib.ExitStack() as stack:
            host, a = self.seats(client, stack, lobby, anna)
            self.act(host, "start")
            self.act(host, "pick", cat=0, q=0)
            self.act(host, "reveal")
            receive(host, "state", lambda m: (m["game"]["question"] or {}).get("timer"))
            room = quizroutes.lobbies[lobby["id"]]
            task = room.timer
            self.assertIsNotNone(task)
            self.act(host, "end")  # the game ends: its countdown too
            receive(host, "state", lambda m: m["game"]["phase"] == "end")
            self.assertIsNone(room.timer)
            self.assertTrue(task.cancelled() or task.cancelling())

    def test_the_picker_drops_while_answering(self):
        lobby = self.create()
        anna = self.join(lobby["id"], "Anna").json()
        ben = self.join(lobby["id"], "Ben").json()
        with TestClient(main.app) as client, contextlib.ExitStack() as stack:
            host, b = self.seats(client, stack, lobby, ben)
            with client.websocket_connect(f"/api/quiz/ws/{lobby['id']}") as a:
                a.send_json({"token": anna["token"]})
                receive(a, "state")
                self.act(host, "start")
                self.act(host, "pick", cat=0, q=0)
                self.act(host, "reveal")
                receive(host, "state", lambda m: (m["game"]["question"] or {}).get("answering"))
            event = receive(host, "event", lambda m: m["event"] == "release")
            self.assertEqual((event["player"], event["reason"]), (anna["id"], "gone"))
            b.send_json({"type": "buzz"})
            self.assertEqual(receive(host, "event", lambda m: m["event"] == "buzz")["player"], ben["id"])

    def test_results_after_a_reload(self):
        lobby = self.create()
        anna = self.join(lobby["id"], "Anna").json()
        ben = self.join(lobby["id"], "Ben").json()
        cleo = self.join(lobby["id"], "Cleo").json()
        with TestClient(main.app) as client, contextlib.ExitStack() as stack:
            host, a, b, c = self.seats(client, stack, lobby, anna, ben, cleo)
            self.act(host, "start")
            self.act(host, "pick", cat=0, q=1)
            self.act(host, "reveal")
            self.act(host, "judge", correct=True)  # Anna +200
            self.act(host, "end")
            results = receive(a, "state", lambda m: m["game"]["phase"] == "end")["game"]["results"]
            self.assertEqual([(r["name"], r["place"], r["score"]) for r in results], [("Anna", 1, 200), ("Ben", 2, 0), ("Cleo", 2, 0)])
            self.act(host, "end")
            self.assertEqual(receive(host, "error")["error"], "Das geht gerade nicht.")
            c.send_json({"type": "leave"})
            again = stack.enter_context(client.websocket_connect(f"/api/quiz/ws/{lobby['id']}"))
            again.send_json({"token": ben["token"]})
            self.assertEqual(receive(again, "state")["game"]["results"], results)  # Cleo left, the results stay
            self.act(host, "again")
            view = receive(again, "state", lambda m: m["game"]["phase"] == "lobby")["game"]
            self.assertIsNone(view["results"])
            self.assertEqual([p["score"] for p in view["players"]], [0, 0])
            self.assertIsNone(quizroutes.lobbies[lobby["id"]].ended)

    def test_strangers_and_other_sites(self):
        lobby = self.create()
        with TestClient(main.app) as client:
            with client.websocket_connect(f"/api/quiz/ws/{lobby['id']}") as ws:
                ws.send_json({"token": "falsch"})
                self.assertEqual(ws.receive_json()["type"], "closed")
            with self.assertRaises(Exception):
                with client.websocket_connect(f"/api/quiz/ws/{lobby['id']}", headers={"origin": "https://evil.example"}) as ws:
                    ws.receive_json()

    def test_lobby_closes_when_the_host_is_gone(self):
        import asyncio
        import time

        lobby = self.create()
        quizboard.store(lobby["id"], [{"name": "a" * 32 + ".png", "data": PNG}])
        with TestClient(main.app) as client:
            with client.websocket_connect(f"/api/quiz/ws/{lobby['id']}") as host:
                host.send_json({"token": lobby["token"]})
                receive(host, "state")
        self.assertIsNotNone(quizroutes.lobbies[lobby["id"]].host_gone)
        asyncio.run(quizroutes.sweep(time.monotonic() + quizroutes.HOST_GRACE + 1))
        self.assertNotIn(lobby["id"], quizroutes.lobbies)
        self.assertIsNone(quizboard.media_path(lobby["id"], "a" * 32 + ".png"))


class RoomsTest(unittest.TestCase):
    def test_a_bad_message_doesnt_end_the_connection(self):
        class Socket:
            def __init__(self, texts):
                self.texts, self.sent = list(texts), []

            async def receive_text(self):
                if not self.texts:
                    raise WebSocketDisconnect()
                return self.texts.pop(0)

            async def send_text(self, text):
                self.sent.append(json.loads(text))

        async def handle(msg):
            if msg["action"] in {"start"}:  # a list here is a TypeError
                return

        socket = Socket(['{"action": []}', "[" * 30000, '{"action": "start"}'])
        with self.assertLogs("uvicorn.error", "ERROR"):
            asyncio.run(rooms.serve(socket, handle))
        self.assertEqual(socket.texts, [])  # all three were read
        self.assertEqual([m["type"] for m in socket.sent], ["error", "error"])


if __name__ == "__main__":
    unittest.main()
