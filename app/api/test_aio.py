"""The shared scene of /aio/: the fire over time, the limits, and the WebSocket.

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
from aioroutes import FIRE_LOG, FIRE_MAX, FIRE_START, SCENE_ACTIONS_PER_SECOND, Scene  # noqa: E402

URL = "/api/aio/ws/scene"


class SceneTest(unittest.TestCase):
    def test_the_fire_burns_down_to_its_embers_and_no_further(self):
        scene = Scene()
        start = scene.fire_at
        self.assertEqual(scene.fire_now(start), FIRE_START)
        self.assertLess(scene.fire_now(start + 3600), FIRE_START)
        self.assertEqual(scene.fire_now(start + 24 * 3600), 0)

    def test_wood_feeds_the_fire_up_to_its_maximum(self):
        scene = Scene()
        scene.add_log(scene.fire_at)
        self.assertEqual(scene.fire, FIRE_START + FIRE_LOG)
        for _ in range(20):
            scene.add_log(scene.fire_at)
        self.assertEqual(scene.fire, FIRE_MAX)

    def test_wood_counts_from_what_is_left_of_the_fire(self):
        scene = Scene()
        later = scene.fire_at + 24 * 3600
        scene.add_log(later)
        self.assertEqual(scene.fire, FIRE_LOG)
        self.assertEqual(scene.fire_at, later)

    def test_the_scene_limits_actions_per_second(self):
        scene = Scene()
        now = time.monotonic()
        allowed = [scene.allow(now) for _ in range(SCENE_ACTIONS_PER_SECOND + 5)]
        self.assertEqual(allowed.count(True), SCENE_ACTIONS_PER_SECOND)
        self.assertTrue(scene.allow(now + 2))


class SocketTest(unittest.TestCase):
    def setUp(self):
        # `with TestClient(app)` runs the app's shutdown, which would close the database
        self.enterContext(mock.patch.object(db, "close"))
        # the limit per connection has its own test
        self.enterContext(mock.patch.object(aioroutes, "ACTION_SECONDS", 0))
        aioroutes.scene = Scene()

    def test_a_new_connection_gets_the_scene(self):
        with TestClient(main.app) as client, client.websocket_connect(URL) as socket:
            state = socket.receive_json()
            self.assertEqual(state["type"], "state")
            self.assertEqual(state["snow"], False)
            self.assertAlmostEqual(state["fire"], FIRE_START, delta=0.1)

    def test_what_one_does_reaches_everybody(self):
        with TestClient(main.app) as client, client.websocket_connect(URL) as a, client.websocket_connect(URL) as b:
            a.receive_json(), b.receive_json()

            a.send_json({"type": "log"})
            for socket in (a, b):
                self.assertEqual(socket.receive_json(), {"type": "event", "kind": "log"})
                self.assertAlmostEqual(socket.receive_json()["fire"], FIRE_START + FIRE_LOG, delta=0.1)

            b.send_json({"type": "pet"})
            for socket in (a, b):
                self.assertEqual(socket.receive_json(), {"type": "event", "kind": "pet"})

            b.send_json({"type": "lantern", "x": 0.25})
            for socket in (a, b):
                self.assertEqual(socket.receive_json(), {"type": "event", "kind": "lantern", "x": 0.25})

            a.send_json({"type": "snow"})
            for socket in (a, b):
                self.assertTrue(socket.receive_json()["snow"])

    def test_a_new_connection_sees_what_happened_before(self):
        with TestClient(main.app) as client:
            with client.websocket_connect(URL) as a:
                a.receive_json()
                a.send_json({"type": "snow"})
                self.assertTrue(a.receive_json()["snow"])
            with client.websocket_connect(URL) as b:
                self.assertTrue(b.receive_json()["snow"])

    def test_nonsense_changes_nothing(self):
        with TestClient(main.app) as client, client.websocket_connect(URL) as socket:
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
                {},
            ):
                socket.send_text(json.dumps(msg))  # NaN too, which a browser can't send
            socket.send_json({"type": "ping"})
            self.assertEqual(socket.receive_json(), {"type": "pong"})

    def test_a_connection_can_not_click_faster_than_the_limit(self):
        with mock.patch.object(aioroutes, "ACTION_SECONDS", 60), TestClient(main.app) as client:
            with client.websocket_connect(URL) as socket:
                socket.receive_json()
                socket.send_json({"type": "pet"})
                self.assertEqual(socket.receive_json()["kind"], "pet")
                socket.send_json({"type": "pet"})
                socket.send_json({"type": "ping"})
                self.assertEqual(socket.receive_json(), {"type": "pong"})

    def test_a_full_scene_turns_new_connections_away(self):
        with mock.patch.object(aioroutes, "SOCKETS_MAX", 1), TestClient(main.app) as client:
            with client.websocket_connect(URL) as socket:
                socket.receive_json()
                with self.assertRaises(WebSocketDisconnect), client.websocket_connect(URL):
                    pass

    def test_other_sites_can_not_connect(self):
        with TestClient(main.app) as client:
            with self.assertRaises(WebSocketDisconnect):
                with client.websocket_connect(URL, headers={"origin": "https://example.com"}):
                    pass


if __name__ == "__main__":
    unittest.main()
