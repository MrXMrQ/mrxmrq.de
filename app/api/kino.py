"""Pixel-Kino (Watch Together): rules of a room without network or storage (see docs/games.md#pixel-kino).

A room has one authoritative playback state: the video, whether it plays, the position at the
moment `updated_ms` and a `version` that grows with every change. Positions in between are
computed (position + time since `updated_ms` while it plays), so the state only changes when the
host does something. Only the host changes it, and every command names the version it was made
on: a double click or a command on an outdated state is refused instead of applied twice.

Videos come from YouTube only, as an 11-character video id read from a link; the server never
contacts YouTube. Times are milliseconds since the epoch (daily.now_ms, movable in tests).
"""

import math
import re
from dataclasses import dataclass, field
from typing import Any
from urllib.parse import parse_qs, urlsplit

from errors import ApiError

MAX_SEATS = 12
POSITION_MAX = 24 * 3600  # seconds; YouTube's longest videos are 12 h
TITLE_MAX = 120
NAME_MAX = 40
CHAT_MAX = 300
CHAT_HISTORY = 50
CHAT_BURST = 5  # messages …
CHAT_WINDOW_MS = 10_000  # … per seat in this window
HOST_GRACE_MS = 30_000  # the host may be gone this long (a reload) before the role moves on
SEAT_GRACE_MS = 10 * 60_000  # a disconnected seat is freed after this
EMPTY_MS = 10 * 60_000  # nobody connected this long: the room closes
MAX_AGE_MS = 24 * 3600_000
PLAYER_STATES = {"consent", "loading", "ready", "playing", "paused", "buffering", "muted", "error"}

YOUTUBE_ID = re.compile(r"[A-Za-z0-9_-]{11}")
YOUTUBE_HOSTS = {
    "youtube.com", "www.youtube.com", "m.youtube.com", "music.youtube.com",
    "youtube-nocookie.com", "www.youtube-nocookie.com", "youtu.be",
}
_TIME = re.compile(r"(?:(\d+)h)?(?:(\d+)m)?(?:(\d+)s?)?")


def _start(value: str | None) -> int:
    """`t=90`, `t=90s`, `t=1m30s`, `start=90` as seconds; anything else is 0."""
    match = _TIME.fullmatch((value or "").strip().lower())
    if not value or not match:
        return 0
    h, m, s = (int(g or 0) for g in match.groups())
    return min(h * 3600 + m * 60 + s, POSITION_MAX)


def youtube_video(raw: str) -> tuple[str, int]:
    """The video id and start second of a YouTube link (watch, youtu.be, shorts, embed, live, or
    a bare id), or an ApiError for the form. Only these hosts and only http(s) count."""
    text = (raw or "").strip()
    if not text:
        raise ApiError(400, "Bitte füg einen YouTube-Link ein.", field="url")
    if len(text) > 500 or any(c.isspace() or ord(c) < 32 for c in text):
        raise ApiError(400, "Das ist kein gültiger YouTube-Link.", field="url")
    if YOUTUBE_ID.fullmatch(text):
        return text, 0
    if "://" not in text:
        text = "https://" + text
    try:
        parts = urlsplit(text)
        port = parts.port
    except ValueError:
        raise ApiError(400, "Das ist kein gültiger YouTube-Link.", field="url") from None
    host = (parts.hostname or "").lower()
    if parts.scheme.lower() not in ("http", "https") or host not in YOUTUBE_HOSTS or "@" in parts.netloc or port not in (None, 80, 443):
        raise ApiError(400, "Im Moment gehen nur Videos von YouTube (youtube.com oder youtu.be).", field="url")
    query = parse_qs(parts.query)
    segments = [s for s in parts.path.split("/") if s]
    video = None
    if host == "youtu.be":
        video = segments[0] if segments else None
    elif segments[:1] == ["watch"]:
        video = (query.get("v") or [None])[0]
    elif len(segments) >= 2 and segments[0] in ("embed", "shorts", "live", "v", "e"):
        video = segments[1]
    if not video and "list" in query:
        raise ApiError(400, "Playlists gehen noch nicht. Nimm den Link eines einzelnen Videos.", field="url")
    if not video or not YOUTUBE_ID.fullmatch(video):
        raise ApiError(400, "In diesem Link steckt kein YouTube-Video.", field="url")
    return video, _start((query.get("t") or query.get("start") or [None])[0])


def clean_text(raw: Any, limit: int) -> str:
    """One line of text: control characters out, whitespace collapsed, at most `limit` characters."""
    text = re.sub(r"[\x00-\x1f\x7f​-‏‪-‮⁦-⁩]", " ", str(raw or ""))
    return re.sub(r"\s+", " ", text).strip()[:limit]


def _number(value: Any) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        raise ApiError(400, "Ungültige Position.")
    return float(value)


@dataclass
class Seat:
    id: str
    name: str
    user_id: int | None
    token_hash: str
    joined_ms: int
    socket: Any = None
    gone_ms: int | None = None
    # what the browser's player reports: consent, loading, ready, playing, paused, buffering, muted, error
    player: str = "loading"
    error: str | None = None
    drift: float | None = None
    said: list[int] = field(default_factory=list)
    # connected at least once (the others hear "… ist dazugekommen" only then)
    arrived: bool = False

    @property
    def connected(self) -> bool:
        return self.socket is not None

    def public(self, host: str) -> dict:
        return {
            "id": self.id, "name": self.name, "guest": self.user_id is None, "host": self.id == host,
            "connected": self.connected, "player": self.player, "error": self.error, "drift": self.drift,
        }


@dataclass
class Room:
    id: str
    name: str
    owner_id: int
    host: str
    created_ms: int
    seats: dict[str, Seat] = field(default_factory=dict)
    status: str = "waiting"  # waiting → active (first play) → closed
    video: dict | None = None
    playing: bool = False
    position: float = 0.0
    updated_ms: int = 0
    version: int = 0
    chat: list[dict] = field(default_factory=list)
    last_ms: int = 0
    empty_since: int | None = None
    chat_count: int = 0

    # ---------- reading ----------

    @property
    def host_seat(self) -> Seat | None:
        return self.seats.get(self.host)

    @property
    def full(self) -> bool:
        return len(self.seats) >= MAX_SEATS

    def position_at(self, now: int) -> float:
        """Where the video is at `now` according to the authoritative state."""
        pos = self.position + ((now - self.updated_ms) / 1000 if self.playing else 0)
        duration = (self.video or {}).get("duration")
        return max(0.0, min(pos, duration)) if duration else max(0.0, pos)

    def playback(self, now: int) -> dict:
        return {
            "video": self.video, "playing": self.playing, "position": round(self.position, 3),
            "updated": self.updated_ms, "version": self.version, "server": now,
        }

    def people(self) -> list[dict]:
        return [s.public(self.host) for s in sorted(self.seats.values(), key=lambda s: s.joined_ms)]

    def info(self) -> dict:
        """What an invitation shows before joining: no video, no chat, no other names."""
        host = self.host_seat
        return {"id": self.id, "name": self.name, "host": host.name if host else None,
                "count": len(self.seats), "max": MAX_SEATS, "status": self.status}

    def view(self, seat: Seat, now: int) -> dict:
        return {
            "type": "state", "you": seat.id, "host": self.host,
            "room": {"id": self.id, "name": self.name, "status": self.status, "max": MAX_SEATS},
            "playback": self.playback(now), "people": self.people(), "chat": self.chat,
        }

    # ---------- the host ----------

    def _require_host(self, seat: Seat) -> None:
        if seat.id != self.host:
            raise ApiError(403, "Das darf nur der Host.")

    def _commit(self, now: int, playing: bool, position: float) -> None:
        self.playing, self.position, self.updated_ms = playing, position, now
        self.version += 1
        self.last_ms = now

    def control(self, seat: Seat, action: Any, version: Any, position: Any, now: int) -> None:
        """play, pause or seek, made on `version`. A position from the host's player is more exact
        than the computed one, so it is taken when given (and kept inside the video)."""
        self._require_host(seat)
        if action not in ("play", "pause", "seek"):
            raise ApiError(400, "Unbekannter Befehl.")
        if self.video is None:
            raise ApiError(409, "Es läuft noch kein Video.")
        if version != self.version:
            raise ApiError(409, "Der Stand hat sich gerade geändert.", stale=True)
        if position is None:
            if action == "seek":
                raise ApiError(400, "Wohin soll gespult werden?")
            pos = self.position_at(now)
        else:
            pos = _number(position)
            if not 0 <= pos <= POSITION_MAX:
                raise ApiError(400, "Ungültige Position.")
            duration = self.video.get("duration")
            if duration:
                pos = min(pos, duration)
        playing = {"play": True, "pause": False, "seek": self.playing}[action]
        if action == "play":
            self.status = "active"
        self._commit(now, playing, pos)

    def set_video(self, seat: Seat, url: Any, now: int) -> None:
        """A new video, paused at its start (or the link's ?t=)."""
        self._require_host(seat)
        video_id, start = youtube_video(str(url or ""))
        self.video = {"provider": "youtube", "id": video_id, "title": None, "duration": None}
        self._commit(now, False, float(start))

    def describe(self, seat: Seat, video_id: Any, title: Any, duration: Any) -> bool:
        """Title and length of the current video as the host's player knows them (shown to the
        others before they load YouTube; the length keeps positions inside the video)."""
        self._require_host(seat)
        if not self.video or video_id != self.video["id"]:
            return False
        changed = False
        text = clean_text(title, TITLE_MAX)
        if text and text != self.video["title"]:
            self.video["title"], changed = text, True
        if duration is not None:
            length = _number(duration)
            if 0 < length <= POSITION_MAX and length != self.video["duration"]:
                self.video["duration"], changed = round(length, 3), True
        return changed

    def hand_over(self, seat: Seat, to: Any) -> Seat:
        self._require_host(seat)
        target = self.seats.get(str(to))
        if target is None or target is seat:
            raise ApiError(404, "Diese Person ist nicht (mehr) im Raum.")
        self.host = target.id
        return target

    def kick(self, seat: Seat, who: Any) -> Seat:
        self._require_host(seat)
        target = self.seats.get(str(who))
        if target is None or target is seat:
            raise ApiError(404, "Diese Person ist nicht (mehr) im Raum.")
        del self.seats[target.id]
        return target

    # ---------- everyone ----------

    def say(self, seat: Seat, text: Any, now: int) -> dict:
        message = clean_text(text, CHAT_MAX + 1)
        if not message:
            raise ApiError(400, "Die Nachricht ist leer.")
        if len(message) > CHAT_MAX:
            raise ApiError(400, f"Höchstens {CHAT_MAX} Zeichen.")
        seat.said = [t for t in seat.said if now - t < CHAT_WINDOW_MS]
        if len(seat.said) >= CHAT_BURST:
            raise ApiError(429, "Nicht so schnell: warte kurz mit der nächsten Nachricht.")
        seat.said.append(now)
        self.chat_count += 1
        entry = {"id": self.chat_count, "from": seat.id, "name": seat.name, "text": message, "at": now}
        self.chat = [*self.chat, entry][-CHAT_HISTORY:]
        self.last_ms = now
        return entry

    def report(self, seat: Seat, state: Any, error: Any, drift: Any) -> bool:
        """The state of a seat's own player, for the others' list. True if it changed visibly."""
        if state not in PLAYER_STATES:
            raise ApiError(400, "Unbekannter Zustand.")
        err = (clean_text(error, 40) or None) if state == "error" else None
        rounded = None
        if drift is not None:
            rounded = round(max(-3600.0, min(3600.0, _number(drift))), 1)
        changed = (seat.player, seat.error) != (state, err) or (
            (seat.drift is None) != (rounded is None) or (rounded is not None and abs(rounded - seat.drift) >= 0.5)
        )
        seat.player, seat.error, seat.drift = state, err, rounded
        return changed

    def leave(self, seat: Seat) -> None:
        """Someone leaves for good. The host's role moves to whoever is in the room longest."""
        self.seats.pop(seat.id, None)
        if seat.id == self.host:
            self._next_host(anyone=True)

    # ---------- time ----------

    def _next_host(self, anyone: bool = False) -> Seat | None:
        """The longest present connected seat becomes host (with `anyone` also a disconnected one,
        connected first). None: nobody there, nothing changes."""
        others = [s for s in self.seats.values() if s.id != self.host and (anyone or s.connected)]
        candidates = sorted(others, key=lambda s: (not s.connected, s.joined_ms))
        if not candidates:
            return None
        self.host = candidates[0].id
        return candidates[0]

    def tick(self, now: int) -> dict:
        """What time changes: a host gone too long passes the role on, long-gone seats are freed,
        an empty or very old room closes. Returns {"host": new host seat?, "removed": [...], "close": reason?}."""
        out: dict = {"host": None, "removed": [], "close": None}
        host = self.host_seat
        if host is None or (not host.connected and host.gone_ms is not None and now - host.gone_ms > HOST_GRACE_MS):
            out["host"] = self._next_host()
        for seat in list(self.seats.values()):
            if not seat.connected and seat.gone_ms is not None and now - seat.gone_ms > SEAT_GRACE_MS and seat.id != self.host:
                del self.seats[seat.id]
                out["removed"].append(seat)
        if any(s.connected for s in self.seats.values()):
            self.empty_since = None
        elif self.empty_since is None:
            self.empty_since = now
        if self.empty_since is not None and now - self.empty_since > EMPTY_MS:
            out["close"] = "Der Raum war zu lange leer."
        elif now - self.created_ms > MAX_AGE_MS:
            out["close"] = "Der Raum war 24 Stunden offen."
        return out
