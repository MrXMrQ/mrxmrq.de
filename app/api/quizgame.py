"""Pixel-Quiz: the state of one game, without any networking (quizroutes.py sends it around).

The host moderates: picks the question the current player names and reveals it (players see it
blurred until then). Then the answer mode decides who may answer: in "picker" mode the player
who picked has the right first and may pass it on to everyone; in "open" mode the buzzer is
free for everyone right away. The first buzz wins. A right answer adds the value, a wrong one
takes half of it and the others may buzz. The host can start a countdown, show the solution to
everyone and close the question. The player who picks moves on clockwise (in joining order)
after every question. Round 2 counts double.
"""

import time
from collections.abc import Callable
from dataclasses import dataclass, field

from errors import ApiError

PHASES = ("lobby", "board", "question", "round-end", "end")
MODES = ("picker", "open")
COUNTDOWNS = (5, 10, 20, 30)  # seconds the host can choose from
COUNTDOWN_DEFAULT = 10


@dataclass
class Player:
    id: str
    name: str
    guest: bool
    score: int = 0
    connected: bool = False
    camera: bool = False
    # points won or lost per round, for the results
    by_round: list[int] = field(default_factory=lambda: [0, 0])


@dataclass
class Question:
    round: int
    cat: int
    q: int
    picker: str | None = None
    mode: str = "picker"
    revealed: bool = False
    answering: str | None = None
    locked: set[str] = field(default_factory=set)
    hints: int = 0
    solved: bool = False  # the answer is shown to everyone: nobody answers any more
    expired: bool = False  # the countdown ran out: nobody buzzes any more
    countdown: int = 0  # the length of the running countdown (seconds)
    deadline: float | None = None  # when it runs out (Game.clock)

    @property
    def armed(self) -> bool:
        """The buzzer is free for everyone who isn't locked out."""
        return self.revealed and self.mode == "open" and not self.answering and not self.solved and not self.expired


class Game:
    def __init__(self, board: dict, clock: Callable[[], float] = time.monotonic):
        self.board = board
        self.clock = clock
        self.phase = "lobby"
        self.round = 0
        self.players: list[Player] = []
        self.turn = 0  # index of the player who picks
        self.used: set[tuple[int, int, int]] = set()
        self.question: Question | None = None
        # the host's choices, kept for the next questions
        self.mode = "picker"
        self.countdown = COUNTDOWN_DEFAULT
        # the final places, fixed once when the game ends
        self.results: list[dict] | None = None

    # ---------- players ----------

    def player(self, pid: str) -> Player | None:
        return next((p for p in self.players if p.id == pid), None)

    def add(self, player: Player) -> None:
        self.players.append(player)

    def remove(self, pid: str) -> None:
        """A player leaves (or is removed); the picking order stays fair."""
        index = next((i for i, p in enumerate(self.players) if p.id == pid), None)
        if index is None:
            return
        self.players.pop(index)
        if index < self.turn:
            self.turn -= 1
        if self.players:
            self.turn %= len(self.players)
        else:
            self.turn = 0
        q = self.question
        if q:
            q.locked.discard(pid)
            if q.answering == pid:
                q.answering = None
            if q.picker == pid:
                q.mode = "open"

    def disconnected(self, pid: str) -> bool:
        """A player's connection dropped. If they held the first right to answer, it passes to
        everyone (True); someone who buzzed keeps answering, the host judges."""
        q = self.question
        if q and q.mode == "picker" and q.picker == pid and q.revealed and not q.solved:
            q.mode = "open"
            q.answering = None
            return True
        return False

    # ---------- board ----------

    def _require(self, *phases: str) -> None:
        if self.phase not in phases:
            raise ApiError(409, "Das geht gerade nicht.")

    def multiplier(self) -> int:
        return 2 if self.round == 1 else 1

    def _question_data(self, r: int, c: int, q: int) -> dict:
        return self.board["rounds"][r]["categories"][c]["questions"][q]

    def value(self, r: int, c: int, q: int) -> int:
        return self._question_data(r, c, q)["value"] * (2 if r == 1 else 1)

    def _left(self) -> int:
        cats = self.board["rounds"][self.round]["categories"]
        total = sum(len(c["questions"]) for c in cats)
        return total - sum(1 for (r, _c, _q) in self.used if r == self.round)

    def _open_question(self) -> Question:
        self._require("question")
        return self.question

    # ---------- host actions ----------

    def start(self) -> None:
        self._require("lobby")
        if not self.players:
            raise ApiError(409, "Es braucht mindestens einen Spieler.")
        self.phase = "board"
        self.round = 0
        self.turn = 0

    def pick(self, c: int, q: int) -> None:
        self._require("board")
        cats = self.board["rounds"][self.round]["categories"]
        if not (isinstance(c, int) and isinstance(q, int) and 0 <= c < len(cats) and 0 <= q < len(cats[c]["questions"])):
            raise ApiError(400, "Diese Frage gibt es nicht.")
        if (self.round, c, q) in self.used:
            raise ApiError(409, "Diese Frage wurde schon gespielt.")
        picker = self.players[self.turn].id if self.players else None
        self.question = Question(self.round, c, q, picker=picker, mode=self.mode)
        self.phase = "question"

    def set_mode(self, mode: str) -> None:
        """Who answers first, for this question (before it is revealed) and the next ones."""
        if mode not in MODES:
            raise ApiError(400, "Diesen Modus gibt es nicht.")
        q = self._open_question()
        if q.revealed:
            raise ApiError(409, "Die Frage ist schon aufgedeckt.")
        q.mode = self.mode = mode

    def reveal(self) -> bool:
        """Shows the question; in picker mode the picker answers first, otherwise (or if the
        picker isn't there) the buzzer is free right away. False if it was revealed already."""
        q = self._open_question()
        if q.revealed:
            return False
        q.revealed = True
        picker = self.player(q.picker) if q.picker else None
        if q.mode == "picker" and picker and picker.connected:
            q.answering = picker.id
        else:
            q.mode = "open"
        return True

    def hint(self) -> None:
        q = self._open_question()
        total = len(self._question_data(q.round, q.cat, q.q)["hints"])
        if not q.revealed or q.hints >= total:
            raise ApiError(409, "Kein weiterer Hinweis.")
        q.hints += 1

    def release(self) -> None:
        """The picker (or the host) passes the first right to answer on: the buzzer for all."""
        q = self._open_question()
        if not q.revealed:
            raise ApiError(409, "Erst die Frage aufdecken.")
        if q.solved:
            raise ApiError(409, "Die Lösung ist schon zu sehen.")
        if q.mode == "open":
            raise ApiError(409, "Der Buzzer ist schon für alle frei.")
        q.mode = "open"
        if q.answering == q.picker:
            q.answering = None

    def judge(self, correct: bool) -> dict:
        """The answer of the player who answers right now; returns what happened (for the sounds)."""
        q = self._open_question()
        player = self.player(q.answering) if q.answering else None
        if not player:
            raise ApiError(409, "Niemand antwortet gerade.")
        value = self.value(q.round, q.cat, q.q)
        if correct:
            self._score(player, value)
            self._finish()
            return {"result": "correct", "player": player.id, "delta": value}
        penalty = value // 2
        self._score(player, -penalty)
        q.locked.add(player.id)
        q.answering = None
        q.mode = "open"  # the others may buzz (unless the time is up)
        return {"result": "wrong", "player": player.id, "delta": -penalty}

    def solve(self) -> bool:
        """Shows the answer to everyone; nobody answers or scores on this question any more.
        False if it is shown already."""
        q = self._open_question()
        if not q.revealed:
            raise ApiError(409, "Erst die Frage aufdecken.")
        if q.answering:
            raise ApiError(409, "Erst die Antwort bewerten.")
        if q.solved:
            return False
        q.solved = True
        q.deadline = None
        return True

    def start_countdown(self, seconds) -> None:
        """Starts the countdown, or starts it again (there is only ever one)."""
        q = self._open_question()
        if type(seconds) is not int or seconds not in COUNTDOWNS:
            raise ApiError(400, "Diese Zeit gibt es nicht.")
        if not q.revealed:
            raise ApiError(409, "Erst die Frage aufdecken.")
        if q.solved:
            raise ApiError(409, "Die Lösung ist schon zu sehen.")
        self.countdown = q.countdown = seconds
        q.deadline = self.clock() + seconds
        q.expired = False

    def stop_countdown(self) -> bool:
        q = self._open_question()
        if q.deadline is None:
            return False
        q.deadline = None
        return True

    def expire(self) -> str | None:
        """Called when the countdown may have run out: the picker's time is up ("release", the
        buzzer for all) or the time to answer ("timeout", nobody buzzes any more). None if it
        hasn't run out (or was stopped or replaced in the meantime)."""
        q = self.question
        if self.phase != "question" or not q or q.deadline is None or self.clock() < q.deadline:
            return None
        q.deadline = None
        if q.mode == "picker":
            q.mode = "open"
            q.answering = None
            return "release"
        q.expired = True
        return "timeout"

    def close(self) -> None:
        """The host moves on: nobody knew it, or the solution was shown. No points."""
        self._require("question")
        self._finish()

    def next_round(self) -> None:
        self._require("round-end")
        if self.round + 1 < len(self.board["rounds"]):
            self.round += 1
            self.phase = "board"
        else:
            self._end()

    def end(self) -> None:
        self._require("board", "question", "round-end")
        self._end()

    def again(self) -> None:
        """The same board with the same players once more: back to the lobby, points at 0."""
        self._require("end")
        self.phase = "lobby"
        self.round = 0
        self.turn = 0
        self.used.clear()
        self.question = None
        self.results = None
        for p in self.players:
            p.score = 0
            p.by_round = [0, 0]

    def _score(self, player: Player, delta: int) -> None:
        player.score += delta
        player.by_round[self.round] += delta

    def _finish(self) -> None:
        q = self.question
        self.used.add((q.round, q.cat, q.q))
        self.question = None
        if self.players:
            self.turn = (self.turn + 1) % len(self.players)
        self.phase = "round-end" if self._left() == 0 else "board"

    def _end(self) -> None:
        self.question = None
        self.phase = "end"
        self.results = self.ranking()

    def ranking(self) -> list[dict]:
        """The players by points. Equal points share a place (1, 1, 3); within a place by name.
        Who left the game isn't in it; who is only offline keeps their place."""
        rounds = self.round + 1
        out = []
        for p in sorted(self.players, key=lambda p: (-p.score, p.name.casefold())):
            ahead = sum(1 for o in self.players if o.score > p.score)
            same = sum(1 for o in self.players if o.score == p.score)
            out.append({
                "id": p.id,
                "name": p.name,
                "score": p.score,
                "rounds": p.by_round[:rounds],
                "place": ahead + 1,
                "tied": same > 1,
            })
        return out

    # ---------- players' action ----------

    def buzz(self, pid: str) -> bool:
        """True if this buzz counts: the buzzer was free, the player not locked out. Messages are
        handled one after the other, so of two buzzes at once the first to arrive wins."""
        q = self.question
        if self.phase != "question" or not q or not q.armed or pid in q.locked:
            return False
        if not self.player(pid):
            return False
        q.answering = pid
        return True

    # ---------- what each side sees ----------

    def view(self, host: bool, media) -> dict:
        """The state for the host (with answers and every image) or for the players (only what
        is open). `media(name)` turns a stored image name into its URL."""
        rnd = self.board["rounds"][self.round]
        board = {
            "name": self.board["name"],
            "categories": [
                {
                    "name": cat["name"],
                    "questions": [
                        {"value": self.value(self.round, c, i), "used": (self.round, c, i) in self.used}
                        for i in range(len(cat["questions"]))
                    ],
                }
                for c, cat in enumerate(rnd["categories"])
            ],
        }
        picker = self.players[self.turn].id if self.players and self.phase != "lobby" else None
        out = {
            "phase": self.phase,
            "round": self.round,
            "rounds": len(self.board["rounds"]),
            "multiplier": self.multiplier(),
            "board": board,
            "players": [
                {"id": p.id, "name": p.name, "guest": p.guest, "score": p.score, "connected": p.connected, "camera": p.camera,
                 "rounds": p.by_round[: self.round + 1]}
                for p in self.players
            ],
            "turn": picker,
            "mode": self.mode,
            "countdown": self.countdown,
            "question": None,
            "results": self.results,
        }
        q = self.question
        if q:
            data = self._question_data(q.round, q.cat, q.q)
            visible = host or q.revealed
            remaining = max(0, round((q.deadline - self.clock()) * 1000)) if q.deadline is not None else None
            out["question"] = {
                "cat": q.cat,
                "q": q.q,
                "category": rnd["categories"][q.cat]["name"],
                "value": self.value(q.round, q.cat, q.q),
                "type": data["type"],
                "picker": q.picker,
                "mode": q.mode,
                "revealed": q.revealed,
                "armed": q.armed and any(p.id not in q.locked for p in self.players),
                "answering": q.answering,
                "locked": sorted(q.locked),
                "solved": q.solved,
                "expired": q.expired,
                "countdown": {"seconds": q.countdown, "remaining": remaining} if remaining is not None else None,
                "text": data["text"] if visible else None,
                "image": media(data["image"]) if visible and data["image"] else None,
                "hints": [media(h) for h in data["hints"][: (len(data["hints"]) if host or q.solved else q.hints)]],
                "hintsShown": q.hints,
                "hintsTotal": len(data["hints"]),
                "answer": data["answer"] if host or q.solved else None,
            }
        return out
