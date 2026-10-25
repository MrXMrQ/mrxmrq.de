"""Attempt limits against password guessing and mass sign-ups.

Counters live in memory only (IP addresses are never written to disk) and are forgotten once
their window has passed. The API therefore runs as a single process.
"""

import math
import threading
import time


class Limiter:
    def __init__(self, max_hits: int, window_seconds: int):
        self.max = max_hits
        self.window = window_seconds
        self._hits: dict[str, list[float]] = {}  # key -> [count, until]
        self._lock = threading.Lock()

    def _sweep(self, now: float) -> None:
        if len(self._hits) > 1000:
            self._hits = {k: v for k, v in self._hits.items() if v[1] > now}

    def blocked(self, key: str) -> int:
        """Seconds until `key` may try again, or 0 if it may now."""
        now = time.monotonic()
        with self._lock:
            entry = self._hits.get(key)
            if not entry or entry[1] <= now or entry[0] < self.max:
                return 0
            return math.ceil(entry[1] - now)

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
