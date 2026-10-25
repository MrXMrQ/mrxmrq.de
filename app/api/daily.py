"""The one clock and calendar of the games.

A day runs from midnight to midnight in Europe/Berlin (like the Minecraft logs); every daily puzzle,
leaderboard and streak uses `today()`. Daily puzzles are drawn with `rng(key)`: seeded with an HMAC
of the pepper, so they are the same for everyone but nobody can compute tomorrow's in advance.
"""

import hashlib
import hmac
import os
import random
import time
from datetime import date, datetime, timedelta, timezone
from zoneinfo import ZoneInfo

import security

TZ = ZoneInfo(os.environ.get("GAMES_TIMEZONE", "Europe/Berlin"))

# tests move the clock by setting this (milliseconds)
offset_ms = 0


def now_ms() -> int:
    return time.time_ns() // 1_000_000 + offset_ms


def day_of(ms: int) -> str:
    """The game day (YYYY-MM-DD) a moment belongs to."""
    return datetime.fromtimestamp(ms / 1000, TZ).date().isoformat()


def today() -> str:
    return day_of(now_ms())


def shift(day: str, days: int) -> str:
    return (date.fromisoformat(day) + timedelta(days=days)).isoformat()


def start_ms(day: str) -> int:
    """Midnight at the start of `day`, in milliseconds since the epoch."""
    local = datetime.combine(date.fromisoformat(day), datetime.min.time(), TZ)
    return int(local.astimezone(timezone.utc).timestamp() * 1000)


def weekday(day: str) -> int:
    """0 = Monday … 6 = Sunday."""
    return date.fromisoformat(day).weekday()


def number(day: str, first: str) -> int:
    """Running number of a daily puzzle: 1 on `first`."""
    return (date.fromisoformat(day) - date.fromisoformat(first)).days + 1


def secret(key: str) -> bytes:
    return hmac.new(security.pepper(), f"games:{key}".encode(), hashlib.sha256).digest()


def rng(key: str) -> random.Random:
    """Random numbers for one puzzle: the same for the same key, unguessable without the pepper."""
    return random.Random(int.from_bytes(secret(key), "big"))
