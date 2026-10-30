"""Attempt limits against password guessing and mass sign-ups.

Counters live in memory only (IP addresses are never written to disk) and are forgotten once
their window has passed: `sweep_all()` runs every minute (main.py), the Datenschutzerklärung
promises it. The API therefore runs as a single process.
"""

import math
import threading
import time


_limiters: list["Limiter"] = []


class Limiter:
    def __init__(self, max_hits: int, window_seconds: int):
        self.max = max_hits
        self.window = window_seconds
        self._hits: dict[str, list[float]] = {}  # key -> [count, until]
        self._lock = threading.Lock()
        _limiters.append(self)

    def _sweep(self, now: float) -> None:
        if len(self._hits) > 1000:
            self._hits = {k: v for k, v in self._hits.items() if v[1] > now}

    def sweep(self) -> None:
        """Forgets every counter whose window has passed."""
        now = time.monotonic()
        with self._lock:
            self._hits = {k: v for k, v in self._hits.items() if v[1] > now}

    def blocked(self, key: str) -> int:
        """Seconds until `key` may try again, or 0 if it may now."""
        now = time.monotonic()
        with self._lock:
            entry = self._hits.get(key)
            if not entry or entry[1] <= now or entry[0] < self.max:
                return 0
            return math.ceil(entry[1] - now)

    def count(self, key: str) -> int:
        """Hits of `key` in its running window."""
        now = time.monotonic()
        with self._lock:
            entry = self._hits.get(key)
            return int(entry[0]) if entry and entry[1] > now else 0

    def hit(self, key: str) -> None:
        now = time.monotonic()
        with self._lock:
            self._sweep(now)
            entry = self._hits.get(key)
            if not entry or entry[1] <= now:
                entry = self._hits[key] = [0, now + self.window]
            entry[0] += 1

    def reset(self, key: str) -> None:
        with self._lock:
            self._hits.pop(key, None)


def sweep_all() -> None:
    for limiter in _limiters:
        limiter.sweep()
