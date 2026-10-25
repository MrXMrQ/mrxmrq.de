"""Ranked matchmaking: who is waiting, who gets paired, and the short confirmation before a game.

Pure logic (the time `now` in ms is passed in); chessroutes.py owns the sockets. One entry per
account. Two players are paired when their rating difference fits both of their search ranges:
±100 at first, 50 wider every 10 seconds of waiting, at most ±1000. Whoever has waited longest is
paired first, with the closest rating in range. A pair then has CONFIRM_MS to accept; whoever
declines or lets it run out leaves the queue, the other one goes back to waiting with their
original place.
"""

import secrets
from dataclasses import dataclass, field
from typing import Any

RANGE_START = 100
RANGE_STEP = 50
RANGE_EVERY_MS = 10_000
RANGE_MAX = 1000
CONFIRM_MS = 15_000


@dataclass
class Entry:
    user_id: int
    name: str
    rating: int
    joined_ms: int
    socket: Any = None
    offer: "Offer | None" = None


@dataclass
class Offer:
    id: str
    a: Entry
    b: Entry
    deadline_ms: int
    accepted: set[int] = field(default_factory=set)

    def entries(self) -> tuple[Entry, Entry]:
        return self.a, self.b

    def opponent(self, entry: Entry) -> Entry:
        return self.b if entry is self.a else self.a


def search_range(entry: Entry, now: int) -> int:
    widened = RANGE_START + RANGE_STEP * (max(0, now - entry.joined_ms) // RANGE_EVERY_MS)
    return min(RANGE_MAX, widened)


class Queue:
    def __init__(self):
        self.entries: dict[int, Entry] = {}
        self.offers: dict[str, Offer] = {}

    def waiting(self) -> list[Entry]:
        return sorted((e for e in self.entries.values() if e.offer is None), key=lambda e: (e.joined_ms, e.user_id))

    def join(self, entry: Entry) -> Entry | None:
        """Adds the account; an entry it already had (another window) is replaced and returned.
        The new one keeps the old place."""
        old = self.leave(entry.user_id)
        if old is not None:
            entry.joined_ms = min(entry.joined_ms, old.joined_ms)
        self.entries[entry.user_id] = entry
        return old

    def leave(self, user_id: int) -> Entry | None:
        """Removes the account (also from a pending offer, whose other side waits again)."""
        entry = self.entries.pop(user_id, None)
        if entry is not None and entry.offer is not None:
            self._cancel(entry.offer)
        return entry

    def _cancel(self, offer: Offer) -> None:
        self.offers.pop(offer.id, None)
        for entry in offer.entries():
            entry.offer = None

    def pair(self, now: int) -> list[Offer]:
        """New offers for players whose ranges overlap."""
        free = self.waiting()
        offers = []
        while free:
            a = free.pop(0)
            fits = [b for b in free if abs(a.rating - b.rating) <= min(search_range(a, now), search_range(b, now))]
            if not fits:
                continue
            b = min(fits, key=lambda e: (abs(a.rating - e.rating), e.joined_ms))
            free.remove(b)
            offer = Offer(secrets.token_hex(8), a, b, now + CONFIRM_MS)
            a.offer = b.offer = offer
            self.offers[offer.id] = offer
            offers.append(offer)
        return offers

    def accept(self, user_id: int) -> Offer | None:
        """Returns the offer once both sides have accepted (it then leaves the queue)."""
        entry = self.entries.get(user_id)
        if entry is None or entry.offer is None:
            return None
        offer = entry.offer
        offer.accepted.add(user_id)
        if len(offer.accepted) < 2:
            return None
        self._cancel(offer)
        for side in offer.entries():
            self.entries.pop(side.user_id, None)
        return offer

    def decline(self, user_id: int) -> Entry | None:
        """The account leaves the queue; returns the opponent of its offer (who waits again)."""
        entry = self.entries.get(user_id)
        if entry is None:
            return None
        opponent = entry.offer.opponent(entry) if entry.offer else None
        self.leave(user_id)
        return opponent

    def expire(self, now: int) -> list[tuple[Offer, list[Entry]]]:
        """Offers that ran out: who didn't accept leaves the queue. Returns (offer, removed)."""
        expired = []
        for offer in [o for o in self.offers.values() if o.deadline_ms <= now]:
            self._cancel(offer)
            removed = [e for e in offer.entries() if e.user_id not in offer.accepted]
            for entry in removed:
                self.entries.pop(entry.user_id, None)
            expired.append((offer, removed))
        return expired
