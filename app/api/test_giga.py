"""Tests of the Giga-Slots: clusters, patterns, tumble, free spins, the cap, the routes with
their bookings, "double or nothing", the quests and the data export."""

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

import daily  # noqa: E402
import db  # noqa: E402
import gcroutes  # noqa: E402
import giga  # noqa: E402
import main  # noqa: E402
import quests  # noqa: E402
import wallet  # noqa: E402
from db import _one  # noqa: E402

PASSWORD = "gutesPasswort9"
CODES = {".": "skull", "h": "heart", "b": "bell", "s": "star", "e": "emerald", "d": "diamond", "w": "totem", "c": "crown", "o": "orb:5"}


def grid(*rows: str) -> list[str]:
    """A grid from up to ten rows of codes (missing rows and cells are skulls)."""
    out = [giga.SKULL] * giga.CELLS
    for r, row in enumerate(rows):
        for c, code in enumerate(row):
            out[r * giga.COLS + c] = CODES[code]
    return out


def fake(total: int, free: dict | None = None) -> dict:
    """A spin result as giga.spin() gives it, without steps (for the routes)."""
    base = {"grid": grid(), "steps": [], "base": total, "orbs": [], "crowns": 0, "multi": 1, "pays": total}
    return {"base": base, "free": free, "total": total, "capped": False}


class GigaRulesTest(unittest.TestCase):
    def test_lines_need_four_in_a_row(self):
        self.assertEqual(giga.wins(grid("hhh")), [])
        self.assertEqual(giga.wins(grid("hh.hh")), [])
        self.assertEqual(giga.wins(grid("wwww")), [])  # jokers alone are nothing
        cells = lambda g: [w["cells"] for w in giga.wins(g)]  # noqa: E731
        self.assertEqual(cells(grid("hhhw")), [[0, 1, 2, 3]])  # a row, the joker counts
        self.assertEqual(cells(grid("h", "h", "h", "h")), [[0, 10, 20, 30]])  # a column
        self.assertEqual(cells(grid("h", ".h", "..h", "...h")), [[0, 11, 22, 33]])  # a diagonal
        self.assertEqual(cells(grid("...h", "..h", ".h", "h")), [[3, 12, 21, 30]])  # the other one
        five = giga.wins(grid("sssss"))[0]
        self.assertEqual((five["symbol"], five["size"], five["patterns"], five["pays"]), ("star", 5, [], giga.pays("star", 5)))

    def test_patterns_multiply(self):
        # a row and a column crossing: Kreuz ×2 for both
        found = giga.wins(grid("sssss", "..s", "..s", "..s"))
        self.assertEqual(sorted(w["size"] for w in found), [4, 5])
        for w in found:
            self.assertEqual([(p["id"], p["cells"]) for p in w["patterns"]], [("cross", [2])])
            self.assertEqual(w["pays"], giga.pays("star", w["size"]) * giga.PATTERNS["cross"])
        # a row, a column and a diagonal through one cell: Stern ×4
        found = giga.wins(grid("bb", "bbbbb", ".bb", ".b.b"))
        self.assertEqual(len(found), 3)
        self.assertTrue(all(w["patterns"][0]["id"] == "star" for w in found))
        # all ten: Volle Linie ×5
        full = giga.wins(grid(*["e"] * 10))[0]
        self.assertEqual([p["id"] for p in full["patterns"]], ["fullline"])
        self.assertEqual(full["pays"], giga.pays("emerald", 10) * giga.PATTERNS["fullline"])

    def test_a_joker_joins_two_lines(self):
        found = giga.wins(grid("hhhwbbb"))
        self.assertEqual(sorted((w["symbol"], w["cells"]) for w in found), [("bell", [3, 4, 5, 6]), ("heart", [0, 1, 2, 3])])

    def test_fall_keeps_order_and_fills_the_top(self):
        g = grid("h", "b", "s", "e")
        after = giga.fall(g, {1, 2 * giga.COLS}, random.Random(1), giga.WEIGHTS)  # (0,1) and the star at (2,0)
        column0 = [after[r * giga.COLS] for r in range(giga.ROWS)]
        self.assertEqual(column0[1:4], ["heart", "bell", "emerald"])
        self.assertEqual(column0[4:], ["skull"] * 6)
        # column 1 lost its top cell: everything below stays where it was
        self.assertEqual([after[r * giga.COLS + 1] for r in range(1, giga.ROWS)], [g[r * giga.COLS + 1] for r in range(1, giga.ROWS)])

    def test_spins_stay_within_the_rules(self):
        rng = random.Random(7)
        free = 0
        for _ in range(3000):
            res = giga.spin(rng)
            self.assertLessEqual(res["total"], giga.CAP * 100)
            parts = res["base"]["pays"] + (res["free"]["pays"] if res["free"] else 0)
            self.assertEqual(res["total"], min(parts, giga.CAP * 100))
            if res["free"]:
                free += 1
                self.assertLessEqual(len(res["free"]["rounds"]), giga.MAX_FREE)
                self.assertGreaterEqual(res["base"]["crowns"], min(giga.FREE_SPINS))
            for step in res["base"]["steps"]:
                self.assertEqual(step["pays"], sum(w["pays"] for w in step["wins"]))
                self.assertEqual(len(step["grid"]), giga.CELLS)
            # orbs multiply only a win
            if not res["base"]["base"]:
                self.assertEqual(res["base"]["multi"], 1)
        self.assertLess(free, 60)  # about 1 in 450

    def test_the_cap(self):
        with mock.patch.object(giga, "tumble", lambda rng, weights=None: {
            "grid": [], "steps": [], "base": 10_000_000, "orbs": [], "crowns": 4,
        }):
            res = giga.spin(random.Random(1))
        self.assertTrue(res["capped"])
        self.assertEqual(res["total"], giga.CAP * 100)
        self.assertEqual(res["free"]["rounds"], [])  # capped already: the free spins end at once

    def test_figures_match_a_simulation(self):
        sim = giga.simulate(6000, seed=3)
        # the hit rate hardly varies; the payout swings too much for a short run (giga-sim.py)
        self.assertAlmostEqual(sim["hit"], giga.FIGURES["hitRate"], delta=0.03)
        self.assertGreater(sim["rtp"], 0.3)
        self.assertTrue(0.9 <= giga.FIGURES["rtp"] <= 0.97)

    def test_labels(self):
        self.assertEqual([giga.label(fake(t)) for t in (0, 50, 100, 2000, 10000, 50000)], [None, "part", "win", "big", "mega", "giga"])


class GigaApiTest(unittest.TestCase):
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
        client.get("/api/gc/me")  # known to the Gamecenter: no catch-up later
        return client, uid

    def later(self, ms: int = giga.GAP_MS) -> None:
        daily.offset_ms += ms

    def tx_sum(self, uid: int) -> int:
        return _one("SELECT COALESCE(SUM(amount), 0) FROM coin_tx WHERE user_id = ?", uid)[0]

    def test_spin_pays_in_one_step(self):
        a, uid = self.user("Alpha")
        self.assertEqual(a.post("/api/gc/giga/spin", json={"bet": 10}).status_code, 409)  # no coins
        wallet.book(uid, 1000, "quest", "gift", {}, daily.now_ms())
        self.assertEqual(a.post("/api/gc/giga/spin", json={"bet": 7}).status_code, 400)
        with mock.patch.object(giga, "spin", lambda: fake(0)):
            res = a.post("/api/gc/giga/spin", json={"bet": 100}).json()
        self.assertEqual((res["spin"]["win"], res["balance"], res["spin"]["open"]), (0, 900, False))
        self.assertEqual(a.post("/api/gc/giga/spin", json={"bet": 100}).status_code, 429)  # the gap
        self.later()
        # a part win: 0.4 × the bet comes back
        with mock.patch.object(giga, "spin", lambda: fake(40)):
            res = a.post("/api/gc/giga/spin", json={"bet": 100}).json()
        self.assertEqual((res["spin"]["win"], res["spin"]["label"], res["balance"]), (40, "part", 840))
        self.assertEqual(wallet.get(uid)["earned"], 1000)  # less than the bet: nothing earned
        self.assertEqual(wallet.balance(uid), self.tx_sum(uid))
        state = a.get("/api/gc/giga").json()
        self.assertEqual([s["win"] for s in state["spins"]], [40, 0])
        self.assertEqual(state["table"]["bets"], list(giga.BETS))

    def test_big_bets_and_giga_quests(self):
        a, uid = self.user("Alpha")
        wallet.book(uid, 20000, "quest", "gift", {}, daily.now_ms())
        free = {"count": 10, "extra": 0, "multi": 7, "pays": 60000, "rounds": [
            {"grid": grid(), "steps": [], "base": 6000, "orbs": [], "crowns": 0, "multi": 7, "pays": 42000, "more": 0},
            {"grid": grid(), "steps": [], "base": 6000, "orbs": [], "crowns": 0, "multi": 3, "pays": 18000, "more": 0},
        ]}
        with mock.patch.object(giga, "spin", lambda: fake(60000, free)):
            res = a.post("/api/gc/giga/spin", json={"bet": 20000}).json()
        win = 20000 * 600
        self.assertEqual((res["spin"]["win"], res["spin"]["label"], res["spin"]["free"]), (win, "giga", 2))
        self.assertEqual([r["coins"] for r in res["free"]["rounds"]], [20000 * 420, 20000 * 180])
        done = {q["id"] for q in res["quests"]}
        self.assertTrue({"giga-free", "giga-win"} <= done)
        quest_coins = sum(quests.BY_ID[q].coins for q in done)
        self.assertEqual(res["balance"], win + quest_coins)
        # the profit over the bet counts as earned
        self.assertEqual(wallet.get(uid)["earned"], 20000 + quest_coins + win - 20000)

    def test_double_or_nothing(self):
        a, uid = self.user("Alpha")
        wallet.book(uid, 100, "quest", "gift", {}, daily.now_ms())
        with mock.patch.object(giga, "spin", lambda: fake(300)):
            spin = a.post("/api/gc/giga/spin", json={"bet": 10}).json()["spin"]
        self.assertTrue(spin["open"])
        earned = wallet.get(uid)["earned"]
        self.assertEqual(a.post("/api/gc/giga/gamble", json={"spin": spin["id"], "pick": "gold"}).status_code, 400)
        with mock.patch.object(giga, "flip", lambda: "diamond"):
            res = a.post("/api/gc/giga/gamble", json={"spin": spin["id"], "pick": "diamond"}).json()
        self.assertEqual((res["won"], res["spin"]["payout"], res["balance"]), (True, 60, 150))
        self.assertEqual(wallet.get(uid)["earned"], earned)  # a coin flip earns nothing
        with mock.patch.object(giga, "flip", lambda: "diamond"):
            res = a.post("/api/gc/giga/gamble", json={"spin": spin["id"], "pick": "skull"}).json()
        self.assertEqual((res["won"], res["spin"]["payout"], res["spin"]["open"], res["balance"]), (False, 0, False, 90))
        # lost: nothing left to risk
        self.assertEqual(a.post("/api/gc/giga/gamble", json={"spin": spin["id"], "pick": "skull"}).status_code, 409)
        self.assertEqual(wallet.balance(uid), self.tx_sum(uid))

    def test_gamble_ends_with_the_next_spin_and_after_the_limit(self):
        a, uid = self.user("Alpha")
        b, _ = self.user("Beta")
        wallet.book(uid, 1000, "quest", "gift", {}, daily.now_ms())
        with mock.patch.object(giga, "spin", lambda: fake(200)):
            first = a.post("/api/gc/giga/spin", json={"bet": 10}).json()["spin"]
        # not someone else's
        self.assertEqual(b.post("/api/gc/giga/gamble", json={"spin": first["id"], "pick": "skull"}).status_code, 409)
        with mock.patch.object(giga, "flip", lambda: "skull"):
            for step in range(giga.GAMBLE_MAX):
                res = a.post("/api/gc/giga/gamble", json={"spin": first["id"], "pick": "skull"}).json()
                self.assertEqual(res["spin"]["payout"], 20 * 2 ** (step + 1))
            self.assertFalse(res["spin"]["open"])
            self.assertEqual(a.post("/api/gc/giga/gamble", json={"spin": first["id"], "pick": "skull"}).status_code, 409)
        self.later()
        with mock.patch.object(giga, "spin", lambda: fake(200)):
            second = a.post("/api/gc/giga/spin", json={"bet": 10}).json()["spin"]
        self.later()
        with mock.patch.object(giga, "spin", lambda: fake(0)):
            a.post("/api/gc/giga/spin", json={"bet": 10})
        self.assertEqual(a.post("/api/gc/giga/gamble", json={"spin": second["id"], "pick": "skull"}).status_code, 409)
        # too late
        self.later()
        with mock.patch.object(giga, "spin", lambda: fake(200)):
            third = a.post("/api/gc/giga/spin", json={"bet": 10}).json()["spin"]
        self.later(giga.GAMBLE_MS)
        self.assertEqual(a.post("/api/gc/giga/gamble", json={"spin": third["id"], "pick": "skull"}).status_code, 409)
        self.assertEqual(wallet.balance(uid), self.tx_sum(uid))

    def test_real_spins_and_export(self):
        a, uid = self.user("Alpha")
        wallet.book(uid, 100_000, "quest", "gift", {}, daily.now_ms())
        for _ in range(20):
            res = a.post("/api/gc/giga/spin", json={"bet": 50}).json()
            # the steps' coins add up to the round before orbs: each step is rounded down on its
            # own, the round once, so they may differ by less than a coin per step
            base = res["base"]
            steps = sum(s["coins"] for s in base["steps"])
            self.assertTrue(0 <= base["base"] - steps < max(1, len(base["steps"])), (base["base"], steps))
            self.later()
        self.assertEqual(wallet.balance(uid), self.tx_sum(uid))
        export = a.get("/api/export").json()["gamecenter"]
        self.assertEqual(len(export["gigaAutomat"]), 20)
        a.post("/api/delete", json={"password": PASSWORD})
        self.assertEqual(_one("SELECT COUNT(*) FROM giga_spins WHERE user_id = ?", uid)[0], 0)


if __name__ == "__main__":
    unittest.main()
