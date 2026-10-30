"""Pixel-Ships: placing the fleet, the areas of the abilities, shots, sinking and the end, turns
and energy, every ability with its cost and effect, refused actions, scans that never count as
attacks, what each seat may see, storing a result once, and lobbies and games over HTTP and
WebSockets (ShipsApiTest).

    cd app/api && .venv/bin/python -m unittest -v test_ships
"""

import asyncio
import json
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
import main  # noqa: E402
import shipsdb  # noqa: E402
import shipsroutes  # noqa: E402
from errors import ApiError  # noqa: E402
from shipsgame import GRACE_MS, IDLE_MS, TURN_MS, Game, Player  # noqa: E402
from shipsrules import (  # noqa: E402
    ABILITIES, CHARACTERS, ENERGY_MAX, FLEET, area, cells_of, fleet_layout, parse_fleet, random_fleet, ray, rays,
)

PASSWORD = "gutesPasswort9"

# rows 0, 2, 4, 6, 8 from the left edge: 0-4, 20-23, 40-42, 60-62, 80-81
ROWS = [{"cell": c, "dir": "h"} for c in (0, 20, 40, 60, 80)]
# columns 9, 7, 5, 3 from the top, the destroyer at the bottom right: 9…49, 7…37, 5…25, 3…23, 88 89
COLUMNS = [{"cell": 9, "dir": "v"}, {"cell": 7, "dir": "v"}, {"cell": 5, "dir": "v"}, {"cell": 3, "dir": "v"}, {"cell": 88, "dir": "h"}]
ROW_CELLS = [c for cells in parse_fleet(ROWS) for c in cells]
COLUMN_CELLS = [c for cells in parse_fleet(COLUMNS) for c in cells]


def game(mode="classic", a=None, b=None, characters=(None, None)) -> Game:
    """Anna (rows) begins against Ben (columns)."""
    anna, ben = Player(None, "Anna"), Player(None, "Ben")
    anna.fleet, ben.fleet = parse_fleet(a or ROWS), parse_fleet(b or COLUMNS)
    anna.character, ben.character = characters
    return Game("G1", mode, [anna, ben], 1)


def water(fleet_cells) -> list[int]:
    return [c for c in range(100) if c not in fleet_cells]


class FleetTest(unittest.TestCase):
    def test_valid_fleets(self):
        self.assertEqual(parse_fleet(ROWS)[0], [0, 1, 2, 3, 4])
        self.assertEqual(parse_fleet(COLUMNS)[0], [9, 19, 29, 39, 49])
        # ships may touch
        touching = [{"cell": c, "dir": "h"} for c in (0, 10, 20, 30, 40)]
        self.assertEqual(len(parse_fleet(touching)), 5)
        self.assertEqual(fleet_layout(parse_fleet(COLUMNS)), COLUMNS)
        rng = random.Random(7)
        for _ in range(50):
            self.assertEqual(sum(map(len, parse_fleet(random_fleet(rng)))), 17)

    def test_invalid_fleets(self):
        cases = {
            "missing ship": ROWS[:4],
            "one too many": [*ROWS, {"cell": 90, "dir": "h"}],
            "off the right edge": [{"cell": 6, "dir": "h"}, *ROWS[1:]],
            "off the bottom": [{"cell": 70, "dir": "v"}, *ROWS[1:]],
            "overlap": [ROWS[0], {"cell": 2, "dir": "v"}, *ROWS[2:]],
            "outside the sea": [{"cell": 100, "dir": "h"}, *ROWS[1:]],
            "negative": [{"cell": -1, "dir": "h"}, *ROWS[1:]],
            "no number": [{"cell": "0", "dir": "h"}, *ROWS[1:]],
            "bool": [{"cell": True, "dir": "h"}, *ROWS[1:]],
            "direction": [{"cell": 0, "dir": "x"}, *ROWS[1:]],
            "no list": {"cell": 0},
        }
        for name, fleet in cases.items():
            with self.subTest(name), self.assertRaises(ApiError):
                parse_fleet(fleet)


class AreaTest(unittest.TestCase):
    def test_shapes_are_clipped_at_the_edge(self):
        self.assertEqual(area("cross", 44), [34, 43, 44, 45, 54])
        self.assertEqual(area("cross", 0), [0, 1, 10])
        self.assertEqual(area("square3", 99), [88, 89, 98, 99])
        self.assertEqual(len(area("square3", 55)), 9)
        self.assertEqual(len(area("square5", 55)), 25)
        self.assertEqual(len(area("square5", 0)), 9)

    def test_lines_and_rays(self):
        salvo = ABILITIES["salvo"]
        self.assertEqual(cells_of(salvo, {"cell": 12, "dir": "h"}), [12, 13, 14, 15])
        self.assertEqual(cells_of(salvo, {"cell": 18, "dir": "h"}), [18, 19])  # clipped
        self.assertEqual(cells_of(salvo, {"cell": 72, "dir": "v"}), [72, 82, 92])
        self.assertEqual(ray(34, "left"), [39, 38, 37, 36, 35, 34, 33, 32, 31, 30])
        self.assertEqual(ray(34, "down")[:3], [4, 14, 24])
        self.assertEqual(rays(ABILITIES["bearing"], {"cell": 34, "dir": "v"}), [ray(34, "down"), ray(34, "up")])
        self.assertEqual(len(rays(ABILITIES["crossbearing"], {"cell": 34})), 4)
        self.assertEqual(len(cells_of(ABILITIES["crossbearing"], {"cell": 34})), 19)
        self.assertEqual(cells_of(ABILITIES["chart"], {}), list(range(100)))

    def test_bad_targets(self):
        for aid, target in (
            ("double", {"cells": [5, 5]}), ("double", {"cells": [5]}), ("double", None),
            ("salvo", {"cell": 3, "dir": "d"}), ("bearing", {"cell": 3}), ("sector", {"cell": 120}),
            ("sector", {"cell": 1.5}), ("crossbearing", {}),
        ):
            with self.subTest(aid=aid, target=target), self.assertRaises(ApiError):
                cells_of(ABILITIES[aid], target)

    def test_every_commander_has_light_mid_ultimate(self):
        self.assertEqual(len(CHARACTERS), 3)
        for character, ids in CHARACTERS.items():
            self.assertEqual([(ABILITIES[i].tier, ABILITIES[i].cost) for i in ids], [("light", 2), ("mid", 4), ("ultimate", 8)])
            self.assertTrue(all(ABILITIES[i].character == character for i in ids))


class GameTest(unittest.TestCase):
    def test_turn_limit(self):
        g = game()
        for p in g.players:
            p.socket = object()
        self.assertEqual(g.view(0, g.turn_ms + 1000)["turnLeft"], TURN_MS - 1000)
        self.assertFalse(g.tick(g.turn_ms + TURN_MS))
        self.assertTrue(g.tick(g.turn_ms + TURN_MS + 1))
        self.assertEqual((g.status, g.reason, g.players[g.turn].out, g.winner()), ("finished", "forfeit", "timeout", 1 - g.turn))
        self.assertIsNone(g.view(0, g.finished_ms)["turnLeft"])

    def test_no_turn_limit_without_anyone_waiting(self):
        g = game()
        g.players[1 - g.turn].socket = None
        g.players[g.turn].socket = object()
        self.assertFalse(g.tick(g.turn_ms + TURN_MS + 1))

    def test_hits_misses_and_turns(self):
        g = game()
        event = g.fire(0, 9, 0, 5)  # Ben's carrier
        self.assertEqual((event["hits"], event["sunk"], event["again"], g.turn, g.version, g.turns), ([9], [], True, 0, 1, 1))
        with self.assertRaisesRegex(ApiError, "Anna ist am Zug"):  # a hit keeps the turn
            g.fire(1, 99, 1, 6)
        g.fire(0, 19, 1, 6)  # hit again: still Anna
        self.assertEqual(g.turn, 0)
        event = g.fire(0, 50, 2, 7)  # a miss ends the turn
        self.assertEqual((event["hits"], g.turn), ([], 1))
        self.assertNotIn("again", event)
        g.fire(1, 99, 3, 8)  # Ben misses: Anna again
        self.assertEqual((g.players[1].shots, g.turn), ({99: False}, 0))
        with self.assertRaisesRegex(ApiError, "schon geschossen"):
            g.fire(0, 9, 4, 9)
        for bad in (-1, 100, "3", None, 2.0):
            with self.subTest(cell=bad), self.assertRaises(ApiError):
                g.fire(0, bad, 4, 9)
        self.assertEqual(g.version, 4)  # nothing refused changed the game
        self.assertEqual([e["seat"] for e in g.log], [0, 0, 0, 1])

    def test_a_hit_keeps_the_turn_in_both_modes(self):
        for mode in ("classic", "tactics"):
            with self.subTest(mode=mode):
                g = game(mode, characters=("gunner", "gunner") if mode == "tactics" else (None, None))
                for v, cell in enumerate((88, 89)):  # Ben's destroyer: hit, hit and sunk
                    event = g.fire(0, cell, v, v)
                    self.assertEqual((g.turn, event["again"]), (0, True))
                self.assertEqual(event["sunk"], ["destroyer"])
                with self.assertRaisesRegex(ApiError, "geändert"):  # the same shot sent twice counts once
                    g.fire(0, 3, 1, 2)
                g.fire(0, 3, 2, 2)  # another ship: still Anna
                self.assertEqual(g.turn, 0)
                g.fire(0, 50, 3, 3)  # the miss hands over
                self.assertEqual((g.turn, g.turns, g.version), (1, 4, 4))
                self.assertEqual([(e["seat"], bool(e.get("again"))) for e in g.log], [(0, True), (0, True), (0, True), (0, False)])
                self.assertEqual(g.players[0].energy, 4 if mode == "tactics" else 0)  # 3 hits and a miss: 4 shots
                view = g.view(1, 4)
                self.assertEqual((view["turn"], view["you"]), (1, 1))  # Ben's screen: his turn now

    def test_out_of_turn_and_stale_versions(self):
        g = game()
        with self.assertRaisesRegex(ApiError, "Anna ist am Zug"):
            g.fire(1, 0, 0, 1)
        g.fire(0, 50, 0, 1)
        with self.assertRaisesRegex(ApiError, "geändert"):  # the same message again (a retry)
            g.fire(0, 51, 0, 1)
        with self.assertRaisesRegex(ApiError, "geändert"):
            g.fire(1, 51, "1", 1)
        self.assertEqual(len(g.players[0].shots), 1)

    def test_sinking_and_victory(self):
        g = game()
        for i, cell in enumerate(COLUMN_CELLS):  # 17 hits in a row: one turn
            self.assertEqual(g.turn, 0)
            event = g.fire(0, cell, i, i)
            if cell == 49:
                self.assertEqual((event["sunk"], event["again"]), (["carrier"], True))  # sinking keeps the turn too
        self.assertNotIn("again", event)  # the last ship: the game is over at once
        self.assertEqual((g.status, g.reason, g.winner()), ("finished", "complete", 0))
        self.assertEqual([p.place for p in g.players], [1, 2])
        self.assertEqual(len(Game.sunk(g.players[1].fleet, g.players[0].shots)), 5)
        # nothing happens after the end
        with self.assertRaisesRegex(ApiError, "vorbei"):
            g.fire(1, 0, g.version, 99)
        with self.assertRaisesRegex(ApiError, "vorbei"):
            g.forfeit(1, "left", 99)

    def test_classic_has_no_energy_or_abilities(self):
        g = game()
        g.fire(0, 9, 0, 1)
        g.fire(0, 50, 1, 1)
        self.assertEqual(g.players[0].energy, 0)
        g.players[1].energy = 8
        with self.assertRaisesRegex(ApiError, "klassischen"):
            g.use(1, "spyglass", {"cell": 0}, 2, 2)
        view = g.view(0, 3)
        self.assertTrue(all(p["energy"] is None and p["character"] is None for p in view["players"]))

    def test_energy(self):
        """+1 for every shot, hit or miss, with the shot itself; ending the turn earns nothing."""
        g = game("tactics", characters=("scout", "gunner"))
        anna, ben = g.players
        v = 0

        def shoot(seat: int, cell: int) -> dict:
            nonlocal v
            event = g.fire(seat, cell, v, v + 1)
            v += 1
            return event

        def turn(seat: int, cells: list[int]) -> int:
            """A turn of these shots (the last one a miss, or the turn goes on); the energy it earned."""
            before = g.players[seat].energy
            for cell in cells:
                event = shoot(seat, cell)
                self.assertEqual(event["energy"], 1)  # credited with the shot, not at the turn's end
            return g.players[seat].energy - before

        # Ben's fleet stands in columns (Anna hits 9, 19, …), Anna's in rows (Ben hits 0, 1, …)
        self.assertEqual(turn(0, [50]), 1)  # one miss: +1, and the turn change adds nothing
        self.assertEqual((anna.energy, g.turn), (1, 1))
        self.assertEqual(turn(1, [0, 1, 99]), 3)  # two hits and a miss: +3
        self.assertEqual(turn(0, [9, 51]), 2)  # one hit and a miss: +2
        before = ben.energy
        self.assertEqual(turn(1, [2]), 1)  # one hit: +1 at once, and Ben is still at it
        self.assertEqual((g.turn, ben.energy), (1, before + 1))
        self.assertEqual(turn(1, [98]), 1)
        self.assertEqual(sum(turn(s, [c]) for s, c in ((0, 52), (1, 97), (0, 53), (1, 96), (0, 54))), 5)  # misses: +1 each
        self.assertEqual((anna.energy, ben.energy), (1 + 2 + 3, 3 + 1 + 1 + 2))
        # a repeated or outdated shot is refused: it earns nothing a second time
        with self.assertRaisesRegex(ApiError, "geändert"):
            g.fire(1, 95, v - 1, v)
        self.assertEqual(ben.energy, 7)
        # the cap
        ben.energy = 10
        self.assertEqual((shoot(1, 95)["energy"], ben.energy), (0, ENERGY_MAX))
        # an ability counts as one action (however many cells it shoots); its cost is paid first
        anna.energy = 0
        ben.energy = 4
        shoot(0, 55)
        event = g.use(1, "salvo", {"cell": 3, "dir": "h"}, v, v + 1)
        v += 1
        self.assertEqual((event["hits"], event["again"], event["energy"], ben.energy, g.turn), ([3, 4], True, 1, 1, 1))
        self.assertEqual(shoot(1, 94)["energy"], 1)  # the miss: +1, nothing for the turn
        self.assertEqual((ben.energy, g.turn), (2, 0))
        self.assertTrue(all(e["energy"] == 1 for e in g.log if e["kind"] in ("shot", "ability") and e["seat"] == 0))

    def test_classic_shots_earn_no_energy(self):
        g = game()
        for v, cell in enumerate((9, 19, 50)):
            event = g.fire(0, cell, v, v)
            self.assertNotIn("energy", event)
        self.assertEqual([p.energy for p in g.players], [0, 0])

    def test_abilities_cost_and_refusals(self):
        g = game("tactics", characters=("navigator", "gunner"))
        with self.assertRaisesRegex(ApiError, "2 Energie"):
            g.use(0, "bearing", {"cell": 0, "dir": "h"}, 0, 1)
        g.players[0].energy = 10
        with self.assertRaisesRegex(ApiError, "nicht"):  # another commander's ability
            g.use(0, "spyglass", {"cell": 0}, 0, 1)
        with self.assertRaises(ApiError):
            g.use(0, "teleport", {}, 0, 1)
        with self.assertRaises(ApiError):  # bad target: nothing paid
            g.use(0, "bearing", {"cell": 0}, 0, 1)
        self.assertEqual(g.players[0].energy, 10)
        g.use(0, "chart", {}, 0, 1)
        self.assertEqual(g.players[0].energy, 10 - 8 + 1)
        g.fire(1, 99, 1, 2)
        g.players[0].energy = 10
        with self.assertRaisesRegex(ApiError, "einmal"):
            g.use(0, "chart", {}, 2, 3)

    def test_scans_never_attack(self):
        g = game("tactics", characters=("scout", "gunner"))
        g.players[0].energy = 10
        event = g.use(0, "spyglass", {"cell": 19}, 0, 1)  # around Ben's carrier: 9, 18, 19, 29 (and off the edge)
        me = g.players[0]
        self.assertEqual(sorted(event["cells"]), [9, 18, 19, 29])
        self.assertEqual(event["found"], [9, 19, 29])
        self.assertEqual(me.shots, {})  # no shot, no damage
        self.assertEqual((me.seen[9], me.seen[18]), (True, False))
        self.assertEqual(me.energy, 10 - 2 + 1)  # one action: +1
        self.assertNotIn("hits", event)
        g.fire(1, 50, 1, 2)
        # shooting a sighted cell is a normal hit (its energy at once)
        me.energy = 0
        g.fire(0, 9, 2, 3)
        self.assertEqual((me.shots[9], me.energy, g.turn), (True, 1, 0))
        view = g.view(0, 4)
        self.assertEqual((view["sea"]["seenShips"], view["sea"]["seenWater"], view["sea"]["hits"]), ([19, 29], [18], [9]))
        g.fire(0, 50, 3, 4)
        self.assertEqual(me.energy, 2)
        g.fire(1, 51, 4, 5)
        # a scan of cells that are all known is refused (no energy for nothing), a scan over a shot cell keeps the shot
        me.energy = 10
        with self.assertRaisesRegex(ApiError, "schon alles"):
            g.use(0, "spyglass", {"cell": 19}, 5, 6)
        g.use(0, "sector", {"cell": 19}, 5, 6)
        sea = g.view(0, 6)["sea"]
        self.assertEqual((sea["hits"], sea["seenShips"], sea["seenWater"]), ([9], [19, 29], [8, 18, 28]))

    def test_scout(self):
        g = game("tactics", characters=("scout", "scout"))
        g.players[0].energy = 10
        event = g.use(0, "recon", {"cell": 27}, 0, 1)  # 5 × 5 around H3
        self.assertEqual(len(event["cells"]), 25)
        self.assertEqual(event["found"], [5, 7, 9, 15, 17, 19, 25, 27, 29, 37, 39, 49])
        self.assertEqual(g.players[0].energy, 3)

    def test_gunner(self):
        g = game("tactics", characters=("gunner", "gunner"))
        me = g.players[0]
        me.energy = 10
        event = g.use(0, "double", {"cells": [9, 50]}, 0, 1)
        self.assertEqual((me.shots, event["hits"], g.turn), ({9: True, 50: False}, [9], 0))  # one of two hit: again
        g.fire(0, 51, 1, 2)
        g.fire(1, 99, 2, 3)
        with self.assertRaisesRegex(ApiError, "schon geschossen"):  # both cells must be new
            g.use(0, "double", {"cells": [9, 60]}, 3, 4)
        event = g.use(0, "barrage", {"cell": 18}, 3, 4)  # 3 × 3 around I2: 9 was shot already, only the new cells
        self.assertEqual(sorted(event["cells"]), [7, 8, 9, 17, 18, 19, 27, 28, 29])
        self.assertEqual(event["hits"], [7, 17, 19, 27, 29])
        self.assertEqual(sorted(c for c in me.shots if c in (7, 8, 17, 18, 19, 27, 28, 29)), [7, 8, 17, 18, 19, 27, 28, 29])
        me.energy = 10  # the barrage hit: Anna again
        with self.assertRaisesRegex(ApiError, "überall"):
            g.use(0, "barrage", {"cell": 18}, 4, 5)
        event = g.use(0, "salvo", {"cell": 39, "dir": "v"}, 4, 5)  # finishes the carrier
        self.assertEqual((event["hits"], event["sunk"]), ([39, 49], ["carrier"]))
        self.assertEqual(event["cells"], [39, 49, 59, 69])

    def test_attack_ability_can_win_in_the_middle(self):
        g = game("tactics", characters=("gunner", "gunner"))
        me = g.players[0]
        for c in COLUMN_CELLS:
            me.shots[c] = True
        del me.shots[89]
        me.energy = 8
        event = g.use(0, "barrage", {"cell": 88}, 0, 1)
        self.assertEqual((event["sunk"], g.status, g.winner()), (["destroyer"], "finished", 0))

    def test_navigator(self):
        g = game("tactics", characters=("navigator", "navigator"))
        me = g.players[0]
        me.energy = 10
        event = g.use(0, "bearing", {"cell": 50, "dir": "h"}, 0, 1)  # row 6 of Ben's sea: nothing from the left until …
        self.assertEqual(event["found"], [])  # no ship in row 6? columns 3, 5 end at row 2, 7 at row 3, 9 at 4
        self.assertEqual(sorted(event["cells"]), list(range(50, 60)))
        self.assertTrue(all(me.seen[c] is False for c in range(50, 60)))
        g.fire(1, 99, 1, 2)
        event = g.use(0, "crossbearing", {"cell": 11}, 2, 3)  # row 2 and column 2
        # row 2 from the left: 10, 11, 12, then the submarine at 13; from the right: 19 (carrier)
        # column 2 from the top: water down to the end
        self.assertEqual(event["found"], [13, 19])
        self.assertIn(12, event["cells"])
        self.assertNotIn(14, event["cells"])
        self.assertTrue(me.seen[13] and me.seen[19])
        g.fire(1, 98, 3, 4)
        me.energy = 8
        event = g.use(0, "chart", {}, 4, 5)
        self.assertEqual(me.chart["rows"], [4, 4, 4, 2, 1, 0, 0, 0, 2, 0])
        self.assertEqual(me.chart["cols"], [0, 0, 0, 3, 0, 3, 0, 4, 1, 6])
        # rows and columns without any segment are water
        self.assertTrue(all(me.seen[c] is False for c in range(90, 100)))
        self.assertNotIn(1, me.shots)

    def test_views_keep_the_fleets_secret(self):
        g = game("tactics", characters=("scout", "gunner"))
        g.fire(0, 9, 0, 1)
        view = g.view(0, 2)
        self.assertEqual([s["cells"] for s in view["own"]["ships"]], parse_fleet(ROWS))
        # of Ben's sea only the own shot: no ship cells, no sightings, no chart
        self.assertEqual(view["sea"], {
            "hits": [9], "misses": [], "sunk": [], "seenShips": [], "seenWater": [], "chart": None, "ships": None,
        })
        self.assertTrue(all(set(s) == {"id", "size", "sunk"} for p in view["players"] for s in p["fleet"]))
        other = g.view(1, 2)
        self.assertEqual(other["own"]["hits"], [9])
        self.assertEqual([s["cells"] for s in other["own"]["ships"]], parse_fleet(COLUMNS))
        # the end reveals both fleets
        g.forfeit(1, "left", 3)
        self.assertEqual([s["cells"] for s in g.view(0, 4)["sea"]["ships"]], parse_fleet(COLUMNS))

    def test_scanned_cells_show_on_the_own_sea(self):
        g = game("tactics", characters=("scout", "gunner"))
        g.players[0].energy = 2
        g.use(0, "spyglass", {"cell": 55}, 0, 1)
        self.assertEqual(g.view(1, 2)["own"]["scanned"], [45, 54, 55, 56, 65])

    def test_forfeits_and_time(self):
        g = game()
        g.forfeit(1, "left", 5)
        self.assertEqual((g.status, g.reason, g.winner(), g.players[1].out), ("finished", "forfeit", 0, "left"))

        g = game()
        g.players[0].gone_ms = 1000
        g.players[1].socket = object()
        g.turn_ms = 1000
        self.assertFalse(g.tick(1000 + GRACE_MS))
        self.assertTrue(g.tick(1001 + GRACE_MS))
        self.assertEqual((g.players[0].out, g.winner()), ("abandoned", 1))

        g = game()  # the opponent is gone too: nobody loses for it, only a day later it's aborted
        g.players[0].gone_ms = g.players[1].gone_ms = 1000
        self.assertFalse(g.tick(1000 + GRACE_MS * 2))
        self.assertTrue(g.tick(1001 + IDLE_MS))
        self.assertEqual((g.status, g.winner()), ("aborted", None))

    def test_state_round_trip(self):
        g = game("tactics", characters=("navigator", "scout"))
        g.players[0].energy = 10
        g.use(0, "chart", {}, 0, 1)
        g.fire(1, 0, 1, 2)
        copy = game("tactics")
        copy.load(json.loads(json.dumps(g.state())))
        copy.turn_ms = g.turn_ms  # the running turn starts anew after a restart
        self.assertEqual(copy.view(0, 3), g.view(0, 3))
        self.assertEqual(copy.view(1, 3), g.view(1, 3))


class StoreTest(unittest.TestCase):
    def tearDown(self):
        db._run("DELETE FROM ships_games")

    def finished(self) -> Game:
        g = game()
        g.id = "S1"
        shipsdb.insert_game(g)
        g.fire(0, 9, 0, 2)
        g.forfeit(1, "left", 3)
        return g

    def test_stored_once(self):
        g = self.finished()
        self.assertTrue(shipsdb.finish(g))
        self.assertFalse(shipsdb.finish(g))
        seats = shipsdb.seats("S1")
        self.assertEqual([(s["name"], s["place"], s["shots"], s["hits"], s["out"]) for s in seats], [("Anna", 1, 1, 1, None), ("Ben", 2, 0, 0, "left")])

    def test_simultaneous_finishes(self):
        g = self.finished()
        results = []
        threads = [threading.Thread(target=lambda: results.append(shipsdb.finish(g))) for _ in range(8)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()
        self.assertEqual(sorted(results), [False] * 7 + [True])

    def test_finished_games_are_not_overwritten(self):
        g = self.finished()
        shipsdb.finish(g)
        g.players[0].shots[55] = False
        shipsdb.save(g)  # a late save of an old copy changes nothing
        self.assertNotIn(55, shipsdb.load(shipsdb.game("S1"), 10).players[0].shots)

    def test_load_after_restart(self):
        g = game("tactics", characters=("scout", "gunner"))
        g.id = "S2"
        shipsdb.insert_game(g)
        g.fire(0, 9, 0, 5)
        shipsdb.save(g)
        back = shipsdb.load(shipsdb.game("S2"), 1000)
        self.assertEqual((back.players[0].shots, back.turn, back.version, back.turn_ms), ({9: True}, 0, 1, 1000))
        self.assertEqual(back.players[0].energy, 1)  # the hit's energy was stored with it
        back.fire(0, 50, 1, 1001)
        self.assertEqual(back.players[0].energy, 2)
        back.load({**g.state(), "turnHit": True})  # stored before the hit bonus was dropped: still loads
        self.assertEqual((back.players[0].character, back.players[1].fleet), ("scout", parse_fleet(COLUMNS)))
        self.assertTrue(all(p.gone_ms == 1000 for p in back.players))


def receive(ws, kind: str, until=lambda msg: True, limit: int = 2000) -> dict:
    """The next message of a type (that fits `until`), skipping the others."""
    for _ in range(limit):
        msg = ws.receive_json()
        if msg["type"] == kind and until(msg):
            return msg
    raise AssertionError(f"no {kind} message")


def gone(player: Player, timeout: float = 10) -> None:
    """Waits until the server noticed that a seat closed its WebSocket."""
    end = time.monotonic() + timeout
    while player.connected or player.gone_ms is None:
        if time.monotonic() > end:
            raise AssertionError(f"{player.name} still connected")
        time.sleep(0.01)


def at(version: int):
    return lambda m: m["game"]["version"] == version


class ShipsApiTest(unittest.TestCase):
    def setUp(self):
        self.enterContext(mock.patch.object(db, "close"))
        for limiter in [*main.limits.values(), *shipsroutes.limits.values()]:
            limiter._hits.clear()
        shipsroutes.lobbies.clear()
        shipsroutes.games.clear()
        daily.offset_ms = 0

    def tearDown(self):
        daily.offset_ms = 0
        db._run("DELETE FROM ships_games")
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

    def lobby(self, host: TestClient, mode="classic", public=False) -> str:
        res = host.post("/api/ships/lobbies", json={"mode": mode, "public": public})
        self.assertEqual(res.status_code, 200, res.text)
        return res.json()["id"]

    def join(self, gid: str, name: str) -> str:
        res = TestClient(main.app).post(f"/api/ships/lobbies/{gid}/join", json={"name": name})
        self.assertEqual(res.status_code, 200, res.text)
        return res.json()["token"]

    def start(self, h, g, mode="classic", host=("scout", ROWS), guest=("gunner", COLUMNS)) -> dict:
        """Guest ready, host starts; the first state on both sockets."""
        h.send_json({})
        g.send_json({"token": self.guest_token})
        receive(h, "lobby", lambda m: len(m["players"]) == 2 and m["players"][1]["connected"])
        g.send_json({"type": "ready", "ready": True, "fleet": guest[1], "character": guest[0]})
        receive(h, "lobby", lambda m: m["startable"])
        h.send_json({"type": "start", "fleet": host[1], "character": host[0]})
        receive(g, "state")
        return receive(h, "state")["game"]

    def test_a_lobby_survives_a_deleted_account(self):
        host, guest = self.account("Host1"), self.account("Gast1")
        gid = self.lobby(host)
        self.assertEqual(guest.post(f"/api/ships/lobbies/{gid}/join", json={}).status_code, 200)
        room = shipsroutes.lobbies[gid]
        self.assertEqual(guest.post("/api/delete", json={"password": PASSWORD}).status_code, 200)
        asyncio.run(shipsroutes._start_lobby(room))
        self.assertIn(gid, shipsroutes.lobbies)
        self.assertIsNone(room.guest)
        self.assertEqual(len(shipsroutes.games), 0)

    def test_lobby_rules(self):
        anna = self.account("Anna")
        self.assertEqual(TestClient(main.app).post("/api/ships/lobbies", json={}).status_code, 401)
        self.assertEqual(anna.post("/api/ships/lobbies", json={"mode": "salvo"}).status_code, 400)
        gid = self.lobby(anna, "tactics", public=True)
        guest = TestClient(main.app)
        listed = guest.get("/api/ships/lobbies").json()["lobbies"]
        self.assertEqual([(l["id"], l["host"], l["mode"]) for l in listed], [(gid, "Anna", "tactics")])
        self.assertEqual(guest.post(f"/api/ships/lobbies/{gid}/join", json={"name": "anna"}).status_code, 409)
        self.assertEqual(guest.post(f"/api/ships/lobbies/{gid}/join", json={"name": "!"}).status_code, 400)
        self.assertEqual(anna.post(f"/api/ships/lobbies/{gid}/join", json={}).status_code, 409)  # own lobby
        self.guest_token = self.join(gid, "Ben")
        self.assertEqual(guest.post(f"/api/ships/lobbies/{gid}/join", json={"name": "Cleo"}).status_code, 409)  # two at most
        self.assertEqual(guest.get(f"/api/ships/lobbies/{gid}").json()["status"], "full")

        with TestClient(main.app) as client:
            url = f"/api/ships/ws/game/{gid}"
            with client.websocket_connect(url, headers=self.cookie(anna)) as h, client.websocket_connect(url) as g:
                h.send_json({})
                g.send_json({"token": self.guest_token})
                receive(h, "lobby", lambda m: m["players"][1]["connected"])
                h.send_json({"type": "start", "fleet": ROWS, "character": "scout"})
                self.assertIn("nicht bereit", receive(h, "error")["error"])
                g.send_json({"type": "ready", "ready": True, "fleet": ROWS[:3], "character": "scout"})
                self.assertIn("Schiffe", receive(g, "error")["error"])
                g.send_json({"type": "ready", "ready": True, "fleet": COLUMNS})  # no commander in tactics
                self.assertIn("Kommandanten", receive(g, "error")["error"])
                g.send_json({"type": "ready", "ready": True, "fleet": COLUMNS, "character": "gunner"})
                lobby = receive(h, "lobby", lambda m: m["startable"])
                # the host learns that Ben is ready, never his fleet or commander
                self.assertNotIn("gunner", json.dumps(lobby))
                self.assertIsNone(lobby["setup"])
                mine = receive(g, "lobby", lambda m: m["setup"] is not None)
                self.assertEqual((mine["setup"]["fleet"], mine["setup"]["character"]), (COLUMNS, "gunner"))
                g.send_json({"type": "mode", "mode": "classic"})  # only the host
                receive(g, "error")
                h.send_json({"type": "mode", "mode": "classic"})
                lobby = receive(h, "lobby", lambda m: m["mode"] == "classic")
                self.assertFalse(lobby["startable"])  # the guest agrees to the new mode again
                g.send_json({"type": "ready", "ready": True, "fleet": COLUMNS})
                receive(h, "lobby", lambda m: m["startable"])
                h.send_json({"type": "public", "public": False})
                receive(h, "lobby", lambda m: not m["public"])
                self.assertEqual(guest.get("/api/ships/lobbies").json()["lobbies"], [])
                h.send_json({"type": "start", "fleet": [ROWS[0], ROWS[0], *ROWS[2:]]})
                self.assertIn("übereinander", receive(h, "error")["error"])
                h.send_json({"type": "start", "fleet": ROWS})
                state = receive(g, "state")["game"]
                self.assertEqual((state["mode"], {p["name"] for p in state["players"]}), ("classic", {"Anna", "Ben"}))
                self.assertTrue(all(p["character"] is None and p["energy"] is None for p in state["players"]))
        self.assertEqual(guest.post(f"/api/ships/lobbies/{gid}/join", json={"name": "Emil"}).status_code, 409)  # started
        self.assertEqual(guest.get(f"/api/ships/lobbies/{gid}").json()["status"], "started")

    def test_kick_and_leave(self):
        anna = self.account("Anna")
        gid = self.lobby(anna)
        token = self.join(gid, "Ben")
        with TestClient(main.app) as client:
            url = f"/api/ships/ws/game/{gid}"
            with client.websocket_connect(url, headers=self.cookie(anna)) as h, client.websocket_connect(url) as g:
                h.send_json({})
                g.send_json({"token": token})
                receive(h, "lobby", lambda m: len(m["players"]) == 2)
                h.send_json({"type": "kick"})
                self.assertEqual(receive(g, "kicked")["type"], "kicked")
                receive(h, "lobby", lambda m: len(m["players"]) == 1)
        token = self.join(gid, "Cleo")
        with TestClient(main.app) as client:
            with client.websocket_connect(f"/api/ships/ws/game/{gid}") as g:
                g.send_json({"token": token})
                receive(g, "lobby")
                g.send_json({"type": "leave"})
                self.assertIn("verlassen", receive(g, "closed")["reason"])
        self.assertIsNone(shipsroutes.lobbies[gid].guest)

    def test_a_tactics_game(self):
        anna = self.account("Anna")
        gid = self.lobby(anna, "tactics")
        self.guest_token = self.join(gid, "Ben")
        with TestClient(main.app) as client:
            url = f"/api/ships/ws/game/{gid}"
            with client.websocket_connect(url, headers=self.cookie(anna)) as h, client.websocket_connect(url) as g:
                state = self.start(h, g, "tactics")
                by_name = {p["name"]: p for p in state["players"]}
                self.assertEqual((by_name["Anna"]["character"], by_name["Ben"]["character"]), ("scout", "gunner"))
                sockets = {"Anna": h, "Ben": g}
                fleets = {"Anna": COLUMN_CELLS, "Ben": ROW_CELLS}  # what each has to hit
                mover = state["players"][state["turn"]]["name"]
                other = "Ben" if mover == "Anna" else "Anna"

                # out of turn, and the same shot twice at once: one shot only
                sockets[other].send_json({"type": "fire", "v": 0, "cell": 0})
                self.assertIn("am Zug", receive(sockets[other], "error")["error"])
                sockets[mover].send_json({"type": "fire", "v": 0, "cell": fleets[mover][0]})
                sockets[mover].send_json({"type": "fire", "v": 0, "cell": fleets[mover][1]})
                state = receive(sockets[mover], "state", at(1))["game"]
                self.assertIn("geändert", receive(sockets[mover], "error")["error"])
                me = state["players"][state["you"]]
                # a hit: the same player again, +1 energy with the shot (both shots sent at once count once)
                self.assertEqual((me["shots"], me["hits"], me["energy"], state["turn"]), (1, 1, 1, state["you"]))
                self.assertTrue(state["log"][-1]["again"])
                sockets[other].send_json({"type": "fire", "v": 1, "cell": 0})
                self.assertIn("am Zug", receive(sockets[other], "error")["error"])
                sockets[mover].send_json({"type": "fire", "v": 1, "cell": 66})  # water: the turn ends
                state = receive(sockets[mover], "state", at(2))["game"]
                self.assertEqual((state["players"][state["you"]]["energy"], state["turn"]), (2, 1 - state["you"]))
                # an ability the energy can't pay, and one it can
                ultimate = {"Anna": "recon", "Ben": "barrage"}[other]
                sockets[other].send_json({"type": "ability", "v": 2, "ability": ultimate, "target": {"cell": 44}})
                self.assertIn("8 Energie", receive(sockets[other], "error")["error"])
                sockets[other].send_json({"type": "fire", "v": 2, "cell": 99 if other == "Anna" else 50})
                state = receive(sockets[mover], "state", at(3))["game"]
                ability = {"Anna": ("spyglass", {"cell": 55}), "Ben": ("double", {"cells": [60, 61]})}[mover]
                sockets[mover].send_json({"type": "ability", "v": 3, "ability": ability[0], "target": ability[1]})
                state = receive(sockets[mover], "state", at(4))["game"]
                # the ability costs 2 and, as one action, earns 1; Anna's scan ends her turn, Ben's double shot hits: he stays
                self.assertEqual(state["players"][state["you"]]["energy"], 2 - 2 + 1)
                self.assertEqual(state["turn"], state["you"] if mover == "Ben" else 1 - state["you"])
                self.assertEqual(state["log"][-1]["ability"], ability[0])
                # leaving gives the opponent the win
                sockets[other].send_json({"type": "leave"})
                end = receive(sockets[mover], "state", lambda m: m["game"]["status"] == "finished")["game"]
                self.assertEqual((end["reason"], end["players"][end["you"]]["place"]), ("forfeit", 1))
                self.assertIsNotNone(end["sea"]["ships"])  # the end shows the other fleet
                sockets[mover].send_json({"type": "fire", "v": end["version"], "cell": 77})
                self.assertIn("vorbei", receive(sockets[mover], "error")["error"])

        stats = anna.get("/api/ships/me").json()["me"]
        self.assertEqual((stats["games"], stats["modes"]["tactics"]["games"], stats["characters"]["scout"]["games"]), (1, 1, 1))
        self.assertEqual(stats["recent"][0]["opponentCharacter"], "gunner")

    def test_a_classic_game_to_the_end(self):
        anna = self.account("Anna")
        gid = self.lobby(anna)
        self.guest_token = self.join(gid, "Ben")
        with TestClient(main.app) as client:
            url = f"/api/ships/ws/game/{gid}"
            with client.websocket_connect(url, headers=self.cookie(anna)) as h, client.websocket_connect(url) as g:
                state = self.start(h, g)
                sockets = {"Anna": h, "Ben": g}
                # Anna (rows) sinks Ben (columns), Ben only finds water
                targets = {"Anna": iter(COLUMN_CELLS), "Ben": iter(water(ROW_CELLS))}
                # the guest's socket never sees the host's fleet
                while state["status"] == "active":
                    name = state["players"][state["turn"]]["name"]
                    ws = sockets[name]
                    ws.send_json({"type": "fire", "v": state["version"], "cell": next(targets[name])})
                    msg = receive(g, "state", at(state["version"] + 1))["game"]
                    if msg["status"] == "active":
                        self.assertIsNone(msg["sea"]["ships"])
                        hidden = set(ROW_CELLS) - set(msg["sea"]["hits"])
                        self.assertFalse(hidden & set(msg["sea"]["seenShips"] + [c for s in msg["sea"]["sunk"] for c in s["cells"]]))
                    state = receive(h, "state", at(state["version"] + 1))["game"]
                self.assertEqual((state["reason"], state["players"][state["you"]]["place"]), ("complete", 1))
                self.assertTrue(all(s["sunk"] for s in next(p for p in state["players"] if p["name"] == "Ben")["fleet"]))
                # the next round: only the host opens it, both keep their seats
                g.send_json({"type": "rematch"})
                receive(g, "error")
                h.send_json({"type": "rematch"})
                new = receive(g, "rematch")["game"]
            with client.websocket_connect(f"/api/ships/ws/game/{new}") as g:
                g.send_json({"token": self.guest_token})
                lobby = receive(g, "lobby")
                self.assertEqual((len(lobby["players"]), lobby["mode"], lobby["setup"]), (2, "classic", None))

        me = anna.get("/api/ships/me").json()["me"]
        self.assertEqual((me["games"], me["wins"], me["hits"], me["sunk"], me["accuracy"]), (1, 1, 17, 5, 100.0))
        board = anna.get("/api/ships/leaderboard").json()["players"]
        self.assertEqual([(r["name"], r["wins"], r["games"]) for r in board], [("Anna", 1, 1)])
        export = anna.get("/api/export").json()["pixelShips"]["partien"][0]
        self.assertEqual((export["platz"], export["treffer"], export["flotte"]["carrier"]), (1, 17, [0, 1, 2, 3, 4]))
        res = TestClient(main.app).get(f"/api/ships/games/{gid}", headers={"x-ships-token": self.guest_token})
        self.assertEqual(res.json()["game"]["players"][res.json()["game"]["you"]]["name"], "Ben")
        self.assertEqual(TestClient(main.app).get(f"/api/ships/games/{gid}").status_code, 403)
        self.assertEqual(self.account("Mallory").get(f"/api/ships/games/{gid}").status_code, 403)

    def test_reconnect_disconnect_and_restart(self):
        anna = self.account("Anna")
        gid = self.lobby(anna)
        self.guest_token = self.join(gid, "Ben")
        url = f"/api/ships/ws/game/{gid}"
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
            with client.websocket_connect(url, headers=self.cookie(anna)) as h:
                with client.websocket_connect(url) as g:
                    state = self.start(h, g)
                game = shipsroutes.games[gid]
                ben = next(i for i, p in enumerate(game.players) if p.name == "Ben")
                gone(game.players[ben])
                # a refresh brings the same seat back with the same game
                with client.websocket_connect(url) as g:
                    g.send_json({"token": self.guest_token})
                    back = receive(g, "state")["game"]
                    self.assertEqual((back["you"], back["version"]), (ben, state["version"]))
                    with client.websocket_connect(url) as g2:  # a second window takes over
                        g2.send_json({"token": self.guest_token})
                        self.assertIn("anderen Fenster", receive(g, "closed")["reason"])
                        receive(h, "state", lambda m: m["game"]["players"][ben]["connected"])
                gone(game.players[ben])
                if state["turn"] != ben:
                    h.send_json({"type": "fire", "v": state["version"], "cell": 0})
                    state = receive(h, "state", at(state["version"] + 1))["game"]
                version = state["version"]

        shipsroutes.games.clear()  # the api restarts
        with TestClient(main.app) as client:
            restored = shipsroutes.games[gid]
            self.assertEqual(restored.version, version)
            with client.websocket_connect(url, headers=self.cookie(anna)) as h:
                h.send_json({})
                again = receive(h, "state")["game"]
                self.assertEqual((again["turn"], again["sea"]), (state["turn"], state["sea"]))
                # Ben is to move and stays away while Anna is connected: Ben loses
                shipsroutes.games[gid].turn_ms = daily.now_ms()
                daily.offset_ms = GRACE_MS + 1000
                end = receive(h, "state", lambda m: m["game"]["status"] == "finished")["game"]
                self.assertEqual((end["players"][ben]["out"], end["players"][1 - ben]["place"]), ("abandoned", 1))
        self.assertEqual(shipsdb.game(gid)["status"], "finished")


if __name__ == "__main__":
    unittest.main()
