"""One chess game while it is played: the two seats, the clocks, draw offers and the rules for
aborts and forfeits (see docs/games.md#schach). Pure logic: the time (`now`, ms) is passed in,
chessroutes.py sends the views and chessdb.py stores the game.

Rules:
- Each side must make its first move within FIRST_MOVE_MS of its turn. Otherwise a casual or
  ranked game is aborted (no result, no rating change), a tournament game is lost ("noshow").
- The clocks run once both sides have moved (Fischer increment after every later move). A side
  whose time is up loses, or draws when the opponent cannot mate with what is left.
- Before both sides have moved, casual and ranked games can be aborted by either player.
- Once both have moved, a player who is disconnected for more than GRACE_MS while the opponent is
  connected loses ("abandoned"). If both are gone, the clock decides; an untimed casual game
  with both players gone for IDLE_MS is aborted.
- A draw offer stands until the opponent answers or moves; whoever was turned down may offer
  again after their next move.
"""

from dataclasses import dataclass, field
from typing import Any

from chessrules import COLORS, DRAW, WIN, Position, other
from errors import ApiError

FIRST_MOVE_MS = {"casual": 60_000, "ranked": 60_000, "tournament": 120_000}
GRACE_MS = 60_000
IDLE_MS = 24 * 3600 * 1000


@dataclass
class Side:
    """A seat: an account (user_id) or a guest (name only), with its connection."""

    user_id: int | None
    name: str
    token_hash: str | None = None
    rating: int | None = None
    delta: int | None = None
    socket: Any = None
    # since when this side is disconnected (None while connected)
    gone_ms: int | None = None
    rematch: bool = False

    @property
    def connected(self) -> bool:
        return self.socket is not None

    @property
    def guest(self) -> bool:
        return self.user_id is None

    def public(self) -> dict:
        return {"name": self.name, "guest": self.guest, "rating": self.rating, "delta": self.delta, "connected": self.connected}


@dataclass
class Match:
    id: str
    mode: str  # casual, ranked, tournament
    rated: bool
    white: Side
    black: Side
    # starting time per side in ms (None: no clock; Armageddon gives Black less) and increment
    base_ms: dict[str, int] | None
    inc_ms: int
    created_ms: int
    position: Position = field(default_factory=Position)
    clock: dict[str, int] = field(default_factory=dict)
    # when the side to move began its turn: clock and first-move window count from here
    turn_ms: int = 0
    status: str = "active"  # active, finished, aborted
    result: str | None = None
    reason: str | None = None
    finished_ms: int | None = None
    draw_offer: str | None = None
    no_offer: set[str] = field(default_factory=set)
    tournament: str | None = None
    slot: str | None = None
    armageddon: bool = False
    # tournament participants watching (read only)
    watchers: set = field(default_factory=set)
    # set once the result is stored (rating changes are in the sides)
    stored: bool = False
    # the casual rematch both sides agreed on
    rematch_id: str | None = None
    # coins every seat put in at the start (gamify.take_stakes); the winner takes the pot.
    # gamify.CUSTOM: each their own `pledges` (per seat); `pot`: all of them, as booked
    stake: int = 0
    pledges: list[int] = field(default_factory=list)
    pot: int = 0

    def __post_init__(self):
        if self.base_ms and not self.clock:
            self.clock = dict(self.base_ms)
        if not self.turn_ms:
            self.turn_ms = self.created_ms

    # ---------- state ----------

    def side(self, color: str) -> Side:
        return self.white if color == "white" else self.black

    def color_of(self, side: Side) -> str | None:
        return "white" if side is self.white else "black" if side is self.black else None

    @property
    def timed(self) -> bool:
        return self.base_ms is not None

    @property
    def running(self) -> bool:
        """The clock of the side to move is running."""
        return self.timed and self.status == "active" and self.position.ply >= 2

    def left(self, color: str, now: int) -> int | None:
        """Time left on a clock in ms (None without clocks)."""
        if not self.timed:
            return None
        ms = self.clock[color]
        if self.running and color == self.position.turn:
            ms -= now - self.turn_ms
        return max(0, ms)

    def _first_move_window(self) -> int | None:
        """ms the side to move has for its first move, or None when no window applies."""
        if self.status != "active" or self.position.ply >= 2:
            return None
        if self.mode == "casual" and not self.timed:
            return None
        return FIRST_MOVE_MS[self.mode]

    def _active(self) -> None:
        if self.status != "active":
            raise ApiError(409, "Die Partie ist vorbei.")

    # ---------- actions ----------

    def move(self, color: str, uci: str, ply: int, now: int) -> str:
        """Plays a move of `color`; `ply` is the number of moves the sender has seen, so a repeated
        or outdated submission is refused instead of being played twice."""
        self._active()
        if ply != self.position.ply:
            raise ApiError(409, "Die Stellung hat sich inzwischen geändert.")
        if color != self.position.turn:
            raise ApiError(409, "Du bist nicht am Zug.")
        was_running = self.running
        san = self.position.push(uci)
        if was_running:
            self.clock[color] += self.inc_ms - (now - self.turn_ms)
        self.turn_ms = now
        self.draw_offer = None
        self.no_offer.discard(color)
        if outcome := self.position.outcome():
            self.finish(*outcome, now)
        return san

    def resign(self, color: str, now: int) -> None:
        self._active()
        self.finish(WIN[other(color)], "resign", now)

    def abort(self, color: str, now: int) -> None:
        self._active()
        if self.mode == "tournament":
            raise ApiError(409, "Turnierpartien kann man nicht abbrechen.")
        if self.position.ply >= 2:
            raise ApiError(409, "Abbrechen geht nur, bevor beide gezogen haben.")
        self.finish(None, "aborted", now)

    def offer_draw(self, color: str, now: int) -> None:
        self._active()
        if self.position.ply < 2:
            raise ApiError(409, "Remis geht erst, wenn beide gezogen haben.")
        if self.draw_offer == other(color):
            self.finish(DRAW, "agreement", now)
        elif self.draw_offer == color:
            raise ApiError(409, "Dein Remisangebot steht schon.")
        elif color in self.no_offer:
            raise ApiError(409, "Ein neues Remisangebot geht erst nach deinem nächsten Zug.")
        else:
            self.draw_offer = color

    def answer_draw(self, color: str, accept: bool, now: int) -> None:
        self._active()
        if self.draw_offer != other(color):
            raise ApiError(409, "Es gibt kein Remisangebot.")
        if accept:
            self.finish(DRAW, "agreement", now)
        else:
            self.draw_offer = None
            self.no_offer.add(other(color))

    def finish(self, result: str | None, reason: str, now: int) -> None:
        """Ends the game; result None means aborted (no result at all)."""
        if self.timed:
            self.clock = {c: self.left(c, now) for c in COLORS}
        self.status = "finished" if result else "aborted"
        self.result, self.reason, self.finished_ms = result, reason, now
        self.draw_offer = None

    # ---------- time ----------

    def tick(self, now: int) -> bool:
        """Applies the time rules; True if that ended the game."""
        if self.status != "active":
            return False
        turn = self.position.turn
        if self.running and self.left(turn, now) <= 0:
            self.finish(*self.position.timeout(turn), now)
            return True
        window = self._first_move_window()
        if window is not None and now - self.turn_ms > window:
            if self.mode == "tournament":
                self.finish(WIN[other(turn)], "noshow", now)
            else:
                self.finish(None, "first-move", now)
            return True
        if self.position.ply >= 2:
            for color in COLORS:
                side, opponent = self.side(color), self.side(other(color))
                if side.gone_ms is not None and opponent.connected and now - side.gone_ms > GRACE_MS:
                    self.finish(WIN[other(color)], "abandoned", now)
                    return True
        if not self.timed and self.white.gone_ms is not None and self.black.gone_ms is not None:
            if now - max(self.turn_ms, self.white.gone_ms, self.black.gone_ms) > IDLE_MS:
                self.finish(None, "idle", now)
                return True
        return False

    def next_deadline(self, now: int) -> int | None:
        """The next moment tick() could end the game (for timers); None if nothing is pending."""
        if self.status != "active":
            return None
        moments = []
        turn = self.position.turn
        if self.running:
            moments.append(now + self.left(turn, now))
        window = self._first_move_window()
        if window is not None:
            moments.append(self.turn_ms + window + 1)
        if self.position.ply >= 2:
            for color in COLORS:
                side, opponent = self.side(color), self.side(other(color))
                if side.gone_ms is not None and opponent.connected:
                    moments.append(side.gone_ms + GRACE_MS + 1)
        return min(moments) if moments else None

    # ---------- what a seat sees ----------

    def view(self, color: str | None, now: int) -> dict:
        """The game as `color` sees it (None: a watcher). Legal moves only for the side to move."""
        position = self.position
        active = self.status == "active"
        window = self._first_move_window()
        grace = None
        if active and color and position.ply >= 2:
            opponent = self.side(other(color))
            if opponent.gone_ms is not None and self.side(color).connected:
                grace = max(0, GRACE_MS - (now - opponent.gone_ms))
        return {
            "id": self.id,
            "mode": self.mode,
            "stake": self.stake,
            "pot": self.pot,
            "rated": self.rated,
            "status": self.status,
            "result": self.result,
            "reason": self.reason,
            "you": color,
            "white": {**self.white.public(), "clock": self.left("white", now)},
            "black": {**self.black.public(), "clock": self.left("black", now)},
            "timeControl": {"base": self.base_ms, "inc": self.inc_ms} if self.timed else None,
            "running": position.turn if self.running else None,
            "firstMove": max(0, window - (now - self.turn_ms)) if window is not None else None,
            "position": position.view(legal=active and color == position.turn),
            "drawOffer": self.draw_offer,
            "canOffer": active and color is not None and position.ply >= 2 and color not in self.no_offer and self.draw_offer is None,
            "canAbort": active and self.mode != "tournament" and position.ply < 2,
            "opponentGrace": grace,
            "rematch": {**{c: self.side(c).rematch for c in COLORS}, "game": self.rematch_id} if self.mode == "casual" and not active else None,
            "tournament": self.tournament,
            "armageddon": self.armageddon,
        }
