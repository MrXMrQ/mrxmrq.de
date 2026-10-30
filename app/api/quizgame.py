"""Pixel-Quiz: the state of one game, without any networking (quizroutes.py sends it around).

The host moderates: picks the question the current player names and reveals it (players see it
blurred until then). Then the answer mode decides who may answer: in "picker" mode the player
who picked has the right first, until the host opens the buzzer for everyone; in "open" mode the
buzzer is free for everyone right away. The first buzz wins. A right answer adds the value, a
wrong one takes half of it and the others may buzz. The host closes a question in two steps:
first the buzzer goes off and everyone sees the solution, then it is closed for good. The player who picks moves on clockwise (in joining order) after every question.
Round 2 counts double.

Whoever gets the right to answer gets a countdown with it (the picker on the reveal, everyone else
on their buzz), its length chosen with the lobby. It only shows the time: running out changes
nothing in the game, the host decides. The host can pause, reset or cancel it.
"""

import time
from collections.abc import Callable
from dataclasses import dataclass, field

from errors import ApiError

PHASES = ("lobby", "board", "question", "round-end", "end")
MODES = ("picker", "open")
# seconds to answer, chosen once with the lobby: for the picker's own right, and after a buzz
ANSWER_TIMES = (5, 10, 20, 30, 60, 120)
BUZZER_TIMES = (5, 10, 15, 20, 30)
TIMES_DEFAULT = {"answer": 30, "buzzer": 10}
TIMER_OPS = ("start", "pause", "reset", "cancel")


def check_times(answer, buzzer) -> dict:
    """The lobby's countdown lengths, only from the presets."""
    if type(answer) is not int or answer not in ANSWER_TIMES:
        raise ApiError(400, "Diese Antwortzeit gibt es nicht.", field="answerTime")
    if type(buzzer) is not int or buzzer not in BUZZER_TIMES:
        raise ApiError(400, "Diese Buzzer-Zeit gibt es nicht.", field="buzzerTime")
    return {"answer": answer, "buzzer": buzzer}


@dataclass
class Player:
    id: str
    name: str
    guest: bool
    score: int = 0
    connected: bool = False
    camera: bool = False
    # takes part in camera connections (quizroutes.Seat.watching)
    watching: bool = False
    # points won or lost per round, for the results
    by_round: list[int] = field(default_factory=lambda: [0, 0])


@dataclass
class Countdown:
    """The time of one right to answer. Only the clock moves it on its own (running to expired)."""

    id: int  # new for every right to answer: a click meant for an older one changes nothing
    kind: str  # "answer" (the picker's own right) or "buzzer" (after a buzz)
    player: str
    seconds: int
    status: str = "running"  # running, paused, ready (full, not started), expired, cancelled
    deadline: float | None = None  # while running (Game.clock)
    left: float = 0.0  # seconds left while paused or ready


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
    timer: Countdown | None = None  # belongs to `answering`, gone with their right

    @property
    def armed(self) -> bool:
        """The buzzer is free for everyone who isn't locked out."""
        return self.revealed and self.mode == "open" and not self.answering and not self.solved


class Game:
    def __init__(self, board: dict, clock: Callable[[], float] = time.monotonic, times: dict | None = None):
        self.board = board
        self.clock = clock
        # the countdown lengths, fixed for the whole lobby
        self.times = dict(times or TIMES_DEFAULT)
        self.timers = 0  # countdowns given so far (their ids)
        self.phase = "lobby"
        self.round = 0
        self.players: list[Player] = []
        self.turn = 0  # index of the player who picks
        self.used: set[tuple[int, int, int]] = set()
        self.question: Question | None = None
        # the host's choice, kept for the next questions
        self.mode = "picker"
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
                self._take(q)
            if q.picker == pid:
                q.mode = "open"

    def disconnected(self, pid: str) -> bool:
        """A player's connection dropped. If they held the first right to answer, it passes to
        everyone (True); someone who buzzed keeps answering, the host judges."""
        q = self.question
        if q and q.mode == "picker" and q.picker == pid and q.revealed and not q.solved:
            q.mode = "open"
            self._take(q)
            return True
        return False

    # ---------- the right to answer and its countdown ----------

    def _give(self, q: Question, pid: str, kind: str) -> None:
        """`pid` answers now; their countdown starts with it (exactly once: one per right)."""
        self.timers += 1
        seconds = self.times[kind]
        q.answering = pid
        q.timer = Countdown(self.timers, kind, pid, seconds, deadline=self.clock() + seconds)

    def _take(self, q: Question) -> None:
        """Nobody answers any more; the countdown of that right goes with it."""
        q.answering = None
        q.timer = None

    def _settle(self, t: Countdown) -> bool:
        """A running countdown past its end is expired (True if it just turned)."""
        if t.status == "running" and self.clock() >= t.deadline:
            t.status, t.deadline, t.left = "expired", None, 0.0
            return True
        return False

    def countdown(self, op, timer_id) -> bool:
        """The host steers the countdown of the current right to answer. Nothing else in the game
        changes. False if nothing changed (a second click)."""
        q = self._open_question()
        t = q.timer
        if op not in TIMER_OPS:
            raise ApiError(400, "Unbekannte Countdown-Aktion.")
        if t is None or type(timer_id) is not int or timer_id != t.id:
            raise ApiError(409, "Dieser Countdown ist schon vorbei.")
        self._settle(t)
        now = self.clock()
        if op == "start":
            # a paused one goes on where it stopped, a reset or cancelled one from the full time
            if t.status == "running":
                return False
            if t.status == "expired":
                raise ApiError(409, "Die Zeit ist um: erst zurücksetzen.")
            t.deadline = now + (t.left if t.status in ("paused", "ready") else t.seconds)
            t.status, t.left = "running", 0.0
        elif op == "pause":
            if t.status != "running":
                return False
            t.status, t.left, t.deadline = "paused", t.deadline - now, None
        elif op == "reset":
            # the full time of its kind; it keeps running if it ran, else it waits
            if t.status == "running":
                t.deadline = now + t.seconds
            elif t.status == "paused":
                if t.left == t.seconds:
                    return False
                t.left = float(t.seconds)
            else:
                if t.status == "ready":
                    return False
                t.status, t.left, t.deadline = "ready", float(t.seconds), None
        else:
            if t.status == "cancelled":
                return False
            t.status, t.left, t.deadline = "cancelled", 0.0, None
        return True

    def expire(self) -> bool:
        """Called when the countdown may have run out: it shows 0, nothing else happens (the
        player keeps answering, the buzzer stays as it is). False if it hasn't run out (or was
        paused, cancelled or replaced in the meantime)."""
        q = self.question
        if self.phase != "question" or not q or not q.timer:
            return False
        return self._settle(q.timer)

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
        """Shows the question; in picker mode the picker answers first (their countdown starts),
        otherwise (or if the picker isn't there) the buzzer is free right away. False if it was
        revealed already."""
        q = self._open_question()
        if q.revealed:
            return False
        q.revealed = True
        picker = self.player(q.picker) if q.picker else None
        if q.mode == "picker" and picker and picker.connected:
            self._give(q, picker.id, "answer")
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
        """The host passes the picker's first right to answer on: the buzzer for all."""
        q = self._open_question()
        if not q.revealed:
            raise ApiError(409, "Erst die Frage aufdecken.")
        if q.solved:
            raise ApiError(409, "Die Lösung ist schon zu sehen.")
        if q.mode == "open":
            raise ApiError(409, "Der Buzzer ist schon für alle frei.")
        q.mode = "open"
        if q.answering == q.picker:
            self._take(q)

    def judge(self, correct: bool, expected: str | None = None) -> dict:
        """The answer of the player who answers right now; returns what happened (for the sounds).
        `expected`: the player the host meant, so a late second click can't judge the next one."""
        q = self._open_question()
        player = self.player(q.answering) if q.answering else None
        if not player:
            raise ApiError(409, "Niemand antwortet gerade.")
        if expected is not None and expected != player.id:
            raise ApiError(409, "Inzwischen antwortet jemand anderes.")
        value = self.value(q.round, q.cat, q.q)
        if correct:
            self._score(player, value)
            self._finish()
            return {"result": "correct", "player": player.id, "delta": value}
        penalty = value // 2
        self._score(player, -penalty)
        q.locked.add(player.id)
        self._take(q)
        q.mode = "open"  # the others may buzz
        return {"result": "wrong", "player": player.id, "delta": -penalty}

    def solve(self) -> bool:
        """The host closes the question (step 1 of 2): the buzzer goes off, whoever answers right
        now stops (no points either way, their countdown ends) and everyone sees the solution.
        `close` then ends it for good. False if it is shown already."""
        q = self._open_question()
        if not q.revealed:
            raise ApiError(409, "Erst die Frage aufdecken.")
        if q.solved:
            return False
        self._take(q)
        q.solved = True
        return True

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
        """True if this buzz counts: the buzzer was free, the player not locked out; their
        countdown starts. Messages are handled one after the other, so of two buzzes at once the
        first to arrive wins (and only it gets a countdown)."""
        q = self.question
        if self.phase != "question" or not q or not q.armed or pid in q.locked:
            return False
        if not self.player(pid):
            return False
        self._give(q, pid, "buzzer")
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
                 "watching": p.watching, "rounds": p.by_round[: self.round + 1]}
                for p in self.players
            ],
            "turn": picker,
            "mode": self.mode,
            "times": dict(self.times),
            "question": None,
            "results": self.results,
        }
        q = self.question
        if q:
            data = self._question_data(q.round, q.cat, q.q)
            visible = host or q.revealed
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
                "timer": self._timer_view(q.timer),
                "text": data["text"] if visible else None,
                "image": media(data["image"]) if visible and data["image"] else None,
                "hints": [media(h) for h in data["hints"][: (len(data["hints"]) if host or q.solved else q.hints)]],
                "hintsShown": q.hints,
                "hintsTotal": len(data["hints"]),
                "answer": data["answer"] if host or q.solved else None,
            }
        return out

    def _timer_view(self, t: Countdown | None) -> dict | None:
        """The countdown with the milliseconds left when it is sent (each screen counts them
        down itself). Past its end it reads expired, even if the timer task hasn't run yet."""
        if t is None:
            return None
        status, left = t.status, t.left
        if status == "running":
            left = t.deadline - self.clock()
            if left <= 0:
                status = "expired"
        return {
            "id": t.id,
            "kind": t.kind,
            "player": t.player,
            "seconds": t.seconds,
            "status": status,
            "remaining": max(0, round(left * 1000)),
        }
