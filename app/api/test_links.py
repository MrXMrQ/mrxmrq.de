"""Pixel-Link: destination rules, aliases and codes, bots and referrers (LinkRulesTest), the
redirect, owners, expiry, statistics, limits and moderation over HTTP (LinksApiTest), and the
migration (LinksSchemaTest).

    cd app/api && .venv/bin/python -m unittest -v test_links
"""

import os
import secrets
import sqlite3
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from unittest import mock

os.environ.setdefault("ACCOUNTS_PEPPER", secrets.token_hex(32))
os.environ.setdefault("ACCOUNTS_DB", os.path.join(tempfile.mkdtemp(), "test.db"))
os.environ.setdefault("COOKIE_SECURE", "0")
os.environ.setdefault("GAMES_PREPARE", "0")

from fastapi.testclient import TestClient  # noqa: E402

import admin  # noqa: E402
import daily  # noqa: E402
import db  # noqa: E402
import linkdb  # noqa: E402
import linkroutes  # noqa: E402
import linkrules  # noqa: E402
import main  # noqa: E402
from db import _one, _run  # noqa: E402
from linkrules import LinkProblem, normalise_url  # noqa: E402

PASSWORD = "gutesPasswort9"
BROWSER = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/141.0 Safari/537.36"


def in_hours(hours: float) -> str:
    return (datetime.now(timezone.utc) + timedelta(hours=hours)).isoformat()


class LinkRulesTest(unittest.TestCase):
    def test_normalised(self):
        self.assertEqual(normalise_url("https://Example.COM"), "https://example.com/")
        self.assertEqual(normalise_url("  example.com/a?b=1#c "), "https://example.com/a?b=1#c")
        self.assertEqual(normalise_url("HTTP://example.com:80/x"), "http://example.com/x")
        self.assertEqual(normalise_url("https://example.com:443/x"), "https://example.com/x")
        self.assertEqual(normalise_url("example.com:8080/x"), "https://example.com:8080/x")
        self.assertEqual(normalise_url("https://bücher.de/straße"), "https://xn--bcher-kva.de/stra%C3%9Fe")
        self.assertEqual(normalise_url("https://example.com/a%20b"), "https://example.com/a%20b")  # not twice
        self.assertEqual(normalise_url("https://93.184.215.14/x"), "https://93.184.215.14/x")
        self.assertEqual(normalise_url("https://[2606:4700::1111]/"), "https://[2606:4700::1111]/")
        # long pages of this site are fine, only short links are not
        self.assertEqual(
            normalise_url("https://mrxmrq.de/minecraft/", {"mrxmrq.de"}), "https://mrxmrq.de/minecraft/"
        )

    def test_refused(self):
        refused = [
            "", "   ", "javascript:alert(1)", "JaVaScRiPt:alert(1)", "data:text/html;base64,PHNjcmlwdD4=",
            "vbscript:msgbox(1)", "file:///etc/passwd", "ftp://example.com/x", "mailto:a@example.com",
            "https://bank.de@evil.example.org/", "https://user:pw@example.com/", "https://example.com\\@evil.org",
            "http://localhost:3000/", "http://127.0.0.1/", "http://10.0.0.1/", "http://192.168.1.1/admin",
            "http://[::1]/", "http://169.254.169.254/latest/meta-data/", "http://router.local/", "http://intranet/",
            "https://exa mple.com", "https://example.com/\r\nSet-Cookie: x=1", "https://example.com/\x00",
            "https://" + "a" * 2050 + ".com", "https://-bad-.com/", "http://example.com:99999/", "https://",
        ]
        for url in refused:
            with self.subTest(url=url), self.assertRaises(LinkProblem):
                normalise_url(url)

    def test_no_chains(self):
        own = {"mrxmrq.de", "www.mrxmrq.de"}
        for url in (
            "https://mrxmrq.de/s/abc", "mrxmrq.de/s/abc", "https://WWW.mrxmrq.de//S/abc", "https://mrxmrq.de/s",
            "https://mrxmrq.de/%73/abc", "https://mrxmrq.de/./s/abc", "https://mrxmrq.de/x/../s/abc",
        ):
            with self.subTest(url=url), self.assertRaises(LinkProblem):
                normalise_url(url, own)
        self.assertEqual(normalise_url("https://mrxmrq.de/games/", own), "https://mrxmrq.de/games/")

    def test_alias(self):
        self.assertEqual(linkrules.check_alias(" Discord_2026 "), "Discord_2026")
        for alias in ("ab", "-abc", "abc-", "a/b", "../etc", "a b", "%2e%2e", "x" * 33, "ädé", "Admin", "pixel-link"):
            with self.subTest(alias=alias), self.assertRaises(LinkProblem):
                linkrules.check_alias(alias)

    def test_codes(self):
        codes = {linkrules.new_code() for _ in range(200)}
        self.assertEqual(len(codes), 200)
        for code in codes:
            self.assertRegex(code, r"^[a-hjkmnp-z2-9]{7}$")

    def test_bots_and_referrers(self):
        self.assertFalse(linkrules.is_bot(BROWSER))
        for agent in (None, "", "Googlebot/2.1", "WhatsApp/2.23", "Discordbot/2.0", "facebookexternalhit/1.1",
                      "curl/8.5", "python-requests/2.31", "Slackbot-LinkExpanding 1.0", "TelegramBot (like TwitterBot)"):
            with self.subTest(agent=agent):
                self.assertTrue(linkrules.is_bot(agent))
        self.assertEqual(linkrules.referrer_host("https://www.Reddit.com/r/x?secret=1"), "reddit.com")
        self.assertEqual(linkrules.referrer_host("https://mrxmrq.de/pixel-link/", "mrxmrq.de"), "mrxmrq.de")
        self.assertEqual(linkrules.referrer_host("android-app://com.discord"), "")
        self.assertEqual(linkrules.referrer_host(None), "")


class LinksApiTest(unittest.TestCase):
    def setUp(self):
        for limiter in [*main.limits.values(), *linkroutes.limits.values()]:
            limiter._hits.clear()
        linkroutes.clicks.forget()
        self.visitor = TestClient(main.app, follow_redirects=False)

    def tearDown(self):
        daily.offset_ms = 0
        for user in db.list_users():
            db.delete_user(user["id"])
        _run("DELETE FROM links")

    def user(self, name: str) -> TestClient:
        client = TestClient(main.app, follow_redirects=False)
        res = client.post("/api/register", json={"name": name, "password": PASSWORD, "adult": True})
        self.assertEqual(res.status_code, 201)
        return client

    def create(self, client: TestClient, target="https://example.com/page", **body) -> dict:
        res = client.post("/api/links", json={"target": target, **body})
        self.assertEqual(res.status_code, 201, res.text)
        return res.json()["link"]

    def follow(self, code: str, ip="203.0.113.7", agent=BROWSER, method="GET", **headers):
        return self.visitor.request(
            method, f"/s/{code}", headers={"x-client-ip": ip, "user-agent": agent, **headers}
        )

    # ----- creating -----

    def test_create_and_redirect(self):
        owner = self.user("LinkHalter")
        link = self.create(owner, "Example.com/Lange/Seite?x=1")
        self.assertRegex(link["code"], r"^[a-z2-9]{7}$")
        self.assertEqual(link["path"], f"/s/{link['code']}")
        self.assertEqual(link["target"], "https://example.com/Lange/Seite?x=1")
        self.assertEqual((link["state"], link["clicks"], link["custom"]), ("active", 0, False))

        res = self.follow(link["code"])
        self.assertEqual(res.status_code, 302)
        self.assertEqual(res.headers["location"], "https://example.com/Lange/Seite?x=1")
        self.assertEqual(res.headers["cache-control"], "no-store")
        self.assertEqual(res.headers["x-robots-tag"], "noindex")
        # codes compare without case, a trailing slash is fine
        self.assertEqual(self.follow(link["code"].upper()).status_code, 302)
        self.assertEqual(self.visitor.get(f"/s/{link['code']}/").status_code, 302)

    def test_only_accounts_create(self):
        res = self.visitor.post("/api/links", json={"target": "https://example.com"})
        self.assertEqual(res.status_code, 401)
        self.assertEqual(self.visitor.get("/api/links").status_code, 401)

    def test_refused_destinations(self):
        owner = self.user("LinkHalter")
        for target in ("javascript:alert(document.cookie)", "data:text/html,<b>x</b>", "http://127.0.0.1:3000/api/me",
                       "https://mrxmrq.de/s/abcdefg", "https://www.mrxmrq.de/s/abcdefg"):
            with self.subTest(target=target):
                res = owner.post("/api/links", json={"target": target})
                self.assertEqual(res.status_code, 400)
                self.assertEqual(res.json()["field"], "target")

    def test_no_extra_fields(self):
        """Owner, counters and the blocked flag never come from a request."""
        owner = self.user("LinkHalter")
        for extra in ({"user_id": 1}, {"clicks": 999}, {"blocked": False}, {"code": "frei"}):
            with self.subTest(extra=extra):
                res = owner.post("/api/links", json={"target": "https://example.com", **extra})
                self.assertEqual(res.status_code, 400)
        link = self.create(owner)
        res = owner.post(f"/api/links/{link['id']}", json={"clicks": 5, "enabled": True})
        self.assertEqual(res.status_code, 400)
        self.assertEqual(res.json()["error"], "Ungültige Anfrage.")

    def test_alias(self):
        owner, other = self.user("LinkHalter"), self.user("Zweite")
        link = self.create(owner, alias="Discord")
        self.assertEqual((link["code"], link["custom"]), ("Discord", True))
        self.assertEqual(self.follow("discord").status_code, 302)
        # taken, also in another case and by another account
        for client, alias in ((owner, "Discord"), (other, "DISCORD")):
            res = client.post("/api/links", json={"target": "https://example.org", "alias": alias})
            self.assertEqual((res.status_code, res.json()["field"]), (409, "alias"))
        for alias in ("../../etc", "a", "api", "x;DROP TABLE links"):
            res = owner.post("/api/links", json={"target": "https://example.org", "alias": alias})
            self.assertEqual((res.status_code, res.json()["field"]), (400, "alias"), alias)

    def test_code_collision(self):
        owner = self.user("LinkHalter")
        self.create(owner, alias="abcdefg")
        with mock.patch.object(linkrules, "new_code", side_effect=["ABCDEFG", "abcdefg", "hjkmnpq"]):
            link = self.create(owner)
        self.assertEqual(link["code"], "hjkmnpq")
        with mock.patch.object(linkrules, "new_code", return_value="abcdefg"):
            res = owner.post("/api/links", json={"target": "https://example.com"})
        self.assertEqual(res.status_code, 503)

    # ----- the redirect -----

    def test_unknown_and_malformed(self):
        self.assertEqual(self.follow("nichtda").status_code, 404)
        self.assertEqual(self.follow("a" * 40).status_code, 404)
        self.assertEqual(self.follow("%2e%2e").status_code, 404)
        self.assertEqual(self.visitor.post("/s/nichtda").status_code, 405)

    def test_expired(self):
        owner = self.user("LinkHalter")
        link = self.create(owner, expiresAt=in_hours(2))
        self.assertTrue(link["expiresAt"].endswith("Z"))
        self.assertEqual(self.follow(link["code"]).status_code, 302)
        _run("UPDATE links SET expires_at = ? WHERE id = ?", db.in_days(-0.01), link["id"])
        self.assertEqual(self.follow(link["code"]).status_code, 410)
        self.assertEqual(owner.get("/api/links").json()["links"][0]["state"], "expired")
        self.assertIsNone(self.visitor.get(f"/api/links/check/{link['code']}").json()["target"])
        # a new date brings it back, no date at all too
        res = owner.post(f"/api/links/{link['id']}", json={"expiresAt": in_hours(48)})
        self.assertEqual(res.json()["link"]["state"], "active")
        self.assertEqual(self.follow(link["code"]).status_code, 302)
        res = owner.post(f"/api/links/{link['id']}", json={"expiresAt": None})
        self.assertIsNone(res.json()["link"]["expiresAt"])

    def test_expiry_rules(self):
        owner = self.user("LinkHalter")
        for expires in (in_hours(-1), "2026-13-01T00:00:00Z", "morgen", "2030-01-01T00:00:00", in_hours(24 * 365 * 6)):
            with self.subTest(expires=expires):
                res = owner.post("/api/links", json={"target": "https://example.com", "expiresAt": expires})
                self.assertEqual((res.status_code, res.json()["field"]), (400, "expiresAt"))

    def test_disable_and_delete(self):
        owner = self.user("LinkHalter")
        link = self.create(owner)
        res = owner.post(f"/api/links/{link['id']}", json={"enabled": False})
        self.assertEqual(res.json()["link"]["state"], "disabled")
        self.assertEqual(self.follow(link["code"]).status_code, 403)
        owner.post(f"/api/links/{link['id']}", json={"enabled": True})
        self.assertEqual(self.follow(link["code"]).status_code, 302)
        self.assertEqual(owner.post(f"/api/links/{link['id']}/delete").status_code, 200)
        self.assertEqual(self.follow(link["code"]).status_code, 404)
        self.assertEqual(owner.get("/api/links").json()["links"], [])

    def test_changed_destination(self):
        """No cache in between: the next redirect already uses the new destination."""
        owner = self.user("LinkHalter")
        link = self.create(owner, "https://example.com/alt")
        self.assertEqual(self.follow(link["code"]).headers["location"], "https://example.com/alt")
        res = owner.post(f"/api/links/{link['id']}", json={"target": "example.org/neu"})
        self.assertEqual(res.json()["link"]["target"], "https://example.org/neu")
        self.assertEqual(self.follow(link["code"]).headers["location"], "https://example.org/neu")
        res = owner.post(f"/api/links/{link['id']}", json={"target": "javascript:alert(1)"})
        self.assertEqual(res.status_code, 400)
        self.assertEqual(owner.post(f"/api/links/{link['id']}", json={}).status_code, 400)

    # ----- owners -----

    def test_only_the_owner(self):
        owner, other = self.user("LinkHalter"), self.user("Fremde")
        link = self.create(owner)
        lid = link["id"]
        # a foreign link answers like a missing one
        self.assertEqual(other.post(f"/api/links/{lid}", json={"target": "https://evil.example.org"}).status_code, 404)
        self.assertEqual(other.post(f"/api/links/{lid}", json={"enabled": False}).status_code, 404)
        self.assertEqual(other.post(f"/api/links/{lid}/delete").status_code, 404)
        self.assertEqual(other.get(f"/api/links/{lid}/stats").status_code, 404)
        self.assertEqual(other.get("/api/links").json()["links"], [])
        self.assertEqual(self.visitor.post(f"/api/links/{lid}", json={"enabled": False}).status_code, 401)
        self.assertEqual(self.follow(link["code"]).headers["location"], "https://example.com/page")

    def test_cross_site_writes(self):
        owner = self.user("LinkHalter")
        link = self.create(owner)
        res = owner.post(f"/api/links/{link['id']}/delete", headers={"origin": "https://evil.example.org"})
        self.assertEqual(res.status_code, 403)
        self.assertEqual(len(owner.get("/api/links").json()["links"]), 1)

    def test_deleted_account(self):
        owner = self.user("LinkHalter")
        link = self.create(owner)
        self.follow(link["code"])
        linkroutes.clicks.flush()
        owner.post("/api/delete", json={"password": PASSWORD})
        self.assertEqual(self.follow(link["code"]).status_code, 404)
        self.assertEqual(_one("SELECT COUNT(*) FROM link_days")[0], 0)
        self.assertEqual(_one("SELECT COUNT(*) FROM link_referrers")[0], 0)

    def test_export(self):
        owner = self.user("LinkHalter")
        self.create(owner, alias="meinlink")
        self.follow("meinlink", referer="https://news.example.com/artikel")
        linkroutes.clicks.flush()
        TestClient(main.app).post("/api/links/report", json={"code": "meinlink"})
        data = owner.get("/api/export").json()["kurzlinks"]
        self.assertEqual(data[0]["gemeldet"], 1)
        self.assertIsNotNone(data[0]["zuletztGemeldetAm"])
        self.assertEqual(data[0]["code"], "meinlink")
        self.assertEqual(data[0]["aufrufe"], 1)
        self.assertEqual(data[0]["herkunft"], {"news.example.com": 1})

    # ----- statistics -----

    def test_clicks(self):
        owner = self.user("LinkHalter")
        link = self.create(owner)
        code = link["code"]
        self.follow(code, ip="198.51.100.1", referer="https://www.reddit.com/r/minecraft/comments/x")
        self.follow(code, ip="198.51.100.1")  # the same visitor again at once: not counted
        self.follow(code, ip="198.51.100.2")
        self.follow(code, ip="198.51.100.3", agent="Discordbot/2.0")
        self.follow(code, ip="198.51.100.4", method="HEAD")
        # not stored yet: written in batches
        self.assertEqual(_one("SELECT clicks FROM links WHERE id = ?", link["id"])[0], 0)
        linkroutes.clicks.flush()

        row = owner.get("/api/links").json()["links"][0]
        self.assertEqual((row["clicks"], row["bots"]), (2, 1))
        self.assertIsNotNone(row["lastClickAt"])
        stats = owner.get(f"/api/links/{link['id']}/stats?days=7").json()
        self.assertEqual(stats["days"], [{"day": daily.today(), "clicks": 2}])
        self.assertEqual(stats["since"], daily.shift(daily.today(), -6))
        self.assertEqual({r["host"]: r["clicks"] for r in stats["referrers"]}, {"reddit.com": 1, "": 1})

        # the repeat window passed: counts again
        with mock.patch.object(linkroutes.Clicks, "REPEAT_SECONDS", 0):
            linkroutes.clicks.forget()
            self.follow(code, ip="198.51.100.1")
            self.follow(code, ip="198.51.100.1")
        linkroutes.clicks.flush()
        self.assertEqual(owner.get("/api/links").json()["links"][0]["clicks"], 4)

    def test_clicks_per_day_and_deleted_links(self):
        owner = self.user("LinkHalter")
        link = self.create(owner)
        daily.offset_ms = -2 * 24 * 3600_000
        self.follow(link["code"], ip="198.51.100.1")
        daily.offset_ms = 0
        self.follow(link["code"], ip="198.51.100.2")
        linkroutes.clicks.flush()
        days = owner.get(f"/api/links/{link['id']}/stats").json()["days"]
        self.assertEqual([d["clicks"] for d in days], [1, 1])
        self.assertEqual(days[0]["day"], daily.shift(daily.today(), -2))

        # clicks of a link deleted before the batch is written are dropped quietly
        self.follow(link["code"], ip="198.51.100.3")
        owner.post(f"/api/links/{link['id']}/delete")
        linkroutes.clicks.flush()
        self.assertEqual(_one("SELECT COUNT(*) FROM link_days")[0], 0)

    def test_referrer_hosts_capped(self):
        owner = self.user("LinkHalter")
        link = self.create(owner)
        for i in range(linkdb.REFERRER_HOSTS + 5):
            self.follow(link["code"], ip=f"198.51.100.{i}", referer=f"https://site{i}.example.com/")
        linkroutes.clicks.flush()
        hosts = {r["host"]: r["clicks"] for r in owner.get(f"/api/links/{link['id']}/stats").json()["referrers"]}
        self.assertEqual(len(hosts), linkdb.REFERRER_HOSTS + 1)
        self.assertEqual(hosts[linkdb.OTHER_HOSTS], 5)

    def test_failed_flush_keeps_clicks(self):
        owner = self.user("LinkHalter")
        link = self.create(owner)
        self.follow(link["code"])
        with mock.patch.object(linkdb, "add_hits", side_effect=sqlite3.OperationalError("locked")):
            with self.assertRaises(sqlite3.OperationalError):
                linkroutes.clicks.flush()
        linkroutes.clicks.flush()
        self.assertEqual(_one("SELECT clicks FROM links WHERE id = ?", link["id"])[0], 1)

    # ----- limits and abuse -----

    def test_guessing_codes(self):
        owner = self.user("LinkHalter")
        link = self.create(owner)
        for i in range(30):
            self.assertEqual(self.follow(f"rate{i:03d}", ip="198.51.100.9").status_code, 404)
        res = self.follow("rate999", ip="198.51.100.9")
        self.assertEqual(res.status_code, 429)
        self.assertIn("retry-after", res.headers)
        # blocked for real codes too, and for checks; other visitors are not affected
        self.assertEqual(self.follow(link["code"], ip="198.51.100.9").status_code, 429)
        res = self.visitor.get(f"/api/links/check/{link['code']}", headers={"x-client-ip": "198.51.100.9"})
        self.assertEqual(res.status_code, 429)
        self.assertEqual(self.follow(link["code"], ip="198.51.100.10").status_code, 302)

    def test_quota(self):
        owner = self.user("LinkHalter")
        with mock.patch.object(linkroutes, "PER_DAY", 2):
            self.create(owner)
            self.create(owner)
            res = owner.post("/api/links", json={"target": "https://example.com"})
            self.assertEqual(res.status_code, 429)
            # yesterday's links don't count for today
            _run("UPDATE links SET created_at = ?", db.in_days(-1.1))
            linkroutes.limits["create_user"]._hits.clear()
            self.create(owner)
        with mock.patch.object(linkroutes, "MAX_LINKS", 3):
            res = owner.post("/api/links", json={"target": "https://example.com"})
            self.assertEqual(res.status_code, 403)
            quota = owner.get("/api/links").json()["quota"]
            self.assertEqual((quota["total"], quota["today"]), (3, 1))

    def test_deleting_makes_no_room_in_the_daily_limit(self):
        owner = self.user("LinkHalter")
        with mock.patch.object(linkroutes, "PER_DAY", 2):
            for _ in range(2):
                owner.post(f"/api/links/{self.create(owner)['id']}/delete", json={})
            res = owner.post("/api/links", json={"target": "https://example.com"})
            self.assertEqual(res.status_code, 429)

    def test_creators(self):
        owner, other = self.user("LinkHalter"), self.user("Fremde")
        with mock.patch.object(linkroutes, "CREATORS", {"linkhalter"}):
            self.create(owner)
            self.assertFalse(other.get("/api/links").json()["canCreate"])
            self.assertEqual(other.post("/api/links", json={"target": "https://example.com"}).status_code, 403)

    def test_check_and_report(self):
        owner = self.user("LinkHalter")
        link = self.create(owner, alias="Pruefmich")
        res = self.visitor.get("/api/links/check/pruefmich")
        self.assertEqual(res.json(), {"code": "Pruefmich", "state": "active", "target": "https://example.com/page"})
        self.assertEqual(self.visitor.get("/api/links/check/fehlt").status_code, 404)

        for _ in range(3):  # the same visitor counts once
            res = self.visitor.post("/api/links/report", json={"code": "pruefmich"}, headers={"x-client-ip": "198.51.100.1"})
            self.assertEqual(res.status_code, 200)
        self.visitor.post("/api/links/report", json={"code": "Pruefmich"}, headers={"x-client-ip": "198.51.100.2"})
        self.assertEqual(_one("SELECT reports FROM links WHERE id = ?", link["id"])[0], 2)
        self.assertEqual(self.visitor.post("/api/links/report", json={"code": "fehlt"}).status_code, 404)

    def test_blocked_by_operator(self):
        owner = self.user("LinkHalter")
        link = self.create(owner, alias="boese")
        self.visitor.post("/api/links/report", json={"code": "boese"})
        self.assertEqual([r["code"] for r in linkdb.reported()], ["boese"])
        admin.main(["links", "block", "/s/boese"])
        self.assertEqual(self.follow("boese").status_code, 403)
        self.assertEqual(self.visitor.get("/api/links/check/boese").json(), {"code": "boese", "state": "blocked", "target": None})
        # the owner can neither switch it on again nor change it
        self.assertEqual(owner.post(f"/api/links/{link['id']}", json={"enabled": True}).status_code, 403)
        self.assertEqual(owner.post(f"/api/links/{link['id']}", json={"target": "https://example.org"}).status_code, 403)
        self.assertEqual(owner.get("/api/links").json()["links"][0]["state"], "blocked")
        admin.main(["links", "unblock", "boese"])
        self.assertEqual(self.follow("boese").status_code, 302)
        self.assertEqual(linkdb.reported(), [])

    def test_location_is_never_raw_input(self):
        """Whatever was typed, the Location header holds the normalised destination only."""
        owner = self.user("LinkHalter")
        link = self.create(owner, "https://example.com/ä ö".replace(" ", "%20"))
        location = self.follow(link["code"]).headers["location"]
        self.assertEqual(location, "https://example.com/%C3%A4%20%C3%B6")


class LinksSchemaTest(unittest.TestCase):
    def test_migration_from_schema_5(self):
        """A database of the previous release gets the link tables, its data stays."""
        path = os.path.join(tempfile.mkdtemp(), "old.db")
        conn = sqlite3.connect(path, isolation_level=None)
        for i, step in enumerate(db.MIGRATIONS[:5]):
            conn.executescript(f"BEGIN; {step} PRAGMA user_version = {i + 1}; COMMIT;")
        conn.execute("INSERT INTO users (name, password_hash, recovery_hash, created_at, password_changed_at) "
                     "VALUES ('Alt', 'x', 'y', '2026-01-01T00:00:00Z', '2026-01-01T00:00:00Z')")
        conn.close()
        with mock.patch.object(db, "FILE", path):
            new = db._connect()
        self.assertEqual(new.execute("PRAGMA user_version").fetchone()[0], len(db.MIGRATIONS))
        self.assertEqual(new.execute("SELECT name FROM users").fetchone()[0], "Alt")
        # the redirect's lookup uses the unique index on code
        plan = " ".join(r[3] for r in new.execute("EXPLAIN QUERY PLAN SELECT id FROM links WHERE code = 'abc'"))
        self.assertRegex(plan, r"SEARCH links USING (COVERING )?INDEX")
        new.execute("INSERT INTO links (code, target, created_at, updated_at) VALUES ('Abc', 'https://a.example/', 'x', 'x')")
        with self.assertRaises(sqlite3.IntegrityError):
            new.execute("INSERT INTO links (code, target, created_at, updated_at) VALUES ('aBC', 'https://b.example/', 'x', 'x')")
        new.close()


if __name__ == "__main__":
    unittest.main()
