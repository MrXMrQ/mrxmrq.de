"""The shared scene of /aio/: the fire over time, the limits, the worlds, and the WebSocket.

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
from aioroutes import EVENTS, FIRE_LOG, FIRE_MAX, FIRE_START, SCENE_ACTIONS_PER_SECOND, SCENE_VERSION, ZOOM_PETS, Scene  # noqa: E402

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
        self.assertFalse(scene.add_log(scene.fire_at))
        self.assertEqual(scene.fire, FIRE_START + FIRE_LOG)
        filled = [scene.add_log(scene.fire_at) for _ in range(20)]
        self.assertEqual(scene.fire, FIRE_MAX)
        self.assertEqual(filled.count(True), 1)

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
        # the limits per connection have their own test
        self.enterContext(mock.patch.object(aioroutes, "ACTION_SECONDS", 0))
        self.enterContext(mock.patch.object(aioroutes, "MOVE_SECONDS", 0))
        aioroutes.scene = Scene()

    def test_a_new_connection_gets_the_scene(self):
        with TestClient(main.app) as client, client.websocket_connect(URL) as socket:
            state = socket.receive_json()
            self.assertEqual(state["type"], "state")
            self.assertEqual(state["scene"], SCENE_VERSION)
            self.assertEqual(state["world"], "space")
            self.assertEqual(state["snow"], False)
            self.assertGreater(state["you"], 0)
            self.assertAlmostEqual(state["fire"], FIRE_START, delta=0.1)

    def test_every_connection_flies_its_own_ship(self):
        with TestClient(main.app) as client, client.websocket_connect(URL) as a, client.websocket_connect(URL) as b:
            self.assertNotEqual(a.receive_json()["you"], b.receive_json()["you"])

    def test_what_one_does_reaches_everybody(self):
        with TestClient(main.app) as client, client.websocket_connect(URL) as a, client.websocket_connect(URL) as b:
            a.receive_json(), b.receive_json()

            a.send_json({"type": "log"})
            for socket in (a, b):
                self.assertEqual(socket.receive_json(), {"type": "event", "kind": "log"})
                self.assertAlmostEqual(socket.receive_json()["fire"], FIRE_START + FIRE_LOG, delta=0.1)

            b.send_json({"type": "lantern", "x": 0.25})
            for socket in (a, b):
                self.assertEqual(socket.receive_json(), {"type": "event", "kind": "lantern", "x": 0.25})

            a.send_json({"type": "snow"})
            for socket in (a, b):
                self.assertTrue(socket.receive_json()["snow"])

    def test_a_comet_feeds_the_black_hole(self):
        with TestClient(main.app) as client, client.websocket_connect(URL) as socket:
            socket.receive_json()
            socket.send_json({"type": "comet", "x": 0.1, "y": 0.9})
            self.assertEqual(socket.receive_json(), {"type": "event", "kind": "comet", "x": 0.1, "y": 0.9})
            self.assertAlmostEqual(socket.receive_json()["fire"], FIRE_START + FIRE_LOG, delta=0.1)

    def test_every_secret_is_shown_to_everybody(self):
        with TestClient(main.app) as client, client.websocket_connect(URL) as a, client.websocket_connect(URL) as b:
            a.receive_json(), b.receive_json()
            for kind in sorted(EVENTS):
                a.send_json({"type": kind})
                for socket in (a, b):
                    self.assertEqual(socket.receive_json(), {"type": "event", "kind": kind})
                # one past the scene's limit per second would be dropped
                aioroutes.scene.window = 0.0

    def test_a_swallowed_ship_does_not_eat_the_click_after_it(self):
        with mock.patch.object(aioroutes, "ACTION_SECONDS", 60), TestClient(main.app) as client:
            with client.websocket_connect(URL) as socket:
                socket.receive_json()
                socket.send_json({"type": "swallow"})
                self.assertEqual(socket.receive_json()["kind"], "swallow")
                socket.send_json({"type": "pulse"})
                self.assertEqual(socket.receive_json()["kind"], "pulse")

    def test_a_ship_is_swallowed_only_once_in_a_while(self):
        with TestClient(main.app) as client, client.websocket_connect(URL) as socket:
            socket.receive_json()
            socket.send_json({"type": "swallow"})
            self.assertEqual(socket.receive_json()["kind"], "swallow")
            socket.send_json({"type": "swallow"})
            socket.send_json({"type": "ping"})
            self.assertEqual(socket.receive_json(), {"type": "pong"})

    def test_a_full_fire_is_an_event_once(self):
        aioroutes.scene.fire = FIRE_MAX - 1
        with TestClient(main.app) as client, client.websocket_connect(URL) as socket:
            socket.receive_json()
            socket.send_json({"type": "log"})
            self.assertEqual(socket.receive_json()["kind"], "log")
            self.assertEqual(socket.receive_json()["kind"], "full")
            self.assertEqual(socket.receive_json()["type"], "state")
            socket.send_json({"type": "log"})
            self.assertEqual(socket.receive_json()["kind"], "log")
            self.assertEqual(socket.receive_json()["type"], "state")

    def test_the_ninth_pet_is_too_much_for_the_cat(self):
        with TestClient(main.app) as client, client.websocket_connect(URL) as socket:
            socket.receive_json()
            kinds = []
            for _ in range(ZOOM_PETS):
                socket.send_json({"type": "pet"})
                kinds.append(socket.receive_json()["kind"])
            self.assertEqual(kinds, ["pet"] * (ZOOM_PETS - 1) + ["zoom"])

    def test_the_portal_leads_to_the_campfire_and_back(self):
        with TestClient(main.app) as client, client.websocket_connect(URL) as socket:
            socket.receive_json()
            socket.send_json({"type": "world"})
            self.assertEqual(socket.receive_json()["world"], "campfire")
            socket.send_json({"type": "world"})
            self.assertEqual(socket.receive_json()["world"], "space")

    def test_the_campfire_is_only_a_visit(self):
        with mock.patch.object(aioroutes, "WORLD_SECONDS", 0), TestClient(main.app) as client:
            with client.websocket_connect(URL) as socket:
                socket.receive_json()
                socket.send_json({"type": "world"})
                self.assertEqual(socket.receive_json()["world"], "campfire")
                self.assertEqual(socket.receive_json()["world"], "space")

    def test_a_new_connection_sees_what_happened_before(self):
        with TestClient(main.app) as client:
            with client.websocket_connect(URL) as a:
                a.receive_json()
                a.send_json({"type": "snow"})
                self.assertTrue(a.receive_json()["snow"])
            with client.websocket_connect(URL) as b:
                self.assertTrue(b.receive_json()["snow"])

    def test_ships_reach_everybody_with_their_place(self):
        with TestClient(main.app) as client, client.websocket_connect(URL) as a, client.websocket_connect(URL) as b:
            me = a.receive_json()["you"]
            b.receive_json()
            a.send_json({"type": "move", "x": 0.5, "y": 0.25})
            for socket in (a, b):
                self.assertEqual(socket.receive_json(), {"type": "ships", "ships": [[me, 0.5, 0.25]]})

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
                {"type": "comet", "x": 0.5},
                {"type": "comet", "x": 0.5, "y": 7},
                {"type": "move", "x": 0.5},
                {"type": "move", "x": 5, "y": 0.5},
                {"type": "move", "x": float("inf"), "y": 0.5},
                {"type": "fire", "fire": 100},
                {"type": "state", "world": "campfire"},
                {"type": ["log"]},
                {"type": {"a": 1}},
                {"type": None},
                {},
            ):
                socket.send_text(json.dumps(msg))  # NaN too, which a browser can't send
            socket.send_json({"type": "ping"})
            self.assertEqual(socket.receive_json(), {"type": "pong"})

    def test_a_connection_can_not_click_faster_than_the_limit(self):
        with mock.patch.object(aioroutes, "ACTION_SECONDS", 60), TestClient(main.app) as client:
            with client.websocket_connect(URL) as socket:
                socket.receive_json()
                socket.send_json({"type": "moon"})
                self.assertEqual(socket.receive_json()["kind"], "moon")
                socket.send_json({"type": "moon"})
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
