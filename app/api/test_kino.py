"""Pixel-Kino: YouTube links, the room's playback state and its versions, host rights and hand-over,
chat, seats over time (KinoRulesTest), and rooms over HTTP and WebSockets (KinoApiTest).

    cd app/api && .venv/bin/python -m unittest -v test_kino
"""

import asyncio
import os
import secrets
import tempfile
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
import kino  # noqa: E402
import kinoroutes  # noqa: E402
import main  # noqa: E402
from errors import ApiError  # noqa: E402
from kino import Room, Seat, youtube_video  # noqa: E402

PASSWORD = "gutesPasswort9"
VIDEO = "dQw4w9WgXcQ"
T0 = 1_800_000_000_000


def room(*names: str) -> Room:
    """A room at T0 with a connected host and the given connected guests."""
    host = Seat("h", "Host", 1, "x", T0, socket=object())
    r = Room("ABCDEF", "Kino", 1, "h", T0, {"h": host}, updated_ms=T0, last_ms=T0)
    for i, name in enumerate(names):
        r.seats[f"p{i}"] = Seat(f"p{i}", name, None, "x", T0 + i + 1, socket=object())
    return r


class KinoRulesTest(unittest.TestCase):
    def test_youtube_links(self):
        good = {
            f"https://www.youtube.com/watch?v={VIDEO}": (VIDEO, 0),
            f"youtube.com/watch?v={VIDEO}&t=90": (VIDEO, 90),
            f"https://youtu.be/{VIDEO}?t=1m30s": (VIDEO, 90),
            f"https://m.youtube.com/watch?feature=share&v={VIDEO}": (VIDEO, 0),
            f"https://www.youtube.com/shorts/{VIDEO}": (VIDEO, 0),
            f"https://www.youtube-nocookie.com/embed/{VIDEO}?start=12": (VIDEO, 12),
            f"https://www.youtube.com/live/{VIDEO}": (VIDEO, 0),
            f"https://music.youtube.com/watch?v={VIDEO}&list=RD123": (VIDEO, 0),
            f"http://youtube.com/watch?v={VIDEO}&t=1h2m3s": (VIDEO, 3723),
            VIDEO: (VIDEO, 0),
        }
        for url, expected in good.items():
            with self.subTest(url=url):
                self.assertEqual(youtube_video(url), expected)

    def test_not_youtube(self):
        bad = [
            "", "   ", "https://vimeo.com/123456", f"https://youtube.com.evil.example/watch?v={VIDEO}",
            f"https://evil.example/youtu.be/{VIDEO}", f"https://user@youtube.com/watch?v={VIDEO}",
            f"javascript:alert('{VIDEO}')", f"data:text/html,{VIDEO}", f"ftp://youtube.com/watch?v={VIDEO}",
            "https://www.youtube.com/watch?v=kurz", "https://www.youtube.com/watch?v=<script>x", "https://www.youtube.com/",
            "https://www.youtube.com/playlist?list=PL123", f"https://youtu.be/{VIDEO}x", f"https://youtube.com:8080/watch?v={VIDEO}",
            "https://www.youtube.com/watch?v=" + "a" * 600, f"https://youtube.com/watch?v={VIDEO}\nSet-Cookie: x",
        ]
        for url in bad:
            with self.subTest(url=url), self.assertRaises(ApiError) as err:
                youtube_video(url)
            self.assertEqual(err.exception.extra.get("field"), "url")

    def test_position_follows_the_clock(self):
        r = room()
        r.set_video(r.seats["h"], VIDEO, T0)
        self.assertEqual(r.position_at(T0 + 60_000), 0)  # paused: stays
        r.control(r.seats["h"], "play", r.version, 10, T0)
        self.assertEqual(r.status, "active")
        self.assertAlmostEqual(r.position_at(T0 + 2_500), 12.5)
        r.describe(r.seats["h"], VIDEO, "Ein Video", 20)
        self.assertEqual(r.position_at(T0 + 60_000), 20)  # not past the end
        r.control(r.seats["h"], "pause", r.version, None, T0 + 4_000)
        self.assertAlmostEqual(r.position, 14)
        self.assertFalse(r.playing)

    def test_only_the_host_steers(self):
        r = room("Anna")
        anna = r.seats["p0"]
        with self.assertRaises(ApiError):
            r.set_video(anna, VIDEO, T0)
        r.set_video(r.seats["h"], VIDEO, T0)
        for act in (lambda: r.control(anna, "play", r.version, None, T0), lambda: r.describe(anna, VIDEO, "x", 1),
                    lambda: r.hand_over(anna, "h"), lambda: r.kick(anna, "h")):
            with self.subTest(), self.assertRaises(ApiError) as err:
                act()
            self.assertEqual(err.exception.status, 403)
        self.assertFalse(r.playing)

    def test_versions_stop_doubles_and_conflicts(self):
        r = room()
        host = r.seats["h"]
        r.set_video(host, VIDEO, T0)
        seen = r.version
        r.control(host, "play", seen, 0, T0)
        # the same click again, or a seek made on the old state: refused, nothing changes
        for action in ("play", "seek"):
            with self.subTest(action=action), self.assertRaises(ApiError) as err:
                r.control(host, action, seen, 30, T0 + 100)
            self.assertTrue(err.exception.extra["stale"])
        self.assertEqual((r.position, r.version), (0, seen + 1))
        r.control(host, "seek", r.version, 30, T0 + 1_000)
        self.assertTrue(r.playing)  # seeking keeps playing
        self.assertAlmostEqual(r.position_at(T0 + 2_000), 31)

    def test_bad_commands(self):
        r = room()
        host = r.seats["h"]
        with self.assertRaises(ApiError):  # no video yet
            r.control(host, "play", r.version, None, T0)
        r.set_video(host, VIDEO, T0)
        for action, position in (("rewind", 1), ("seek", None), ("seek", -5), ("seek", float("nan")), ("seek", float("inf")),
                                 ("seek", "10"), ("seek", True), ("seek", kino.POSITION_MAX + 1)):
            with self.subTest(action=action, position=position), self.assertRaises(ApiError):
                r.control(host, action, r.version, position, T0)

    def test_new_video_starts_paused(self):
        r = room()
        host = r.seats["h"]
        r.set_video(host, VIDEO, T0)
        r.control(host, "play", r.version, 0, T0)
        r.set_video(host, f"https://youtu.be/aaaaaaaaaaa?t=42", T0 + 5_000)
        self.assertEqual((r.video["id"], r.playing, r.position, r.video["title"]), ("aaaaaaaaaaa", False, 42, None))
        self.assertFalse(r.describe(host, VIDEO, "altes Video", 100))  # the old video's title doesn't stick
        self.assertTrue(r.describe(host, "aaaaaaaaaaa", "  Neues‮ Video\n ", 300))
        self.assertEqual(r.video["title"], "Neues Video")

    def test_chat(self):
        r = room("Anna")
        anna = r.seats["p0"]
        entry = r.say(anna, "  Hallo\n  ihr  ", T0)
        self.assertEqual((entry["text"], entry["name"], entry["from"]), ("Hallo ihr", "Anna", "p0"))
        for text in ("", "   ", "\x00\x01", "x" * (kino.CHAT_MAX + 1)):
            with self.subTest(text=text[:10]), self.assertRaises(ApiError):
                r.say(anna, text, T0)
        for i in range(kino.CHAT_BURST - 1):
            r.say(anna, f"m{i}", T0 + i)
        with self.assertRaises(ApiError) as err:
            r.say(anna, "zu schnell", T0 + 10)
        self.assertEqual(err.exception.status, 429)
        r.say(anna, "wieder da", T0 + kino.CHAT_WINDOW_MS + 10)
        for i in range(kino.CHAT_HISTORY):
            r.say(r.seats["h"], f"h{i}", T0 + i * kino.CHAT_WINDOW_MS)
        self.assertEqual(len(r.chat), kino.CHAT_HISTORY)

    def test_host_leaves_for_a_moment_then_for_good(self):
        r = room("Anna", "Ben")
        host = r.seats["h"]
        host.socket, host.gone_ms = None, T0
        self.assertIsNone(r.tick(T0 + kino.HOST_GRACE_MS - 1)["host"])  # a reload: nothing happens
        self.assertEqual(r.host, "h")
        out = r.tick(T0 + kino.HOST_GRACE_MS + 1)
        self.assertEqual((out["host"].name, r.host), ("Anna", "p0"))  # in the room longest
        # the old host is back as a normal guest; gone seats are freed later
        r.seats["p1"].socket, r.seats["p1"].gone_ms = None, T0
        self.assertEqual([s.name for s in r.tick(T0 + kino.SEAT_GRACE_MS + 1)["removed"]], ["Host", "Ben"])

    def test_host_hands_over_and_leaves(self):
        r = room("Anna", "Ben")
        self.assertEqual(r.hand_over(r.seats["h"], "p1").name, "Ben")
        r.seats["p0"].socket = None  # Anna dropped out
        r.leave(r.seats["p1"])
        self.assertEqual(r.host, "h")  # the longest present connected one
        r.leave(r.seats["h"])
        self.assertEqual(r.host, "p0")  # nobody connected: still someone takes it

    def test_empty_and_old_rooms_close(self):
        r = room()
        r.seats["h"].socket, r.seats["h"].gone_ms = None, T0
        self.assertIsNone(r.tick(T0)["close"])
        self.assertIsNotNone(r.tick(T0 + kino.EMPTY_MS + 1)["close"])
        r = room()
        self.assertIsNotNone(r.tick(T0 + kino.MAX_AGE_MS + 1)["close"])

    def test_player_reports(self):
        r = room("Anna")
        anna = r.seats["p0"]
        self.assertTrue(r.report(anna, "playing", None, 0.1))
        self.assertFalse(r.report(anna, "playing", None, 0.3))  # small drift changes: no new list
        self.assertTrue(r.report(anna, "playing", None, 1.4))
        self.assertTrue(r.report(anna, "error", "150", None))
        self.assertEqual(anna.public(r.host)["error"], "150")
        with self.assertRaises(ApiError):
            r.report(anna, "hacked", None, None)
        with self.assertRaises(ApiError):
            r.report(anna, "playing", None, "1")


def receive(ws, kind: str, until=lambda msg: True, limit: int = 40) -> dict:
    """The next message of a type (that fits `until`), skipping the others."""
    for _ in range(limit):
        msg = ws.receive_json()
        if msg["type"] == kind and until(msg):
            return msg
    raise AssertionError(f"no {kind} message")


class KinoApiTest(unittest.TestCase):
    def setUp(self):
        # `with TestClient(app)` runs the app's shutdown, which would close the database
        self.enterContext(mock.patch.object(db, "close"))
        for limiter in [*main.limits.values(), *kinoroutes.limits.values()]:
            limiter._hits.clear()
        kinoroutes.rooms_.clear()
        self.host = self.account("Filmfan")

    def tearDown(self):
        daily.offset_ms = 0
        for user in db.list_users():
            db.delete_user(user["id"])

    def account(self, name: str) -> TestClient:
        client = TestClient(main.app)
        res = client.post("/api/register", json={"name": name, "password": PASSWORD, "adult": True})
        self.assertEqual(res.status_code, 201)
        return client

    def create(self, **body) -> dict:
        res = self.host.post("/api/kino/rooms", json=body)
        self.assertEqual(res.status_code, 200, res.text)
        return res.json()

    def join(self, rid: str, name: str | None = None, client: TestClient | None = None):
        return (client or TestClient(main.app)).post(f"/api/kino/rooms/{rid}/join", json={"name": name})

    def test_rooms_and_invitations(self):
        guest = TestClient(main.app)
        self.assertEqual(guest.post("/api/kino/rooms", json={}).status_code, 401)
        self.assertEqual(self.host.post("/api/kino/rooms", json={"url": "https://vimeo.com/1"}).status_code, 400)
        self.assertEqual(kinoroutes.rooms_, {})  # a bad link opens no room
        r = self.create(name="Filmabend", url=f"https://youtu.be/{VIDEO}")
        info = guest.get(f"/api/kino/rooms/{r['id'].lower()}").json()
        self.assertEqual(info, {"id": r["id"], "name": "Filmabend", "host": "Filmfan", "count": 1, "max": kino.MAX_SEATS, "status": "waiting"})
        self.assertNotIn(VIDEO, str(info))  # no video, chat or names before joining
        self.assertEqual(self.join(r["id"], "Anna").status_code, 200)
        self.assertEqual(self.join(r["id"], "anna").status_code, 409)
        self.assertEqual(self.join(r["id"], "filmfan").status_code, 409)
        self.assertEqual(self.join(r["id"], "!").status_code, 400)
        self.assertEqual(self.join("NOPE00", "Ben").status_code, 404)
        with mock.patch.object(kino, "MAX_SEATS", 2):
            self.assertEqual(self.join(r["id"], "Ben").json()["error"], "Der Raum ist voll.")
        # a new room of the same account replaces the old one
        second = self.create()
        self.assertEqual(list(kinoroutes.rooms_), [second["id"]])
        self.assertEqual(kinoroutes.rooms_[second["id"]].name, "Kino von Filmfan")

    def test_watching_together(self):
        r = self.create(url=f"https://www.youtube.com/watch?v={VIDEO}")
        anna = self.join(r["id"], "Anna").json()
        url = f"/api/kino/ws/{r['id']}"
        with TestClient(main.app) as client:
            with client.websocket_connect(url) as host, client.websocket_connect(url) as a:
                host.send_json({"token": r["token"]})
                state = receive(host, "state")
                self.assertEqual(state["host"], state["you"])
                self.assertEqual(state["playback"]["video"]["id"], VIDEO)
                a.send_json({"token": anna["token"]})
                mine = receive(a, "state")
                self.assertNotEqual(mine["you"], mine["host"])
                self.assertEqual(receive(host, "notice")["text"], "Anna ist dazugekommen.")

                # guests can't steer, not even by claiming to be the host
                a.send_json({"type": "control", "action": "play", "v": mine["playback"]["version"], "host": True})
                self.assertEqual(receive(a, "error")["error"], "Das darf nur der Host.")
                a.send_json({"type": "video", "url": "https://youtu.be/aaaaaaaaaaa"})
                self.assertEqual(receive(a, "error")["error"], "Das darf nur der Host.")

                v = state["playback"]["version"]
                host.send_json({"type": "control", "action": "play", "v": v, "position": 5})
                played = receive(a, "playback", lambda m: m["playing"])
                self.assertEqual((played["position"], played["version"]), (5, v + 1))
                self.assertLessEqual(abs(played["server"] - played["updated"]), 1000)

                # a double click: the second command names the old version and is refused
                host.send_json({"type": "control", "action": "pause", "v": v + 1})
                host.send_json({"type": "control", "action": "pause", "v": v + 1})
                paused = receive(a, "playback", lambda m: not m["playing"])
                self.assertEqual(receive(host, "error")["error"], "Der Stand hat sich gerade geändert.")
                self.assertEqual(kinoroutes.rooms_[r["id"]].version, paused["version"])

                host.send_json({"type": "control", "action": "seek", "v": paused["version"], "position": 120})
                self.assertEqual(receive(a, "playback", lambda m: m["position"] == 120)["playing"], False)
                host.send_json({"type": "describe", "video": VIDEO, "title": "Ein Lied", "duration": 213})
                self.assertEqual(receive(a, "playback", lambda m: m["video"]["title"])["video"]["duration"], 213)

                # chat for everyone, separate from playback
                a.send_json({"type": "chat", "text": "Gänsehaut!"})
                said = receive(host, "chat")["message"]
                self.assertEqual((said["name"], said["text"]), ("Anna", "Gänsehaut!"))
                a.send_json({"type": "player", "state": "buffering", "drift": -0.4})
                people = receive(host, "people", lambda m: any(p["player"] == "buffering" for p in m["people"]))
                self.assertEqual([p["name"] for p in people["people"]], ["Filmfan", "Anna"])

    def test_joining_a_running_session(self):
        r = self.create(url=f"https://youtu.be/{VIDEO}")
        room = kinoroutes.rooms_[r["id"]]
        host = room.host_seat
        room.control(host, "play", room.version, 30, daily.now_ms())
        daily.offset_ms += 10_000  # ten seconds later someone joins
        ben = self.join(r["id"], "Ben").json()
        with TestClient(main.app) as client, client.websocket_connect(f"/api/kino/ws/{r['id']}") as b:
            b.send_json({"token": ben["token"]})
            pb = receive(b, "state")["playback"]
            # what the browser computes: position + (server - updated) while playing
            self.assertTrue(pb["playing"])
            self.assertAlmostEqual(pb["position"] + (pb["server"] - pb["updated"]) / 1000, 40, delta=0.5)

    def test_reconnects_keep_the_seat(self):
        r = self.create()
        anna = self.join(r["id"], "Anna").json()
        account = self.account("Kinogast")
        self.assertEqual(self.join(r["id"], client=account).status_code, 200)
        url = f"/api/kino/ws/{r['id']}"
        with TestClient(main.app) as client:
            with client.websocket_connect(url) as a:
                a.send_json({"token": anna["token"]})
                first = receive(a, "state")["you"]
            with client.websocket_connect(url) as a:  # a reload: same token, same seat
                a.send_json({"token": anna["token"]})
                self.assertEqual(receive(a, "state")["you"], first)
                # the same seat in a second window: the newest wins
                with client.websocket_connect(url) as a2:
                    a2.send_json({"token": anna["token"]})
                    receive(a2, "state")
                    self.assertEqual(receive(a, "closed")["reason"], "Du bist in einem anderen Fenster dabei.")
        # an account comes back by its session, without a token
        with account.websocket_connect(url) as k:
            k.send_json({})
            state = receive(k, "state")
            self.assertEqual(next(p["name"] for p in state["people"] if p["id"] == state["you"]), "Kinogast")
        self.assertEqual(len(kinoroutes.rooms_[r["id"]].seats), 3)

    def test_host_gone_hands_over(self):
        r = self.create(url=VIDEO)
        anna = self.join(r["id"], "Anna").json()
        url = f"/api/kino/ws/{r['id']}"
        with TestClient(main.app) as client:
            with client.websocket_connect(url) as host:
                host.send_json({"token": r["token"]})
                receive(host, "state")
            with client.websocket_connect(url) as a:
                a.send_json({"token": anna["token"]})
                me = receive(a, "state")["you"]
                daily.offset_ms += kino.HOST_GRACE_MS + 1
                client.portal.call(kinoroutes.tick)
                receive(a, "notice", lambda m: m["text"] == "Anna ist jetzt Host.")
                self.assertEqual(receive(a, "people")["host"], me)
                v = kinoroutes.rooms_[r["id"]].version
                a.send_json({"type": "control", "action": "play", "v": v})  # now she may
                self.assertTrue(receive(a, "playback")["playing"])
            # the old host is back: a guest now
            with client.websocket_connect(url) as host:
                host.send_json({"token": r["token"]})
                state = receive(host, "state")
                self.assertNotEqual(state["host"], state["you"])

    def test_kick_close_and_leave(self):
        r = self.create()
        anna = self.join(r["id"], "Anna").json()
        ben = self.join(r["id"], "Ben").json()
        url = f"/api/kino/ws/{r['id']}"
        with TestClient(main.app) as client:
            with client.websocket_connect(url) as host, client.websocket_connect(url) as a, client.websocket_connect(url) as b:
                host.send_json({"token": r["token"]})
                receive(host, "state")
                a.send_json({"token": anna["token"]})
                aid = receive(a, "state")["you"]
                b.send_json({"token": ben["token"]})
                receive(b, "state")
                b.send_json({"type": "kick", "who": aid})
                self.assertEqual(receive(b, "error")["error"], "Das darf nur der Host.")
                host.send_json({"type": "kick", "who": aid})
                self.assertEqual(receive(a, "kicked")["type"], "kicked")
                b.send_json({"type": "leave"})
                receive(host, "notice", lambda m: m["text"] == "Ben ist gegangen.")
                host.send_json({"type": "close"})
                self.assertIn("geschlossen", receive(host, "closed")["reason"])
        self.assertEqual(kinoroutes.rooms_, {})

    def test_strangers_and_other_sites(self):
        r = self.create()
        with TestClient(main.app) as client:
            with client.websocket_connect(f"/api/kino/ws/{r['id']}") as ws:
                ws.send_json({"token": "falsch"})
                closed = ws.receive_json()
                self.assertEqual((closed["type"], closed["seat"]), ("closed", False))
            with self.assertRaises(Exception):
                with client.websocket_connect(f"/api/kino/ws/{r['id']}", headers={"origin": "https://evil.example"}) as ws:
                    ws.receive_json()

    def test_empty_rooms_are_cleaned_up(self):
        r = self.create()
        daily.offset_ms += 60_000
        asyncio.run(kinoroutes.tick())  # empty since now (the host never connected)
        daily.offset_ms += kino.EMPTY_MS + 1
        asyncio.run(kinoroutes.tick())
        self.assertNotIn(r["id"], kinoroutes.rooms_)
        self.assertEqual(TestClient(main.app).get(f"/api/kino/rooms/{r['id']}").status_code, 404)

    def test_clock_sync(self):
        r = self.create()
        with TestClient(main.app) as client, client.websocket_connect(f"/api/kino/ws/{r['id']}") as ws:
            ws.send_json({"token": r["token"]})
            receive(ws, "state")
            ws.send_json({"type": "time", "t": 123.5})
            reply = receive(ws, "time")
            self.assertEqual(reply["t"], 123.5)
            self.assertAlmostEqual(reply["server"], daily.now_ms(), delta=2000)


if __name__ == "__main__":
    unittest.main()
