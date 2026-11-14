"""Tests of Pixel-Roulette: spots, payouts and the house edge, checked bets, and the tables over
WebSockets: alone ("Drehen" spins at once), with others (the countdown, "Fertig"), the bookings,
the table's standing, leaving, the quests and the data export."""

import os
import secrets
import tempfile
import time
import unittest
from unittest import mock

os.environ.setdefault("ACCOUNTS_PEPPER", secrets.token_hex(32))
os.environ.setdefault("ACCOUNTS_DB", os.path.join(tempfile.mkdtemp(), "test.db"))
os.environ.setdefault("COOKIE_SECURE", "0")
os.environ.setdefault("GAMES_PREPARE", "0")

from fastapi.testclient import TestClient  # noqa: E402

import daily  # noqa: E402
import db  # noqa: E402
import gcroutes  # noqa: E402
import main  # noqa: E402
import roulette  # noqa: E402
import rouletteroutes as rr  # noqa: E402
import wallet  # noqa: E402
from db import _one  # noqa: E402

PASSWORD = "gutesPasswort9"


class RulesTest(unittest.TestCase):
    def test_spots(self):
        self.assertEqual(len(roulette.WHEEL), 37)
        self.assertEqual(sorted(roulette.WHEEL), list(range(37)))
        self.assertEqual(len(roulette.RED), 18)
        for spot, size in (("red", 18), ("black", 18), ("odd", 18), ("even", 18), ("low", 18), ("high", 18), ("d2", 12), ("c3", 12), ("n0", 1)):
            self.assertEqual(len(roulette.SPOTS[spot]), size, spot)
        self.assertNotIn(0, roulette.SPOTS["even"])  # zero is no even chance
        self.assertEqual(roulette.SPOTS["c1"], frozenset({1, 4, 7, 10, 13, 16, 19, 22, 25, 28, 31, 34}))
        self.assertEqual((roulette.color(0), roulette.color(1), roulette.color(2)), ("green", "red", "black"))

    def test_payouts(self):
        self.assertEqual(roulette.settle({"n17": 10}, 17), (360, {"n17": 360}))
        self.assertEqual(roulette.settle({"red": 100, "d1": 50, "c3": 20}, 5), (200 + 150, {"red": 200, "d1": 150}))
        self.assertEqual(roulette.settle({"red": 100, "black": 100, "even": 10}, 0)[0], 0)  # zero takes the outside bets
        self.assertAlmostEqual(roulette.rtp(), 36 / 37)
        # every spot pays back the same 36/37 on average
        for spot in roulette.SPOTS:
            mean = sum(roulette.settle({spot: 10}, n)[0] for n in roulette.NUMBERS) / 37
            self.assertAlmostEqual(mean, 10 * 36 / 37, msg=spot)

    def test_check(self):
        self.assertEqual(roulette.check({"red": 20, "n3": 0}), {"red": 20})
        for bad in ({"blue": 10}, {"red": 15}, {"red": -10}, {"red": 10.0}, {"red": True}, [], {"red": 20_010}):
            with self.assertRaises(ValueError, msg=bad):
                roulette.check(bad)
        with self.assertRaises(ValueError):
            roulette.check({"red": 10_000, "black": 10_010})


def until(ws, test, limit: int = 20) -> dict:
    for _ in range(limit):
        msg = ws.receive_json()
        if msg.get("type") == "state" and test(msg):
            return msg
    raise AssertionError("no such state")


class TableTest(unittest.TestCase):
    def setUp(self):
        self.enterContext(mock.patch.object(db, "close"))
        for limiter in [*main.limits.values(), *gcroutes.limits.values(), *rr.limits.values()]:
            limiter._hits.clear()
        rr.tables.clear()
        daily.offset_ms = 0

    def tearDown(self):
        rr.tables.clear()
        daily.offset_ms = 0
        for user in db.list_users():
            db.delete_user(user["id"])

    def user(self, name: str, coins: int = 10_000) -> tuple[TestClient, int]:
        for limiter in main.limits.values():
            limiter._hits.clear()
        client = TestClient(main.app)
        self.assertEqual(client.post("/api/register", json={"name": name, "password": PASSWORD, "adult": True}).status_code, 201)
        uid = db.user_by_name(name)["id"]
        client.get("/api/gc/me")  # known to the Gamecenter: no catch-up later
        if coins:
            wallet.book(uid, coins, "quest", "gift", {}, daily.now_ms())
        return client, uid

    @staticmethod
    def cookie(client: TestClient) -> dict:
        return {"cookie": f"session={client.cookies.get('session')}"}

    def tx_sum(self, uid: int) -> int:
        return _one("SELECT COALESCE(SUM(amount), 0) FROM coin_tx WHERE user_id = ?", uid)[0]

    def test_accounts_only(self):
        guest = TestClient(main.app)
        self.assertEqual(guest.post("/api/roulette/tables", json={}).status_code, 401)
        self.assertEqual(guest.get("/api/roulette/table").json()["table"]["edge"], 0.027)

    def test_alone_against_the_bank(self):
        a, uid = self.user("Alpha")
        tid = a.post("/api/roulette/tables", json={"public": True}).json()["id"]
        self.assertEqual([t["id"] for t in a.get("/api/roulette/tables").json()["tables"]], [tid])
        with TestClient(main.app) as live, live.websocket_connect(f"/api/roulette/ws/{tid}", headers=self.cookie(a)) as ws:
            state = until(ws, lambda m: True)
            self.assertEqual((state["phase"], state["round"], state["balance"], state["left"]), ("betting", 1, 10_000, None))
            # too much, a wrong round, nothing on the table yet
            ws.send_json({"type": "bets", "round": 1, "bets": {"red": 10_010}})
            self.assertEqual(ws.receive_json()["type"], "error")
            ws.send_json({"type": "ready", "round": 1, "ready": True})
            self.assertEqual(ws.receive_json()["type"], "error")
            ws.send_json({"type": "bets", "round": 2, "bets": {"red": 10}})
            self.assertEqual(ws.receive_json()["type"], "error")
            ws.send_json({"type": "bets", "round": 1, "bets": {"n17": 100, "red": 200, "d3": 50}})
            state = until(ws, lambda m: m["seats"][0]["total"] == 350)
            self.assertIsNone(state["left"])  # alone there is no countdown
            with mock.patch.object(roulette, "spin", lambda: 17):
                ws.send_json({"type": "ready", "round": 1, "ready": True})
                state = until(ws, lambda m: m["phase"] == "spin")
        me = state["seats"][0]
        self.assertEqual(state["number"], 17)
        self.assertEqual(me["last"]["payout"], 3600 + 0 + 0)  # 17 is black and in the second dozen
        quest_coins = _one("SELECT COALESCE(SUM(amount), 0) FROM coin_tx WHERE user_id = ? AND kind = 'quest' AND ref != 'gift'", uid)[0]
        self.assertGreaterEqual(quest_coins, 150)  # at least "Volltreffer"
        self.assertEqual((me["net"], me["rounds"], state["balance"]), (3250, 1, 10_000 + 3250 + quest_coins))
        self.assertEqual(wallet.balance(uid), self.tx_sum(uid))
        row = _one("SELECT * FROM rl_rounds WHERE user_id = ?", uid)
        self.assertEqual((row["number"], row["staked"], row["payout"], row["straight"], row["players"]), (17, 350, 3600, 1, 1))
        self.assertEqual(_one("SELECT COUNT(*) FROM quests_done WHERE user_id = ? AND quest = 'rl-number'", uid)[0], 1)
        # the profit counts as earned
        self.assertEqual(wallet.get(uid)["earned"], 10_000 + 3250 + quest_coins)
        # after the ball and the result the next round starts, the chips are off the table
        table = rr.tables[tid]
        self.assertTrue(rr.tick_table(table, daily.now_ms() + rr.SPIN_MS + rr.RESULT_MS))
        self.assertEqual((table.phase, table.round, table.seats[0].bets, table.seats[0].last_bets), ("betting", 2, {}, {"n17": 100, "red": 200, "d3": 50}))
        me = a.get("/api/roulette/me").json()["me"]
        self.assertEqual((me["table"], me["rounds"], me["net"], me["straight"]), (tid, 1, 3250, 1))

    def test_with_others(self):
        a, ua = self.user("Alpha")
        b, ub = self.user("Beta", coins=100)
        tid = a.post("/api/roulette/tables", json={}).json()["id"]
        self.assertEqual(b.get(f"/api/roulette/tables/{tid}").json()["count"], 1)
        self.assertEqual(b.post(f"/api/roulette/tables/{tid}/join").status_code, 200)
        table = rr.tables[tid]
        with TestClient(main.app) as live, live.websocket_connect(f"/api/roulette/ws/{tid}", headers=self.cookie(a)) as wa, \
                live.websocket_connect(f"/api/roulette/ws/{tid}", headers=self.cookie(b)) as wb:
            until(wb, lambda m: len(m["seats"]) == 2 and all(s["connected"] for s in m["seats"]))
            # the first chip starts the countdown
            wa.send_json({"type": "bets", "round": 1, "bets": {"red": 500}})
            state = until(wa, lambda m: m["seats"][0]["total"] == 500)
            self.assertGreater(state["left"], rr.BET_MS - 2000)
            wb.send_json({"type": "bets", "round": 1, "bets": {"black": 200}})  # more than Beta has
            self.assertEqual(until_error(wb), "Dafür reichen deine Coins nicht.")
            wb.send_json({"type": "bets", "round": 1, "bets": {"black": 100}})
            until(wa, lambda m: m["seats"][1]["total"] == 100)
            # one "Fertig" is not enough while another one is connected
            wa.send_json({"type": "ready", "round": 1, "ready": True})
            state = until(wa, lambda m: m["seats"][0]["ready"])
            self.assertEqual(state["phase"], "betting")
            # the countdown runs out: the ball rolls for both
            with mock.patch.object(roulette, "spin", lambda: 3):
                self.assertTrue(rr.tick_table(table, table.until))
        self.assertEqual((table.phase, table.number), ("spin", 3))
        alpha, beta = table.seats
        self.assertEqual((alpha.net, beta.net), (500, -100))
        self.assertEqual(wallet.balance(ub), 50)  # all lost, then 50 for "Tischgesellschaft"
        self.assertEqual(_one("SELECT players FROM rl_rounds WHERE user_id = ?", ua)[0], 2)
        for uid in (ua, ub):
            self.assertEqual(wallet.balance(uid), self.tx_sum(uid))
            self.assertEqual(_one("SELECT COUNT(*) FROM quests_done WHERE user_id = ? AND quest = 'rl-table'", uid)[0], 1)

    def test_all_ready_spins_early_and_leaving(self):
        a, ua = self.user("Alpha")
        b, ub = self.user("Beta")
        tid = a.post("/api/roulette/tables", json={}).json()["id"]
        b.post(f"/api/roulette/tables/{tid}/join")
        table = rr.tables[tid]
        with TestClient(main.app) as live, live.websocket_connect(f"/api/roulette/ws/{tid}", headers=self.cookie(a)) as wa, \
                live.websocket_connect(f"/api/roulette/ws/{tid}", headers=self.cookie(b)) as wb:
            until(wa, lambda m: all(s["connected"] for s in m["seats"]) and len(m["seats"]) == 2)
            wa.send_json({"type": "bets", "round": 1, "bets": {"low": 100}})
            until(wb, lambda m: m["seats"][0]["total"] == 100)
            wa.send_json({"type": "ready", "round": 1, "ready": True})
            until(wb, lambda m: m["seats"][0]["ready"])
            with mock.patch.object(roulette, "spin", lambda: 0):
                wb.send_json({"type": "ready", "round": 1, "ready": True})  # Beta watches, without chips
                state = until(wa, lambda m: m["phase"] == "spin")
            self.assertEqual((state["number"], state["seats"][0]["net"]), (0, -100))
            self.assertIsNone(state["seats"][1]["last"])  # no chips, nothing played
            # the host leaves: the table goes on with Beta as host
            wa.send_json({"type": "leave"})
            state = until(wb, lambda m: len(m["seats"]) == 1)
            self.assertTrue(state["host"])
        self.assertEqual(table.host_id, ub)
        self.assertEqual(_one("SELECT COUNT(*) FROM rl_rounds WHERE user_id = ?", ub)[0], 0)

    def test_one_table_per_account_and_full(self):
        a, ua = self.user("Alpha")
        first = a.post("/api/roulette/tables", json={}).json()["id"]
        second = a.post("/api/roulette/tables", json={}).json()["id"]
        self.assertNotIn(first, rr.tables)  # alone at the old one: it closed
        others = [self.user(f"Spieler{i}", coins=0)[0] for i in range(rr.MAX_SEATS - 1)]
        for c in others:
            self.assertEqual(c.post(f"/api/roulette/tables/{second}/join").status_code, 200)
        late, _ = self.user("Spaet", coins=0)
        self.assertEqual(late.post(f"/api/roulette/tables/{second}/join").status_code, 409)
        self.assertEqual(late.post("/api/roulette/tables/NOPE00/join").status_code, 404)

    def test_export_and_delete(self):
        a, uid = self.user("Alpha")
        tid = a.post("/api/roulette/tables", json={}).json()["id"]
        with TestClient(main.app) as live, live.websocket_connect(f"/api/roulette/ws/{tid}", headers=self.cookie(a)) as ws:
            until(ws, lambda m: True)
            ws.send_json({"type": "bets", "round": 1, "bets": {"odd": 50}})
            until(ws, lambda m: m["seats"][0]["total"] == 50)
            ws.send_json({"type": "ready", "round": 1, "ready": True})
            until(ws, lambda m: m["phase"] == "spin")
        export = a.get("/api/export").json()["gamecenter"]["roulette"]
        self.assertEqual((len(export), export[0]["einsaetze"]), (1, {"odd": 50}))
        a.post("/api/delete", json={"password": PASSWORD})
        self.assertEqual(_one("SELECT COUNT(*) FROM rl_rounds WHERE user_id = ?", uid)[0], 0)


def until_error(ws, limit: int = 10) -> str:
    for _ in range(limit):
        msg = ws.receive_json()
        if msg.get("type") == "error":
            return msg["error"]
    raise AssertionError("no error")


if __name__ == "__main__":
    unittest.main()
