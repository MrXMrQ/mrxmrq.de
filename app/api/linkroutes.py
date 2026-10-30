"""Pixel-Link, the URL shortener: the redirect under /s/<code> and the routes under /api/links/
(see docs/links.md).

Links belong to accounts: only the owner lists, edits, switches off or deletes a link (a foreign
link answers like a missing one). The operator blocks harmful links from the shell (admin.py);
anyone may check where a code leads and report it. Destinations are only checked as text
(linkrules.py), never fetched.

The redirect is a 302 with `Cache-Control: no-store`: a link can change its destination, be switched
off or expire at any time, so neither browsers nor Cloudflare may keep it. It reads one row and
counts the click in memory (Clicks); the counts reach the database in batches every few seconds.

Environment:
    LINKS_PER_DAY     new links per account within 24 hours (default 30)
    LINKS_MAX         links per account (default 500)
    LINKS_CREATORS    comma-separated account names that may create links; empty: every account
"""

import asyncio
import logging
import os
import sqlite3
import threading
import time
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Request, Response
from pydantic import BaseModel, ConfigDict, Field, StrictBool

import daily
import db
import linkdb
import linkrules
from errors import ApiError
from limits import Limiter
from linkrules import LinkProblem
from web import client_ip, require_session, too_many

log = logging.getLogger("uvicorn.error")

router = APIRouter()

PER_DAY = int(os.environ.get("LINKS_PER_DAY", "30"))
MAX_LINKS = int(os.environ.get("LINKS_MAX", "500"))
CREATORS = {n.strip().lower() for n in os.environ.get("LINKS_CREATORS", "").split(",") if n.strip()}
EXPIRY_MAX_DAYS = 5 * 366
STATS_SPANS = (7, 30, 90)
# this site under its public names: no short link may lead to another one
OWN_HOSTS = {"mrxmrq.de", "www.mrxmrq.de"}

MINUTE = 60
limits = {
    # IPs stay in memory at most an hour (Datenschutzerklärung), never on disk
    "redirect_ip": Limiter(600, 10 * MINUTE),
    # unknown codes: guessing codes one by one gets nowhere
    "miss_ip": Limiter(30, 10 * MINUTE),
    "check_ip": Limiter(60, 10 * MINUTE),
    "create_ip": Limiter(60, 60 * MINUTE),
    # links made in the last 24 hours, also the ones deleted right after (see _made_today)
    "create_user": Limiter(10_000, 24 * 60 * MINUTE),
    "edit_user": Limiter(120, 60 * MINUTE),
    "report_ip": Limiter(10, 60 * MINUTE),
    "report_once": Limiter(1, 60 * MINUTE),
}


# ---------- clicks ----------


class Clicks:
    """Counts redirects in memory and stores them in one transaction per batch (flush()).

    A click is a redirect request (GET) that does not look like a bot. The same visitor (IP) on
    the same link within REPEAT_SECONDS counts once, so reloads and double clicks don't add up.
    That is no count of people: one IP can be many visitors, one visitor can have many IPs.
    """

    REPEAT_SECONDS = 30

    def __init__(self):
        self._lock = threading.Lock()
        self._hits: dict[tuple[int, str, str], int] = {}
        self._bots: dict[int, int] = {}
        self._last: dict[int, str] = {}
        self._seen: dict[str, float] = {}  # "ip|link" -> until (monotonic)

    def count(self, link_id: int, visitor: str, bot: bool, host: str) -> str:
        """Notes one redirect: "click", "bot" or "repeat" (not counted)."""
        now = time.monotonic()
        with self._lock:
            if bot:
                self._bots[link_id] = self._bots.get(link_id, 0) + 1
                return "bot"
            if len(self._seen) > 10_000:
                self._seen = {k: until for k, until in self._seen.items() if until > now}
            key = f"{visitor}|{link_id}"
            if self._seen.get(key, 0) > now:
                return "repeat"
            self._seen[key] = now + self.REPEAT_SECONDS
            hit = (link_id, daily.today(), host)
            self._hits[hit] = self._hits.get(hit, 0) + 1
            self._last[link_id] = db.now()
            return "click"

    def flush(self) -> None:
        with self._lock:
            hits, bots, last = self._hits, self._bots, self._last
            self._hits, self._bots, self._last = {}, {}, {}
        if not hits and not bots:
            return
        try:
            linkdb.add_hits(hits, bots, last)
        except Exception:
            # keep them for the next try
            with self._lock:
                for k, n in hits.items():
                    self._hits[k] = self._hits.get(k, 0) + n
                for k, n in bots.items():
                    self._bots[k] = self._bots.get(k, 0) + n
                for k, at in last.items():
                    self._last[k] = max(at, self._last.get(k, ""))
            raise

    def sweep(self) -> None:
        """Forgets the visitors whose REPEAT_SECONDS have passed."""
        now = time.monotonic()
        with self._lock:
            self._seen = {k: until for k, until in self._seen.items() if until > now}

    def forget(self) -> None:
        """Tests: drop everything not yet stored and every remembered visitor."""
        with self._lock:
            self._hits, self._bots, self._last, self._seen = {}, {}, {}, {}


clicks = Clicks()
FLUSH_SECONDS = 5


async def flusher() -> None:
    """Writes the counted clicks every few seconds (and once more when the api stops)."""
    try:
        while True:
            await asyncio.sleep(FLUSH_SECONDS)
            clicks.sweep()
            try:
                await asyncio.to_thread(clicks.flush)
            except Exception as err:
                log.error("link clicks: %s", type(err).__name__)
    finally:
        try:
            clicks.flush()
        except Exception as err:
            log.error("link clicks: %s", type(err).__name__)


# ---------- request bodies ----------

# unknown fields are refused: owner, counters or the blocked flag can never come from a request


class NewLink(BaseModel):
    model_config = ConfigDict(extra="forbid")
    target: str = Field(max_length=4096)
    alias: str | None = Field(default=None, max_length=64)
    expiresAt: str | None = Field(default=None, max_length=40)


class LinkChange(BaseModel):
    model_config = ConfigDict(extra="forbid")
    target: str | None = Field(default=None, max_length=4096)
    enabled: StrictBool | None = None
    expiresAt: str | None = Field(default=None, max_length=40)


class Report(BaseModel):
    model_config = ConfigDict(extra="forbid")
    code: str = Field(max_length=64)


# ---------- helpers ----------


def public_link(link: sqlite3.Row) -> dict:
    return {
        "id": link["id"],
        "code": link["code"],
        "path": f"/s/{link['code']}",
        "target": link["target"],
        "custom": bool(link["custom"]),
        "state": linkdb.state(link),
        "enabled": bool(link["enabled"]),
        "blocked": bool(link["blocked"]),
        "expiresAt": link["expires_at"],
        "createdAt": link["created_at"],
        "updatedAt": link["updated_at"],
        "clicks": link["clicks"],
        "bots": link["bot_hits"],
        "lastClickAt": link["last_click_at"],
    }


def _own_hosts(request: Request) -> set[str]:
    host = (request.headers.get("host") or "").lower().rsplit(":", 1)[0]
    return OWN_HOSTS | ({host} if host else set())


def _target(raw: str, request: Request) -> str:
    try:
        return linkrules.normalise_url(raw, _own_hosts(request))
    except LinkProblem as problem:
        raise ApiError(400, str(problem), field="target") from None


def _expiry(raw: str) -> str:
    try:
        at = datetime.fromisoformat(raw)
    except ValueError:
        raise ApiError(400, "Das Ablaufdatum ist ungültig.", field="expiresAt") from None
    if at.tzinfo is None:
        raise ApiError(400, "Das Ablaufdatum braucht eine Zeitzone.", field="expiresAt")
    now = datetime.now(timezone.utc)
    if at <= now + timedelta(minutes=1):
        raise ApiError(400, "Das Ablaufdatum muss in der Zukunft liegen.", field="expiresAt")
    if at > now + timedelta(days=EXPIRY_MAX_DAYS):
        raise ApiError(400, "Ein Link läuft höchstens 5 Jahre.", field="expiresAt")
    return db.iso(at)


def _made_today(user_id: int) -> int:
    """New links of the account in 24 hours. The database survives restarts, the counter in memory
    also knows the links deleted since: deleting doesn't make room in the daily limit."""
    return max(linkdb.count_of_user(user_id, db.in_days(-1)), limits["create_user"].count(str(user_id)))


def _quota(user_id: int) -> dict:
    return {
        "perDay": PER_DAY,
        "max": MAX_LINKS,
        "today": _made_today(user_id),
        "total": linkdb.count_of_user(user_id),
    }


def _may_create(user: sqlite3.Row) -> bool:
    return not CREATORS or user["name"].lower() in CREATORS


def _owned(link_id: int, user_id: int) -> sqlite3.Row:
    link = linkdb.owned(link_id, user_id)
    if not link:
        raise ApiError(404, "Diesen Link gibt es nicht.")
    return link


def _lookup(code: str, ip: str) -> sqlite3.Row:
    """The link of a code; unknown codes count against the visitor's misses."""
    link = linkdb.by_code(code) if linkrules.CODE.fullmatch(code) else None
    if not link:
        limits["miss_ip"].hit(ip)
        raise ApiError(404, "Diesen Kurzlink gibt es nicht.")
    return link


# ---------- the redirect ----------


@router.api_route("/s/{code}", methods=["GET", "HEAD"], include_in_schema=False)
@router.api_route("/s/{code}/", methods=["GET", "HEAD"], include_in_schema=False)
def follow(code: str, request: Request):
    """302 to the destination. nginx shows its own pages for 403 (switched off or blocked),
    404 (unknown), 410 (expired) and 429 (too many requests)."""
    ip = client_ip(request)
    if wait := max(limits["redirect_ip"].blocked(ip), limits["miss_ip"].blocked(ip)):
        raise too_many(wait)
    limits["redirect_ip"].hit(ip)
    link = _lookup(code, ip)
    state = linkdb.state(link)
    if state == "expired":
        raise ApiError(410, "Dieser Kurzlink ist abgelaufen.")
    if state != "active":
        raise ApiError(403, "Dieser Kurzlink ist ausgeschaltet.")
    if request.method == "GET":
        clicks.count(
            link["id"], ip,
            linkrules.is_bot(request.headers.get("user-agent")),
            linkrules.referrer_host(request.headers.get("referer"), request.headers.get("host")),
        )
    return Response(status_code=302, headers={"Location": link["target"], "X-Robots-Tag": "noindex"})


# ---------- public: check and report ----------


@router.get("/api/links/check/{code}")
def check(code: str, request: Request):
    """Where a code leads, without following it. The destination only while the link works."""
    ip = client_ip(request)
    if wait := max(limits["check_ip"].blocked(ip), limits["miss_ip"].blocked(ip)):
        raise too_many(wait)
    limits["check_ip"].hit(ip)
    link = _lookup(code.strip(), ip)
    state = linkdb.state(link)
    return {"code": link["code"], "state": state, "target": link["target"] if state == "active" else None}


@router.post("/api/links/report")
def report(body: Report, request: Request):
    """Somebody thinks a link is harmful (phishing, malware, spam). The operator sees it with
    `admin.py links reported`; one report per visitor and link an hour counts."""
    ip, code = client_ip(request), body.code.strip()
    if wait := limits["report_ip"].blocked(ip):
        raise too_many(wait)
    limits["report_ip"].hit(ip)
    link = _lookup(code, ip)
    once = f"{ip}|{link['id']}"
    if not limits["report_once"].blocked(once):
        limits["report_once"].hit(once)
        linkdb.report(link["code"])
        log.warning("Pixel-Link /s/%s gemeldet", link["code"])
    return {"ok": True}


# ---------- the owner's links ----------


@router.get("/api/links")
def own_links(request: Request):
    session = require_session(request)
    clicks.flush()  # the owner sees a click they just tried at once
    return {
        "links": [public_link(link) for link in linkdb.of_user(session["id"])],
        "quota": _quota(session["id"]),
        "canCreate": _may_create(session),
    }


@router.post("/api/links", status_code=201)
def create(body: NewLink, request: Request):
    session = require_session(request)
    ip, user_id = client_ip(request), session["id"]
    if wait := limits["create_ip"].blocked(ip):
        raise too_many(wait)
    if not _may_create(session):
        raise ApiError(403, "Kurzlinks erstellen ist gerade nur für ausgewählte Konten freigeschaltet.")
    target = _target(body.target, request)
    alias = (body.alias or "").strip()
    if alias:
        try:
            alias = linkrules.check_alias(alias)
        except LinkProblem as problem:
            raise ApiError(400, str(problem), field="alias") from None
    expires = _expiry(body.expiresAt) if body.expiresAt else None
    if linkdb.count_of_user(user_id) >= MAX_LINKS:
        raise ApiError(403, f"Mehr als {MAX_LINKS} Links gehen nicht. Lösch alte, die du nicht mehr brauchst.")
    if _made_today(user_id) >= PER_DAY:
        raise ApiError(429, f"Mehr als {PER_DAY} neue Links in 24 Stunden gehen nicht. Bitte versuch es später nochmal.")
    limits["create_ip"].hit(ip)

    if alias:
        try:
            link = linkdb.create(alias, target, user_id, True, expires)
        except sqlite3.IntegrityError:  # also taken at the same moment by someone else
            raise ApiError(409, "Dieser Wunschname ist schon vergeben.", field="alias") from None
    else:
        # the unique index decides; a taken code just means drawing again
        for _attempt in range(8):
            try:
                link = linkdb.create(linkrules.new_code(), target, user_id, False, expires)
                break
            except sqlite3.IntegrityError:
                continue
        else:
            log.error("link codes: no free code in 8 attempts")
            raise ApiError(503, "Gerade ließ sich kein freier Code finden. Bitte versuch es nochmal.")
    limits["create_user"].hit(str(user_id))
    return {"link": public_link(link), "quota": _quota(user_id)}


@router.post("/api/links/{link_id:int}")
def change(link_id: int, body: LinkChange, request: Request):
    """Changes the destination, switches the link on or off, sets or clears the expiry date.
    The redirect uses the new state at once (it is never cached)."""
    session = require_session(request)
    key = str(session["id"])
    if wait := limits["edit_user"].blocked(key):
        raise too_many(wait)
    link = _owned(link_id, session["id"])
    if link["blocked"]:
        raise ApiError(403, "Dieser Link wurde gesperrt und lässt sich nicht mehr ändern.")
    given, fields = body.model_fields_set, {}
    if "target" in given and body.target is not None:
        fields["target"] = _target(body.target, request)
    if "enabled" in given and body.enabled is not None:
        fields["enabled"] = 1 if body.enabled else 0
    if "expiresAt" in given:
        fields["expires_at"] = _expiry(body.expiresAt) if body.expiresAt else None
    if not fields:
        raise ApiError(400, "Es gibt nichts zu ändern.")
    limits["edit_user"].hit(key)
    return {"link": public_link(linkdb.update(link_id, session["id"], **fields))}


@router.post("/api/links/{link_id:int}/delete")
def delete(link_id: int, request: Request):
    session = require_session(request)
    if not linkdb.delete(link_id, session["id"]):
        raise ApiError(404, "Diesen Link gibt es nicht.")
    return {"ok": True, "quota": _quota(session["id"])}


@router.get("/api/links/{link_id:int}/stats")
def stats(link_id: int, request: Request, days: int = 30):
    """Clicks per day (the last 7, 30 or 90 days; days without clicks are missing) and the
    referring domains ("" = none sent: typed in, apps, privacy settings)."""
    session = require_session(request)
    clicks.flush()
    link = _owned(link_id, session["id"])
    span = days if days in STATS_SPANS else 30
    today = daily.today()
    since = daily.shift(today, -(span - 1))
    return {
        "since": since,
        "today": today,
        "days": [{"day": r["day"], "clicks": r["clicks"]} for r in linkdb.days(link_id, since)],
        "referrers": [{"host": r["host"], "clicks": r["clicks"]} for r in linkdb.referrers(link_id)],
        "link": public_link(link),
    }
