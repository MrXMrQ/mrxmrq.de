"""The shared scenes of /aio1/ to /aio3/: the fire over time, the limits, and the WebSocket.

    cd app/api && .venv/bin/python -m unittest -v test_aio
"""

import json
import os
import secrets
import tempfile
import time
import unittest
from unittest import mock

os.environ.setdefault("ACCOUNTS_PEPPER", secrets.token_hex(32))
os.environ.setdefault("ACCOUNTS_DB", os.path.join(tempfile.mkdtemp(), "test.db"))
os.environ.setdefault("COOKIE_SECURE", "0")
os.environ.setdefault("QUIZ_MEDIA_DIR", os.path.join(tempfile.mkdtemp(), "quiz-media"))
os.environ.setdefault("GAMES_PREPARE", "0")

from fastapi.testclient import TestClient  # noqa: E402
from starlette.websockets import WebSocketDisconnect  # noqa: E402

import aioroutes  # noqa: E402
import db  # noqa: E402
import main  # noqa: E402
from aioroutes import FIRE_LOG, FIRE_MAX, FIRE_START, SCENE_ACTIONS_PER_SECOND, SCENE_VERSION, WORLDS, Scene  # noqa: E402

HOUSE = "/api/aio/ws/house"
SPACE = "/api/aio/ws/space"
GOLD = "/api/aio/ws/gold"


class SceneTest(unittest.TestCase):
    def setUp(self):
        self.scene = Scene(WORLDS["house"])

    def test_the_fire_burns_down_to_its_embers_and_no_further(self):
        start = self.scene.fire_at
        self.assertEqual(self.scene.fire_now(start), FIRE_START)
        self.assertLess(self.scene.fire_now(start + 3600), FIRE_START)
        self.assertEqual(self.scene.fire_now(start + 24 * 3600), 0)

    def test_wood_feeds_the_fire_up_to_its_maximum(self):
        self.scene.add_log(self.scene.fire_at)
        self.assertEqual(self.scene.fire, FIRE_START + FIRE_LOG)
        for _ in range(20):
            self.scene.add_log(self.scene.fire_at)
        self.assertEqual(self.scene.fire, FIRE_MAX)

    def test_wood_counts_from_what_is_left_of_the_fire(self):
        later = self.scene.fire_at + 24 * 3600
        self.scene.add_log(later)
        self.assertEqual(self.scene.fire, FIRE_LOG)
        self.assertEqual(self.scene.fire_at, later)

    def test_the_scene_limits_actions_per_second(self):
        now = time.monotonic()
        allowed = [self.scene.allow(now) for _ in range(SCENE_ACTIONS_PER_SECOND + 5)]
        self.assertEqual(allowed.count(True), SCENE_ACTIONS_PER_SECOND)
        self.assertTrue(self.scene.allow(now + 2))


class SocketTest(unittest.TestCase):
    def setUp(self):
        # `with TestClient(app)` runs the app's shutdown, which would close the database
        self.enterContext(mock.patch.object(db, "close"))
        # the limit per connection has its own test
        self.enterContext(mock.patch.object(aioroutes, "ACTION_SECONDS", 0))
        self.enterContext(mock.patch.dict(aioroutes.scenes, {name: Scene(actions) for name, actions in WORLDS.items()}))

    def test_a_new_connection_gets_the_scene(self):
        with TestClient(main.app) as client, client.websocket_connect(HOUSE) as socket:
            state = socket.receive_json()
            self.assertEqual(state["type"], "state")
            self.assertEqual(state["scene"], SCENE_VERSION)
            self.assertEqual(state["snow"], False)
            self.assertAlmostEqual(state["fire"], FIRE_START, delta=0.1)

    def test_what_one_does_reaches_everybody_in_that_world(self):
        with TestClient(main.app) as client, client.websocket_connect(HOUSE) as a, client.websocket_connect(HOUSE) as b:
            a.receive_json(), b.receive_json()

            a.send_json({"type": "log"})
            for socket in (a, b):
                self.assertEqual(socket.receive_json(), {"type": "event", "kind": "log"})
                self.assertAlmostEqual(socket.receive_json()["fire"], FIRE_START + FIRE_LOG, delta=0.1)

            b.send_json({"type": "pet"})
            for socket in (a, b):
                self.assertEqual(socket.receive_json(), {"type": "event", "kind": "pet"})

            b.send_json({"type": "lantern", "x": 0.25, "y": 0.5})
            for socket in (a, b):
                self.assertEqual(socket.receive_json(), {"type": "event", "kind": "lantern", "x": 0.25})

            a.send_json({"type": "snow"})
            for socket in (a, b):
                self.assertTrue(socket.receive_json()["snow"])

    def test_the_worlds_know_nothing_of_each_other(self):
        with TestClient(main.app) as client, client.websocket_connect(HOUSE) as house, client.websocket_connect(GOLD) as gold:
            house.receive_json(), gold.receive_json()
            house.send_json({"type": "log"})
            self.assertEqual(house.receive_json()["kind"], "log")
            self.assertAlmostEqual(house.receive_json()["fire"], FIRE_START + FIRE_LOG, delta=0.1)
            gold.send_json({"type": "ping"})
            self.assertEqual(gold.receive_json(), {"type": "pong"})
            self.assertAlmostEqual(aioroutes.scenes["gold"].fire, FIRE_START, delta=0.1)

    def test_a_star_feeds_the_black_hole(self):
        with TestClient(main.app) as client, client.websocket_connect(SPACE) as socket:
            socket.receive_json()
            socket.send_json({"type": "star", "x": 0.1, "y": 0.9})
            self.assertEqual(socket.receive_json(), {"type": "event", "kind": "star", "x": 0.1, "y": 0.9})
            self.assertAlmostEqual(socket.receive_json()["fire"], FIRE_START + FIRE_LOG, delta=0.1)

    def test_each_world_has_its_own_things_to_do(self):
        for url, kinds in ((SPACE, ("slow", "pet")), (GOLD, ("praise", "leaves", "pet"))):
            with TestClient(main.app) as client, client.websocket_connect(url) as socket:
                socket.receive_json()
                for kind in kinds:
                    socket.send_json({"type": kind})
                    self.assertEqual(socket.receive_json(), {"type": "event", "kind": kind})

    def test_things_of_another_world_do_nothing(self):
        with TestClient(main.app) as client, client.websocket_connect(GOLD) as socket:
            socket.receive_json()
            for msg in ({"type": "snow"}, {"type": "lantern", "x": 0.5}, {"type": "slow"}, {"type": "star", "x": 0.5, "y": 0.5}):
                socket.send_json(msg)
            socket.send_json({"type": "ping"})
            self.assertEqual(socket.receive_json(), {"type": "pong"})
            self.assertFalse(aioroutes.scenes["gold"].snow)

    def test_a_new_connection_sees_what_happened_before(self):
        with TestClient(main.app) as client:
            with client.websocket_connect(HOUSE) as a:
                a.receive_json()
                a.send_json({"type": "snow"})
                self.assertTrue(a.receive_json()["snow"])
            with client.websocket_connect(HOUSE) as b:
                self.assertTrue(b.receive_json()["snow"])

    def test_nonsense_changes_nothing(self):
        with TestClient(main.app) as client, client.websocket_connect(HOUSE) as socket:
            socket.receive_json()
            for msg in (
                {"type": "lantern"},
                {"type": "lantern", "x": 2},
                {"type": "lantern", "x": -0.1},
                {"type": "lantern", "x": True},
                {"type": "lantern", "x": "0.5"},
                {"type": "lantern", "x": float("nan")},
                {"type": "fire", "fire": 100},
                {"type": ["log"]},
                {"type": {"a": 1}},
                {"type": None},
                {},
            ):
                socket.send_text(json.dumps(msg))  # NaN too, which a browser can't send
            socket.send_json({"type": "ping"})
            self.assertEqual(socket.receive_json(), {"type": "pong"})

    def test_a_star_needs_a_place(self):
        with TestClient(main.app) as client, client.websocket_connect(SPACE) as socket:
            socket.receive_json()
            socket.send_json({"type": "star", "x": 0.5})
            socket.send_json({"type": "ping"})
            self.assertEqual(socket.receive_json(), {"type": "pong"})

    def test_a_connection_can_not_click_faster_than_the_limit(self):
        with mock.patch.object(aioroutes, "ACTION_SECONDS", 60), TestClient(main.app) as client:
            with client.websocket_connect(HOUSE) as socket:
                socket.receive_json()
                socket.send_json({"type": "pet"})
                self.assertEqual(socket.receive_json()["kind"], "pet")
                socket.send_json({"type": "pet"})
                socket.send_json({"type": "ping"})
                self.assertEqual(socket.receive_json(), {"type": "pong"})

    def test_a_full_scene_turns_new_connections_away(self):
        with mock.patch.object(aioroutes, "SOCKETS_MAX", 1), TestClient(main.app) as client:
            with client.websocket_connect(HOUSE) as socket:
                socket.receive_json()
                with self.assertRaises(WebSocketDisconnect), client.websocket_connect(HOUSE):
                    pass

    def test_an_unknown_world_turns_connections_away(self):
        with TestClient(main.app) as client:
            with self.assertRaises(WebSocketDisconnect), client.websocket_connect("/api/aio/ws/scene"):
                pass

    def test_other_sites_can_not_connect(self):
        with TestClient(main.app) as client:
            with self.assertRaises(WebSocketDisconnect):
                with client.websocket_connect(HOUSE, headers={"origin": "https://example.com"}):
                    pass


if __name__ == "__main__":
    unittest.main()
