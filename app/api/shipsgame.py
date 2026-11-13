"""One Pixel-Ships game while it is played: two seats with their fleets, the shots, the commanders'
abilities and energy, forfeits and the views (see docs/games.md#pixel-ships). Pure logic: the time
(`now`, ms) is passed in, shipsroutes.py sends the views and shipsdb.py stores the game.

Rules (shipsrules.py has the fleet and the abilities):
- Who begins is drawn by lot at the start. An action is a shot at a cell of the opponent's sea
  that wasn't shot yet, or (mode tactics) one ability of the own commander that the energy pays
  for. An action that hits a ship keeps the turn: the same seat acts again (in both modes, also
  after an ability that hit and after a sunk ship). A miss or a scan ends the turn.
- Every action names the `version` of the game it was made on: a repeated or outdated one is
  refused instead of shooting twice, so every action is counted once. Only the seat to move may
  act; energy is only ever earned here, with the action itself (+1 per action, hit or miss, at
  most ENERGY_MAX): a turn of two hits and a miss earns 3, ending the turn earns nothing.
- A ship sinks once all its cells are hit; then the attacker sees the whole ship. Whoever sinks
  the last ship wins at once, also in the middle of an ability's cells.
- A player who leaves is out and loses. The player to move who is disconnected for more than
  GRACE_MS while the opponent is connected is out too ("abandoned"), and so is one who is
  connected but does nothing for TURN_MS while the opponent waits ("timeout"): a lost game
  can't be held up by leaving the tab open. If both are gone for IDLE_MS the game is aborted
  (no result).

What a seat sees (view): its own fleet with the opponent's shots and the cells the opponent
scanned; of the opponent's sea only its own shots, the ships it sank and what its scans showed.
The opponent's fleet is revealed only when the game is over.
"""

from dataclasses import dataclass, field
from typing import Any

from errors import ApiError
from shipsrules import (
    ABILITIES, CELLS, CHARACTERS, ENERGY_ACTION, ENERGY_MAX, FLEET, SIZE, chart, cells_of, rays,
)

GRACE_MS = 90_000
TURN_MS = 5 * 60_000  # per action: a hit starts it anew
IDLE_MS = 24 * 3600 * 1000
OUT_REASONS = ("left", "abandoned", "timeout")
LOG_MAX = 12


@dataclass
class Player:
    """A seat: an account (user_id) or a guest (name only), with fleet, commander and connection."""

    user_id: int | None
    name: str
    token_hash: str | None = None
    character: str | None = None  # tactics only
    fleet: list[list[int]] = field(default_factory=list)  # the cells of each ship of FLEET
    energy: int = 0
    # cells of the opponent's sea this seat shot at: cell -> hit
    shots: dict[int, bool] = field(default_factory=dict)
    # what this seat's scans showed: cell -> a ship segment lies there
    seen: dict[int, bool] = field(default_factory=dict)
    chart: dict | None = None
    # abilities used: id -> how often
    used: dict[str, int] = field(default_factory=dict)
    out: str | None = None
    out_ms: int | None = None
    place: int | None = None
    socket: Any = None
    gone_ms: int | None = None
    # in the lobby: fleet and commander confirmed (the guest), see shipsroutes.py
    ready: bool = False

    @property
    def connected(self) -> bool:
        return self.socket is not None

    @property
    def guest(self) -> bool:
        return self.user_id is None

    @property
    def hits(self) -> int:
        return sum(self.shots.values())

    @property
    def abilities(self) -> int:
        return sum(self.used.values())

    def ships(self) -> set[int]:
        return {c for cells in self.fleet for c in cells}


@dataclass
class Game:
    id: str
    mode: str  # classic, tactics
    players: list[Player]
    created_ms: int
    host: int = 0  # seat of the lobby's host
    turn: int = 0
    version: int = 0
    turns: int = 0  # actions played (both seats together); log events count with it
    turn_ms: int = 0
    status: str = "active"  # active, finished, aborted
    reason: str | None = None
    finished_ms: int | None = None
    # the latest actions, newest last (the same for both seats: nothing in them is secret to either)
    log: list[dict] = field(default_factory=list)
    stored: bool = False
    rematch: str | None = None
    # coins every seat put in at the start (gamify.take_stakes); the winner takes the pot.
    # gamify.CUSTOM: each their own `pledges` (per seat); `pot`: all of them, as booked
    stake: int = 0
    pledges: list[int] = field(default_factory=list)
    pot: int = 0

    def __post_init__(self):
        if len(self.players) != 2:
            raise ValueError("2 players")
        if not self.turn_ms:
            self.turn_ms = self.created_ms

    # ---------- state ----------

    def seat_of(self, player: Player | None) -> int | None:
        return next((i for i, p in enumerate(self.players) if p is player), None)

    @property
    def mover(self) -> Player:
        return self.players[self.turn]

    def _check(self, seat: int | None, version: Any) -> tuple[Player, Player]:
        """The seat to move and its opponent, for a fresh action; ApiError otherwise."""
        if self.status != "active":
            raise ApiError(409, "Das Spiel ist vorbei.")
        if seat is None:
            raise ApiError(403, "Du spielst hier nicht mit.")
        if type(version) is not int or version != self.version:
            raise ApiError(409, "Das Spiel hat sich inzwischen geändert.")
        if seat != self.turn:
            raise ApiError(409, f"{self.mover.name} ist am Zug.")
        return self.players[seat], self.players[1 - seat]

    @staticmethod
    def sunk(fleet: list[list[int]], shots: dict[int, bool]) -> list[int]:
        """The indexes of the ships of `fleet` whose cells are all hit."""
        return [i for i, cells in enumerate(fleet) if all(shots.get(c) for c in cells)]

    # ---------- actions ----------

    def fire(self, seat: int | None, cell: Any, version: Any, now: int) -> dict:
        """One shot at a cell of the opponent's sea."""
        me, them = self._check(seat, version)
        if type(cell) is not int or not 0 <= cell < CELLS:
            raise ApiError(400, "Dieses Feld gibt es nicht.")
        if cell in me.shots:
            raise ApiError(409, "Auf dieses Feld hast du schon geschossen.")
        event = {"seat": seat, "kind": "shot", "cells": [cell]}
        self._shoot(me, them, [cell], event)
        return self._done(me, event, now)

    def use(self, seat: int | None, ability_id: Any, target: Any, version: Any, now: int) -> dict:
        """One ability of the own commander (mode tactics) instead of a shot."""
        me, them = self._check(seat, version)
        if self.mode != "tactics":
            raise ApiError(409, "Im klassischen Modus gibt es keine Fähigkeiten.")
        ability = ABILITIES.get(ability_id) if isinstance(ability_id, str) else None
        if ability is None or ability.id not in CHARACTERS.get(me.character or "", ()):
            raise ApiError(400, "Diese Fähigkeit hat dein Kommandant nicht.")
        if ability.once and me.used.get(ability.id):
            raise ApiError(409, "Die Lagekarte gibt es nur einmal pro Spiel.")
        if me.energy < ability.cost:
            raise ApiError(409, f"Dafür brauchst du {ability.cost} Energie.")
        cells = cells_of(ability, target)
        event: dict = {"seat": seat, "kind": "ability", "ability": ability.id, "cells": cells}
        if ability.attack:
            fresh = [c for c in cells if c not in me.shots]
            if ability.target == "pair" and len(fresh) < 2:
                raise ApiError(409, "Auf eines der Felder hast du schon geschossen.")
            if not fresh:
                raise ApiError(409, "Hier hast du schon überall geschossen.")
            me.energy -= ability.cost
            me.used[ability.id] = me.used.get(ability.id, 0) + 1
            self._shoot(me, them, fresh, event)
        else:
            known = me.shots.keys() | me.seen.keys()
            if ability.effect != "chart" and all(c in known for c in cells):
                raise ApiError(409, "Über diese Felder weißt du schon alles.")
            me.energy -= ability.cost
            me.used[ability.id] = me.used.get(ability.id, 0) + 1
            self._scan(me, them, ability, target, cells, event)
        return self._done(me, event, now)

    def _shoot(self, me: Player, them: Player, cells: list[int], event: dict) -> None:
        ships = them.ships()
        before = set(self.sunk(them.fleet, me.shots))
        for c in cells:
            me.shots[c] = c in ships
        event["hits"] = [c for c in cells if me.shots[c]]
        event["sunk"] = [FLEET[i][0] for i in self.sunk(them.fleet, me.shots) if i not in before]

    def _scan(self, me: Player, them: Player, ability, target: Any, cells: list[int], event: dict) -> None:
        """Scans never damage and never count as hits; cells already shot keep their result."""
        ships = them.ships()

        def sight(c: int) -> None:
            if c not in me.shots:
                me.seen[c] = c in ships

        if ability.effect == "reveal":
            for c in cells:
                sight(c)
            event["found"] = [c for c in cells if c in ships]
        elif ability.effect == "ray":
            covered, found = set(), set()
            for line in rays(ability, target):
                for c in line:
                    sight(c)
                    covered.add(c)
                    if c in ships:
                        found.add(c)
                        break
            event["cells"], event["found"] = sorted(covered), sorted(found)
        else:  # chart
            me.chart = chart(ships)
            for c in cells:
                if me.chart["rows"][c // SIZE] == 0 or me.chart["cols"][c % SIZE] == 0:
                    sight(c)
            event["cells"] = []
            event["chart"] = me.chart

    def _done(self, me: Player, event: dict, now: int) -> dict:
        """After an action: its energy (mode tactics), then the end if the fleet is gone; after a
        hit the same seat again (`again`); else the opponent's turn (which earns nothing)."""
        seat = self.seat_of(me)
        them = self.players[1 - seat]
        hit = bool(event.get("hits"))
        self.turns += 1
        self.version += 1
        event["turn"] = self.turns
        if self.mode == "tactics":
            event["energy"] = min(ENERGY_MAX, me.energy + ENERGY_ACTION) - me.energy
            me.energy += event["energy"]
        self.log = [*self.log, event][-LOG_MAX:]
        if len(self.sunk(them.fleet, me.shots)) == len(FLEET):
            self.finish(seat, "complete", now)
        elif hit:
            event["again"] = True
            self.turn_ms = now
        else:
            self.turn, self.turn_ms = 1 - seat, now
        return event

    # ---------- leaving and the end ----------

    def forfeit(self, seat: int, reason: str, now: int) -> None:
        """The seat is out (left, abandoned, timeout): the opponent wins."""
        if self.status != "active":
            raise ApiError(409, "Das Spiel ist vorbei.")
        player = self.players[seat]
        player.out, player.out_ms = reason, now
        self.version += 1
        self.log = [*self.log, {"seat": seat, "kind": "out", "out": reason, "turn": self.turns}][-LOG_MAX:]
        self.finish(1 - seat, "forfeit", now)

    def finish(self, winner: int | None, reason: str | None, now: int) -> None:
        """Ends the game; winner None means aborted (no result at all)."""
        self.status = "finished" if winner is not None else "aborted"
        self.reason = reason if winner is not None else "aborted"
        self.finished_ms = now
        if winner is not None:
            self.players[winner].place, self.players[1 - winner].place = 1, 2

    def winner(self) -> int | None:
        return next((i for i, p in enumerate(self.players) if p.place == 1), None)

    # ---------- time ----------

    def tick(self, now: int) -> bool:
        """Applies the time rules; True if that changed the game."""
        if self.status != "active":
            return False
        mover, other = self.mover, self.players[1 - self.turn]
        if mover.gone_ms is not None and other.connected and now - max(mover.gone_ms, self.turn_ms) > GRACE_MS:
            self.forfeit(self.turn, "abandoned", now)
            return True
        if other.connected and now - self.turn_ms > TURN_MS:
            self.forfeit(self.turn, "timeout", now)
            return True
        if all(p.gone_ms is not None for p in self.players):
            if now - max(self.turn_ms, *(p.gone_ms for p in self.players)) > IDLE_MS:
                self.finish(None, None, now)
                return True
        return False

    # ---------- what a seat sees ----------

    def view(self, seat: int, now: int) -> dict:
        """The game as `seat` sees it. Nothing of the opponent's fleet goes out before the end
        except what this seat found out by shooting and scanning."""
        active = self.status == "active"
        me, them = self.players[seat], self.players[1 - seat]
        grace = None
        if active and self.mover.gone_ms is not None and self.players[1 - self.turn].connected:
            grace = max(0, GRACE_MS - (now - max(self.mover.gone_ms, self.turn_ms)))
        their_sunk = self.sunk(them.fleet, me.shots)
        my_sunk = self.sunk(me.fleet, them.shots)
        tactics = self.mode == "tactics"
        return {
            "id": self.id,
            "mode": self.mode,
            "stake": self.stake,
            "pot": self.pot,
            "status": self.status,
            "reason": self.reason,
            "you": seat,
            "host": self.host,
            "turn": self.turn if active else None,
            "version": self.version,
            "turns": self.turns,
            "players": [
                {
                    "seat": i, "name": p.name, "guest": p.guest, "connected": p.connected, "out": p.out,
                    "place": p.place, "character": p.character if tactics else None,
                    "energy": p.energy if tactics else None,
                    "shots": len(p.shots), "hits": p.hits, "abilities": p.abilities,
                    # whose ships are sunk is public; where they lie is not
                    "fleet": [
                        {"id": FLEET[k][0], "size": FLEET[k][1], "sunk": k in self.sunk(p.fleet, self.players[1 - i].shots)}
                        for k in range(len(FLEET))
                    ],
                }
                for i, p in enumerate(self.players)
            ],
            "own": {
                "ships": [
                    {"id": FLEET[k][0], "cells": cells, "sunk": k in my_sunk} for k, cells in enumerate(me.fleet)
                ],
                "hits": sorted(c for c, hit in them.shots.items() if hit),
                "misses": sorted(c for c, hit in them.shots.items() if not hit),
                # where the opponent's scans looked (what they found is the own fleet anyway)
                "scanned": sorted(them.seen.keys()),
                "charted": them.chart is not None,
            },
            "sea": {
                "hits": sorted(c for c, hit in me.shots.items() if hit),
                "misses": sorted(c for c, hit in me.shots.items() if not hit),
                "sunk": [{"id": FLEET[k][0], "cells": them.fleet[k]} for k in their_sunk],
                "seenShips": sorted(c for c, ship in me.seen.items() if ship and c not in me.shots),
                "seenWater": sorted(c for c, ship in me.seen.items() if not ship and c not in me.shots),
                "chart": me.chart,
                # the opponent's whole fleet, once the game is over
                "ships": None if active else [
                    {"id": FLEET[k][0], "cells": cells, "sunk": k in their_sunk} for k, cells in enumerate(them.fleet)
                ],
            },
            "used": me.used,
            "turnLeft": max(0, TURN_MS - (now - self.turn_ms)) if active else None,
            "grace": grace,
            "log": self.log,
            "rematch": self.rematch,
        }

    # ---------- storage ----------

    def state(self) -> dict:
        """What shipsdb.py stores besides the seats' identities (names and tokens are columns)."""
        return {
            "turn": self.turn, "version": self.version, "turns": self.turns, "host": self.host, "log": self.log,
            "players": [
                {
                    "character": p.character, "fleet": p.fleet, "energy": p.energy,
                    "shots": [[c, hit] for c, hit in p.shots.items()], "seen": [[c, s] for c, s in p.seen.items()],
                    "chart": p.chart, "used": p.used, "out": p.out, "outMs": p.out_ms, "place": p.place,
                }
                for p in self.players
            ],
        }

    def load(self, state: dict) -> None:
        for key in ("turn", "version", "turns", "host", "log"):
            setattr(self, key, state[key])
        for p, saved in zip(self.players, state["players"]):
            p.character, p.fleet, p.energy = saved["character"], saved["fleet"], saved["energy"]
            p.shots = {c: hit for c, hit in saved["shots"]}
            p.seen = {c: s for c, s in saved["seen"]}
            p.chart, p.used = saved["chart"], dict(saved["used"])
            p.out, p.out_ms, p.place = saved["out"], saved["outMs"], saved["place"]
