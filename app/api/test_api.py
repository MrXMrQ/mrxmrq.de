"""End-to-end tests of the accounts API against a throwaway database.

    cd app/api && .venv/bin/python -m unittest -v
"""

import contextlib
import io
import os
import secrets
import sqlite3
import tempfile
import time
import types
import unittest

os.environ["ACCOUNTS_PEPPER"] = secrets.token_hex(32)
os.environ["ACCOUNTS_DB"] = os.path.join(tempfile.mkdtemp(), "test.db")
os.environ["COOKIE_SECURE"] = "0"

from fastapi.testclient import TestClient  # noqa: E402

import admin  # noqa: E402
import db  # noqa: E402
import games  # noqa: E402
import main  # noqa: E402
from limits import Limiter, sweep_all  # noqa: E402

PASSWORD = "gutesPasswort9"


class AccountsTest(unittest.TestCase):
    def setUp(self):
        for limiter in main.limits.values():
            limiter._hits.clear()
        self.client = TestClient(main.app)

    def register(self, name="DunkleMelone", password=PASSWORD, adult=True, client=None):
        return (client or self.client).post("/api/register", json={"name": name, "password": password, "adult": adult})

    def tearDown(self):
        for user in db.list_users():
            db.delete_user(user["id"])

    # ----- sign-up -----

    def test_register_rules(self):
        self.assertEqual(self.register(name="a!").status_code, 400)
        self.assertEqual(self.register(name="Admin").json()["error"], "Dieser Name ist reserviert.")
        self.assertEqual(self.register(adult=False).json()["field"], "adult")
        self.assertEqual(self.register(password="kurz").json()["field"], "password")
        self.assertEqual(self.register(password="minecraft123").status_code, 400)
        self.assertEqual(self.register(password="xxDunkleMelonexx").status_code, 400)
        self.assertEqual(self.register(adult="ja").status_code, 400)  # strict bool

    def test_register_and_session(self):
        res = self.register()
        self.assertEqual(res.status_code, 201)
        self.assertRegex(res.json()["recoveryCode"], r"^([0-9A-Z]{4}-){4}[0-9A-Z]{4}$")
        cookie = res.headers["set-cookie"]
        self.assertIn("HttpOnly", cookie)
        self.assertIn("SameSite=lax", cookie)
        self.assertEqual(self.client.get("/api/me").json()["user"]["name"], "DunkleMelone")
        # names are unique without case
        self.assertEqual(self.register(name="dunklemelone", client=TestClient(main.app)).status_code, 409)

    def test_nothing_readable_in_database(self):
        code = self.register().json()["recoveryCode"]
        row = db.user_by_name("DunkleMelone")
        self.assertTrue(row["password_hash"].startswith("$argon2id$"))
        self.assertNotIn(PASSWORD, row["password_hash"])
        self.assertNotEqual(row["recovery_hash"], code)
        token = self.client.cookies.get("session")
        self.assertIsNone(db.get_session(token))  # only its hash is stored

    # ----- login -----

    def test_login_logout(self):
        self.register()
        self.client.post("/api/logout")
        self.assertIsNone(self.client.get("/api/me").json()["user"])
        self.assertEqual(self.client.post("/api/login", json={"name": "DunkleMelone", "password": "falsch1234"}).status_code, 401)
        res = self.client.post("/api/login", json={"name": "dunkleMELONE", "password": PASSWORD})
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.json()["user"]["name"], "DunkleMelone")

    def test_unknown_name_takes_as_long(self):
        self.register()
        start = time.perf_counter()
        self.client.post("/api/login", json={"name": "DunkleMelone", "password": "falschesPasswort"})
        known = time.perf_counter() - start
        start = time.perf_counter()
        res = self.client.post("/api/login", json={"name": "Niemand", "password": "falschesPasswort"})
        unknown = time.perf_counter() - start
        self.assertEqual(res.json()["error"], "Name oder Passwort stimmt nicht.")
        self.assertGreater(unknown, known * 0.5)

    def test_login_is_limited(self):
        for i in range(8):
            self.client.post("/api/login", json={"name": "Brute", "password": f"falsch{i:06}"})
        res = self.client.post("/api/login", json={"name": "Brute", "password": "falschesPasswort"})
        self.assertEqual(res.status_code, 429)
        self.assertIn("Retry-After", res.headers)

    def test_strangers_cant_lock_an_account(self):
        self.register()
        other = TestClient(main.app)
        for i in range(8):
            other.post("/api/login", json={"name": "DunkleMelone", "password": f"falsch{i:06}"}, headers={"x-client-ip": "198.51.100.1"})
        res = other.post("/api/login", json={"name": "DunkleMelone", "password": "falschesPasswort"}, headers={"x-client-ip": "198.51.100.1"})
        self.assertEqual(res.status_code, 429)
        res = other.post("/api/login", json={"name": "DunkleMelone", "password": PASSWORD}, headers={"x-client-ip": "203.0.113.5"})
        self.assertEqual(res.status_code, 200)

    def test_guessing_from_many_addresses_is_limited(self):
        self.register()
        for i in range(100):
            main.limits["login_name_all"].hit("dunklemelone")
        res = self.client.post("/api/login", json={"name": "DunkleMelone", "password": PASSWORD}, headers={"x-client-ip": "203.0.113.6"})
        self.assertEqual(res.status_code, 429)

    def test_asking_for_the_password_is_limited(self):
        self.register()
        for i in range(10):
            res = self.client.post("/api/recovery-code", json={"password": f"falsch{i:06}"})
            self.assertEqual(res.status_code, 403)
        self.assertEqual(self.client.post("/api/delete", json={"password": PASSWORD}).status_code, 429)

    # ----- recovery and password -----

    def test_recover_with_sloppy_code(self):
        code = self.register().json()["recoveryCode"]
        self.client.post("/api/logout")
        bad = self.client.post("/api/recover", json={"name": "DunkleMelone", "code": "AAAA", "password": "neuesPasswort1"})
        self.assertEqual(bad.status_code, 401)
        sloppy = code.lower().replace("-", " ").replace("0", "o").replace("1", "l")
        res = self.client.post("/api/recover", json={"name": "DunkleMelone", "code": sloppy, "password": "neuesPasswort1"})
        self.assertEqual(res.status_code, 200)
        self.assertNotEqual(res.json()["recoveryCode"], code)
        # the old code is used up
        again = self.client.post("/api/recover", json={"name": "DunkleMelone", "code": code, "password": "neuesPasswort2"})
        self.assertEqual(again.status_code, 401)
        self.assertEqual(self.client.post("/api/login", json={"name": "DunkleMelone", "password": "neuesPasswort1"}).status_code, 200)

    def test_change_password_logs_out_elsewhere(self):
        self.register()
        other = TestClient(main.app)
        other.post("/api/login", json={"name": "DunkleMelone", "password": PASSWORD})
        self.assertIsNotNone(other.get("/api/me").json()["user"])
        wrong = self.client.post("/api/password", json={"current": "nope", "password": "nochBesser12"})
        self.assertEqual(wrong.status_code, 403)
        ok = self.client.post("/api/password", json={"current": PASSWORD, "password": "nochBesser12"})
        self.assertEqual(ok.status_code, 200)
        self.assertIsNotNone(self.client.get("/api/me").json()["user"])
        self.assertIsNone(other.get("/api/me").json()["user"])

    def test_admin_sets_a_password(self):
        import contextlib
        import io
        from unittest import mock

        import admin

        self.register()
        recovery = db.user_by_name("DunkleMelone")["recovery_hash"]
        out = io.StringIO()
        # from the shell script: the password on stdin with its newline; any password, the site's rules only warn
        with mock.patch("sys.stdin", io.StringIO("1234\n")), contextlib.redirect_stdout(out):
            admin.main(["password", "dunklemelone"])
        self.assertIn("Neues Passwort für DunkleMelone gesetzt", out.getvalue())
        self.assertIn("Hinweis", out.getvalue())
        self.assertIsNone(self.client.get("/api/me").json()["user"])  # every device logged out
        self.assertEqual(self.client.post("/api/login", json={"name": "DunkleMelone", "password": PASSWORD}).status_code, 401)
        self.assertEqual(self.client.post("/api/login", json={"name": "DunkleMelone", "password": "1234"}).status_code, 200)
        self.assertEqual(db.user_by_name("DunkleMelone")["recovery_hash"], recovery)  # the recovery code stays
        for args, stdin in ((["password", "Niemand"], "x"), (["password", "DunkleMelone"], "\n"), (["password", "DunkleMelone"], "a" * 129)):
            with self.subTest(args=args, stdin=stdin[:5]), mock.patch("sys.stdin", io.StringIO(stdin)), self.assertRaises(SystemExit):
                admin.main(args)
        self.assertEqual(self.client.post("/api/login", json={"name": "DunkleMelone", "password": "1234"}).status_code, 200)

    def test_admin_names_and_delete(self):
        import contextlib
        import io

        import admin

        self.register()
        self.register(name="anna_b", client=TestClient(main.app))
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            admin.main(["names"])
        lines = out.getvalue().splitlines()
        self.assertEqual([line.split("\t")[0] for line in lines], ["anna_b", "DunkleMelone"])  # by name, no hashes
        self.assertNotIn("argon", out.getvalue())
        with contextlib.redirect_stdout(io.StringIO()):
            admin.main(["delete", "anna_b"])
        self.assertEqual([u["name"] for u in db.list_users()], ["DunkleMelone"])

    # ----- settings, export, deletion -----

    def test_settings_and_export(self):
        self.register()
        res = self.client.post("/api/settings", json={"leaderboards": False})
        self.assertFalse(res.json()["user"]["leaderboards"])
        export = self.client.get("/api/export")
        self.assertIn("attachment", export.headers["content-disposition"])
        data = export.json()
        self.assertEqual(data["konto"]["name"], "DunkleMelone")
        self.assertFalse(data["konto"]["aufBestenlisten"])
        self.assertTrue(data["konto"]["sudokuReplaysAufnehmen"])
        self.assertNotIn("argon2", export.text)
        # one setting at a time leaves the other as it is
        user = self.client.post("/api/settings", json={"replays": False}).json()["user"]
        self.assertEqual((user["leaderboards"], user["replays"]), (False, False))
        user = self.client.post("/api/settings", json={"leaderboards": True}).json()["user"]
        self.assertEqual((user["leaderboards"], user["replays"]), (True, False))
        self.assertEqual(self.client.post("/api/settings", json={"replays": "nein"}).status_code, 400)

    def test_delete_account(self):
        self.register()
        user_id = db.user_by_name("DunkleMelone")["id"]
        self.assertEqual(self.client.post("/api/delete", json={"password": "falsch"}).status_code, 403)
        self.assertEqual(self.client.post("/api/delete", json={"password": PASSWORD}).status_code, 200)
        self.assertIsNone(db.user_by_name("DunkleMelone"))
        self.assertEqual(db.user_sessions(user_id), [])
        self.assertEqual(self.client.post("/api/login", json={"name": "DunkleMelone", "password": PASSWORD}).status_code, 401)

    # ----- abuse -----

    def test_cross_site_and_form_posts_are_refused(self):
        self.register()
        cross = self.client.post("/api/settings", json={"leaderboards": False}, headers={"origin": "https://evil.example"})
        self.assertEqual(cross.status_code, 403)
        form = self.client.post("/api/settings", content="leaderboards=false",
                                headers={"content-type": "application/x-www-form-urlencoded"})
        self.assertEqual(form.status_code, 400)
        self.assertTrue(self.client.get("/api/me").json()["user"]["leaderboards"])

    def test_needs_login_and_unknown_routes(self):
        self.assertEqual(self.client.get("/api/export").status_code, 401)
        self.assertEqual(self.client.get("/api/nope").status_code, 404)
        self.assertEqual(self.client.post("/api/login", json={"name": "x" * 500, "password": "y"}).status_code, 400)
        self.assertIsNone(self.client.get("/docs").json().get("openapi"))


class SessionsTest(unittest.TestCase):
    def test_expired_sessions_are_purged_by_housekeeping(self):
        client = TestClient(main.app)
        client.post("/api/register", json={"name": "Abgelaufen", "password": PASSWORD, "adult": True})
        db._run("UPDATE sessions SET expires_at = '2020-01-01T00:00:00Z'")
        games.housekeeping(force=True)
        self.assertEqual(db._one("SELECT COUNT(*) FROM sessions")[0], 0)
        for user in db.list_users():
            db.delete_user(user["id"])


class BackupTest(unittest.TestCase):
    def test_backup_is_a_database_with_the_accounts(self):
        client = TestClient(main.app)
        client.post("/api/register", json={"name": "Gesichert", "password": PASSWORD, "adult": True})
        out = io.BytesIO()
        with contextlib.redirect_stdout(types.SimpleNamespace(buffer=out)):
            admin.backup()
        self.assertEqual(out.getvalue()[:15], b"SQLite format 3")
        self.assertFalse(os.path.exists(f"{db.FILE}.backup"))
        with tempfile.TemporaryDirectory() as folder:
            path = os.path.join(folder, "copy.db")
            with open(path, "wb") as f:
                f.write(out.getvalue())
            copy = sqlite3.connect(path)
            self.assertEqual(copy.execute("SELECT name FROM users").fetchall(), [("Gesichert",)])
            copy.close()
        for user in db.list_users():
            db.delete_user(user["id"])


class LimiterTest(unittest.TestCase):
    def test_expired_counters_leave_memory(self):
        limiter = Limiter(5, 0.01)
        limiter.hit("203.0.113.7")
        self.assertIn("203.0.113.7", limiter._hits)
        time.sleep(0.02)
        sweep_all()
        self.assertNotIn("203.0.113.7", limiter._hits)

    def test_running_counters_stay(self):
        limiter = Limiter(1, 60)
        limiter.hit("203.0.113.8")
        sweep_all()
        self.assertTrue(limiter.blocked("203.0.113.8"))


if __name__ == "__main__":
    unittest.main()
