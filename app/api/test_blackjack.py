"""Tests of Blackjack: totals, the dealer, every payout, splits, doubles, insurance, the routes
with their bookings, a hand that survives a reload, the quests and the data export."""

import os
import random
import secrets
import tempfile
import unittest
from unittest import mock

os.environ.setdefault("ACCOUNTS_PEPPER", secrets.token_hex(32))
os.environ.setdefault("ACCOUNTS_DB", os.path.join(tempfile.mkdtemp(), "test.db"))
os.environ.setdefault("COOKIE_SECURE", "0")

from fastapi.testclient import TestClient  # noqa: E402

import blackjack as bj  # noqa: E402
import daily  # noqa: E402
import db  # noqa: E402
import gcroutes  # noqa: E402
import main  # noqa: E402
import wallet  # noqa: E402
from db import _one  # noqa: E402

PASSWORD = "gutesPasswort9"


def stacked(*cards: str):
    """A shoe that deals these cards first (player, dealer, player, dealer's hole card, then the
    draws in order), followed by fives."""
    shoe = ["5C"] * 40 + list(reversed(cards))
    return lambda rng=None: list(shoe)


def deal(bet: int, *cards: str) -> dict:
    with mock.patch.object(bj, "shoe", stacked(*cards)):
        return bj.deal(bet)


def play(state: dict, *moves: str) -> dict:
    for move in moves:
        assert move in bj.actions(state, 10**9), (move, bj.actions(state, 10**9))
        bj.apply(state, move)
    return state


class RulesTest(unittest.TestCase):
    def test_totals(self):
        self.assertEqual(bj.total(["AS", "KD"]), (21, True))
        self.assertEqual(bj.total(["AS", "AD", "9C"]), (21, True))
        self.assertEqual(bj.total(["AS", "AD", "KC"]), (12, False))
        self.assertEqual(bj.total(["TS", "QD", "2C"]), (22, False))
        self.assertTrue(bj.natural(["AH", "JC"]))
        self.assertFalse(bj.natural(["7H", "7C", "7D"]))

    def test_the_shoe(self):
        cards = bj.shoe(random.Random(1))
        self.assertEqual(len(cards), 52 * bj.DECKS)
        self.assertEqual(cards.count("AS"), bj.DECKS)

    def test_blackjack_pays_three_to_two(self):
        s = deal(100, "AS", "9D", "KH", "7C")
        self.assertEqual((s["phase"], bj.label(s), bj.payout(s)), ("done", "blackjack", 250))
        self.assertEqual(s["dealer"], ["9D", "7C"])  # the dealer doesn't draw against a blackjack

    def test_both_blackjack_is_a_push(self):
        s = deal(100, "AS", "KD", "KH", "AC")
        self.assertEqual((bj.label(s), bj.payout(s)), ("push", 100))

    def test_dealer_peeks_under_a_ten(self):
        s = deal(100, "9S", "KD", "9H", "AC")
        self.assertEqual((s["phase"], bj.label(s), bj.payout(s)), ("done", "lose", 0))
        self.assertTrue(bj.view(s)["dealerBlackjack"])

    def test_win_lose_push_bust(self):
        s = play(deal(100, "TS", "TD", "9H", "8C"), "stand")  # 19 against 18
        self.assertEqual((bj.label(s), bj.payout(s)), ("win", 200))
        s = play(deal(100, "TS", "TD", "7H", "8C"), "stand")  # 17 against 18
        self.assertEqual((bj.label(s), bj.payout(s)), ("lose", 0))
        s = play(deal(100, "TS", "TD", "8H", "8C"), "stand")
        self.assertEqual((bj.label(s), bj.payout(s)), ("push", 100))
        s = play(deal(100, "TS", "TD", "6H", "8C", "KH"), "hit")  # 26: lost at once
        self.assertEqual((s["phase"], s["hands"][0]["result"], bj.payout(s)), ("done", "bust", 0))
        self.assertEqual(s["dealer"], ["TD", "8C"])  # nobody left to play against

    def test_dealer_stands_on_soft_17_and_busts(self):
        s = play(deal(100, "TS", "6D", "8H", "AC"), "stand")  # 6A = soft 17: stands
        self.assertEqual((s["dealer"], bj.label(s)), (["6D", "AC"], "win"))
        s = play(deal(100, "TS", "6D", "7H", "TC", "9H"), "stand")  # 16 draws 9: 25
        self.assertEqual((s["hands"][0]["result"], bj.payout(s)), ("win", 200))

    def test_hit_to_21_stands_by_itself(self):
        s = play(deal(100, "5S", "TD", "6H", "7C", "KH"), "hit")
        self.assertEqual((s["phase"], bj.total(s["hands"][0]["cards"])[0], bj.label(s)), ("done", 21, "win"))

    def test_double(self):
        s = deal(100, "5S", "TD", "6H", "7C", "KH")
        self.assertIn("double", bj.actions(s, 100))
        self.assertNotIn("double", bj.actions(s, 99))  # not enough coins
        self.assertEqual(bj.cost(s, "double"), 100)
        play(s, "double")
        self.assertEqual((s["hands"][0]["bet"], len(s["hands"][0]["cards"]), bj.staked(s), bj.payout(s)), (200, 3, 200, 400))
        s = play(deal(100, "5S", "TD", "6H", "7C", "2H", "KH"), "hit")
        self.assertNotIn("double", bj.actions(s, 1000))  # only on two cards

    def test_split(self):
        # 8 8 against 6: split, the first hand gets a 3 and doubles to 21 with a T, the second gets a K and stands;
        # the dealer draws a T to 16 + ... let the dealer go 6 T 9 = 25
        s = deal(100, "8S", "6D", "8H", "TC", "3H", "TD", "KS", "9C")
        self.assertIn("split", bj.actions(s, 100))
        play(s, "split")
        self.assertEqual([h["cards"] for h in s["hands"]], [["8S", "3H"], ["8H"]])
        play(s, "double")  # 8 3 T = 21
        self.assertEqual(s["active"], 1)
        self.assertEqual(s["hands"][1]["cards"], ["8H", "KS"])
        play(s, "stand")
        self.assertEqual(s["phase"], "done")
        self.assertEqual(s["dealer"], ["6D", "TC", "9C"])
        self.assertEqual([h["result"] for h in s["hands"]], ["win", "win"])
        self.assertEqual((bj.staked(s), bj.payout(s), bj.label(s)), (300, 600, "win"))

    def test_split_tens_and_21_is_no_blackjack(self):
        s = play(deal(100, "KS", "9D", "QH", "8C", "AH", "7D"), "split")
        # K A = 21 stands by itself, then Q 7 stands against 9 8
        self.assertEqual(s["active"], 1)
        play(s, "stand")
        self.assertEqual([h["result"] for h in s["hands"]], ["win", "push"])
        self.assertEqual(s["hands"][0]["payout"], 200)  # 1:1, not 3:2

    def test_split_aces_get_one_card(self):
        s = play(deal(100, "AS", "9D", "AH", "7C", "AD", "KD"), "split")
        self.assertEqual(s["phase"], "done")  # both aces are done with one card each
        self.assertEqual([h["cards"] for h in s["hands"]], [["AS", "AD"], ["AH", "KD"]])
        self.assertEqual([h["result"] for h in s["hands"]], ["lose", "push"])  # 12 and 21 against 9 7 5 = 21

    def test_at_most_four_hands(self):
        s = play(deal(10, "8S", "6D", "8H", "TC", "8C", "8D", "8H", "9C"), "split", "split", "split")
        self.assertEqual(len(s["hands"]), bj.MAX_HANDS)
        self.assertNotIn("split", bj.actions(s, 1000))

    def test_insurance(self):
        s = deal(100, "TS", "AD", "9H", "KC")
        self.assertEqual(s["phase"], "insurance")
        self.assertEqual(bj.actions(s, 50), ["insure", "no-insure"])
        self.assertEqual(bj.actions(s, 49), ["no-insure"])
        self.assertIsNone(bj.view(s)["dealer"][1])  # the hole card stays hidden
        play(s, "insure")
        # the dealer has blackjack: the bet is lost, the insurance pays 2:1 (50 back as 150)
        self.assertEqual((s["phase"], bj.staked(s), bj.payout(s), bj.label(s)), ("done", 150, 150, "push"))
        s = play(deal(100, "TS", "AD", "9H", "7C"), "insure")
        self.assertEqual(s["phase"], "player")  # no blackjack: the insurance is lost, play on
        play(s, "stand")  # 19 against 18
        self.assertEqual((bj.staked(s), bj.payout(s), bj.label(s)), (150, 200, "win"))
        s = play(deal(100, "TS", "AD", "9H", "7C"), "no-insure", "stand")
        self.assertEqual((bj.staked(s), bj.payout(s)), (100, 200))

    def test_view_hides_the_shoe(self):
        s = deal(100, "TS", "9D", "8H", "7C")
        v = bj.view(s)
        self.assertNotIn("shoe", v)
        self.assertEqual((v["dealer"], v["dealerTotal"]), (["9D", None], 9))

    def test_random_hands_keep_the_rules(self):
        rng = random.Random(7)
        for _ in range(3000):
            s = bj.deal(100, rng)
            while s["phase"] != "done":
                s_actions = bj.actions(s, 10**6)
                bj.apply(s, rng.choice(s_actions))
            if any(bj.total(h["cards"])[0] <= 21 for h in s["hands"]) and s["hands"][0]["result"] != "blackjack":
                self.assertGreaterEqual(bj.total(s["dealer"])[0], 17)
            self.assertLessEqual(len(s["hands"]), bj.MAX_HANDS)
            for h in s["hands"]:
                self.assertIn(h["result"], ("blackjack", "win", "push", "lose", "bust"))

    def test_bets(self):
        self.assertIsNone(bj.check_bet(10))
        self.assertIsNone(bj.check_bet(20_000))
        self.assertIsNotNone(bj.check_bet(5))
        self.assertIsNotNone(bj.check_bet(25))
        self.assertIsNotNone(bj.check_bet(20_010))


class ApiTest(unittest.TestCase):
    def setUp(self):
        for limiter in [*main.limits.values(), *gcroutes.limits.values()]:
            limiter._hits.clear()
        daily.offset_ms = 0

    def tearDown(self):
        daily.offset_ms = 0
        for user in db.list_users():
            db.delete_user(user["id"])

    def user(self, name: str) -> tuple[TestClient, int]:
        client = TestClient(main.app)
        self.assertEqual(client.post("/api/register", json={"name": name, "password": PASSWORD, "adult": True}).status_code, 201)
        uid = db.user_by_name(name)["id"]
        client.get("/api/gc/me")
        return client, uid

    def tx_sum(self, uid: int) -> int:
        return _one("SELECT COALESCE(SUM(amount), 0) FROM coin_tx WHERE user_id = ?", uid)[0]

    def test_a_hand_through_the_routes(self):
        a, uid = self.user("Alpha")
        self.assertEqual(a.post("/api/gc/blackjack/deal", json={"bet": 100}).status_code, 409)  # no coins
        wallet.book(uid, 1000, "quest", "gift", {}, daily.now_ms())
        self.assertEqual(a.post("/api/gc/blackjack/deal", json={"bet": 15}).status_code, 400)
        with mock.patch.object(bj, "shoe", stacked("8S", "6D", "8H", "TC", "3H", "TD", "KS", "9C")):
            res = a.post("/api/gc/blackjack/deal", json={"bet": 100}).json()
        hand = res["hand"]
        self.assertEqual((res["balance"], hand["phase"], hand["dealer"]), (900, "player", ["6D", None]))
        self.assertIn("split", hand["actions"])
        # a second deal waits for this hand; a reload brings it back
        self.assertEqual(a.post("/api/gc/blackjack/deal", json={"bet": 100}).status_code, 409)
        self.assertEqual(a.get("/api/gc/blackjack").json()["hand"]["id"], hand["id"])
        self.assertEqual(a.post("/api/gc/blackjack/act", json={"hand": hand["id"], "action": "fly"}).status_code, 409)
        self.assertEqual(a.post("/api/gc/blackjack/act", json={"hand": hand["id"] + 1, "action": "hit"}).status_code, 409)
        res = a.post("/api/gc/blackjack/act", json={"hand": hand["id"], "action": "split"}).json()
        self.assertEqual(res["balance"], 800)
        res = a.post("/api/gc/blackjack/act", json={"hand": hand["id"], "action": "double"}).json()
        self.assertEqual(res["balance"], 700)
        res = a.post("/api/gc/blackjack/act", json={"hand": hand["id"], "action": "stand"}).json()
        hand = res["hand"]
        self.assertEqual((hand["phase"], hand["staked"], hand["payout"], hand["label"]), ("done", 300, 600, "win"))
        self.assertEqual(hand["dealer"], ["6D", "TC", "9C"])
        quest_coins = sum(q["coins"] for q in res["quests"])
        self.assertEqual(res["balance"], 1300 + quest_coins)
        self.assertEqual(wallet.balance(uid), self.tx_sum(uid))
        self.assertEqual(wallet.get(uid)["earned"], 1000 + 300 + quest_coins)  # the profit counts as earned
        self.assertEqual(a.post("/api/gc/blackjack/act", json={"hand": hand["id"], "action": "hit"}).status_code, 409)
        state = a.get("/api/gc/blackjack").json()
        self.assertIsNone(state["hand"])
        self.assertEqual(state["hands"][0]["hands"], [21, 18])
        self.assertEqual(state["table"]["chips"], list(bj.CHIPS))

    def test_not_enough_for_a_double(self):
        a, uid = self.user("Alpha")
        wallet.book(uid, 150, "quest", "gift", {}, daily.now_ms())
        with mock.patch.object(bj, "shoe", stacked("5S", "TD", "6H", "7C", "KH")):
            hand = a.post("/api/gc/blackjack/deal", json={"bet": 100}).json()["hand"]
        self.assertNotIn("double", hand["actions"])
        self.assertEqual(a.post("/api/gc/blackjack/act", json={"hand": hand["id"], "action": "double"}).status_code, 409)
        self.assertEqual(wallet.balance(uid), 50)

    def test_insurance_and_a_natural_quest(self):
        a, uid = self.user("Alpha")
        wallet.book(uid, 1000, "quest", "gift", {}, daily.now_ms())
        with mock.patch.object(bj, "shoe", stacked("TS", "AD", "9H", "KC")):
            hand = a.post("/api/gc/blackjack/deal", json={"bet": 100}).json()["hand"]
        self.assertEqual((hand["phase"], hand["actions"]), ("insurance", ["insure", "no-insure"]))
        res = a.post("/api/gc/blackjack/act", json={"hand": hand["id"], "action": "insure"}).json()
        self.assertEqual((res["hand"]["label"], res["hand"]["insurancePay"], res["balance"]), ("push", 150, 1000))
        self.assertEqual(wallet.get(uid)["earned"], 1000)  # a push earns nothing
        with mock.patch.object(bj, "shoe", stacked("AS", "9D", "KH", "7C")):
            res = a.post("/api/gc/blackjack/deal", json={"bet": 100}).json()
        self.assertEqual((res["hand"]["label"], res["hand"]["payout"]), ("blackjack", 250))
        self.assertIn("bj-natural", {q["id"] for q in res["quests"]})
        self.assertEqual(wallet.balance(uid), self.tx_sum(uid))

    def test_real_hands_and_export(self):
        a, uid = self.user("Alpha")
        wallet.book(uid, 100_000, "quest", "gift", {}, daily.now_ms())
        rng = random.Random(3)
        for _ in range(25):
            res = a.post("/api/gc/blackjack/deal", json={"bet": 50}).json()
            while res["hand"]["phase"] != "done":
                res = a.post("/api/gc/blackjack/act", json={"hand": res["hand"]["id"], "action": rng.choice(res["hand"]["actions"])}).json()
        self.assertEqual(wallet.balance(uid), self.tx_sum(uid))
        # the bookings match the hands: everything put on the table, everything that came back
        self.assertEqual(-_one("SELECT SUM(amount) FROM coin_tx WHERE user_id = ? AND kind = 'bj-bet'", uid)[0],
                         _one("SELECT SUM(staked) FROM bj_hands WHERE user_id = ?", uid)[0])
        self.assertEqual(_one("SELECT COALESCE(SUM(amount), 0) FROM coin_tx WHERE user_id = ? AND kind = 'bj-win'", uid)[0],
                         _one("SELECT SUM(payout) FROM bj_hands WHERE user_id = ?", uid)[0])
        export = a.get("/api/export").json()["gamecenter"]
        self.assertEqual(len(export["blackjack"]), 25)
        a.post("/api/delete", json={"password": PASSWORD})
        self.assertEqual(_one("SELECT COUNT(*) FROM bj_hands WHERE user_id = ?", uid)[0], 0)


if __name__ == "__main__":
    unittest.main()
