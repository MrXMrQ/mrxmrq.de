"""Tests of the Gamecenter: rewards, wallet, quests, badges, slot machine, notifications, profiles.

    cd app/api && .venv/bin/python -m unittest -v test_gamecenter
"""

import json
import os
import random
import secrets
import tempfile
import time
import unittest
from datetime import datetime
from unittest import mock

os.environ.setdefault("ACCOUNTS_PEPPER", secrets.token_hex(32))
os.environ.setdefault("ACCOUNTS_DB", os.path.join(tempfile.mkdtemp(), "test.db"))
os.environ.setdefault("COOKIE_SECURE", "0")

from fastapi.testclient import TestClient  # noqa: E402

import daily  # noqa: E402
import db  # noqa: E402
import gamedb  # noqa: E402
import games  # noqa: E402
import gamify  # noqa: E402
import gcroutes  # noqa: E402
import main  # noqa: E402
import quests  # noqa: E402
import rewards  # noqa: E402
import slots  # noqa: E402
import snake  # noqa: E402
import wallet  # noqa: E402
import wordle  # noqa: E402
from db import _all, _one, _run  # noqa: E402

PASSWORD = "gutesPasswort9"
MONDAY = "2026-11-02T10:00:00+01:00"


def at(when: str) -> None:
    target = int(datetime.fromisoformat(when).timestamp() * 1000)
    daily.offset_ms = target - time.time_ns() // 1_000_000


def later(ms: int) -> None:
    daily.offset_ms += ms


def run_row(**fields) -> dict:
    row = {"game": "sudoku", "mode": "daily", "status": "won", "difficulty": "medium", "duration_ms": 600_000,
           "attempts": 1, "mistakes": 0, "hints": 0, "score": None}
    row.update(fields)
    return row


class RewardRulesTest(unittest.TestCase):
    """The calculation alone (rewards.py), without a database."""

    def test_harder_and_faster_pays_more(self):
        easy = rewards.total(rewards.for_run(run_row(difficulty="easy", duration_ms=900_000)))
        hard = rewards.total(rewards.for_run(run_row(difficulty="hard", duration_ms=2_400_000)))
        self.assertGreater(hard, easy)
        slow = rewards.total(rewards.for_run(run_row(duration_ms=1_500_000)))
        fast = rewards.total(rewards.for_run(run_row(duration_ms=300_000)))
        self.assertGreater(fast, slow)
        self.assertIn("speed", [line["id"] for line in rewards.for_run(run_row(duration_ms=300_000))])
        messy = rewards.total(rewards.for_run(run_row(duration_ms=1_500_000, mistakes=2)))
        self.assertGreater(slow, messy)  # the clean bonus only without mistakes
        self.assertNotIn("clean", [line["id"] for line in rewards.for_run(run_row(mistakes=1))])
        self.assertNotIn("clean", [line["id"] for line in rewards.for_run(run_row(hints=1))])

    def test_daily_pays_more_than_free(self):
        daily_ = rewards.total(rewards.for_run(run_row()))
        free = rewards.total(rewards.for_run(run_row(mode="free")))
        self.assertGreater(daily_, free)

    def test_nothing_for_abandoned_or_short_losses(self):
        self.assertEqual(rewards.for_run(run_row(status="abandoned")), [])
        self.assertEqual(rewards.for_run(run_row(status="lost", duration_ms=5_000)), [])
        self.assertEqual(rewards.for_run(run_row(status="lost", mode="free", duration_ms=900_000)), [])
        self.assertEqual(rewards.total(rewards.for_run(run_row(status="lost", duration_ms=900_000))), rewards.LOSS_COINS)

    def test_wordle_by_tries(self):
        one = rewards.total(rewards.for_run(run_row(game="wordle", difficulty=None, attempts=1)))
        six = rewards.total(rewards.for_run(run_row(game="wordle", difficulty=None, attempts=6)))
        base = rewards.RUNS[("wordle", "daily")].base
        self.assertEqual(six, base)
        self.assertEqual(one, base + 5 * rewards.WORDLE_TRY)

    def test_snake_by_score_with_personal_best(self):
        row = run_row(game="snake", mode="endless", status="done", score=30, difficulty=None)
        coins = 30 // rewards.SNAKE_PER * rewards.SNAKE_COINS  # 45 for 30 points
        self.assertEqual(rewards.total(rewards.for_run(row, best_before=40)), coins)
        self.assertEqual(rewards.total(rewards.for_run(row, best_before=20)), coins + rewards.SNAKE_BEST)
        self.assertEqual(rewards.total(rewards.for_run({**row, "score": 400}, best_before=0)), rewards.SNAKE_MAX + rewards.SNAKE_BEST)
        self.assertEqual(rewards.total(rewards.for_run({**row, "score": 400})), rewards.SNAKE_MAX)  # the first round: no best to beat
        self.assertEqual(rewards.for_run({**row, "score": 1}), [])

    def test_free_play_after_the_daily_count_pays_a_fifth(self):
        full = rewards.total(rewards.for_run(run_row(mode="free", difficulty="expert", duration_ms=700_000)))
        late = rewards.total(rewards.for_run(run_row(mode="free", difficulty="expert", duration_ms=700_000), late=True))
        self.assertEqual(late, int(full * rewards.LATE_RATE))
        # the daily puzzle is once a day anyway
        self.assertEqual(rewards.for_run(run_row(), late=True), rewards.for_run(run_row()))

    def test_catalog_ranges_match_the_calculation(self):
        cat = rewards.catalog()["games"]
        best = rewards.total(rewards.for_run(run_row(difficulty="expert", duration_ms=1, mode="daily")))
        self.assertEqual(cat["sudoku"]["daily"]["max"], best)
        self.assertEqual(cat["sudoku"]["daily"]["min"], rewards.total(rewards.for_run(run_row(difficulty="easy", duration_ms=10**9, mistakes=1))))
        self.assertEqual(cat["wordle"]["daily"]["max"], rewards.RUNS[("wordle", "daily")].base + 5 * rewards.WORDLE_TRY)
        for game in ("chess", "pixel-pasch", "pixel-ships", "snake", "puzzles", "pixelsweeper"):
            self.assertIn(game, cat)

    def test_levels(self):
        self.assertEqual(gamify.level(0)["level"], 1)
        self.assertEqual(gamify.level(24)["level"], 1)
        self.assertEqual(gamify.level(25)["level"], 2)
        self.assertEqual(gamify.level(100)["level"], 3)
        for earned in range(0, 20000, 7):
            lv = gamify.level(earned)
            self.assertLessEqual(lv["from"], earned)
            self.assertLess(earned, lv["to"])


class SlotRulesTest(unittest.TestCase):
    def test_house_keeps_a_little(self):
        rtp = slots.rtp()
        self.assertLess(rtp, 0.97)
        self.assertGreater(rtp, 0.85)
        self.assertAlmostEqual(sum(slots.odds().values()), 1.0)

    def test_outcomes(self):
        self.assertEqual(slots.outcome(("diamond",) * 3), (slots.PAYS_3["diamond"], "jackpot"))
        self.assertEqual(slots.outcome(("skull",) * 3), (0, "died"))
        self.assertEqual(slots.outcome(("star", "star", "bell")), (slots.PAYS_2["star"], "pair"))
        self.assertEqual(slots.outcome(("diamond", "bell", "star")), (slots.DIAMOND_FIRST, "first"))
        self.assertEqual(slots.outcome(("bell", "star", "star")), (0, None))
        # every symbol on the reels can come up
        seen = {s for _ in range(400) for s in slots.spin(random.Random(_))}
        self.assertEqual(seen, set(slots.SYMBOLS))

    def test_jackpot_is_rare(self):
        self.assertLess(slots.odds()[("diamond",) * 3], 1 / 1000)


class GamecenterTest(unittest.TestCase):
    def setUp(self):
        for limiter in [*main.limits.values(), *games.limits.values(), *gcroutes.limits.values()]:
            limiter._hits.clear()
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

    def uid(self, name: str) -> int:
        return db.user_by_name(name)["id"]

    def solve_wordle(self, client: TestClient, misses: int = 0) -> dict:
        run = client.post("/api/games/wordle/start", json={"mode": "daily"}).json()
        answer = wordle.answer(daily.today())
        for word in [w for w in sorted(wordle.ALLOWED) if w != answer][:misses]:
            client.post(f"/api/games/runs/{run['run']['id']}/guess", json={"word": word})
        res = client.post(f"/api/games/runs/{run['run']['id']}/guess", json={"word": answer})
        self.assertEqual(res.status_code, 200, res.text)
        return res.json()

    def tx_sum(self, user_id: int) -> int:
        return _one("SELECT COALESCE(SUM(amount), 0) FROM coin_tx WHERE user_id = ?", user_id)[0]

    # ----- the full way of a solved puzzle -----

    def test_solved_puzzle_pays_once_and_completes_quests(self):
        a = self.user("Alpha")
        a.get("/api/gc/me")  # the account is known to the Gamecenter (no catch-up later)
        res = self.solve_wordle(a, misses=1)
        reward = res["reward"]
        self.assertEqual(reward["coins"], rewards.RUNS[("wordle", "daily")].base + 4 * rewards.WORDLE_TRY)
        self.assertEqual([line["id"] for line in reward["lines"]], ["base", "tries"])
        # the result card asks again: the same reward, not a second one
        again = a.get(f"/api/games/runs/{res['run']['id']}").json()
        self.assertEqual(again["reward"]["coins"], reward["coins"])
        # the winning word sent again changes nothing
        self.assertEqual(a.post(f"/api/games/runs/{res['run']['id']}/guess", json={"word": "crane"}).status_code, 409)
        # and the hook called twice neither
        gamify.run_finished(gamedb.run(res["run"]["id"]))
        uid = self.uid("Alpha")
        self.assertEqual(_one("SELECT COUNT(*) FROM coin_tx WHERE user_id = ? AND kind = 'play:wordle'", uid)[0], 1)

        me = a.get("/api/gc/me").json()
        notes = [n for n in me["notifications"] if n["kind"] == "quest"]
        self.assertIn("wordle-first", [n["data"]["id"] for n in notes])
        first = next(n for n in notes if n["data"]["id"] == "wordle-first")
        self.assertEqual(first["data"]["coins"], quests.RARITY_COINS["common"])
        self.assertTrue(_one("SELECT 1 FROM badges WHERE user_id = ? AND badge = 'wordle-first'", uid))
        # the balance is exactly the sum of the bookings
        self.assertEqual(me["balance"], self.tx_sum(uid))
        self.assertEqual(me["earned"], me["balance"])
        self.assertEqual(me["unseen"], len(me["notifications"]))
        self.assertEqual(a.post("/api/gc/notifications/seen", json={"upTo": me["notifications"][-1]["id"]}).json()["unseen"], 0)
        # only newer ones when asked with `after`
        self.assertEqual(a.get("/api/gc/me", params={"after": me["notifications"][-1]["id"]}).json()["notifications"], [])

        board = a.get("/api/gc/quests").json()
        perm = {q["id"]: q for q in board["permanent"]}
        self.assertIsNotNone(perm["wordle-first"]["doneAt"])
        self.assertEqual(perm["wordle-30"]["progress"], 1)
        self.assertNotIn("locked", perm["wordle-30"])
        self.assertTrue(perm["sudoku-10"]["locked"])

    def test_guests_get_no_coins(self):
        guest = TestClient(main.app)
        run = guest.post("/api/games/wordle/start", json={"mode": "daily", "guess": wordle.answer(daily.today())}).json()
        self.assertEqual(run["run"]["status"], "won")
        self.assertNotIn("reward", run)
        self.assertEqual(_one("SELECT COUNT(*) FROM coin_tx")[0], 0)
        self.assertEqual(guest.get("/api/gc/me").status_code, 401)
        self.assertEqual(guest.post("/api/gc/slots/spin", json={"bet": 5}).status_code, 401)
        board = guest.get("/api/gc/quests").json()
        self.assertEqual(len(board["daily"]), 3)
        self.assertNotIn("progress", board["daily"][0])

    def test_daily_quests_and_bonus(self):
        a = self.user("Alpha")
        uid = self.uid("Alpha")
        day = daily.today()
        todays = [q.id for q in quests.daily_quests(day)]
        self.assertEqual(len(set(todays)), 3)
        self.assertEqual(todays, [q.id for q in quests.daily_quests(day)])  # the same all day
        with mock.patch.object(quests, "daily_quests", lambda d: [quests.DAILY_BY_ID["d-wordle"],
                                                                  quests.DAILY_BY_ID["d-snake-3"],
                                                                  quests.DAILY_BY_ID["d-two-dailies"]]):
            a.get("/api/gc/me")
            self.solve_wordle(a)
            board = a.get("/api/gc/quests").json()
            done = {q["id"]: q["doneAt"] for q in board["daily"]}
            self.assertIsNotNone(done["d-wordle"])
            self.assertIsNone(done["d-snake-3"])
            self.assertIsNone(board["bonus"]["doneAt"])
            self.assertEqual(board["daily"][2]["progress"], 1)
            # three Snake rounds and a second daily puzzle (a Zip, solved through its path)
            for _ in range(3):
                run = a.post("/api/games/snake/start", json={"mode": "endless"}).json()
                result = snake.simulate(run["puzzle"]["seed"], [], 100)
                later(result["durationMs"] + 1000)
                a.post(f"/api/games/runs/{run['run']['id']}/end", json={"inputs": "", "ticks": result["ticks"]})
            zip_run = a.post("/api/games/puzzles/start", json={"mode": "daily"}).json()
            solution = gamedb.puzzle(gamedb.run(zip_run["run"]["id"])["puzzle_key"])["path"]
            self.assertEqual(a.post(f"/api/games/runs/{zip_run['run']['id']}/path", json={"path": solution}).status_code, 200)
            board = a.get("/api/gc/quests").json()
            self.assertTrue(all(q["doneAt"] for q in board["daily"]))
            self.assertIsNotNone(board["bonus"]["doneAt"])
        rows = _all("SELECT quest FROM quests_done WHERE user_id = ? AND period = ?", uid, day)
        self.assertEqual({r[0] for r in rows}, {"d-wordle", "d-snake-3", "d-two-dailies", "d-all"})
        refs = {r[0] for r in _all("SELECT ref FROM coin_tx WHERE user_id = ? AND kind = 'quest'", uid)}
        self.assertIn(f"d-all:{day}", refs)
        self.assertEqual(wallet.balance(uid), self.tx_sum(uid))

    def test_free_play_full_count_per_day(self):
        a = self.user("Alpha")
        uid = self.uid("Alpha")
        paid = []
        for i in range(rewards.FULL_PER_DAY + 2):
            row = gamedb.create_run(f"r{i}", "x", "sudoku", "free", f"k{i}", "easy", daily.today(), uid, None, daily.now_ms() - 600_000, {})
            with db.transaction():
                gamedb.finish(row["id"], "won", daily.now_ms(), {}, attempts=1)
                gamify.run_finished(gamedb.run(row["id"]))
            paid.append(gamify.run_reward(gamedb.run(row["id"]))["coins"])
        self.assertEqual(len(set(paid[: rewards.FULL_PER_DAY])), 1)
        self.assertLess(paid[-1], paid[0])
        self.assertEqual(wallet.balance(uid), self.tx_sum(uid))
        del a

    def test_catch_up_is_silent_with_one_summary(self):
        """Games played before the Gamecenter: badges and coins at once, one notification."""
        a = self.user("Alpha")
        uid = self.uid("Alpha")
        for i in range(3):
            row = gamedb.create_run(f"old{i}", "x", "sudoku", "free", f"o{i}", "hard", daily.shift(daily.today(), -i - 3),
                                    uid, None, daily.now_ms() - 10**9, {})
            gamedb.finish(row["id"], "won", daily.now_ms() - 10**8, {}, attempts=1)
        _run("DELETE FROM wallets WHERE user_id = ?", uid)
        gamify.catch_up()
        notes = gamify.notifications(uid)
        self.assertEqual([n["kind"] for n in notes], ["welcome"])
        self.assertGreaterEqual(notes[0]["data"]["badges"], 2)  # sudoku-first, sudoku-hard
        self.assertEqual(notes[0]["data"]["coins"], wallet.balance(uid))
        self.assertEqual(len(_all("SELECT day FROM active_days WHERE user_id = ?", uid)), 3)
        gamify.catch_up()  # nothing twice
        self.assertEqual(len(gamify.notifications(uid)), 1)
        del a

    # ----- multiplayer -----

    def test_match_rewards(self):
        self.user("Alpha"), self.user("Bravo")
        a, b = self.uid("Alpha"), self.uid("Bravo")
        now = daily.now_ms()
        with db.transaction():
            gamify.match_finished("chess", "g1", "ranked", [
                {"user_id": a, "outcome": "win", "eligible": True},
                {"user_id": b, "outcome": "loss", "eligible": True},
                {"user_id": None, "outcome": "loss", "eligible": True},
            ], now)
        win = rewards.total(rewards.for_match("chess", "ranked", "win"))
        self.assertEqual(wallet.booking(a, "play:chess", "g1")["amount"], win)
        self.assertEqual(wallet.booking(b, "play:chess", "g1")["amount"], rewards.total(rewards.for_match("chess", "ranked", "loss")))
        with db.transaction():  # stored twice: paid once
            gamify.match_finished("chess", "g1", "ranked", [{"user_id": a, "outcome": "win", "eligible": True}], now)
        self.assertEqual(_one("SELECT COUNT(*) FROM coin_tx WHERE user_id = ? AND kind = 'play:chess'", a)[0], 1)
        kinds = [n["data"].get("coins") for n in gamify.notifications(a) if n["kind"] == "reward"]
        self.assertEqual(kinds, [win])
        with db.transaction():  # too short or left: nothing
            gamify.match_finished("pixel-ships", "s1", "classic", [{"user_id": a, "outcome": "win", "eligible": False}], now)
        self.assertIsNone(wallet.booking(a, "play:pixel-ships", "s1"))
        with db.transaction():
            gamify.tournament_finished("pasch", "t1", [(a, 1), (b, 2), (None, 3)], now)
            gamify.tournament_finished("pasch", "t1", [(a, 1)], now)
        self.assertEqual(wallet.booking(a, "tournament", "pasch:t1")["amount"], rewards.TOURNAMENT[1])
        self.assertEqual(wallet.booking(b, "tournament", "pasch:t1")["amount"], rewards.TOURNAMENT[2])
        self.assertEqual(_one("SELECT COUNT(*) FROM coin_tx WHERE kind = 'tournament'")[0], 2)

    def test_matches_pay_through_the_stores(self):
        """The real ends: chessdb, paschdb and shipsdb.finish call the hook in their transaction."""
        import chessdb
        import paschdb
        import shipsdb
        from chessgame import Match, Side
        from chessrules import Position
        from paschgame import Game as PaschGame
        from paschgame import Player as PaschPlayer
        from shipsgame import Game as ShipsGame
        from shipsgame import Player as ShipsPlayer

        self.user("Alpha"), self.user("Bravo")
        a, b = self.uid("Alpha"), self.uid("Bravo")
        now = daily.now_ms()

        moves = ["e2e4", "e7e5", "g1f3", "b8c6", "f1c4", "g8f6", "d2d3", "f8c5", "c2c3", "d7d6"]
        match = Match("c1", "casual", False, Side(a, "Alpha"), Side(b, "Bravo"), None, 0, now, position=Position(moves))
        chessdb.insert_game(match)
        match.finish("1-0", "resign", now)
        self.assertTrue(chessdb.finish(match))
        self.assertFalse(chessdb.finish(match))  # stored once
        self.assertEqual(wallet.booking(a, "play:chess", "c1")["amount"], rewards.total(rewards.for_match("chess", "casual", "win")))
        self.assertIsNotNone(wallet.booking(b, "play:chess", "c1"))
        short = Match("c2", "casual", False, Side(a, "Alpha"), Side(b, "Bravo"), None, 0, now, position=Position(moves[:4]))
        chessdb.insert_game(short)
        short.finish("1-0", "resign", now)
        chessdb.finish(short)
        self.assertIsNone(wallet.booking(a, "play:chess", "c2"))  # resigned after two moves: no coins

        pasch = PaschGame("p1", "casual", [PaschPlayer(a, "Alpha"), PaschPlayer(b, "Bravo")], now)
        paschdb.insert_game(pasch)
        for p, total in zip(pasch.players, (6, 1)):
            p.sheet = {box: total for box in ("ones", "twos", "threes", "fours", "fives", "sixes")}
        pasch.finish("done", now)
        self.assertTrue(paschdb.finish(pasch))
        self.assertEqual(wallet.booking(a, "play:pixel-pasch", "p1")["detail"], json.dumps(
            {"game": "pixel-pasch", "mode": "casual", "outcome": "win", "lines": rewards.for_match("pixel-pasch", "casual", "win")},
            separators=(",", ":")))

        ships = ShipsGame("s1", "classic", [ShipsPlayer(a, "Alpha"), ShipsPlayer(b, "Bravo")], now)
        shipsdb.insert_game(ships)
        ships.turns = 30
        ships.forfeit(1, "left", now)
        self.assertTrue(shipsdb.finish(ships))
        self.assertIsNotNone(wallet.booking(a, "play:pixel-ships", "s1"))
        self.assertIsNone(wallet.booking(b, "play:pixel-ships", "s1"))  # left: nothing
        self.assertEqual(wallet.balance(a), self.tx_sum(a))
        self.assertIn("mp-first", {r[0] for r in _all("SELECT badge FROM badges WHERE user_id = ?", b)})

    def test_stakes_of_matches(self):
        """Every seat pays at the start (all or nothing), the winner takes the pot, a draw or an
        abort gives everything back, and nothing is paid twice."""
        import chessdb
        import paschdb
        import shipsdb
        from chessgame import Match, Side
        from errors import ApiError
        from paschgame import Game as PaschGame
        from paschgame import Player as PaschPlayer
        from shipsgame import Game as ShipsGame
        from shipsgame import Player as ShipsPlayer

        self.user("Alpha"), self.user("Bravo"), self.user("Charlie")
        a, b, c = self.uid("Alpha"), self.uid("Bravo"), self.uid("Charlie")
        now = daily.now_ms()
        for u in (a, b):
            wallet.book(u, 100, "quest", "gift", {}, now)

        # too few coins: nothing is taken, nothing stored
        poor = Match("x1", "casual", False, Side(a, "Alpha"), Side(c, "Charlie"), None, 0, now, stake=50)
        with self.assertRaises(ApiError) as err:
            chessdb.insert_game(poor)
        self.assertIn("Charlie", err.exception.message if hasattr(err.exception, "message") else str(err.exception.args))
        self.assertIsNone(chessdb.game("x1"))
        self.assertEqual(wallet.balance(a), 100)
        with self.assertRaises(ApiError):  # guests never play for coins
            chessdb.insert_game(Match("x2", "casual", False, Side(a, "Alpha"), Side(None, "Gast"), None, 0, now, stake=10))

        # a win: the pot to the winner, once
        win = Match("x3", "casual", False, Side(a, "Alpha"), Side(b, "Bravo"), None, 0, now, stake=50)
        chessdb.insert_game(win)
        self.assertEqual((wallet.balance(a), wallet.balance(b)), (50, 50))
        self.assertEqual(gamify.staked("chess", "x3"), 50)
        win.finish("0-1", "resign", now)
        chessdb.finish(win)
        chessdb.finish(win)
        gamify.settle_stakes("chess", "x3", [b], now)  # settled again: nothing more
        self.assertEqual((wallet.balance(a) - self.rewards_of(a), wallet.balance(b) - self.rewards_of(b)), (50, 150))

        # a draw: both get their stake back
        draw = Match("x4", "casual", False, Side(a, "Alpha"), Side(b, "Bravo"), None, 0, now, stake=25)
        chessdb.insert_game(draw)
        draw.finish("1/2-1/2", "agreement", now)
        chessdb.finish(draw)
        self.assertEqual(wallet.balance(a) - self.rewards_of(a), 50)

        # Pixel-Ships aborted (both gone): stakes back; the game survives a restart with its stake
        ships = ShipsGame("x5", "classic", [ShipsPlayer(a, "Alpha"), ShipsPlayer(b, "Bravo")], now, stake=10)
        shipsdb.insert_game(ships)
        self.assertEqual(shipsdb.load(shipsdb.game("x5"), now).stake, 10)
        ships.finish(None, None, now)
        shipsdb.finish(ships)
        self.assertEqual(wallet.balance(a) - self.rewards_of(a), 50)

        # Pixel-Pasch: a shared first place shares the pot
        wallet.book(c, 30, "quest", "gift", {}, now)
        pasch = PaschGame("x6", "casual", [PaschPlayer(a, "Alpha"), PaschPlayer(b, "Bravo"), PaschPlayer(c, "Charlie")], now, stake=25)
        paschdb.insert_game(pasch)
        for p, total in zip(pasch.players, (5, 5, 1)):
            p.sheet = {"ones": total}
        pasch.finish("done", now)
        paschdb.finish(pasch)
        pots = {r["user_id"]: r["amount"] for r in _all("SELECT user_id, amount FROM coin_tx WHERE kind = 'pot' AND ref = 'pixel-pasch:x6'")}
        self.assertEqual(sorted(pots.values()), [37, 38])
        self.assertEqual(sum(pots.values()), 75)
        for u in (a, b, c):
            self.assertEqual(wallet.balance(u), self.tx_sum(u))
        # stakes and pots never count as earned
        self.assertEqual(wallet.get(c)["earned"], 30 + self.rewards_of(c))

    def test_custom_pot(self):
        """Every player puts in their own amount; the winner takes it all, a draw gives each their
        own back, and a restart keeps the pot."""
        import asyncio

        import chessdb
        import chessroutes
        import paschdb
        import paschroutes
        from chessgame import Match, Side
        from errors import ApiError
        from paschgame import Game as PaschGame
        from paschgame import Player as PaschPlayer

        self.user("Alpha"), self.user("Bravo"), self.user("Charlie")
        a, b, c = self.uid("Alpha"), self.uid("Bravo"), self.uid("Charlie")
        now = daily.now_ms()
        for u in (a, b, c):
            wallet.book(u, 1000, "quest", "gift", {}, now)
        custom = gamify.CUSTOM

        # amounts are checked: only in a custom pot, only accounts, 0 to PLEDGE_MAX
        self.assertEqual(gamify.check_pledge(custom, a, 0), 0)
        for stake, user, amount in ((50, a, 10), (custom, None, 10), (custom, a, -1), (custom, a, gamify.PLEDGE_MAX + 1), (custom, a, "5")):
            with self.assertRaises(ApiError):
                gamify.check_pledge(stake, user, amount)

        # 300 against 0: whoever wins takes 300; staked() says custom, the pot survives a restart
        bet = Match("p1", "casual", False, Side(a, "Alpha"), Side(b, "Bravo"), None, 0, now, stake=custom, pledges=[300, 0])
        chessdb.insert_game(bet)
        self.assertEqual((bet.pot, wallet.balance(a), wallet.balance(b)), (300, 700, 1000))
        self.assertEqual(gamify.staked("chess", "p1"), custom)
        loaded = chessroutes._match_from_row(chessdb.game("p1"), now)
        self.assertEqual((loaded.stake, loaded.pot, loaded.pledges), (custom, 300, [300, 0]))
        bet.finish("0-1", "resign", now)
        chessdb.finish(bet)
        self.assertEqual(wallet.balance(b) - self.rewards_of(b), 1300)

        # too few coins for one's own amount: nothing taken
        with self.assertRaises(ApiError):
            chessdb.insert_game(Match("p2", "casual", False, Side(a, "Alpha"), Side(b, "Bravo"), None, 0, now, stake=custom, pledges=[5000, 1]))
        self.assertIsNone(chessdb.game("p2"))

        # a draw: each gets their own amount back
        draw = Match("p3", "casual", False, Side(a, "Alpha"), Side(b, "Bravo"), None, 0, now, stake=custom, pledges=[40, 70])
        chessdb.insert_game(draw)
        draw.finish("1/2-1/2", "agreement", now)
        chessdb.finish(draw)
        refunds = {r["user_id"]: r["amount"] for r in _all("SELECT user_id, amount FROM coin_tx WHERE kind = 'stake-back' AND ref = 'chess:p3'")}
        self.assertEqual(refunds, {a: 40, b: 70})

        # Pixel-Pasch with three amounts, a shared first place shares the pot of 60
        pasch = PaschGame("p4", "casual", [PaschPlayer(a, "Alpha"), PaschPlayer(b, "Bravo"), PaschPlayer(c, "Charlie")], now,
                          stake=custom, pledges=[30, 20, 10])
        paschdb.insert_game(pasch)
        self.assertEqual(paschdb.load(paschdb.game("p4"), now).pledges, [30, 20, 10])
        for p, total in zip(pasch.players, (1, 5, 5)):
            p.sheet = {"ones": total}
        pasch.finish("done", now)
        paschdb.finish(pasch)
        pots = sorted(r["amount"] for r in _all("SELECT amount FROM coin_tx WHERE kind = 'pot' AND ref = 'pixel-pasch:p4'"))
        self.assertEqual(pots, [30, 30])
        for u in (a, b, c):
            self.assertEqual(wallet.balance(u), self.tx_sum(u))

        # the lobby: each enters their amount, the others confirm again
        host = PaschPlayer(a, "Alpha")
        guest = PaschPlayer(b, "Bravo")
        guest.ready = True
        lobby = paschroutes.Lobby("L1", host, False, now, guests=[guest], stake=custom)
        asyncio.run(paschroutes._lobby_message(lobby, host, {"type": "pledge", "amount": 250}))
        self.assertEqual((lobby.pledges, guest.ready), ({a: 250}, False))
        self.assertEqual([p["pledge"] for p in paschroutes._lobby_view(lobby, guest)["players"]], [250, 0])

    def test_daily_coins(self):
        a = self.user("Alpha")
        uid = self.uid("Alpha")
        a.get("/api/gc/me")
        me = a.get("/api/gc/me").json()["daily"]
        start, step = rewards.DAILY_START, rewards.DAILY_STEP
        self.assertEqual((me["claimed"], me["amount"], me["next"]), (False, start, start + step))
        res = a.post("/api/gc/daily").json()
        self.assertEqual((res["coins"], res["claimed"], res["streak"]), (start, True, 1))
        self.assertEqual(a.post("/api/gc/daily").status_code, 409)  # once a day
        later(24 * 3600_000)
        self.assertEqual(a.post("/api/gc/daily").json()["coins"], start + step)  # day 2 in a row
        later(24 * 3600_000)
        self.assertEqual(a.post("/api/gc/daily").json()["coins"], start + 2 * step)
        later(2 * 24 * 3600_000)  # a day missed: back to the start
        self.assertEqual(a.post("/api/gc/daily").json()["coins"], start)
        # the cap: 20,000 at most
        _run("UPDATE wallets SET daily_streak = 5000 WHERE user_id = ?", uid)
        later(24 * 3600_000)
        self.assertEqual(a.post("/api/gc/daily").json()["coins"], 20_000)
        self.assertEqual(wallet.balance(uid), self.tx_sum(uid))
        self.assertEqual(TestClient(main.app).post("/api/gc/daily").status_code, 401)

    def test_a_pixel_pasch_pays(self):
        self.user("Alpha")
        uid = self.uid("Alpha")
        now = daily.now_ms()
        gamify.pasch_rolled(uid, "g1", 7, now)
        gamify.pasch_rolled(uid, "g1", 7, now)  # the same roll again: nothing more
        gamify.pasch_rolled(None, "g1", 8, now)  # guests get nothing
        paid = [r["amount"] for r in _all("SELECT amount FROM coin_tx WHERE user_id = ? AND kind = 'pasch-roll'", uid)]
        self.assertEqual(paid, [rewards.PASCH_COINS])
        for v in range(9, 9 + rewards.FULL_PER_DAY):  # the daily limit: then a fifth
            gamify.pasch_rolled(uid, "g1", v, now)
        last = _one("SELECT amount FROM coin_tx WHERE user_id = ? AND kind = 'pasch-roll' ORDER BY id DESC LIMIT 1", uid)[0]
        self.assertEqual(last, round(rewards.PASCH_COINS * rewards.LATE_RATE))
        note = _one("SELECT data FROM notifications WHERE user_id = ? AND kind = 'reward' ORDER BY id LIMIT 1", uid)[0]
        self.assertIn('"pasch":true', note)

    def rewards_of(self, user_id: int) -> int:
        """Coins from rewards and quests (not stakes), to compare balances around them."""
        return _one(
            "SELECT COALESCE(SUM(amount), 0) FROM coin_tx WHERE user_id = ? AND (kind LIKE 'play:%' OR (kind = 'quest' AND ref != 'gift'))",
            user_id,
        )[0]

    def test_a_failing_hook_never_spoils_the_game(self):
        a = self.user("Alpha")
        with mock.patch.object(gamify, "evaluate", side_effect=RuntimeError("boom")), self.assertLogs("uvicorn.error", "ERROR"):
            res = self.solve_wordle(a)
        self.assertEqual(res["run"]["status"], "won")
        # the savepoint took the booking back with it, the run stays won
        self.assertEqual(res["reward"], {"coins": 0, "lines": []})
        self.assertEqual(gamedb.run(res["run"]["id"])["status"], "won")

    # ----- slot machine -----

    def test_slot_machine(self):
        a = self.user("Alpha")
        uid = self.uid("Alpha")
        self.assertEqual(a.post("/api/gc/slots/spin", json={"bet": 5}).status_code, 409)  # no coins yet
        wallet.book(uid, 100, "quest", "gift", {}, daily.now_ms())
        self.assertEqual(a.post("/api/gc/slots/spin", json={"bet": 7}).status_code, 400)
        with mock.patch.object(slots, "spin", lambda: ("bell", "star", "heart")):
            res = a.post("/api/gc/slots/spin", json={"bet": 10}).json()
        self.assertEqual((res["spin"]["payout"], res["balance"]), (0, 90))
        # faster than the reels turn: refused, nothing taken
        self.assertEqual(a.post("/api/gc/slots/spin", json={"bet": 10}).status_code, 429)
        self.assertEqual(wallet.balance(uid), 90)
        later(slots.GAP_MS)
        with mock.patch.object(slots, "spin", lambda: ("diamond",) * 3):
            res = a.post("/api/gc/slots/spin", json={"bet": 50}).json()
        jackpot = 50 * slots.PAYS_3["diamond"]
        self.assertEqual(res["spin"]["line"], "jackpot")
        new = [q["id"] for q in res["quests"]]
        self.assertIn("jackpot", new)
        self.assertIn("coins-1000", new)  # the jackpot quest's 1000 coins count as earned
        quest_coins = quests.RARITY_COINS["legendary"] + quests.RARITY_COINS["rare"]
        self.assertEqual(res["balance"], 90 - 50 + jackpot + quest_coins)
        self.assertEqual(wallet.balance(uid), self.tx_sum(uid))
        # a slot win counts as earned with its profit over the bet, like quests
        self.assertEqual(wallet.get(uid)["earned"], 100 + quest_coins + jackpot - 50)
        state = a.get("/api/gc/slots").json()
        self.assertEqual([s["line"] for s in state["spins"]], ["jackpot", None])
        self.assertAlmostEqual(state["table"]["rtp"], slots.rtp(), 3)

    def test_balance_never_goes_below_zero(self):
        self.user("Alpha")
        uid = self.uid("Alpha")
        wallet.book(uid, 30, "quest", "gift", {}, daily.now_ms())
        with self.assertRaises(Exception):
            wallet.book(uid, -31, "slot-bet", "x", {}, daily.now_ms())
        self.assertEqual(wallet.balance(uid), 30)
        self.assertIsNone(wallet.book(uid, 30, "quest", "gift", {}, daily.now_ms()))  # same ref: never twice
        self.assertEqual(wallet.balance(uid), 30)

    # ----- players and privacy -----

    def test_directory_and_profiles(self):
        a, b = self.user("Alpha"), self.user("Hidden", leaderboards=False)
        self.solve_wordle(a)
        self.solve_wordle(b)
        names = [p["name"] for p in a.get("/api/gc/players").json()["players"]]
        self.assertEqual(names, ["Alpha"])
        # the rarest badges first: a Wordle at the first try is epic
        self.assertEqual(a.get("/api/gc/players", params={"q": "alp"}).json()["players"][0]["showcase"], ["wordle-two", "wordle-first"])
        self.assertEqual(a.get("/api/gc/players", params={"q": "zzz"}).json()["players"], [])
        prof = TestClient(main.app).get("/api/gc/players/alpha").json()
        self.assertEqual(prof["name"], "Alpha")
        self.assertNotIn("balance", prof)  # the balance is only for oneself
        self.assertEqual(prof["badges"], 2)
        self.assertEqual(prof["stats"]["wordle"]["won"], 1)
        self.assertIn("balance", a.get("/api/gc/players/Alpha").json())
        # off the leaderboards: no public profile, but one's own
        self.assertEqual(a.get("/api/gc/players/Hidden").status_code, 404)
        self.assertEqual(b.get("/api/gc/players/Hidden").status_code, 200)

    def test_export_and_deletion(self):
        a = self.user("Alpha")
        self.solve_wordle(a)
        export = a.get("/api/export").json()["gamecenter"]
        self.assertGreater(export["coins"]["stand"], 0)
        self.assertTrue(export["buchungen"])
        self.assertEqual(export["abzeichen"][0]["abzeichen"], "wordle-first")
        uid = self.uid("Alpha")
        a.post("/api/delete", json={"password": PASSWORD})
        for table in ("wallets", "coin_tx", "quests_done", "badges", "active_days", "notifications", "slot_spins"):
            self.assertEqual(_one(f"SELECT COUNT(*) FROM {table} WHERE user_id = ?", uid)[0], 0, table)

    def test_catalog_is_public(self):
        cat = TestClient(main.app).get("/api/gc/catalog").json()
        self.assertEqual(len(cat["permanent"]), len(quests.PERMANENT))
        self.assertEqual(cat["slots"]["bets"], list(slots.BETS))
        ids = [q["id"] for q in cat["permanent"]]
        self.assertEqual(len(ids), len(set(ids)))
        for q in quests.PERMANENT:  # chains point at real quests
            self.assertTrue(q.after is None or q.after in quests.BY_ID, q.id)
        self.assertEqual(set(cat["rarities"]), set(quests.RARITIES))


if __name__ == "__main__":
    unittest.main()
