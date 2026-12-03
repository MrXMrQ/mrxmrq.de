"""End-to-end tests of the games API against a throwaway database, with a movable clock.

    cd app/api && .venv/bin/python -m unittest -v test_games
"""

import json
import os
import secrets
import tempfile
import time
import unittest
from datetime import datetime

os.environ.setdefault("ACCOUNTS_PEPPER", secrets.token_hex(32))
os.environ.setdefault("ACCOUNTS_DB", os.path.join(tempfile.mkdtemp(), "test.db"))
os.environ.setdefault("COOKIE_SECURE", "0")

from fastapi.testclient import TestClient  # noqa: E402

import boards  # noqa: E402
import daily  # noqa: E402
import db  # noqa: E402
import gamedb  # noqa: E402
import games  # noqa: E402
import main  # noqa: E402
import minesweeper  # noqa: E402
import snake  # noqa: E402
import sudoku  # noqa: E402
import wordle  # noqa: E402
import zipgame  # noqa: E402
from db import _all, _run  # noqa: E402

PASSWORD = "gutesPasswort9"
MONDAY = "2026-11-02T10:00:00+01:00"


def at(when: str) -> None:
    """Moves the games' clock to a moment (ISO with offset)."""
    target = int(datetime.fromisoformat(when).timestamp() * 1000)
    daily.offset_ms = target - time.time_ns() // 1_000_000


def later(ms: int) -> None:
    daily.offset_ms += ms


def _b36(cell: int) -> str:
    """A Sudoku cell as the replay log writes it: two base-36 digits."""
    digits = "0123456789abcdefghijklmnopqrstuvwxyz"
    return digits[cell // 36] + digits[cell % 36]


def wrong_words(answer: str, n: int) -> list[str]:
    return [w for w in sorted(wordle.ALLOWED) if w != answer][:n]


class GamesTest(unittest.TestCase):
    def setUp(self):
        for limiter in [*main.limits.values(), *games.limits.values()]:
            limiter._hits.clear()
        games._activity_cache.clear()
        at(MONDAY)

    def tearDown(self):
        daily.offset_ms = 0
        for user in db.list_users():
            db.delete_user(user["id"])
        _run("DELETE FROM runs")

    def user(self, name: str, leaderboards: bool = True) -> TestClient:
        client = TestClient(main.app)
        res = client.post("/api/register", json={"name": name, "password": PASSWORD, "adult": True})
        self.assertEqual(res.status_code, 201)
        if not leaderboards:
            client.post("/api/settings", json={"leaderboards": False})
        return client

    def start(self, client: TestClient, game: str, **body) -> dict:
        res = client.post(f"/api/games/{game}/start", json={"mode": "daily", **body})
        self.assertEqual(res.status_code, 200, res.text)
        return res.json()

    def guess(self, client: TestClient, run: dict, word: str, token: str | None = None):
        headers = {"x-run-token": token} if token else {}
        return client.post(f"/api/games/runs/{run['run']['id']}/guess", json={"word": word}, headers=headers)

    def solve_wordle(self, client: TestClient, misses: int = 0, token: str | None = None) -> dict:
        run = self.start(client, "wordle")
        answer = wordle.answer(daily.today())
        for word in wrong_words(answer, misses):
            self.assertEqual(self.guess(client, run, word, token).status_code, 200)
        res = self.guess(client, run, answer, token)
        self.assertEqual(res.status_code, 200, res.text)
        return res.json()

    def board(self, client: TestClient, board_id: str, **params) -> dict:
        res = client.get(f"/api/games/boards/{board_id}", params=params)
        self.assertEqual(res.status_code, 200, res.text)
        return res.json()

    def mines_of(self, run: dict) -> tuple[dict, set[int]]:
        """The board behind a Minesweeper run, read from the database as only the server can."""
        row = gamedb.run(run["run"]["id"])
        board = minesweeper.board_of(json.loads(row["state"]), gamedb.puzzle(row["puzzle_key"]))
        return board, minesweeper.decode(board["mines"])

    def sweep(self, client: TestClient, run: dict, moves: list[str], token: str | None = None):
        headers = {"x-run-token": token} if token else {}
        return client.post(f"/api/games/runs/{run['run']['id']}/sweep", json={"moves": moves}, headers=headers)

    def clear(self, client: TestClient, run: dict, flags: int = 0, token: str | None = None) -> dict:
        """Opens every safe cell still covered (after flagging `flags` mines)."""
        board, mines = self.mines_of(run)
        cells = gamedb.run(run["run"]["id"])["state"]
        covered = [i for i, c in enumerate(json.loads(cells)["cells"]) if c == minesweeper.HIDDEN and i not in mines]
        moves = [f"f{i}" for i in sorted(mines)[:flags]] + [f"r{i}" for i in covered]
        res = self.sweep(client, run, moves, token)
        self.assertEqual(res.status_code, 200, res.text)
        return res.json()

    # ----- Wordle, daily puzzles and streaks -----

    def test_daily_puzzle_is_shared_and_resumes(self):
        a, b = self.user("Alpha"), self.user("Bravo")
        ra, rb = self.start(a, "wordle"), self.start(b, "wordle")
        self.assertEqual(ra["run"]["day"], "2026-11-02")
        self.assertEqual(gamedb.run(ra["run"]["id"])["puzzle_key"], gamedb.run(rb["run"]["id"])["puzzle_key"])
        self.assertIsNone(ra["puzzle"]["answer"])
        self.assertEqual(self.guess(a, ra, "crane").status_code, 200)
        # a refresh (or another device) continues the same run with its guesses
        again = self.start(a, "wordle")
        self.assertEqual(again["run"]["id"], ra["run"]["id"])
        self.assertEqual(again["puzzle"]["guesses"], ["crane"])
        self.assertEqual(a.get(f"/api/games/runs/{ra['run']['id']}").json()["puzzle"]["guesses"], ["crane"])
        # nobody else may play it
        self.assertEqual(self.guess(b, ra, "crane").status_code, 404)

    def test_guesses_are_checked_on_the_server(self):
        a = self.user("Alpha")
        run = self.start(a, "wordle")
        self.assertEqual(self.guess(a, run, "qqqqq").status_code, 422)
        self.assertEqual(self.guess(a, run, "toolong").status_code, 400)
        res = self.guess(a, run, "crane").json()
        self.assertEqual(res["puzzle"]["marks"], [wordle.feedback("crane", wordle.answer(daily.today()))])
        self.assertEqual(res["run"]["attempts"], 1)

    def test_which_words_count_as_guesses(self):
        """Guesses come from the whole dictionary (answers included), the answers from a smaller list;
        anything else is refused without using a try."""
        self.assertTrue(set(wordle.ANSWERS) <= wordle.ALLOWED)  # every possible answer can be guessed
        self.assertGreater(len(wordle.ALLOWED), 4 * len(wordle.ANSWERS))
        a = self.user("Alpha")
        run = self.start(a, "wordle")
        answer = wordle.answer(daily.today())
        rare = next(w for w in sorted(wordle.ALLOWED - set(wordle.ANSWERS)) if wordle.feedback(w, answer) != "g" * 5)
        common = next(w for w in sorted(wordle.ANSWERS) if w != answer)
        for word in ("abcde", "qwert", "aaaaa", "xyzzy", "ab1de", "abcd", "abcdef", "äpfel", ""):
            with self.subTest(word=word):
                self.assertIn(self.guess(a, run, word).status_code, (400, 422))
        again = a.get(f"/api/games/runs/{run['run']['id']}").json()
        self.assertEqual(again["puzzle"]["guesses"], [])  # nothing used up
        self.assertFalse(again["run"]["attempts"])
        self.assertEqual(self.guess(a, run, rare).json()["run"]["attempts"], 1)  # a real word that is never an answer
        res = self.guess(a, run, common.upper()).json()  # a possible answer, in any case
        self.assertEqual((res["puzzle"]["guesses"], res["run"]["attempts"]), ([rare, common], 2))
        self.assertEqual(self.guess(a, run, "qqqqq").status_code, 422)
        self.assertEqual(a.get(f"/api/games/runs/{run['run']['id']}").json()["run"]["attempts"], 2)

    def test_win_counts_once_and_continues_the_streak(self):
        a = self.user("Alpha")
        res = self.solve_wordle(a, misses=2)
        self.assertEqual(res["run"]["status"], "won")
        self.assertEqual(res["run"]["attempts"], 3)
        self.assertEqual(res["puzzle"]["answer"], wordle.answer("2026-11-02"))
        self.assertEqual(res["streak"]["current"], 1)
        # sending the winning guess again (refresh, reconnect) changes nothing
        self.assertEqual(self.guess(a, res, wordle.answer("2026-11-02")).status_code, 409)
        self.assertEqual(self.start(a, "wordle")["streak"]["total"], 1)

        at("2026-11-03T08:00:00+01:00")
        self.assertEqual(self.solve_wordle(a)["streak"]["current"], 2)
        at("2026-11-05T23:30:00+01:00")  # 4 November missed
        self.assertEqual(self.start(a, "wordle")["streak"]["current"], 0)
        streak = self.solve_wordle(a)["streak"]
        self.assertEqual((streak["current"], streak["best"], streak["total"]), (1, 2, 3))
        # the streak table agrees with the history
        user_id = db.user_by_name("Alpha")["id"]
        derived = games.streaks.derive(gamedb.won_days(user_id, "wordle"))
        self.assertEqual(games.streaks.load(user_id, "wordle"), derived)

    def test_failed_game_is_recorded_but_never_a_win(self):
        a, b = self.user("Alpha"), self.user("Bravo")
        answer = wordle.answer(daily.today())
        run = self.start(a, "wordle")
        for word in wrong_words(answer, 6):
            res = self.guess(a, run, word)
        self.assertEqual(res.json()["run"]["status"], "lost")
        self.assertEqual(res.json()["puzzle"]["answer"], answer)
        self.assertEqual(res.json()["streak"]["current"], 0)
        self.assertEqual(self.guess(a, run, answer).status_code, 409)
        self.solve_wordle(b, misses=1)

        self.assertEqual([r["name"] for r in self.board(a, "wordle-fastest")["rows"]], ["Bravo"])
        self.assertEqual([r["name"] for r in self.board(a, "wordle-alltime")["rows"]], ["Bravo"])
        stats = a.get("/api/games/wordle/stats").json()
        self.assertEqual((stats["daily"]["played"], stats["daily"]["won"], stats["daily"]["winRate"]), (1, 0, 0))

    def test_german_wordle_is_a_second_daily_puzzle(self):
        a, b = self.user("Alpha"), self.user("Bravo")
        today = daily.today()
        en, de = wordle.answer(today), wordle.answer(today, "de")
        self.assertIn(de, wordle.ANSWERS_DE)
        self.assertTrue(set(wordle.ANSWERS_DE) <= wordle.ALLOWED_DE)
        # the empty board says which language it is; nothing is started
        peeked = a.post("/api/games/wordle/start", json={"mode": "daily", "difficulty": "de", "peek": True}).json()
        self.assertIsNone(peeked["run"])
        self.assertEqual(peeked["puzzle"]["lang"], "de")
        self.assertEqual(a.post("/api/games/wordle/start", json={"mode": "daily", "difficulty": "fr", "peek": True}).status_code, 400)
        # umlauts are letters in German, English words that aren't German are not
        umlaut = next(w for w in sorted(wordle.ALLOWED_DE) if set(w) & set("äöü") and wordle.feedback(w, de) != "g" * 5)
        self.assertEqual(a.post("/api/games/wordle/start", json={"mode": "daily", "guess": umlaut}).status_code, 400)
        run = self.start(a, "wordle", difficulty="de", guess=umlaut.upper())
        self.assertEqual(run["run"]["difficulty"], "de")
        self.assertEqual(run["puzzle"]["guesses"], [umlaut])
        self.assertEqual(run["puzzle"]["marks"], [wordle.feedback(umlaut, de)])
        self.assertEqual(self.guess(a, run, "crane").status_code, 422)
        res = self.guess(a, run, de)
        self.assertEqual(res.json()["run"]["status"], "won")
        self.assertEqual(res.json()["streak"]["current"], 1)
        # the English Wordle of the day is still open and counts the same day only once
        english = self.start(a, "wordle")
        self.assertIsNone(english["run"].get("difficulty"))
        self.assertEqual(english["puzzle"]["guesses"], [])
        self.assertEqual(self.guess(a, english, en).json()["streak"]["total"], 1)
        # the games page shows the solved one
        self.assertEqual(a.get("/api/games/today").json()["games"]["wordle"]["status"], "won")
        # boards per language: Bravo only played English
        self.solve_wordle(b)
        self.assertEqual([r["name"] for r in self.board(a, "wordle-de-fastest")["rows"]], ["Alpha"])
        self.assertEqual([r["name"] for r in self.board(a, "wordle-de-alltime")["rows"]], ["Alpha"])
        self.assertEqual(sorted(r["name"] for r in self.board(a, "wordle-alltime")["rows"]), ["Alpha", "Bravo"])
        self.assertEqual(sorted(r["name"] for r in self.board(a, "wordle-fastest")["rows"]), ["Alpha", "Bravo"])

    def test_german_wordle_for_guests_and_activity(self):
        guest, other = TestClient(main.app), TestClient(main.app)
        de = wordle.answer(daily.today(), "de")
        word = next(w for w in sorted(wordle.ALLOWED_DE) if w != de)
        run = self.start(guest, "wordle", difficulty="de", guess=word)
        ref = {"id": run["run"]["id"], "token": run["run"]["token"]}
        again = guest.post("/api/games/wordle/start", json={"mode": "daily", "difficulty": "de", "peek": True, "resume": ref}).json()
        self.assertEqual(again["run"]["id"], ref["id"])
        # the English board of the same browser is a different run
        english = guest.post("/api/games/wordle/start", json={"mode": "daily", "peek": True, "resume": ref}).json()
        self.assertIsNone(english["run"])
        self.assertEqual(other.get("/api/games/wordle/activity", params={"lang": "de"}).json()["guests"], 1)
        self.assertEqual(other.get("/api/games/wordle/activity").json()["guests"], 0)
        res = self.guess(guest, run, de, token=ref["token"])
        self.assertEqual(res.json()["run"]["status"], "won")
        self.assertEqual(len(self.board(other, "wordle-de-guests")["rows"]), 1)
        self.assertEqual(len(self.board(other, "wordle-guests")["rows"]), 0)

    def test_yesterdays_run_expires(self):
        a = self.user("Alpha")
        run = self.start(a, "wordle")
        self.guess(a, run, "crane")
        at("2026-11-03T00:00:01+01:00")
        self.assertEqual(self.guess(a, run, wordle.answer("2026-11-02")).status_code, 409)
        games.housekeeping(force=True)
        self.assertEqual(gamedb.run(run["run"]["id"])["status"], "abandoned")
        fresh = self.start(a, "wordle")
        self.assertNotEqual(fresh["run"]["id"], run["run"]["id"])
        self.assertEqual(fresh["run"]["day"], "2026-11-03")
        self.assertEqual(fresh["streak"]["total"], 0)

    # ----- guests -----

    def test_opening_a_page_starts_nothing(self):
        guest = TestClient(main.app)
        res = guest.post("/api/games/wordle/start", json={"mode": "daily", "peek": True}).json()
        self.assertIsNone(res["run"])
        self.assertEqual(res["today"], daily.today())
        self.assertEqual(db._one("SELECT COUNT(*) FROM runs")[0], 0)

        run = self.start(guest, "wordle", mode="daily")["run"]
        ref = {"id": run["id"], "token": run["token"]}
        again = guest.post("/api/games/wordle/start", json={"mode": "daily", "peek": True, "resume": ref}).json()
        self.assertEqual(again["run"]["id"], run["id"])

    def test_peeking_at_a_daily_shows_nothing_of_the_puzzle(self):
        guest = TestClient(main.app)
        res = guest.post("/api/games/sudoku/start", json={"mode": "daily", "peek": True}).json()
        self.assertEqual(set(res), {"run", "today", "nextAt", "serverNow", "difficulty"})
        self.assertEqual(res["difficulty"], sudoku.daily_level(daily.today()))
        self.assertEqual(db._one("SELECT COUNT(*) FROM runs")[0], 0)

    def test_a_free_sudoku_leaves_the_daily_alone(self):
        user = self.user("Frei")
        free = self.start(user, "sudoku", mode="free", difficulty="easy")
        self.assertEqual(free["run"]["mode"], "free")
        self.assertIsNone(user.post("/api/games/sudoku/start", json={"mode": "daily", "peek": True}).json()["run"])
        # peeking finds the open free game again, and starts none when there is none
        again = user.post("/api/games/sudoku/start", json={"mode": "free", "difficulty": "easy", "peek": True}).json()
        self.assertEqual(again["run"]["id"], free["run"]["id"])
        none = user.post("/api/games/sudoku/start", json={"mode": "free", "difficulty": "hard", "peek": True}).json()
        self.assertIsNone(none["run"])

    def test_wordle_starts_with_its_first_word(self):
        guest = TestClient(main.app)
        peeked = guest.post("/api/games/wordle/start", json={"mode": "daily", "peek": True}).json()
        self.assertIsNone(peeked["run"])
        self.assertEqual(peeked["puzzle"]["tries"], wordle.TRIES)
        self.assertIsNone(peeked["puzzle"]["answer"])
        self.assertEqual(db._one("SELECT COUNT(*) FROM runs")[0], 0)

        word = wrong_words(wordle.answer(daily.today()), 1)[0]
        run = self.start(guest, "wordle", guess=word)
        self.assertEqual(run["puzzle"]["guesses"], [word])
        self.assertLess(run["run"]["elapsedMs"], 1000)
        self.assertTrue(run["run"]["token"])
        self.assertEqual(run["run"]["attempts"], 1)
        self.assertEqual(db._one("SELECT COUNT(*) FROM runs")[0], 1)

    def test_a_refused_first_word_starts_nothing(self):
        guest = TestClient(main.app)
        for _ in range(games.limits["guest_daily"].max + 1):
            res = guest.post("/api/games/wordle/start", json={"mode": "daily", "guess": "zzzzz"})
            self.assertEqual(res.status_code, 422)
        self.assertEqual(guest.post("/api/games/wordle/start", json={"mode": "daily", "guess": "abc"}).status_code, 400)
        self.assertEqual(db._one("SELECT COUNT(*) FROM runs")[0], 0)
        self.assertEqual(len(self.start(guest, "wordle", guess=wrong_words(wordle.answer(daily.today()), 1)[0])["puzzle"]["guesses"]), 1)

    def test_the_first_word_can_solve_it(self):
        user = self.user("Treffer")
        run = self.start(user, "wordle", guess=wordle.answer(daily.today()))
        self.assertEqual(run["run"]["status"], "won")
        self.assertLess(run["run"]["durationMs"], 1000)
        self.assertEqual(run["streak"]["current"], 1)

    def test_a_first_word_from_a_second_tab_is_the_next_word(self):
        user = self.user("Zwei")
        one, two = wrong_words(wordle.answer(daily.today()), 2)
        run = self.start(user, "wordle", guess=one)
        again = self.start(user, "wordle", guess=two)
        self.assertEqual(again["run"]["id"], run["run"]["id"])
        self.assertEqual(again["puzzle"]["guesses"], [one, two])

    def test_only_wordle_starts_with_a_word(self):
        guest = TestClient(main.app)
        self.assertEqual(guest.post("/api/games/sudoku/start", json={"mode": "daily", "guess": "crane"}).status_code, 400)

    def test_peeking_uses_up_no_limit(self):
        guest = TestClient(main.app)
        for _ in range(games.limits["guest_daily"].max + 1):
            res = guest.post("/api/games/wordle/start", json={"mode": "daily", "peek": True})
            self.assertEqual(res.status_code, 200)

    def test_guests_play_with_a_run_token(self):
        guest = TestClient(main.app)
        run = self.start(guest, "wordle")
        token = run["run"]["token"]
        self.assertTrue(run["run"]["guest"])
        self.assertTrue(run["run"]["guestName"].startswith("Gast · "))
        self.assertNotIn("streak", run)
        self.assertEqual(self.guess(guest, run, "crane").status_code, 404)  # without its token
        self.assertEqual(self.guess(guest, run, "crane", token).status_code, 200)
        # refresh: the browser sends its run back and continues
        again = self.start(guest, "wordle", resume={"id": run["run"]["id"], "token": token})
        self.assertEqual(again["run"]["id"], run["run"]["id"])
        self.assertNotIn("token", again["run"])
        # a wrong token starts a new run instead
        other = self.start(guest, "wordle", resume={"id": run["run"]["id"], "token": "x" * 40})
        self.assertNotEqual(other["run"]["id"], run["run"]["id"])
        # guests have no statistics, no Snake runs
        self.assertEqual(guest.get("/api/games/wordle/stats").status_code, 401)
        self.assertEqual(guest.post("/api/games/snake/start", json={"mode": "endless"}).status_code, 401)

    def test_guest_boards_are_separate(self):
        a = self.user("Alpha")
        self.solve_wordle(a)
        guest = TestClient(main.app)
        run = self.start(guest, "wordle")
        token = run["run"]["token"]
        self.guess(guest, run, wordle.answer(daily.today()), token)

        fastest = self.board(a, "wordle-fastest")["rows"]
        self.assertEqual([(r["name"], r["guest"]) for r in fastest], [("Alpha", False)])
        guests = self.board(guest, "wordle-guests", run=run["run"]["id"])
        self.assertEqual(len(guests["rows"]), 1)
        self.assertTrue(guests["rows"][0]["guest"] and guests["rows"][0]["me"])
        self.assertEqual(guests["rows"][0]["name"], run["run"]["guestName"])
        # guests never appear on streak boards; old guest boards are gone
        self.assertEqual([r["name"] for r in self.board(a, "wordle-streak")["rows"]], ["Alpha"])
        self.assertEqual(a.get("/api/games/boards/wordle-guests", params={"day": "2026-10-01"}).status_code, 400)
        self.assertEqual(a.get("/api/games/boards/wordle-fastest", params={"day": "2026-11-09"}).status_code, 400)

    def test_guest_runs_are_deleted_after_a_week(self):
        guest = TestClient(main.app)
        run = self.start(guest, "wordle")
        at("2026-11-10T10:00:00+01:00")
        games.housekeeping(force=True)
        self.assertIsNone(gamedb.run(run["run"]["id"]))

    def test_hidden_accounts_stay_off_boards_and_activity(self):
        hidden, seen = self.user("Hidden", leaderboards=False), self.user("Seen")
        self.solve_wordle(hidden)
        run = self.start(seen, "wordle")
        self.assertEqual(self.board(seen, "wordle-fastest")["rows"], [])
        # not even ranked for itself, but its own statistics count
        self.assertEqual(self.board(hidden, "wordle-fastest")["me"], None)
        activity = seen.get("/api/games/wordle/activity", params={"run": run["run"]["id"]}).json()
        self.assertEqual(activity["finished"], [])
        self.assertEqual(hidden.get("/api/games/wordle/stats").json()["daily"]["won"], 1)

    # ----- live activity -----

    def test_activity_shows_colours_only(self):
        a, b = self.user("Alpha"), self.user("Bravo")
        ra = self.start(a, "wordle")
        self.guess(a, ra, "crane")
        self.guess(a, ra, "pious")
        rb = self.start(b, "wordle")
        guest = TestClient(main.app)
        rg = self.start(guest, "wordle")

        res = b.get("/api/games/wordle/activity", params={"run": rb["run"]["id"]})
        data = res.json()
        self.assertEqual([p["name"] for p in data["playing"]], ["Alpha"])
        self.assertEqual(data["guests"], 1)
        text = res.text
        for word in ("crane", "pious", wordle.answer(daily.today())):
            self.assertNotIn(word, text)
        rows = data["playing"][0]["rows"]
        self.assertEqual(len(rows), 2)
        self.assertTrue(all(set(r) <= set("gyb") and len(r) == 5 for r in rows))
        self.assertNotIn("Bravo", text)  # not oneself

        # gone after a minute without a sign of life, back when asking again
        later(games.ACTIVE_MS + 1000)
        games._activity_cache.clear()
        self.assertEqual(b.get("/api/games/wordle/activity").json()["playing"], [])
        a.get("/api/games/wordle/activity", params={"run": ra["run"]["id"]})
        games._activity_cache.clear()
        self.assertEqual([p["name"] for p in b.get("/api/games/wordle/activity").json()["playing"]], ["Alpha"])

        # finished players are listed apart
        self.guess(a, ra, wordle.answer(daily.today()))
        games._activity_cache.clear()
        data = b.get("/api/games/wordle/activity").json()
        self.assertEqual(data["playing"], [])
        self.assertEqual([(p["name"], p["status"]) for p in data["finished"]], [("Alpha", "won")])
        self.assertEqual(rg["run"]["guest"], True)

    # ----- leaderboards -----

    def fake_run(self, name: str, duration: int, finished: int, attempts: int = 3, status: str = "won", day: str | None = None) -> None:
        user = db.user_by_name(name) or db.user_by_id(db.create_user(name, "x", "x"))
        run_id = secrets.token_hex(6)
        start = daily.now_ms()
        day = day or daily.today()
        gamedb.create_run(run_id, "x", "wordle", "daily", wordle.daily_key(day), None, day,
                          user["id"], None, start, {"guesses": [], "marks": []})
        _run("UPDATE runs SET status = ?, duration_ms = ?, finished_ms = ?, attempts = ? WHERE id = ?",
             status, duration, finished, attempts, run_id)

    def test_sorting_and_tie_breaks(self):
        a = self.user("Alpha")
        self.fake_run("Late", 40_000, 3000)
        self.fake_run("Early", 40_000, 1000)
        self.fake_run("Slow", 90_000, 500, attempts=2)
        self.fake_run("Fast", 20_000, 9000, attempts=5)
        self.fake_run("Lost", 10_000, 100, attempts=6, status="lost")
        fastest = [r["name"] for r in self.board(a, "wordle-fastest")["rows"]]
        self.assertEqual(fastest, ["Fast", "Early", "Late", "Slow"])
        fewest = self.board(a, "wordle-fewest")["rows"]
        self.assertEqual([r["name"] for r in fewest], ["Slow", "Early", "Late", "Fast"])
        self.assertEqual([r["rank"] for r in fewest], [1, 2, 3, 4])
        # another day's board is empty: days never mix
        self.assertEqual(self.board(a, "wordle-fastest", day="2026-11-01")["rows"], [])

    def test_all_time_boards(self):
        a = self.user("Alpha")
        self.fake_run("Fast", 20_000, 1000, day="2026-10-30")
        self.fake_run("Fast", 30_000, 2000)
        self.fake_run("Fast", 5_000, 3000, status="lost", day="2026-10-29")
        self.fake_run("Even", 25_000, 900, day="2026-10-31")
        # every player once, with their fastest solve and its day; failed games never count
        rows = self.board(a, "wordle-alltime")["rows"]
        self.assertEqual([(r["name"], r["time"], r["date"]) for r in rows], [("Fast", 20_000, "2026-10-30"), ("Even", 25_000, "2026-10-31")])
        self.assertIsNone(self.board(a, "wordle-alltime", day="2026-10-01")["day"])  # not a daily board

        # most days solved: from the streaks, which only real solves change
        self.solve_wordle(a)
        at("2026-11-03T08:00:00+01:00")
        self.solve_wordle(a)
        b = self.user("Bravo")
        self.solve_wordle(b)
        rows = self.board(a, "wordle-solved")["rows"]
        self.assertEqual([(r["name"], r["total"], r["longest"], r["me"]) for r in rows], [("Alpha", 2, 2, True), ("Bravo", 1, 1, False)])
        # it never expires: a broken streak keeps its days
        at("2026-11-20T08:00:00+01:00")
        self.assertEqual([r["name"] for r in self.board(b, "wordle-solved")["rows"]], ["Alpha", "Bravo"])
        self.assertEqual(self.board(b, "wordle-streak")["rows"], [])

    def test_own_row_below_the_top(self):
        a = self.user("Alpha")
        for i in range(boards.TOP + 2):
            self.fake_run(f"P{i:03d}", 1000 + i, i)
        run = self.start(a, "wordle")
        later(5000)
        self.guess(a, run, wordle.answer(daily.today()))
        data = self.board(a, "wordle-fastest")
        self.assertEqual(len(data["rows"]), boards.TOP)
        self.assertEqual(data["me"]["name"], "Alpha")
        self.assertEqual(data["me"]["rank"], boards.TOP + 3)
        self.assertEqual(data["total"], boards.TOP + 3)

    def test_board_metadata(self):
        res = TestClient(main.app).get("/api/games/sudoku/boards").json()
        ids = [b["id"] for b in res["boards"]]
        for level in ("easy", "medium", "hard", "expert"):
            self.assertIn(f"sudoku-{level}", ids)
        for board in ("sudoku-daily", "sudoku-clean", "sudoku-alltime", "sudoku-solved"):
            self.assertIn(board, ids)
        # every daily game: two boards for today and two for all time
        for game in ("sudoku", "puzzles"):
            metas = TestClient(main.app).get(f"/api/games/{game}/boards").json()["boards"]
            self.assertEqual(sum(b["group"] == "Heute" for b in metas), 2, game)
            self.assertEqual([b["id"] for b in metas if b["group"] == "Allzeit"], [f"{game}-alltime", f"{game}-solved"])
        # Wordle: the same two per language, English first
        metas = TestClient(main.app).get("/api/games/wordle/boards").json()["boards"]
        self.assertEqual([b["group"] for b in metas][:4], ["Englisch", "Englisch", "Deutsch", "Deutsch"])
        self.assertEqual([b["id"] for b in metas if b["group"] == "Allzeit"], ["wordle-alltime", "wordle-solved", "wordle-de-alltime"])
        self.assertEqual(TestClient(main.app).get("/api/games/boards/nope").status_code, 404)

    # ----- Sudoku -----

    def test_sudoku_daily(self):
        a = self.user("Alpha")
        run = self.start(a, "sudoku")
        self.assertEqual(run["run"]["difficulty"], "easy")  # Monday
        self.assertIsNone(run["puzzle"]["solution"])
        data = gamedb.puzzle(gamedb.run(run["run"]["id"])["puzzle_key"])
        url = f"/api/games/runs/{run['run']['id']}"
        free = [i for i, c in enumerate(data["givens"]) if c == "0"]

        # checking marks wrong cells and counts them
        entries = list(data["givens"])
        entries[free[0]] = str(int(data["solution"][free[0]]) % 9 + 1)
        res = a.post(f"{url}/check", json={"entries": "".join(entries)}).json()
        self.assertEqual(res["wrong"], [free[0]])
        self.assertEqual(res["run"]["mistakes"], 1)

        # progress is saved and comes back
        notes = [0] * 81
        notes[free[1]] = 0b101
        self.assertEqual(a.post(f"{url}/state", json={"state": {"entries": "".join(entries), "notes": notes}}).status_code, 200)
        self.assertEqual(self.start(a, "sudoku")["puzzle"]["notes"][free[1]], 0b101)

        # a full but wrong grid is refused and counted; givens can't be changed
        wrong = list(data["solution"])
        wrong[free[0]], wrong[free[1]] = wrong[free[1]], wrong[free[0]]
        if wrong[free[0]] == wrong[free[1]]:
            wrong[free[0]] = str(int(wrong[free[0]]) % 9 + 1)
        self.assertEqual(a.post(f"{url}/solve", json={"entries": "".join(wrong)}).status_code, 422)
        self.assertEqual(gamedb.run(run["run"]["id"])["attempts"], 1)
        given = next(i for i, c in enumerate(data["givens"]) if c != "0")
        changed = list(data["solution"])
        changed[given] = str(int(changed[given]) % 9 + 1)
        self.assertEqual(a.post(f"{url}/solve", json={"entries": "".join(changed)}).status_code, 400)

        res = a.post(f"{url}/solve", json={"entries": data["solution"]})
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.json()["run"]["status"], "won")
        self.assertEqual(res.json()["streak"]["current"], 1)
        self.assertEqual(res.json()["run"]["mistakes"], 1)
        # a second submission is refused, nothing counts twice
        self.assertEqual(a.post(f"{url}/solve", json={"entries": data["solution"]}).status_code, 409)
        row = self.board(a, "sudoku-daily")["rows"][0]
        self.assertEqual((row["mistakes"], row["checks"]), (1, 1))
        row = self.board(a, "sudoku-clean")["rows"][0]
        self.assertEqual((row["checks"], row["mistakes"]), (1, 1))
        row = self.board(a, "sudoku-alltime")["rows"][0]
        self.assertEqual((row["level"], row["date"]), ("easy", "2026-11-02"))

    def test_sudoku_hearts(self):
        a = self.user("Alpha")
        run = self.start(a, "sudoku")
        self.assertEqual(run["puzzle"]["hearts"], {"max": sudoku.HEARTS, "left": 3})
        data = gamedb.puzzle(gamedb.run(run["run"]["id"])["puzzle_key"])
        url = f"/api/games/runs/{run['run']['id']}"
        free = [i for i, c in enumerate(data["givens"]) if c == "0"]
        off = lambda i, k=1: str((int(data["solution"][i]) + k - 1) % 9 + 1)  # noqa: E731

        # one wrong cell: one heart
        entries = list(data["givens"])
        entries[free[0]] = off(free[0])
        res = a.post(f"{url}/check", json={"entries": "".join(entries)}).json()
        self.assertEqual((res["heartsTaken"], res["puzzle"]["hearts"]["left"], res["run"]["mistakes"]), (1, 2, 1))
        # the same wrong digit again costs nothing, saving progress keeps the hearts
        res = a.post(f"{url}/check", json={"entries": "".join(entries)}).json()
        self.assertEqual((res["heartsTaken"], res["puzzle"]["hearts"]["left"], res["run"]["hints"]), (0, 2, 2))
        a.post(f"{url}/state", json={"state": {"entries": "".join(entries), "notes": [0] * 81, "heartsLost": 0}})
        self.assertEqual(self.start(a, "sudoku")["puzzle"]["hearts"]["left"], 2)  # the browser can't refill them

        # another wrong digit in that cell and two more wrong cells: only two hearts were left
        entries[free[0]] = off(free[0], 2)
        entries[free[1]] = off(free[1])
        entries[free[2]] = off(free[2])
        res = a.post(f"{url}/check", json={"entries": "".join(entries)}).json()
        self.assertEqual(len(res["wrong"]), 3)
        self.assertEqual((res["heartsTaken"], res["puzzle"]["hearts"]["left"]), (2, 0))
        self.assertEqual((res["run"]["status"], res["run"]["mistakes"]), ("lost", 3))
        self.assertEqual(res["puzzle"]["solution"], data["solution"])  # lost: the solution is shown
        self.assertEqual(a.post(f"{url}/check", json={"entries": "".join(entries)}).status_code, 409)
        self.assertEqual(a.post(f"{url}/solve", json={"entries": data["solution"]}).status_code, 409)
        self.assertEqual(self.start(a, "sudoku")["run"]["status"], "lost")  # today's is over

        # free Sudokus too, also for guests
        guest = TestClient(main.app)
        run = self.start(guest, "sudoku", mode="free", difficulty="easy")
        data = gamedb.puzzle(gamedb.run(run["run"]["id"])["puzzle_key"])
        free = [i for i, c in enumerate(data["givens"]) if c == "0"]
        entries = list(data["givens"])
        for i in free[:5]:
            entries[i] = off(i)
        res = guest.post(f"/api/games/runs/{run['run']['id']}/check", json={"entries": "".join(entries)},
                         headers={"x-run-token": run["run"]["token"]}).json()
        self.assertEqual((res["run"]["status"], res["heartsTaken"], res["run"]["mistakes"]), ("lost", 3, 3))

    def test_sudoku_malte_mode(self):
        a = self.user("Alpha")
        self.assertEqual(a.post("/api/games/sudoku/start", json={"mode": "daily", "difficulty": "malte"}).json()["run"]["difficulty"], "easy")
        run = self.start(a, "sudoku", mode="free", difficulty="malte")
        self.assertEqual((run["run"]["difficulty"], len(run["puzzle"]["givens"]), len(run["puzzle"]["notes"])), ("malte", 256, 256))
        data = gamedb.puzzle(gamedb.run(run["run"]["id"])["puzzle_key"])
        url = f"/api/games/runs/{run['run']['id']}"
        free = [i for i, c in enumerate(data["givens"]) if c == "0"]
        # progress with letters and 16-bit notes is saved
        entries = list(data["givens"])
        entries[free[0]] = data["solution"][free[0]]
        notes = [0] * 256
        notes[free[1]] = 1 << 15
        self.assertEqual(a.post(f"{url}/state", json={"state": {"entries": "".join(entries), "notes": notes}}).status_code, 200)
        # a wrong letter costs a heart
        entries[free[1]] = "G" if data["solution"][free[1]] != "G" else "A"
        res = a.post(f"{url}/check", json={"entries": "".join(entries)}).json()
        self.assertEqual((res["wrong"], res["puzzle"]["hearts"]["left"]), ([free[1]], 2))
        later(30 * 60_000)
        res = a.post(f"{url}/solve", json={"entries": data["solution"]}).json()
        self.assertEqual(res["run"]["status"], "won")
        self.assertGreater(res["reward"]["coins"], 0)
        self.assertEqual(self.board(a, "sudoku-malte")["rows"][0]["name"], "Alpha")
        done = {q["id"] for q in a.get("/api/gc/quests").json()["permanent"] if q.get("doneAt")}
        self.assertTrue({"sudoku-malte", "sudoku-hard"} <= done)

    def test_sudoku_clean_board(self):
        a, b = self.user("Alpha"), self.user("Bravo")
        for client, checks in ((a, 2), (b, 0)):
            run = self.start(client, "sudoku")
            data = gamedb.puzzle(gamedb.run(run["run"]["id"])["puzzle_key"])
            url = f"/api/games/runs/{run['run']['id']}"
            for _ in range(checks):
                client.post(f"{url}/check", json={"entries": data["givens"]})
            later(10_000 if client is a else 60_000)
            client.post(f"{url}/solve", json={"entries": data["solution"]})
        # Alpha was faster, Bravo needed no check
        self.assertEqual([r["name"] for r in self.board(a, "sudoku-daily")["rows"]], ["Alpha", "Bravo"])
        self.assertEqual([r["name"] for r in self.board(a, "sudoku-clean")["rows"]], ["Bravo", "Alpha"])

    def test_sudoku_free_games(self):
        a = self.user("Alpha")
        first = self.start(a, "sudoku", mode="free", difficulty="easy")
        self.assertEqual(first["run"]["mode"], "free")
        self.assertEqual(self.start(a, "sudoku", mode="free", difficulty="easy")["run"]["id"], first["run"]["id"])
        second = self.start(a, "sudoku", mode="free", difficulty="easy", new=True)
        self.assertNotEqual(second["run"]["id"], first["run"]["id"])
        self.assertEqual(gamedb.run(first["run"]["id"])["status"], "abandoned")
        self.assertEqual(a.post("/api/games/sudoku/start", json={"mode": "free", "difficulty": "nope"}).status_code, 400)

        data = gamedb.puzzle(gamedb.run(second["run"]["id"])["puzzle_key"])
        later(65_000)
        a.post(f"/api/games/runs/{second['run']['id']}/solve", json={"entries": data["solution"]})
        rows = self.board(a, "sudoku-easy")["rows"]
        self.assertEqual(len(rows), 1)
        self.assertGreaterEqual(rows[0]["time"], 65_000)
        # free games are not the daily challenge
        self.assertEqual(self.board(a, "sudoku-daily")["rows"], [])
        stats = a.get("/api/games/sudoku/stats").json()
        self.assertEqual(stats["free"]["easy"]["won"], 1)
        self.assertEqual(stats["daily"]["played"], 0)

    # ----- Sudoku replays -----

    @staticmethod
    def moves_for(data: dict, wrong_first: bool = True, upto: int | None = None) -> str:
        """A log that solves the puzzle: a note, a wrong digit, undone and redone and corrected, then
        every free cell (or the first `upto`); one action per second."""
        free = [i for i, c in enumerate(data["givens"]) if c == "0"]
        first, other = free[0], int(data["solution"][free[0]]) % 9 + 1
        items = [("n", first, other)]
        if wrong_first:
            items += [("p", first, other), ("u",), ("r",), ("p", first, 0)]
        items += [("p", i, int(data["solution"][i])) for i in free[:upto]]
        # "a": ten tenths of a second after the action before
        return ",".join("a" + item[0] + (f"{_b36(item[1])}{item[2]}" if len(item) > 1 else "") for item in items)

    def finish_sudoku(self, client: TestClient, solve: bool = True, moves: str | None = None, **start) -> dict:
        run = self.start(client, "sudoku", **start)
        data = gamedb.puzzle(gamedb.run(run["run"]["id"])["puzzle_key"])
        moves = self.moves_for(data) if moves is None else moves
        later(len(moves.split(",")) * 1000 + 1000)
        url = f"/api/games/runs/{run['run']['id']}"
        if solve:
            res = client.post(f"{url}/solve", json={"entries": data["solution"], "moves": moves})
        else:
            res = client.post(f"{url}/give-up", json={"moves": moves})
        self.assertEqual(res.status_code, 200, res.text)
        return {"id": run["run"]["id"], "data": data, "moves": moves}

    def test_replay_is_kept_and_rebuilt(self):
        a = self.user("Alpha")
        done = self.finish_sudoku(a)
        state = json.loads(gamedb.run(done["id"])["state"])
        self.assertEqual(state["moves"], done["moves"])
        free = done["data"]["givens"].count("0")
        self.assertEqual(state["moveCount"], free + 5)  # every free cell, the note, the wrong digit, undo, redo, clearing it
        replay = a.get(f"/api/games/sudoku/replays/{done['id']}").json()
        self.assertEqual((replay["name"], replay["solved"], replay["mode"]), ("Alpha", True, "daily"))
        # the log played again ends on the solution, the undo and redo included
        grid = sudoku.play_moves(replay["givens"], sudoku.parse_moves(replay["moves"]))
        self.assertEqual(grid[0], replay["solution"])
        rows = a.get("/api/games/sudoku/replays").json()["replays"]
        self.assertEqual([(r["name"], r["moves"], r["solved"], r["me"]) for r in rows], [("Alpha", free + 5, True, True)])

    def test_manipulated_logs_are_left_out(self):
        a, b, c = self.user("Alpha"), self.user("Bravo"), self.user("Charlie")
        # stops before the end, so it doesn't solve: the solve counts, the replay is dropped
        run = self.start(a, "sudoku")
        data = gamedb.puzzle(gamedb.run(run["run"]["id"])["puzzle_key"])
        self.finish_sudoku(a, moves=self.moves_for(data, upto=3))
        # changes a given
        given = next(i for i, ch in enumerate(data["givens"]) if ch != "0")
        self.finish_sudoku(b, moves=self.moves_for(data) + f",1p{_b36(given)}5")
        # claims more time than the run took
        self.finish_sudoku(c, moves="zzzz" + self.moves_for(data)[1:])
        for name in ("Alpha", "Bravo", "Charlie"):
            run_id = gamedb.daily_run(db.user_by_name(name)["id"], sudoku.daily_key(daily.today()))["id"]
            self.assertNotIn("moves", json.loads(gamedb.run(run_id)["state"]), name)
            self.assertEqual(gamedb.run(run_id)["status"], "won")
        self.assertEqual(a.get("/api/games/sudoku/replays").json()["replays"], [])
        for bad in ("", "1q005", "1p9z5", "1n000", ",".join(["1c"] * (sudoku.MAX_MOVES + 1))):
            self.assertIsNone(sudoku.parse_moves(bad), bad)

    def test_todays_replays_wait_for_your_own_game(self):
        a, b = self.user("Alpha"), self.user("Bravo")
        done = self.finish_sudoku(a)
        guest = TestClient(main.app)
        for client in (b, guest):
            res = client.get("/api/games/sudoku/replays").json()
            self.assertEqual((res["replays"], bool(res["locked"])), ([], True))
            self.assertEqual(client.get(f"/api/games/sudoku/replays/{done['id']}").status_code, 403)
        # given up counts as finished, and a given-up game keeps its replay as not solved
        self.finish_sudoku(b, solve=False, moves=None)
        rows = b.get("/api/games/sudoku/replays").json()["replays"]
        self.assertEqual([(r["name"], r["solved"]) for r in rows], [("Alpha", True), ("Bravo", False)])
        # the next day everyone may watch
        at("2026-11-03T08:00:00+01:00")
        res = guest.get("/api/games/sudoku/replays", params={"day": "2026-11-02"}).json()
        self.assertEqual(len(res["replays"]), 2)
        self.assertEqual(guest.get(f"/api/games/sudoku/replays/{done['id']}").status_code, 200)

    def test_hidden_accounts_and_free_replays(self):
        hidden, seen = self.user("Hidden", leaderboards=False), self.user("Seen")
        mine = self.finish_sudoku(hidden, mode="free", difficulty="easy")
        self.finish_sudoku(seen, mode="free", difficulty="hard")
        # someone keeping off the boards is never listed for others, but sees their own replay
        self.assertEqual([r["name"] for r in seen.get("/api/games/sudoku/replays", params={"mode": "free"}).json()["replays"]], ["Seen"])
        own = hidden.get("/api/games/sudoku/replays", params={"mode": "free"}).json()["replays"]
        self.assertEqual(sorted((r["name"], r["me"]) for r in own), [("Hidden", True), ("Seen", False)])
        self.assertEqual(seen.get(f"/api/games/sudoku/replays/{mine['id']}").status_code, 404)
        self.assertEqual(hidden.get(f"/api/games/sudoku/replays/{mine['id']}").status_code, 200)
        res = seen.get("/api/games/sudoku/replays", params={"mode": "free", "level": "easy"}).json()
        self.assertEqual(res["replays"], [])
        self.assertEqual(seen.get("/api/games/sudoku/replays", params={"mode": "free", "level": "nope"}).status_code, 400)
        # free replays are no spoiler: no lock, and they never touch the daily statistics
        self.assertIsNone(res["locked"])
        self.assertEqual(seen.get("/api/games/sudoku/stats").json()["daily"]["played"], 0)

    def test_replays_can_be_switched_off(self):
        a, b = self.user("Alpha"), self.user("Bravo")
        kept = self.finish_sudoku(a, mode="free", difficulty="easy")
        a.post("/api/settings", json={"replays": False})
        # nothing new is kept, also if a log is sent anyway (an old tab)
        later_run = self.finish_sudoku(a, mode="free", difficulty="medium")
        self.assertNotIn("moves", json.loads(gamedb.run(later_run["id"])["state"]))
        # the one kept before is hidden from others, not from its player
        self.assertEqual(b.get("/api/games/sudoku/replays", params={"mode": "free"}).json()["replays"], [])
        self.assertEqual(b.get(f"/api/games/sudoku/replays/{kept['id']}").status_code, 404)
        self.assertEqual(a.get(f"/api/games/sudoku/replays/{kept['id']}").status_code, 200)
        self.assertEqual([r["id"] for r in a.get("/api/games/sudoku/replays", params={"mode": "free"}).json()["replays"]], [kept["id"]])
        # switched on again, it is back
        a.post("/api/settings", json={"replays": True})
        self.assertEqual([r["name"] for r in b.get("/api/games/sudoku/replays", params={"mode": "free"}).json()["replays"]], ["Alpha"])

    def test_guests_keep_no_replay(self):
        guest = TestClient(main.app)
        run = self.start(guest, "sudoku")
        data = gamedb.puzzle(gamedb.run(run["run"]["id"])["puzzle_key"])
        later(60_000)
        res = guest.post(f"/api/games/runs/{run['run']['id']}/solve", json={"entries": data["solution"], "moves": self.moves_for(data)},
                         headers={"x-run-token": run["run"]["token"]})
        self.assertEqual(res.status_code, 200)
        self.assertNotIn("moves", json.loads(gamedb.run(run["run"]["id"])["state"]))

    def test_give_up_shows_the_solution(self):
        a = self.user("Alpha")
        run = self.start(a, "sudoku")
        res = a.post(f"/api/games/runs/{run['run']['id']}/give-up").json()
        self.assertEqual(res["run"]["status"], "lost")
        self.assertIsNotNone(res["puzzle"]["solution"])
        self.assertEqual(self.board(a, "sudoku-daily")["rows"], [])

    # ----- Zip -----

    def test_zip(self):
        a = self.user("Alpha")
        run = self.start(a, "puzzles")
        self.assertIsNone(run["puzzle"]["solution"])
        self.assertEqual(run["puzzle"]["size"], 6)  # Monday
        data = gamedb.puzzle(gamedb.run(run["run"]["id"])["puzzle_key"])
        url = f"/api/games/runs/{run['run']['id']}"

        hint = a.post(f"{url}/hint", json={"path": data["path"][:3] + [data["path"][10]]}).json()
        self.assertEqual(hint["keep"], 3)
        self.assertEqual(hint["next"][0], data["path"][3])
        self.assertEqual(hint["run"]["hints"], 1)
        self.assertEqual(hint["puzzle"]["path"], data["path"][: 3 + len(hint["next"])])

        res = a.post(f"{url}/path", json={"path": data["path"][::-1]})
        self.assertEqual(res.status_code, 422)
        self.assertEqual(gamedb.run(run["run"]["id"])["attempts"], 1)
        res = a.post(f"{url}/path", json={"path": data["path"]}).json()
        self.assertEqual(res["run"]["status"], "won")
        self.assertEqual(res["puzzle"]["solution"], data["path"])
        rows = self.board(a, "puzzles-fastest")["rows"]
        self.assertEqual((rows[0]["name"], rows[0]["hints"]), ("Alpha", 1))

    def test_zip_puzzle_is_valid(self):
        data = games._make_daily("puzzles", "2026-11-02")
        self.assertIsNone(zipgame.problem(data["path"], data))

    # ----- Snake -----

    def test_snake_is_replayed(self):
        a = self.user("Alpha")
        run = a.post("/api/games/snake/start", json={"mode": "endless"}).json()
        seed = run["puzzle"]["seed"]
        url = f"/api/games/runs/{run['run']['id']}/end"
        result = snake.simulate(seed, [], 100)
        # faster than real time is refused
        later(result["durationMs"] // 10)
        self.assertEqual(a.post(url, json={"inputs": "", "ticks": result["ticks"] + 40}).status_code, 422)
        later(result["durationMs"] + 4000)
        self.assertEqual(a.post(url, json={"inputs": "", "ticks": result["ticks"] + 3}).status_code, 422)
        res = a.post(url, json={"inputs": "", "ticks": result["ticks"]}).json()
        self.assertEqual(res["run"]["status"], "done")
        self.assertEqual(res["run"]["score"], result["score"])
        self.assertEqual(res["run"]["durationMs"], result["durationMs"])
        # sent again: the first one counted
        self.assertEqual(a.post(url, json={"inputs": "", "ticks": result["ticks"]}).json()["run"]["score"], result["score"])
        rows = self.board(a, "snake-score")["rows"]
        self.assertEqual((rows[0]["name"], rows[0]["score"]), ("Alpha", result["score"]))
        self.assertEqual(a.get("/api/games/snake/stats").json()["snake"]["games"], 1)

    def test_snake_best_per_player(self):
        a = self.user("Alpha")
        for _ in range(3):
            run = a.post("/api/games/snake/start", json={"mode": "endless"}).json()
            result = snake.simulate(run["puzzle"]["seed"], [], 100)
            later(result["durationMs"] + 1000)
            a.post(f"/api/games/runs/{run['run']['id']}/end", json={"inputs": "", "ticks": result["ticks"]})
        self.assertEqual(len(self.board(a, "snake-score")["rows"]), 1)
        self.assertEqual(len(self.board(a, "snake-survival")["rows"]), 1)

    # ----- account -----

    # ----- Pixelsweeper (Minesweeper) -----

    def test_minesweeper_daily_is_shared_and_starts_open(self):
        a, b = self.user("Alpha"), self.user("Bravo")
        peek = a.post("/api/games/pixelsweeper/start", json={"mode": "daily", "peek": True}).json()
        self.assertIsNone(peek["run"])
        self.assertEqual(peek["difficulty"], "easy")  # Monday
        self.assertNotIn("puzzle", peek)
        ra, rb = self.start(a, "pixelsweeper"), self.start(b, "pixelsweeper")
        self.assertEqual(ra["puzzle"]["cells"], rb["puzzle"]["cells"])
        self.assertEqual(self.mines_of(ra), self.mines_of(rb))
        self.assertEqual(ra["run"]["difficulty"], "easy")
        self.assertEqual((ra["puzzle"]["width"], ra["puzzle"]["height"], ra["puzzle"]["mines"]), (9, 9, 10))
        # the opening is uncovered, nothing tells where the mines are
        cells = ra["puzzle"]["cells"]
        self.assertGreater(sum(c.isdigit() for c in cells), 1)
        self.assertFalse(set(cells) - set(".012345678"))
        self.assertIsNone(ra["puzzle"]["bbbv"])
        self.assertEqual(cells[ra["puzzle"]["start"]], "0")
        # starting again continues the same run
        self.assertEqual(self.start(a, "pixelsweeper")["run"]["id"], ra["run"]["id"])

    def test_minesweeper_daily_win(self):
        a = self.user("Alpha")
        run = self.start(a, "pixelsweeper")
        board, mines = self.mines_of(run)
        later(42_000)
        safe_flag = next(i for i, c in enumerate(run["puzzle"]["cells"]) if c == "." and i not in mines)
        # a flag on a safe cell is taken back before the end and never counts
        self.assertEqual(self.sweep(a, run, [f"f{safe_flag}", f"f{safe_flag}"]).status_code, 200)
        res = self.clear(a, run, flags=3)
        self.assertEqual(res["run"]["status"], "won")
        self.assertAlmostEqual(res["run"]["durationMs"], 42_000, delta=1000)
        self.assertEqual(res["streak"]["current"], 1)
        # every click that changed the board counts, the opening doesn't
        row = gamedb.run(run["run"]["id"])
        # clear() sends 3 flags and every covered safe cell; one that an opening already uncovered is no click
        opening = minesweeper.initial_state(board)
        covered = [f"r{i}" for i, c in enumerate(opening["cells"]) if c == "." and i not in mines]
        _state, clicks = minesweeper.play(opening, board, minesweeper.parse_moves([f"f{i}" for i in sorted(mines)[:3]] + covered, board))
        self.assertEqual(row["attempts"], 2 + clicks)
        self.assertEqual((row["score"], row["mistakes"]), (3, 0))
        # the end shows everything
        self.assertEqual(res["puzzle"]["found"], 3)
        self.assertEqual(res["puzzle"]["bbbv"], board["bbbv"])
        self.assertEqual(res["puzzle"]["cells"].count("*") + res["puzzle"]["cells"].count("F"), 10)
        # over is over
        self.assertEqual(self.sweep(a, run, ["r0"]).status_code, 409)
        rows = self.board(a, "pixelsweeper-fastest")["rows"]
        self.assertEqual((rows[0]["name"], rows[0]["time"], rows[0]["clicks"]), ("Alpha", row["duration_ms"], row["attempts"]))
        alltime = self.board(a, "pixelsweeper-alltime")["rows"][0]
        self.assertEqual((alltime["level"], alltime["date"]), ("easy", "2026-11-02"))
        self.assertEqual(a.get("/api/games/today").json()["games"]["pixelsweeper"]["status"], "won")

    def test_minesweeper_mine_ends_the_game(self):
        a = self.user("Alpha")
        run = self.start(a, "pixelsweeper")
        _board, mines = self.mines_of(run)
        mine, other = sorted(mines)[:2]
        res = self.sweep(a, run, [f"f{other}", f"r{mine}", f"r{other}"]).json()
        self.assertEqual(res["run"]["status"], "lost")
        cells = res["puzzle"]["cells"]
        self.assertEqual(cells[mine], "X")
        self.assertEqual(cells[other], "F")  # the move after the end never happened
        self.assertEqual((res["puzzle"]["found"], res["puzzle"]["exploded"]), (1, 1))
        row = gamedb.run(run["run"]["id"])
        self.assertEqual((row["attempts"], row["score"], row["mistakes"]), (2, 1, 1))
        self.assertEqual(a.get("/api/games/pixelsweeper/stats").json()["streak"]["current"], 0)
        self.assertEqual(self.board(a, "pixelsweeper-fastest")["rows"], [])
        self.assertEqual(self.board(a, "pixelsweeper-mines")["rows"][0]["mines"], 1)

    def test_minesweeper_daily_changes_at_midnight_in_berlin(self):
        a = self.user("Alpha")
        monday = self.start(a, "pixelsweeper")
        # 23:59:59 in Berlin is still Monday: same run
        at("2026-11-02T23:59:59+01:00")
        self.assertEqual(self.sweep(a, monday, ["f0"]).status_code, 200)
        # a second later it is Tuesday: Monday's board can't be played any more, a new one waits
        at("2026-11-03T00:00:01+01:00")
        self.assertEqual(self.sweep(a, monday, ["f0"]).status_code, 409)
        tuesday = self.start(a, "pixelsweeper")
        self.assertNotEqual(tuesday["run"]["id"], monday["run"]["id"])
        self.assertEqual((tuesday["run"]["day"], tuesday["run"]["difficulty"]), ("2026-11-03", "medium"))
        self.assertNotEqual(self.mines_of(tuesday)[1], self.mines_of(monday)[1])
        games.housekeeping(force=True)
        self.assertEqual(gamedb.run(monday["run"]["id"])["status"], "abandoned")

    def test_minesweeper_moves_are_checked(self):
        a, b = self.user("Alpha"), self.user("Bravo")
        run = self.start(a, "pixelsweeper")
        for moves in (["r81"], ["z1"], ["r1"] * (minesweeper.MOVES_MAX + 1), [1]):
            self.assertIn(self.sweep(a, run, moves).status_code, (400, 422))
        # nobody plays someone else's run, and other games have no sweep
        self.assertEqual(self.sweep(b, run, ["r0"]).status_code, 404)
        self.assertEqual(self.sweep(a, self.start(a, "puzzles"), ["r0"]).status_code, 400)
        # the first click only exists in free games
        res = a.post("/api/games/pixelsweeper/start", json={"mode": "daily", "reveal": 3})
        self.assertEqual(res.status_code, 400)

    def test_minesweeper_free_starts_with_the_first_click(self):
        a = self.user("Alpha")
        url = "/api/games/pixelsweeper/start"
        self.assertEqual(a.post(url, json={"mode": "free", "difficulty": "hard"}).status_code, 400)
        self.assertEqual(a.post(url, json={"mode": "free", "difficulty": "expert", "reveal": 0}).status_code, 400)
        self.assertEqual(a.post(url, json={"mode": "free", "difficulty": "easy", "reveal": 81}).status_code, 400)
        peek = a.post(url, json={"mode": "free", "difficulty": "hard", "peek": True}).json()
        self.assertIsNone(peek["run"])
        self.assertEqual((peek["puzzle"]["width"], peek["puzzle"]["height"], peek["puzzle"]["cells"]), (22, 22, "." * 484))
        # the corners and the middle
        for first in (0, 21, 242, 483):
            run = a.post(url, json={"mode": "free", "difficulty": "hard", "reveal": first, "new": True}).json()
            self.assertEqual(run["run"]["difficulty"], "hard")
            # never a mine, always an opening
            self.assertEqual(run["puzzle"]["cells"][first], "0")
            self.assertEqual(run["run"]["attempts"], 1)
            self.assertEqual(run["run"]["status"], "playing")
        # the open one continues, also from a peek; `new` leaves it behind
        again = a.post(url, json={"mode": "free", "difficulty": "hard", "peek": True}).json()
        self.assertEqual(again["run"]["id"], run["run"]["id"])
        statuses = [r["status"] for r in _all("SELECT status FROM runs WHERE game = 'pixelsweeper' ORDER BY started_ms")]
        self.assertEqual(statuses, ["abandoned", "abandoned", "abandoned", "playing"])
        # the daily is left alone
        self.assertIsNone(a.post(url, json={"mode": "daily", "peek": True}).json()["run"])

    def test_minesweeper_free_boards_and_stats(self):
        a, b = self.user("Alpha"), self.user("Bravo")
        url = "/api/games/pixelsweeper/start"
        for client, wait in ((a, 30_000), (a, 20_000), (b, 25_000)):
            run = client.post(url, json={"mode": "free", "difficulty": "easy", "reveal": 40, "new": True}).json()
            later(wait)
            if run["run"]["status"] == "playing":
                self.assertEqual(self.clear(client, run, flags=2)["run"]["status"], "won")
        lost = a.post(url, json={"mode": "free", "difficulty": "medium", "reveal": 0, "new": True}).json()
        later(5_000)
        _board, mines = self.mines_of(lost)
        self.sweep(a, lost, [f"r{min(mines)}"])
        rows = self.board(a, "pixelsweeper-easy")["rows"]
        # the best time per player
        self.assertEqual([r["name"] for r in rows], ["Alpha", "Bravo"])
        for row, expected in zip(rows, (20_000, 25_000)):
            self.assertAlmostEqual(row["time"], expected, delta=1000)
        self.assertEqual(self.board(a, "pixelsweeper-medium")["rows"], [])
        stats = a.get("/api/games/pixelsweeper/stats").json()
        self.assertEqual(stats["streak"]["current"], 0)
        totals = stats["minesweeper"]
        self.assertEqual((totals["played"], totals["won"], totals["lost"], totals["winRate"]), (3, 2, 1, 67))
        self.assertEqual((totals["found"], totals["exploded"]), (4, 1))
        self.assertAlmostEqual(totals["totalMs"], 55_000, delta=2000)
        self.assertAlmostEqual(totals["averageMs"], 25_000, delta=1000)
        easy = totals["levels"]["easy"]
        self.assertEqual((easy["played"], easy["won"]), (2, 2))
        self.assertAlmostEqual(easy["bestMs"], 20_000, delta=1000)
        self.assertAlmostEqual(easy["averageMs"], 25_000, delta=1000)
        self.assertEqual(totals["levels"]["medium"]["won"], 0)
        # nobody else's games count: Bravo has his own
        self.assertEqual(b.get("/api/games/pixelsweeper/stats").json()["minesweeper"]["played"], 1)
        mines_board = self.board(a, "pixelsweeper-mines")["rows"]
        self.assertEqual([(r["name"], r["mines"], r["wins"]) for r in mines_board], [("Alpha", 4, 2), ("Bravo", 2, 1)])

    def test_minesweeper_guests(self):
        guest = TestClient(main.app)
        run = self.start(guest, "pixelsweeper")
        token = run["run"]["token"]
        self.assertEqual(self.sweep(guest, run, ["f0"]).status_code, 404)  # no token, no move
        self.assertEqual(self.clear(guest, run, token=token)["run"]["status"], "won")
        rows = self.board(guest, "pixelsweeper-guests")["rows"]
        self.assertTrue(rows[0]["guest"])
        self.assertEqual(self.board(guest, "pixelsweeper-fastest")["rows"], [])
        # a free game works for guests too, with its token
        free = guest.post("/api/games/pixelsweeper/start", json={"mode": "free", "difficulty": "easy", "reveal": 0}).json()
        self.assertIn("token", free["run"])
        self.assertEqual(self.sweep(guest, free, ["f80"], token=free["run"]["token"]).status_code, 200)

    def test_minesweeper_clicks_board_and_export(self):
        a, b = self.user("Alpha"), self.user("Bravo")
        for client, flags, wait in ((a, 5, 10_000), (b, 0, 30_000)):
            run = self.start(client, "pixelsweeper")
            later(wait)
            self.clear(client, run, flags=flags)
        self.assertEqual([r["name"] for r in self.board(a, "pixelsweeper-fastest")["rows"]], ["Alpha", "Bravo"])
        # Bravo opened without flags: fewer clicks
        self.assertEqual([r["name"] for r in self.board(a, "pixelsweeper-clicks")["rows"]], ["Bravo", "Alpha"])
        # a free game going keeps its mines out of the export, a finished one may show them
        a.post("/api/games/pixelsweeper/start", json={"mode": "free", "difficulty": "easy", "reveal": 40})
        games_export = a.get("/api/export").json()["spiele"]["partien"]
        going = next(g for g in games_export if g["spiel"] == "pixelsweeper" and g["status"] == "playing")
        self.assertNotIn("board", going["spielstand"])

    def test_export_and_delete(self):
        a = self.user("Alpha")
        self.solve_wordle(a)
        export = a.get("/api/export").json()
        self.assertEqual(export["spiele"]["partien"][0]["spiel"], "wordle")
        self.assertEqual(export["spiele"]["serien"][0]["aktuell"], 1)
        user_id = db.user_by_name("Alpha")["id"]
        a.post("/api/delete", json={"password": PASSWORD})
        self.assertEqual(_all("SELECT * FROM runs WHERE user_id = ?", user_id), [])
        self.assertEqual(_all("SELECT * FROM streaks WHERE user_id = ?", user_id), [])

    def test_today_overview(self):
        a = self.user("Alpha")
        self.solve_wordle(a)
        data = a.get("/api/games/today").json()
        self.assertEqual(data["today"], "2026-11-02")
        self.assertEqual(data["games"]["wordle"]["status"], "won")
        self.assertEqual(data["games"]["wordle"]["streak"], 1)
        self.assertIsNone(data["games"]["sudoku"]["status"])
        self.assertNotIn("status", TestClient(main.app).get("/api/games/today").json()["games"]["wordle"])

    def test_unknown_game_and_mode(self):
        client = TestClient(main.app)
        self.assertEqual(client.post("/api/games/chess/start", json={"mode": "daily"}).status_code, 404)
        self.assertEqual(client.post("/api/games/wordle/start", json={"mode": "free"}).status_code, 400)
        self.assertEqual(client.get("/api/games/runs/nope").status_code, 404)

    def test_state_is_checked(self):
        a = self.user("Alpha")
        run = self.start(a, "puzzles")
        url = f"/api/games/runs/{run['run']['id']}/state"
        self.assertEqual(a.post(url, json={"state": {"path": [0, 1, 2]}}).status_code, 200)
        self.assertEqual(a.post(url, json={"state": {"path": [999]}}).status_code, 400)
        wordle_run = self.start(a, "wordle")
        self.assertEqual(a.post(f"/api/games/runs/{wordle_run['run']['id']}/state", json={"state": {}}).status_code, 400)
        self.assertEqual(json.loads(gamedb.run(run["run"]["id"])["state"])["path"], [0, 1, 2])


if __name__ == "__main__":
    unittest.main()
