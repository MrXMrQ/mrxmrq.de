"""Stadt, Land, Fluss: the state of one match, without any networking (slfroutes.py sends it around).

A round goes roll → play → voting → results; after the last one comes end. Every phase has a
deadline, so nobody can hold up the others (`tick` applies them, the ticker calls it four times a
second):

- **roll**: a few seconds to get ready. The letter is drawn already, but stays on the server: every
  browser shows a spinning letter and gets the real one when the round starts, all at once.
- **play**: everyone gets the same letter and types; the browser keeps sending what is in the
  fields, so what stands there when the round locks counts, also without a click. The stop rule
  decides who may end it early: `stop` a player with every field filled (the others get
  STOP_GRACE_MS to finish their word), `all` once everyone connected has handed in, `timer` only
  the clock.
- **voting**: the voters are fixed when the round locks: everyone still in the match, connected or
  not. Nobody votes on their own answers, so an answer has one voter less than the round. Votes stay
  hidden until the phase ends and can be changed until the voter is done. A missing vote is no
  approval, and the threshold never drops because of it. Whoever leaves now stays counted for this
  round.
- **results**: everyone says "weiter", or the clock moves on.

Whoever is disconnected for OUT_GRACE_MS is out from then on (back in if they return before the
end); with fewer than two left the match ends. Scores are only ever summed from `history`, which
gets exactly one entry per round, on the one step from voting to results.
"""

import random
from dataclasses import dataclass, field, replace

from fastapi import WebSocket

import slfrules
from errors import ApiError
from slfrules import Settings

ROLL_MS = 4_000  # the letter spins, everyone gets ready; the round's clock starts after it
STOP_GRACE_MS = 3_000
VOTE_GRACE_MS = 15_000  # all connected voters are done: how long a disconnected one may return
RESULTS_MS = 120_000
OUT_GRACE_MS = 120_000
MAX_PLAYERS = 8
MIN_PLAYERS = 2


@dataclass
class Player:
    user_id: int | None
    name: str
    token_hash: str = ""
    socket: WebSocket | None = None
    gone_ms: int | None = None
    ready: bool = False
    # None while playing; "gone" (disconnected too long), "left", "removed"
    out: str | None = None

    @property
    def guest(self) -> bool:
        return self.user_id is None

    @property
    def connected(self) -> bool:
        return self.socket is not None


@dataclass
class Round:
    """What a round leaves behind once it is scored. Never changed again."""

    number: int
    letter: str
    required: int
    voters: int
    # per player seat: the result per category (slfrules.score_round) and the sum
    answers: dict[int, list[dict]] = field(default_factory=dict)
    points: dict[int, int] = field(default_factory=dict)


class Game:
    def __init__(self, gid: str, players: list[Player], settings: Settings, now: int, rng: random.Random | None = None, host: int = 0):
        self.id = gid
        self.players = players
        # a copy: the lobby's settings may change for the next match, this one stays as it started
        self.settings = replace(settings, categories=list(settings.categories))
        self.rng = rng or random.SystemRandom()
        self.host = host
        self.phase = "play"
        self.round = 0
        self.letter = ""
        self.letters: list[str] = []  # played so far, in order
        self.deadline: int | None = None
        self.vote_until = 0  # the voting's own end, if `deadline` was moved up for an absent voter
        self.stopped_by: int | None = None
        self.drafts: dict[int, list[str]] = {}
        self.submitted: set[int] = set()
        self.voters: list[int] = []
        self.answers: dict[int, list[str]] = {}  # locked
        self.votes: dict[tuple[int, int], dict[int, bool]] = {}
        self.done: set[int] = set()
        self.ready: set[int] = set()
        self.history: list[Round] = []
        self.results: list[dict] | None = None
        self.reason: str | None = None  # how the match ended: "rounds" or "alone"
        self.ended_ms: int | None = None
        self._next_round(now)

    # ---------- helpers ----------

    @property
    def status(self) -> str:
        return "ended" if self.phase == "end" else "active"

    @property
    def categories(self) -> list[str]:
        return self.settings.categories

    def seat_of(self, player: Player) -> int:
        return self.players.index(player)

    def _active(self) -> list[int]:
        return [s for s, p in enumerate(self.players) if p.out is None]

    def _eligible(self) -> int:
        """How many may vote on one answer: the voters of the round, without its owner."""
        return max(1, (len(self.voters) or len(self._active())) - 1)

    def score(self, seat: int) -> int:
        return sum(r.points.get(seat, 0) for r in self.history)

    def _require(self, phase: str, round_number, seat: int | None = None) -> None:
        """A message for this phase of this round, from someone still in the match."""
        if self.phase != phase or round_number != self.round:
            raise ApiError(409, "Diese Runde ist schon weiter.")
        if seat is not None and self.players[seat].out is not None:
            raise ApiError(403, "Du bist nicht mehr dabei.")

    # ---------- round flow ----------

    def _next_round(self, now: int) -> None:
        s = self.settings
        self.round += 1
        self.letter = slfrules.draw_letter(s.letters, self.letters, s.repeat_letters, self.rng)
        self.letters.append(self.letter)
        self.phase = "roll"
        self.deadline = now + ROLL_MS
        self.stopped_by = None
        self.drafts, self.submitted = {}, set()
        self.voters, self.answers, self.votes, self.done, self.ready = [], {}, {}, set(), set()

    def _begin(self, now: int) -> None:
        """The letter is out, the round's clock runs."""
        self.phase = "play"
        self.deadline = now + self.settings.round_seconds * 1000

    def _own_ballots(self, seat: int) -> list[tuple[int, int]]:
        """What this voter decides: every answer in the vote except their own."""
        return [ballot for ballot in self.votes if ballot[0] != seat]

    def _ballots(self) -> list[tuple[int, int]]:
        """The answers that go to the vote: not empty, right first letter."""
        return [
            (seat, cat) for seat, texts in self.answers.items() for cat, text in enumerate(texts)
            if slfrules.rule_of(text, self.letter) == "ok"
        ]

    def _lock(self, now: int) -> None:
        """The round is over for the fields: what stands there now is the answer."""
        empty = [""] * len(self.categories)
        self.voters = self._active()
        self.answers = {s: self.drafts.get(s, empty) for s in self.voters}
        ballots = self._ballots()
        self.votes = {b: {} for b in ballots}
        self.phase = "voting"
        self.deadline = self.vote_until = now + self.settings.vote_seconds * 1000
        self.done = {s for s in self.voters if not self._own_ballots(s)}  # only their own answers count
        if not ballots:  # nobody wrote anything that could count: nothing to vote on
            self._score(now)

    def _score(self, now: int) -> None:
        """Voting → results, the only place that writes points."""
        scored = slfrules.score_round(self.answers, self.votes, self._eligible(), self.settings.approval, self.letter)
        answers = scored["players"]
        self.history.append(Round(
            self.round, self.letter, scored["required"], scored["voters"], answers,
            {seat: sum(r["points"] for r in rows) for seat, rows in answers.items()},
        ))
        self.phase = "results"
        self.deadline = now + RESULTS_MS

    def _advance(self, now: int) -> None:
        if self.round >= self.settings.rounds:
            self._end(now, "rounds")
        else:
            self._next_round(now)

    def _end(self, now: int, reason: str) -> None:
        self.phase = "end"
        self.deadline = None
        self.reason = reason
        self.ended_ms = now
        self.results = self.ranking()

    def _check(self, now: int) -> bool:
        """Moves on if nobody is left to wait for in this phase."""
        active = [s for s in self._active() if self.players[s].connected]
        if self.phase == "play" and self.settings.stop_rule == "all":
            if active and all(s in self.submitted for s in active):
                self._lock(now)
                return True
        elif self.phase == "voting":
            waiting = [s for s in self.voters if s not in self.done and self.players[s].out is None]
            if not waiting:
                self._score(now)
                return True
            if not any(self.players[s].connected for s in waiting) and self.deadline > now + VOTE_GRACE_MS:
                self.deadline = now + VOTE_GRACE_MS
                return True
        elif self.phase == "results" and active and all(s in self.ready for s in active):
            self._advance(now)
            return True
        return False

    def tick(self, now: int) -> bool:
        """Applies the clocks; True if anything changed."""
        if self.phase == "end":
            return False
        changed = False
        for p in self.players:
            if p.out is None and not p.connected and p.gone_ms is not None and now - p.gone_ms >= OUT_GRACE_MS:
                self._out(p, "gone", now)
                changed = True
        if self.phase == "end":
            return True
        if now >= self.deadline:
            if self.phase == "roll":
                self._begin(now)
            elif self.phase == "play":
                self._lock(now)
            elif self.phase == "voting":
                self._score(now)
            else:
                self._advance(now)
            return True
        return self._check(now) or changed

    # ---------- players' actions ----------

    def _store(self, seat: int, raw) -> list[str]:
        texts = slfrules.check_answers(raw, len(self.categories))
        self.drafts[seat] = texts
        return texts

    def type_in(self, seat: int, round_number, raw) -> None:
        """The fields as they stand; nobody else sees them, so nobody needs to be told. Whatever
        arrives after the lock (or the own hand-in) is simply too late: every browser has one of
        these on its way when the round ends, so it is no error."""
        if self.phase == "play" and round_number == self.round and seat not in self.submitted and self.players[seat].out is None:
            self._store(seat, raw)

    def submit(self, seat: int, round_number, raw, now: int) -> bool:
        """Hands in the answers for good; False if they are in already."""
        self._require("play", round_number, seat)
        if self.settings.stop_rule != "all":
            raise ApiError(409, "In diesem Spiel gibt niemand ab.")
        if seat in self.submitted:
            return False
        self._store(seat, raw)
        self.submitted.add(seat)
        self._check(now)
        return True

    def stop(self, seat: int, round_number, raw, now: int) -> bool:
        """Ends the round for everyone in a moment; False if someone was faster."""
        self._require("play", round_number, seat)
        if self.settings.stop_rule != "stop":
            raise ApiError(409, "In diesem Spiel gibt es keinen Stopp.")
        if self.stopped_by is not None:
            return False
        texts = self._store(seat, raw)
        if any(slfrules.rule_of(t, self.letter) != "ok" for t in texts):
            raise ApiError(409, f"Für Stopp brauchst du überall eine Antwort mit {self.letter}.")
        self.stopped_by = seat
        self.submitted.add(seat)
        self.deadline = min(self.deadline, now + STOP_GRACE_MS)
        return True

    def _voter(self, seat: int, round_number) -> None:
        self._require("voting", round_number, seat)
        if seat not in self.voters:
            raise ApiError(403, "In dieser Runde stimmst du nicht ab.")
        if seat in self.done:
            raise ApiError(409, "Du bist mit dieser Abstimmung schon fertig.")

    def vote(self, seat: int, round_number, owner, cat, valid) -> None:
        """One vote per voter and answer: a second one replaces the first. Never on one's own."""
        self._voter(seat, round_number)
        if type(valid) is not bool or type(owner) is not int or type(cat) is not int or (owner, cat) not in self.votes:
            raise ApiError(400, "Über diese Antwort wird nicht abgestimmt.")
        if owner == seat:
            raise ApiError(403, "Über deine eigenen Antworten stimmen die anderen ab.")
        self.votes[(owner, cat)][seat] = valid

    def vote_rest(self, seat: int, round_number) -> None:
        """Everything the voter hasn't decided counts as valid: most answers are fine."""
        self._voter(seat, round_number)
        for ballot in self._own_ballots(seat):
            self.votes[ballot].setdefault(seat, True)

    def finish_voting(self, seat: int, round_number, now: int) -> None:
        self._voter(seat, round_number)
        if any(seat not in self.votes[ballot] for ballot in self._own_ballots(seat)):
            raise ApiError(409, "Stimm erst über alle Antworten ab.")
        self.done.add(seat)
        self._check(now)

    def go_on(self, seat: int, round_number, now: int) -> bool:
        """Ready for what comes after the results; False if this seat said so already."""
        self._require("results", round_number, seat)
        if seat in self.ready:
            return False
        self.ready.add(seat)
        self._check(now)
        return True

    # ---------- coming, going ----------

    def connected(self, seat: int) -> None:
        """Back in time: whoever was only offline plays on, from the next vote at the latest, and
        a vote cut short for them has its full time again."""
        p = self.players[seat]
        if p.out == "gone" and self.phase != "end":
            p.out = None
        if self.phase == "voting" and seat in self.voters:
            self.deadline = self.vote_until

    def _out(self, player: Player, why: str, now: int) -> None:
        seat = self.seat_of(player)
        player.out = why
        if self.phase == "play":
            self.drafts.pop(seat, None)
            self.submitted.discard(seat)
        active = self._active()
        if seat == self.host and active:
            self.host = active[0]
        if len(active) < MIN_PLAYERS:
            if self.phase == "voting":
                self._score(now)  # the round was played: it counts
            self._end(now, "alone")
        else:
            self._check(now)

    def leave(self, seat: int, why: str, now: int) -> None:
        if self.phase == "end":
            raise ApiError(409, "Das Spiel ist schon vorbei.")
        if self.players[seat].out in ("left", "removed"):
            raise ApiError(409, "Dieser Spieler ist schon raus.")
        self._out(self.players[seat], why, now)

    # ---------- the end ----------

    def ranking(self) -> list[dict]:
        """Everyone by points. Equal points share a place; who dropped out has none and comes last."""
        scores = {s: self.score(s) for s in self._active()}
        placed = slfrules.places(scores)
        out = [
            {
                "seat": seat,
                "name": p.name,
                "score": self.score(seat),
                "rounds": [r.points.get(seat, 0) for r in self.history],
                "place": placed.get(seat),
                "tied": seat in placed and sum(1 for other in placed.values() if other == placed[seat]) > 1,
                "out": p.out,
            }
            for seat, p in enumerate(self.players)
        ]
        return sorted(out, key=lambda r: (r["place"] is None, -r["score"], r["name"].casefold()))

    # ---------- what each seat sees ----------

    def view(self, seat: int, now: int) -> dict:
        """The state for one seat. Other players' fields never leave the server before the round
        locks, nor anyone's votes before the voting ends."""
        hidden = self.phase == "roll"  # the letter leaves the server when the round starts
        out = {
            "id": self.id,
            "you": seat,
            "host": self.host,
            "phase": self.phase,
            "round": self.round,
            "rounds": self.settings.rounds,
            "played": len(self.history),
            "letter": "" if hidden else self.letter,
            "letters": self.letters[:-1] if hidden else list(self.letters),
            "categories": list(self.categories),
            "settings": self.settings.view(),
            "left": None if self.deadline is None else max(0, self.deadline - now),
            "stoppedBy": self.stopped_by,
            "voters": self._eligible(),
            "required": slfrules.required_votes(self._eligible(), self.settings.approval),
            "players": [
                {
                    "seat": s,
                    "name": p.name,
                    "guest": p.guest,
                    "connected": p.connected,
                    "out": p.out,
                    "score": self.score(s),
                    "submitted": s in self.submitted,
                    "done": s in self.done,
                    "ready": s in self.ready,
                }
                for s, p in enumerate(self.players)
            ],
            "reason": self.reason,
            "results": self.results,
        }
        if self.phase == "play":
            out["mine"] = {"answers": self.drafts.get(seat, [""] * len(self.categories)), "submitted": seat in self.submitted}
        elif self.phase == "voting":
            out["ballot"] = self._ballot(seat)
        if self.phase in ("results", "end") and self.history:
            out["last"] = self._summary(self.history[-1])
        return out

    def _ballot(self, seat: int) -> dict:
        rows = []
        for owner, texts in self.answers.items():
            for cat, text in enumerate(texts):
                rule = slfrules.rule_of(text, self.letter)
                mine = self.votes.get((owner, cat), {}).get(seat)
                rows.append({"seat": owner, "cat": cat, "text": text, "rule": rule, "vote": mine})
        return {
            "answers": rows,
            "voter": seat in self.voters and self.players[seat].out is None,
            "total": len(self._own_ballots(seat)),
            "cast": sum(1 for ballot in self._own_ballots(seat) if seat in self.votes[ballot]),
            "done": seat in self.done,
        }

    def _summary(self, r: Round) -> dict:
        return {
            "round": r.number,
            "letter": r.letter,
            "required": r.required,
            "voters": r.voters,
            "answers": [
                {"seat": seat, "cat": cat, **result}
                for seat, rows in r.answers.items() for cat, result in enumerate(rows)
            ],
            "points": [{"seat": seat, "points": points} for seat, points in r.points.items()],
        }
