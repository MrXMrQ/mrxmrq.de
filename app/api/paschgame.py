"""One Pixel-Pasch game while it is played: seats in turn order, the dice, the score sheets, forfeits
and the Stechen of a tied tournament game (see docs/games.md#pixel-pasch). Pure logic: the time
(`now`, ms) is passed in, paschroutes.py sends the views and paschdb.py stores the game.

Rules:
- The turn order is drawn by lot at the start. On a turn the player rolls up to three times,
  holding any dice in between (the first roll throws all five), then enters the dice into one
  free box of their sheet, with 0 points if nothing fits. After 13 turns each the sheet is full.
- Every roll and every entry names the `version` of the game it was made on: a repeated or
  outdated submission is refused instead of rolling or scoring twice. Only the seat to move may
  roll, hold or score; the server rolls the dice and computes all points. Within a turn the next
  roll comes ROLL_GAP_MS after the last at the earliest (the browser shows the dice tumbling for
  a moment): clicking or scripting faster doesn't use up the rolls unseen.
- A player who leaves (or whom the host removes) is out: their sheet stays as it is and they
  rank behind everyone who stayed. A player to move who is disconnected for more than GRACE_MS
  while another player is connected is out too ("abandoned"); in a tournament a turn may last
  at most TURN_MS, in other games CASUAL_TURN_MS while someone else is connected ("timeout"). If
  only one player is left of several, the game ends at once.
- Places: by total, equal totals share a place. A tournament game (two players) needs a winner:
  after equal totals both roll all five dice once in a Stechen, the higher sum wins; another tie
  starts another round.
"""

import random
from dataclasses import dataclass, field
from typing import Any

from errors import ApiError
from paschrules import BOXES, bonus_earned, is_five_kind, options, totals

MAX_PLAYERS = 4
ROLLS = 3
ROLL_GAP_MS = 350  # a little less than the browser's roll animation (420 ms), so no fair click is refused
GRACE_MS = 90_000
TURN_MS = 120_000  # tournament games
CASUAL_TURN_MS = 5 * 60_000  # games with friends: only so nobody can hold them up for ever
IDLE_MS = 24 * 3600 * 1000
OUT_REASONS = ("left", "removed", "abandoned", "timeout")


@dataclass
class Player:
    """A seat: an account (user_id) or a guest (name only), with its sheet and connection."""

    user_id: int | None
    name: str
    token_hash: str | None = None
    sheet: dict[str, int] = field(default_factory=dict)
    # Pixel-Pasch bonuses (50 each) and five of a kinds rolled and entered anywhere
    bonuses: int = 0
    five_kinds: int = 0
    # why the player is out of the game (OUT_REASONS), None while playing
    out: str | None = None
    out_ms: int | None = None
    place: int | None = None
    socket: Any = None
    # since when this seat is disconnected (None while connected)
    gone_ms: int | None = None
    # in the lobby before the start: ready to play (the host starts when every guest is)
    ready: bool = False

    @property
    def connected(self) -> bool:
        return self.socket is not None

    @property
    def guest(self) -> bool:
        return self.user_id is None

    @property
    def playing(self) -> bool:
        return self.out is None

    @property
    def done(self) -> bool:
        return len(self.sheet) == len(BOXES)

    @property
    def total(self) -> int:
        return totals(self.sheet, self.bonuses)["total"]


@dataclass
class Game:
    id: str
    mode: str  # casual, tournament
    players: list[Player]
    created_ms: int
    # seat of the lobby's host (casual games; may remove players), None in tournaments
    host: int | None = 0
    turn: int = 0
    dice: list[int] = field(default_factory=lambda: [0] * 5)  # 0: not rolled yet this turn
    held: list[bool] = field(default_factory=lambda: [False] * 5)
    rolls: int = 0
    version: int = 0
    # when the last roll of this turn was made (not stored: after a restart the gap has passed anyway)
    rolled_ms: int = 0
    # when the seat to move began its turn (or reconnected after a restart)
    turn_ms: int = 0
    status: str = "active"  # active, finished, aborted
    phase: str = "play"  # play, tiebreak
    # rounds of the Stechen: per seat the five dice thrown, None until thrown
    tiebreak: list[list[list[int] | None]] = field(default_factory=list)
    reason: str | None = None
    finished_ms: int | None = None
    # the last thing that happened, for the others' screens: {"seat", "box", "points", "bonus"} or a forfeit
    last: dict | None = None
    tournament: str | None = None
    slot: str | None = None
    # tournament entrants watching (read only)
    watchers: set = field(default_factory=set)
    stored: bool = False
    # the lobby of the next round that the host opened after the end (casual)
    rematch: str | None = None
    # coins every seat put in at the start (gamify.take_stakes); the winner takes the pot.
    # gamify.CUSTOM: each their own `pledges` (per seat); `pot`: all of them, as booked
    stake: int = 0
    pledges: list[int] = field(default_factory=list)
    pot: int = 0
    rng: random.Random = field(default_factory=random.SystemRandom, repr=False)

    def __post_init__(self):
        if not 1 <= len(self.players) <= MAX_PLAYERS:
            raise ValueError("1 to 4 players")
        if not self.turn_ms:
            self.turn_ms = self.created_ms

    # ---------- state ----------

    def seat_of(self, player: Player | None) -> int | None:
        return next((i for i, p in enumerate(self.players) if p is player), None)

    @property
    def mover(self) -> Player:
        return self.players[self.turn]

    def _playing(self) -> list[Player]:
        return [p for p in self.players if p.playing]

    def _check(self, seat: int | None, version: Any, phase: str) -> Player:
        """The seat to move, making a fresh move in this phase; ApiError otherwise."""
        if self.status != "active":
            raise ApiError(409, "Das Spiel ist vorbei.")
        if seat is None:
            raise ApiError(403, "Du schaust nur zu.")
        player = self.players[seat]
        if not player.playing:
            raise ApiError(409, "Du bist nicht mehr im Spiel.")
        if type(version) is not int or version != self.version:
            raise ApiError(409, "Das Spiel hat sich inzwischen geändert.")
        if self.phase != phase:
            raise ApiError(409, "Das geht gerade nicht.")
        if seat != self.turn:
            raise ApiError(409, f"{self.mover.name} ist am Zug.")
        return player

    # ---------- a turn ----------

    def roll(self, seat: int | None, held: Any, version: Any, now: int) -> None:
        """Rolls the dice that are not held (the first roll of a turn throws all five)."""
        self._check(seat, version, "play")
        if self.rolls >= ROLLS:
            raise ApiError(409, "Du hast schon dreimal gewürfelt. Trag jetzt ein Feld ein.")
        if self.rolls and now - self.rolled_ms < ROLL_GAP_MS:
            raise ApiError(409, "Nicht so schnell: die Würfel rollen noch.")
        if self.rolls == 0:
            held = [False] * 5
        else:
            held = self._held(held)
            if all(held):
                raise ApiError(409, "Alle Würfel sind gehalten. Lass mindestens einen los oder trag ein Feld ein.")
        self.held = held
        self.dice = [d if keep else self.rng.randint(1, 6) for d, keep in zip(self.dice, held)]
        self.rolls += 1
        self.rolled_ms = now
        self.version += 1

    def hold(self, seat: int | None, held: Any) -> None:
        """Which dice stay for the next roll (shown to everyone; the roll itself names them again)."""
        if self.status != "active" or seat is None or seat != self.turn or self.phase != "play":
            raise ApiError(409, "Das geht gerade nicht.")
        if not 1 <= self.rolls < ROLLS:
            raise ApiError(409, "Halten geht zwischen zwei Würfen.")
        self.held = self._held(held)

    @staticmethod
    def _held(held: Any) -> list[bool]:
        if not isinstance(held, list) or len(held) != 5 or not all(type(h) is bool for h in held):
            raise ApiError(400, "Ungültige Auswahl der Würfel.")
        return held

    def score(self, seat: int | None, box: Any, version: Any, now: int) -> int:
        """Enters the dice into a box; returns its points. Then it is the next player's turn."""
        player = self._check(seat, version, "play")
        if self.rolls == 0:
            raise ApiError(409, "Erst würfeln.")
        allowed = options(player.sheet, self.dice)
        if box not in allowed:
            if box in player.sheet:
                raise ApiError(409, "Dieses Feld ist schon belegt.")
            if box in BOXES:
                raise ApiError(409, "Ein weiterer Pixel-Pasch muss nach der Joker-Regel eingetragen werden.")
            raise ApiError(400, "Dieses Feld gibt es nicht.")
        bonus = bonus_earned(player.sheet, self.dice)
        player.sheet[box] = allowed[box]
        player.bonuses += int(bonus)
        player.five_kinds += int(is_five_kind(self.dice))
        self.last = {"seat": seat, "box": box, "points": allowed[box], "bonus": bonus, "dice": list(self.dice)}
        self.version += 1
        self._next(now)
        return allowed[box]

    def _next(self, now: int) -> None:
        """The next seat in turn order that still plays and has free boxes; the end if there is none."""
        self.dice, self.held, self.rolls, self.turn_ms = [0] * 5, [False] * 5, 0, now
        n = len(self.players)
        for step in range(1, n + 1):
            seat = (self.turn + step) % n
            player = self.players[seat]
            if player.playing and not player.done:
                self.turn = seat
                return
        self._end_of_sheets(now)

    def _end_of_sheets(self, now: int) -> None:
        playing = self._playing()
        if self.mode == "tournament" and len(playing) == 2 and playing[0].total == playing[1].total:
            self.phase = "tiebreak"
            self.tiebreak = [[None] * len(self.players)]
            self.turn = self.seat_of(playing[0])
            self.turn_ms = now
            return
        self.finish("complete", now)

    # ---------- Stechen ----------

    def tiebreak_roll(self, seat: int | None, version: Any, now: int) -> None:
        """One throw of all five dice in the Stechen; the higher sum of a round wins."""
        self._check(seat, version, "tiebreak")
        throw = [self.rng.randint(1, 6) for _ in range(5)]
        current = self.tiebreak[-1]
        current[seat] = throw
        self.dice, self.held = throw, [False] * 5
        self.last = {"seat": seat, "tiebreak": sum(throw), "dice": list(throw)}
        self.version += 1
        self.turn_ms = now
        playing = [self.seat_of(p) for p in self._playing()]
        waiting = [s for s in playing if current[s] is None]
        if waiting:
            self.turn = waiting[0]
            return
        sums = {s: sum(current[s]) for s in playing}
        if len(set(sums.values())) == len(sums):
            self.finish("complete", now)
            return
        self.tiebreak.append([None] * len(self.players))
        self.turn = playing[0]

    # ---------- leaving ----------

    def forfeit(self, seat: int, reason: str, now: int) -> None:
        """The seat is out (left, removed, abandoned, timeout); the game goes on without it, or ends
        if only one player is left (a solo game is aborted)."""
        if self.status != "active":
            raise ApiError(409, "Das Spiel ist vorbei.")
        player = self.players[seat]
        if not player.playing:
            raise ApiError(409, "Du bist nicht mehr im Spiel.")
        player.out, player.out_ms = reason, now
        self.last = {"seat": seat, "out": reason}
        self.version += 1
        playing = self._playing()
        if len(self.players) == 1:
            self.finish(None, now)
        elif len(playing) <= 1:
            self.finish("forfeit", now)
        elif seat == self.turn:
            if self.phase == "tiebreak":  # cannot happen with two players, kept for safety
                self.finish("forfeit", now)
            else:
                self._next(now)

    def remove(self, by: int | None, seat: Any, now: int) -> None:
        """The host of a casual game takes a player out (someone who went away)."""
        if self.mode != "casual" or by is None or by != self.host or not self.players[by].playing:
            raise ApiError(403, "Das darf nur der Host.")
        if type(seat) is not int or not 0 <= seat < len(self.players) or seat == by:
            raise ApiError(404, "Diesen Spieler gibt es nicht.")
        self.forfeit(seat, "removed", now)

    # ---------- the end ----------

    def finish(self, reason: str | None, now: int) -> None:
        """Ends the game and gives the places; reason None means aborted (no result at all)."""
        self.status = "finished" if reason else "aborted"
        self.reason = reason or "aborted"
        self.finished_ms = now
        if not reason:
            return
        stayed = [p for p in self.players if p.playing]
        out = [p for p in self.players if not p.playing]
        decided = self._tiebreak_order(stayed)
        for group, start in ((stayed, 1), (out, len(stayed) + 1)):
            for p in group:
                if decided and p in decided:
                    p.place = start + decided.index(p)
                else:
                    p.place = start + sum(1 for q in group if q.total > p.total)

    def _tiebreak_order(self, stayed: list[Player]) -> list[Player] | None:
        """Winner first after a Stechen (the last round decides)."""
        if self.phase != "tiebreak" or not self.tiebreak:
            return None
        last = self.tiebreak[-1]
        if any(last[self.seat_of(p)] is None for p in stayed):
            return None
        return sorted(stayed, key=lambda p: -sum(last[self.seat_of(p)]))

    def winner(self) -> int | None:
        """The seat on place 1 if exactly one player has it."""
        first = [i for i, p in enumerate(self.players) if p.place == 1]
        return first[0] if len(first) == 1 else None

    # ---------- time ----------

    @property
    def _turn_limit(self) -> int:
        return TURN_MS if self.mode == "tournament" else CASUAL_TURN_MS

    def tick(self, now: int) -> bool:
        """Applies the time rules; True if that changed the game (a forfeit, or the end)."""
        if self.status != "active":
            return False
        mover = self.mover
        others = any(p.connected for p in self.players if p.playing and p is not mover)
        if (self.mode == "tournament" or others) and now - self.turn_ms > self._turn_limit:
            self.forfeit(self.turn, "timeout", now)
            return True
        if mover.gone_ms is not None and others and now - max(mover.gone_ms, self.turn_ms) > GRACE_MS:
            self.forfeit(self.turn, "abandoned", now)
            return True
        playing = self._playing()
        if all(p.gone_ms is not None for p in playing):
            if now - max(self.turn_ms, *(p.gone_ms for p in playing)) > IDLE_MS:
                self.finish(None, now)
                return True
        return False

    # ---------- what a seat sees ----------

    def view(self, seat: int | None, now: int) -> dict:
        """The game as `seat` sees it (None: a watcher). Nothing here is secret: the dice are rolled
        on the server and every sheet is public, so everyone gets the same view."""
        active = self.status == "active"
        mover = self.mover
        others = any(p.connected for p in self.players if p.playing and p is not mover)
        grace = None
        if active and mover.gone_ms is not None and others:
            grace = max(0, GRACE_MS - (now - max(mover.gone_ms, self.turn_ms)))
        allowed = options(mover.sheet, self.dice) if active and self.phase == "play" and self.rolls else None
        return {
            "id": self.id,
            "mode": self.mode,
            "stake": self.stake,
            "pot": self.pot,
            "status": self.status,
            "phase": self.phase,
            "reason": self.reason,
            "you": seat,
            "host": self.host,
            "turn": self.turn if active else None,
            "version": self.version,
            "round": min(len(mover.sheet) + 1, len(BOXES)),
            "dice": self.dice,
            "held": self.held,
            "rolls": self.rolls,
            "rollsLeft": ROLLS - self.rolls if active and self.phase == "play" else 0,
            "options": allowed,
            "players": [
                {
                    "seat": i, "name": p.name, "guest": p.guest, "connected": p.connected, "out": p.out,
                    "sheet": p.sheet, "bonuses": p.bonuses, "fiveKinds": p.five_kinds, "filled": len(p.sheet),
                    "place": p.place, **totals(p.sheet, p.bonuses),
                }
                for i, p in enumerate(self.players)
            ],
            "turnLeft": max(0, self._turn_limit - (now - self.turn_ms)) if active else None,
            "grace": grace,
            "tiebreak": self.tiebreak if self.phase == "tiebreak" else None,
            "last": self.last,
            "tournament": self.tournament,
            "slot": self.slot,
            "rematch": self.rematch,
        }

    # ---------- storage ----------

    def state(self) -> dict:
        """What paschdb.py stores besides the seats' identities (names and tokens are columns)."""
        return {
            "turn": self.turn, "dice": self.dice, "held": self.held, "rolls": self.rolls, "version": self.version,
            "phase": self.phase, "tiebreak": self.tiebreak, "last": self.last, "host": self.host,
            "players": [
                {"sheet": p.sheet, "bonuses": p.bonuses, "fiveKinds": p.five_kinds, "out": p.out, "outMs": p.out_ms, "place": p.place}
                for p in self.players
            ],
        }

    def load(self, state: dict) -> None:
        for key in ("turn", "dice", "held", "rolls", "version", "phase", "tiebreak", "last", "host"):
            setattr(self, key, state[key])
        for p, saved in zip(self.players, state["players"]):
            p.sheet, p.bonuses, p.five_kinds = dict(saved["sheet"]), saved["bonuses"], saved["fiveKinds"]
            p.out, p.out_ms, p.place = saved["out"], saved["outMs"], saved["place"]
