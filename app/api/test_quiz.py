"""Pixel-Quiz: board import, presets, game rules; the lobby API and WebSocket in QuizApiTest.

    cd app/api && .venv/bin/python -m unittest -v test_quiz
"""

import io
import json
import os
import secrets
import tempfile
import unittest
from unittest import mock
import zipfile

os.environ.setdefault("ACCOUNTS_PEPPER", secrets.token_hex(32))
os.environ.setdefault("ACCOUNTS_DB", os.path.join(tempfile.mkdtemp(), "test.db"))
os.environ.setdefault("COOKIE_SECURE", "0")
os.environ.setdefault("QUIZ_MEDIA_DIR", os.path.join(tempfile.mkdtemp(), "quiz-media"))
os.environ.setdefault("GAMES_PREPARE", "0")

import quizboard  # noqa: E402
from errors import ApiError  # noqa: E402
from quizgame import Game, Player  # noqa: E402

PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 40
JPEG = b"\xff\xd8\xff\xe0" + b"\x00" * 40


def category(name: str, n: int = 4, **extra) -> dict:
    return {"name": name, "questions": [{"type": "text", "text": f"{name} Frage {i}", "answer": f"A{i}", **extra} for i in range(1, n + 1)]}


def board(rounds: int = 2, cats: int = 6, n: int = 4) -> dict:
    return {"board_name": "Test", "rounds": [{"categories": [category(f"K{r}{c}", n) for c in range(cats)]} for r in range(rounds)]}


def zipped(files: dict[str, bytes]) -> bytes:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as z:
        for name, data in files.items():
            z.writestr(name, data)
    return buffer.getvalue()


class BoardTest(unittest.TestCase):
    def test_original_format(self):
        """The format of the Jeopardy-X-Quizduell repo: one round, 5 questions, ids and values."""
        data = {
            "board_name": "Das ultimative Quiz-Duell",
            "categories": [
                {"name": "Weltall", "questions": [{"id": f"q{i}", "value": 100 * i, "type": "text", "text": f"F{i}", "answer": f"A{i}"} for i in range(1, 6)]},
                {"name": "Essen", "questions": [{"id": f"q{i}", "value": 100 * i, "type": "text", "text": f"F{i}", "answer": f"A{i}"} for i in range(6, 11)]},
            ],
        }
        b, media = quizboard.parse(data)
        self.assertEqual(len(b["rounds"]), 1)
        self.assertEqual([q["value"] for q in b["rounds"][0]["categories"][0]["questions"]], [100, 200, 300, 400, 500])
        self.assertEqual(media, [])

    def test_rounds_and_default_values(self):
        b, _ = quizboard.parse(board())
        self.assertEqual(len(b["rounds"]), 2)
        self.assertEqual([q["value"] for q in b["rounds"][1]["categories"][0]["questions"]], [100, 200, 300, 400])

    def test_limits(self):
        for bad in (board(cats=1), board(cats=7), board(n=2), board(n=6), board(rounds=3),
                    {"board_name": "x", "rounds": []}, [], {"categories": "nope"}):
            with self.subTest(bad=str(bad)[:60]), self.assertRaises(ApiError):
                quizboard.parse(bad)
        long = board()
        long["rounds"][0]["categories"][0]["questions"][0]["text"] = "x" * 301
        with self.assertRaises(ApiError):
            quizboard.parse(long)
        no_answer = board()
        del no_answer["rounds"][0]["categories"][0]["questions"][0]["answer"]
        with self.assertRaises(ApiError):
            quizboard.parse(no_answer)

    def test_images_in_a_zip(self):
        data = board(rounds=1)
        q = data["rounds"][0]["categories"][0]["questions"]
        q[0].update(type="image", image_main="/images/example/bird.png")
        q[1].update(type="mix", image_main="lion.JPG", hints=["bird.png", "lion.jpg"])
        body = zipped({"quiz/board.json": json.dumps(data).encode(), "quiz/images/bird.png": PNG, "lion.jpg": JPEG,
                       "__MACOSX/._bird.png": b"junk", ".DS_Store": b"junk"})
        b, media = quizboard.read_upload(body, "application/zip")
        self.assertEqual(len(media), 2)  # each file once, however often it is used
        names = {m["name"] for m in media}
        first = b["rounds"][0]["categories"][0]["questions"]
        self.assertIn(first[0]["image"], names)
        self.assertEqual(first[1]["hints"][0], first[0]["image"])
        self.assertTrue(all(n.endswith((".png", ".jpg")) for n in names))
        self.assertNotIn("bird", json.dumps(b))  # original names are gone

    def test_bad_images(self):
        data = board(rounds=1)
        data["rounds"][0]["categories"][0]["questions"][0].update(type="image", image_main="x.png")
        with self.assertRaises(ApiError):  # missing
            quizboard.read_upload(json.dumps(data).encode(), "application/json")
        with self.assertRaises(ApiError):  # not an image
            quizboard.read_upload(zipped({"b.json": json.dumps(data).encode(), "x.png": b"<svg>evil</svg>"}), "application/zip")
        with self.assertRaises(ApiError):  # too big
            quizboard.read_upload(zipped({"b.json": json.dumps(data).encode(), "x.png": PNG + b"\x00" * quizboard.IMAGE_MAX}), "application/zip")

    def test_zip_bomb_and_broken_files(self):
        bomb = io.BytesIO()
        with zipfile.ZipFile(bomb, "w", zipfile.ZIP_DEFLATED) as z:
            z.writestr("b.json", json.dumps(board()))
            z.writestr("big.png", PNG + b"\x00" * (40 * 1024 * 1024))
        self.assertLess(len(bomb.getvalue()), 1024 * 1024)
        with self.assertRaises(ApiError) as err:
            quizboard.read_upload(bomb.getvalue(), "application/zip")
        self.assertEqual(err.exception.status, 413)
        for body in (b"PK\x03\x04broken", b"{not json", "ä".encode("latin-1")):
            with self.assertRaises(ApiError):
                quizboard.read_upload(body, "application/json")
        with self.assertRaises(ApiError):  # two boards
            quizboard.read_upload(zipped({"a.json": b"{}", "b.json": b"{}"}), "application/zip")

    def test_presets(self):
        presets = quizboard.presets()
        self.assertEqual(len(presets), 3)
        for p in presets:
            self.assertEqual([len(r) for r in p["rounds"]], [6, 6])
            self.assertTrue(all(c["questions"] == 4 for r in p["rounds"] for c in r))
            self.assertNotIn("answer", json.dumps(p))
        with self.assertRaises(ApiError):
            quizboard.preset("nope")

    def test_media_store(self):
        _, media = quizboard.parse({"board_name": "x", "categories": [
            {"name": "a", "questions": [{"type": "image", "text": "t", "answer": "a", "image_main": "a.png"}] * 3},
            category("b", 3)]}, {"a.png": PNG})
        quizboard.store("LOBBY1", media)
        path = quizboard.media_path("LOBBY1", media[0]["name"])
        self.assertTrue(path and os.path.isfile(path))
        self.assertIsNone(quizboard.media_path("LOBBY1", "../../etc/passwd"))
        self.assertIsNone(quizboard.media_path("../x", media[0]["name"]))
        quizboard.remove("LOBBY1")
        self.assertIsNone(quizboard.media_path("LOBBY1", media[0]["name"]))


def game(players: int = 3, rounds: int = 2) -> Game:
    b, _ = quizboard.parse(board(rounds=rounds))
    g = Game(b)
    for i in range(players):
        g.add(Player(f"p{i}", f"Spieler{i}", guest=True))
    return g


class GameTest(unittest.TestCase):
    def play(self, g: Game, c: int, q: int, buzzer: str, correct: bool = True):
        g.pick(c, q)
        g.reveal()
        g.release()
        self.assertTrue(g.buzz(buzzer))
        return g.judge(correct)

    def test_picking_goes_round_clockwise(self):
        g = game()
        with self.assertRaises(ApiError):
            g.pick(0, 0)  # not started
        g.start()
        turns = []
        for i in range(4):
            turns.append(g.view(False, str)["turn"])
            self.play(g, i, 0, "p1")
        self.assertEqual(turns, ["p0", "p1", "p2", "p0"])
        with self.assertRaises(ApiError):
            g.pick(0, 0)  # played already

    def test_blur_and_buzzer_order(self):
        g = game()
        g.start()
        g.pick(2, 3)
        view = g.view(False, str)["question"]
        self.assertIsNone(view["text"])  # players only see it blurred
        self.assertIsNone(view["answer"])
        self.assertEqual(g.view(True, str)["question"]["answer"], "A4")
        with self.assertRaises(ApiError):
            g.release()  # reveal first
        self.assertFalse(g.buzz("p0"))  # too early
        g.reveal()
        self.assertEqual(g.view(False, str)["question"]["text"], "K02 Frage 4")
        g.release()
        self.assertTrue(g.buzz("p2"))
        self.assertFalse(g.buzz("p0"))  # only the first one counts
        self.assertEqual(g.view(False, str)["question"]["answering"], "p2")

    def test_wrong_answer_costs_half_and_reopens(self):
        g = game()
        g.start()
        result = self.play(g, 0, 3, "p0", correct=False)  # 400
        self.assertEqual(result, {"result": "wrong", "player": "p0", "delta": -200})
        self.assertEqual(g.player("p0").score, -200)
        q = g.view(False, str)["question"]
        self.assertTrue(q["armed"])
        self.assertEqual(q["locked"], ["p0"])
        self.assertFalse(g.buzz("p0"))  # locked out
        self.assertTrue(g.buzz("p1"))
        self.assertEqual(g.judge(True)["delta"], 400)
        self.assertEqual(g.player("p1").score, 400)
        self.assertEqual(g.phase, "board")

    def test_everyone_wrong_or_closed_gives_nothing(self):
        g = game(players=2)
        g.start()
        self.play(g, 0, 0, "p0", correct=False)
        self.assertTrue(g.buzz("p1"))
        g.judge(False)
        self.assertIsNone(g.question)  # nobody left: closed
        self.assertEqual([p.score for p in g.players], [-50, -50])
        g.pick(1, 0)
        g.close()
        self.assertEqual([p.score for p in g.players], [-50, -50])
        self.assertEqual(g.phase, "board")

    def test_rounds_double_and_end(self):
        g = game(players=2)
        g.start()
        for c in range(6):
            for q in range(4):
                self.play(g, c, q, "p0")
        self.assertEqual(g.phase, "round-end")
        self.assertEqual(g.player("p0").score, 6 * 1000)
        g.next_round()
        self.assertEqual((g.phase, g.multiplier()), ("board", 2))
        self.assertEqual([q["value"] for q in g.view(False, str)["board"]["categories"][0]["questions"]], [200, 400, 600, 800])
        self.play(g, 0, 3, "p1")
        self.assertEqual(g.player("p1").score, 800)
        g.end()
        self.assertEqual(g.phase, "end")

    def test_hints_and_images_stay_hidden(self):
        data = board(rounds=1)
        data["rounds"][0]["categories"][0]["questions"][0].update(type="mix", image_main="m.png", hints=["a.png", "b.png"])
        b, _ = quizboard.parse(data, {"m.png": PNG, "a.png": PNG, "b.png": PNG})
        g = Game(b)
        g.add(Player("p0", "A", guest=True))
        g.start()
        g.pick(0, 0)
        url = lambda name: f"/media/{name}"  # noqa: E731
        self.assertIsNone(g.view(False, url)["question"]["image"])
        self.assertEqual(g.view(False, url)["question"]["hints"], [])
        self.assertEqual(len(g.view(True, url)["question"]["hints"]), 2)
        with self.assertRaises(ApiError):
            g.hint()  # not revealed yet
        g.reveal()
        self.assertTrue(g.view(False, url)["question"]["image"].startswith("/media/"))
        g.hint()
        self.assertEqual(len(g.view(False, url)["question"]["hints"]), 1)
        g.hint()
        with self.assertRaises(ApiError):
            g.hint()

    def test_leaving_players(self):
        g = game()
        g.start()
        self.play(g, 0, 0, "p0")  # p1 picks next
        g.remove("p0")
        self.assertEqual(g.view(False, str)["turn"], "p1")
        g.pick(1, 0)
        g.reveal()
        g.release()
        g.buzz("p2")
        g.remove("p2")  # leaves while answering: the buzzer is free again
        q = g.view(False, str)["question"]
        self.assertIsNone(q["answering"])
        self.assertTrue(q["armed"])


from fastapi.testclient import TestClient  # noqa: E402

import db  # noqa: E402
import main  # noqa: E402
import quizroutes  # noqa: E402

PASSWORD = "gutesPasswort9"


def receive(ws, kind: str, until=lambda msg: True, limit: int = 40) -> dict:
    """The next message of a type (that fits `until`), skipping the others."""
    for _ in range(limit):
        msg = ws.receive_json()
        if msg["type"] == kind and until(msg):
            return msg
    raise AssertionError(f"no {kind} message")


class QuizApiTest(unittest.TestCase):
    def setUp(self):
        # `with TestClient(app)` (one event loop for several WebSockets) runs the app's shutdown,
        # which would close the database for every later test
        self.enterContext(mock.patch.object(db, "close"))
        for limiter in [*main.limits.values(), *quizroutes.limits.values()]:
            limiter._hits.clear()
        quizroutes.lobbies.clear()
        self.host = TestClient(main.app)
        res = self.host.post("/api/register", json={"name": "Quizmaster", "password": PASSWORD, "adult": True})
        self.assertEqual(res.status_code, 201)

    def tearDown(self):
        for user in db.list_users():
            db.delete_user(user["id"])

    def create(self, client=None, **body) -> dict:
        res = (client or self.host).post("/api/quiz/lobbies", json={"name": "Quizabend", "preset": "allgemeinwissen", "maxPlayers": 3, **body})
        self.assertEqual(res.status_code, 200, res.text)
        return res.json()

    def join(self, lobby: str, name: str, password: str | None = None):
        return TestClient(main.app).post(f"/api/quiz/lobbies/{lobby}/join", json={"name": name, "password": password})

    def test_lobbies(self):
        guest = TestClient(main.app)
        self.assertEqual(guest.post("/api/quiz/lobbies", json={"name": "x", "preset": "allgemeinwissen"}).status_code, 401)
        self.assertEqual(len(guest.get("/api/quiz/presets").json()["presets"]), 3)
        lobby = self.create(password="geheim")
        listed = guest.get("/api/quiz/lobbies").json()["lobbies"]
        self.assertEqual([(l["id"], l["locked"], l["players"], l["status"]) for l in listed], [(lobby["id"], True, 0, "waiting")])
        self.assertNotIn("geheim", json.dumps(listed))
        self.assertEqual(self.join(lobby["id"], "Anna", "falsch").status_code, 403)
        self.assertEqual(self.join(lobby["id"], "Anna", "geheim").status_code, 200)
        self.assertEqual(self.join(lobby["id"], "anna", "geheim").status_code, 409)  # name taken
        self.assertEqual(self.join(lobby["id"], "!", "geheim").status_code, 400)
        self.assertEqual(self.join(lobby["id"], "Ben", "geheim").status_code, 200)
        self.assertEqual(self.join(lobby["id"], "Cleo", "geheim").status_code, 200)
        self.assertEqual(self.join(lobby["id"], "Dora", "geheim").status_code, 409)  # full (3)
        self.assertEqual(self.host.post(f"/api/quiz/lobbies/{lobby['id']}/join", json={"password": "geheim"}).status_code, 409)
        # a new lobby of the same host replaces the old one
        second = self.create()
        self.assertEqual([l["id"] for l in guest.get("/api/quiz/lobbies").json()["lobbies"]], [second["id"]])

    def test_board_upload(self):
        lobby = self.create()
        url = f"/api/quiz/lobbies/{lobby['id']}/board"
        data = board(rounds=1)
        data["rounds"][0]["categories"][0]["questions"][0].update(type="image", image_main="bild.png")
        body = zipped({"board.json": json.dumps(data).encode(), "bild.png": PNG})
        self.assertEqual(TestClient(main.app).post(url, content=body).status_code, 403)  # not the host
        res = self.host.post(url, content=body, headers={"x-quiz-token": lobby["token"], "content-type": "application/zip"})
        self.assertEqual(res.status_code, 200, res.text)
        self.assertEqual(res.json()["board"]["images"], 1)
        name = quizroutes.lobbies[lobby["id"]].game.board["rounds"][0]["categories"][0]["questions"][0]["image"]
        image = TestClient(main.app).get(f"/api/quiz/media/{lobby['id']}/{name}")
        self.assertEqual((image.status_code, image.headers["content-type"]), (200, "image/png"))
        res = self.host.post(url + "?preset=welt-wissen", headers={"x-quiz-token": lobby["token"]})
        self.assertEqual(res.json()["board"]["name"], "Welt & Wissen")
        self.assertEqual(TestClient(main.app).get(f"/api/quiz/media/{lobby['id']}/{name}").status_code, 404)

    def test_a_game_over_websockets(self):
        lobby = self.create()
        anna = self.join(lobby["id"], "Anna").json()
        ben = self.join(lobby["id"], "Ben").json()
        with TestClient(main.app) as client:
            ws_url = f"/api/quiz/ws/{lobby['id']}"
            with client.websocket_connect(ws_url) as host, client.websocket_connect(ws_url) as a, client.websocket_connect(ws_url) as b:
                host.send_json({"token": lobby["token"]})
                self.assertEqual(receive(host, "state")["role"], "host")
                a.send_json({"token": anna["token"]})
                b.send_json({"token": ben["token"]})
                state = receive(b, "state")
                self.assertEqual(state["role"], "player")

                a.send_json({"type": "action", "action": "start"})
                self.assertEqual(receive(a, "error")["error"], "Das darfst du hier nicht.")  # players can't steer
                host.send_json({"type": "action", "action": "start"})
                receive(a, "state", lambda m: m["game"]["phase"] == "board")
                host.send_json({"type": "action", "action": "pick", "cat": 0, "q": 3})
                seen = receive(a, "state", lambda m: m["game"]["question"])["game"]["question"]
                self.assertIsNone(seen["text"])  # blurred: not even sent
                self.assertIsNone(seen["answer"])
                self.assertIsNotNone(receive(host, "state", lambda m: m["game"]["question"])["game"]["question"]["answer"])
                host.send_json({"type": "action", "action": "reveal"})
                host.send_json({"type": "action", "action": "release"})
                for ws in (a, b):
                    receive(ws, "state", lambda m: m["game"]["question"] and m["game"]["question"]["armed"])
                a.send_json({"type": "buzz"})
                b.send_json({"type": "buzz"})
                self.assertEqual(receive(host, "event", lambda m: m["event"] == "buzz")["player"], anna["id"])
                host.send_json({"type": "action", "action": "judge", "correct": False})
                event = receive(host, "event", lambda m: m["event"] == "judge")
                self.assertEqual((event["result"], event["delta"]), ("wrong", -200))
                b.send_json({"type": "buzz"})
                receive(host, "event", lambda m: m["event"] == "buzz" and m["player"] == ben["id"])
                host.send_json({"type": "action", "action": "judge", "correct": True})
                final = receive(b, "state", lambda m: m["game"]["phase"] == "board" and m["game"]["players"][1]["score"])
                scores = {p["name"]: p["score"] for p in final["game"]["players"]}
                self.assertEqual(scores, {"Anna": -200, "Ben": 400})
                self.assertEqual(final["game"]["turn"], ben["id"])  # Anna picked, Ben is next

                # camera handshake: relayed to exactly the addressed seat
                a.send_json({"type": "signal", "to": "host", "data": {"sdp": "x"}})
                relayed = receive(host, "signal")
                self.assertEqual((relayed["from"], relayed["data"]), (anna["id"], {"sdp": "x"}))

    def test_strangers_and_other_sites(self):
        lobby = self.create()
        with TestClient(main.app) as client:
            with client.websocket_connect(f"/api/quiz/ws/{lobby['id']}") as ws:
                ws.send_json({"token": "falsch"})
                self.assertEqual(ws.receive_json()["type"], "closed")
            with self.assertRaises(Exception):
                with client.websocket_connect(f"/api/quiz/ws/{lobby['id']}", headers={"origin": "https://evil.example"}) as ws:
                    ws.receive_json()

    def test_lobby_closes_when_the_host_is_gone(self):
        import asyncio
        import time

        lobby = self.create()
        quizboard.store(lobby["id"], [{"name": "a" * 32 + ".png", "data": PNG}])
        with TestClient(main.app) as client:
            with client.websocket_connect(f"/api/quiz/ws/{lobby['id']}") as host:
                host.send_json({"token": lobby["token"]})
                receive(host, "state")
        self.assertIsNotNone(quizroutes.lobbies[lobby["id"]].host_gone)
        asyncio.run(quizroutes.sweep(time.monotonic() + quizroutes.HOST_GRACE + 1))
        self.assertNotIn(lobby["id"], quizroutes.lobbies)
        self.assertIsNone(quizboard.media_path(lobby["id"], "a" * 32 + ".png"))


if __name__ == "__main__":
    unittest.main()
