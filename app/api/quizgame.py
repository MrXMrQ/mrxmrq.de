"""Pixel-Quiz: the state of one game, without any networking (quizroutes.py sends it around).

The host moderates: picks the question the current player names, reveals it (players see it
blurred until then), releases the buzzer and judges the answer. The first buzz wins. A right
answer adds the value, a wrong one takes half of it and the others may buzz again. The player
who picks moves on clockwise (in joining order) after every question. Round 2 counts double.
"""

from dataclasses import dataclass, field

from errors import ApiError

PHASES = ("lobby", "board", "question", "round-end", "end")


@dataclass
class Player:
    id: str
    name: str
    guest: bool
    score: int = 0
    connected: bool = False
    camera: bool = False


@dataclass
class Question:
    round: int
    cat: int
    q: int
    revealed: bool = False
    armed: bool = False
    answering: str | None = None
    locked: set[str] = field(default_factory=set)
    hints: int = 0


class Game:
    def __init__(self, board: dict):
        self.board = board
        self.phase = "lobby"
        self.round = 0
        self.players: list[Player] = []
        self.turn = 0  # index of the player who picks
        self.used: set[tuple[int, int, int]] = set()
        self.question: Question | None = None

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
                q.armed = True
            self._close_if_nobody_left()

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
        self.question = Question(self.round, c, q)
        self.phase = "question"

    def reveal(self) -> None:
        self._require("question")
        self.question.revealed = True

    def hint(self) -> None:
        self._require("question")
        q = self.question
        total = len(self._question_data(q.round, q.cat, q.q)["hints"])
        if not q.revealed or q.hints >= total:
            raise ApiError(409, "Kein weiterer Hinweis.")
        q.hints += 1

    def release(self) -> None:
        self._require("question")
        q = self.question
        if not q.revealed:
            raise ApiError(409, "Erst die Frage aufdecken.")
        if q.answering:
            raise ApiError(409, "Gerade antwortet jemand.")
        q.armed = True

    def judge(self, correct: bool) -> dict:
        """The answer of the player who buzzed; returns what happened (for the sounds)."""
        self._require("question")
        q = self.question
        player = self.player(q.answering) if q.answering else None
        if not player:
            raise ApiError(409, "Niemand antwortet gerade.")
        value = self.value(q.round, q.cat, q.q)
        if correct:
            player.score += value
            self._finish()
            return {"result": "correct", "player": player.id, "delta": value}
        penalty = value // 2
        player.score -= penalty
        q.locked.add(player.id)
        q.answering = None
        q.armed = True  # the others may buzz again
        self._close_if_nobody_left()
        return {"result": "wrong", "player": player.id, "delta": -penalty}

    def close(self) -> None:
        """Nobody knew it (or the host moves on): no points."""
        self._require("question")
        self._finish()

    def next_round(self) -> None:
        self._require("round-end")
        if self.round + 1 < len(self.board["rounds"]):
            self.round += 1
            self.phase = "board"
        else:
            self.phase = "end"

    def end(self) -> None:
        self._require("board", "question", "round-end")
        self.question = None
        self.phase = "end"

    def _finish(self) -> None:
        q = self.question
        self.used.add((q.round, q.cat, q.q))
        self.question = None
        if self.players:
            self.turn = (self.turn + 1) % len(self.players)
        self.phase = "round-end" if self._left() == 0 else "board"

    def _close_if_nobody_left(self) -> None:
        q = self.question
        if q and not q.answering and all(p.id in q.locked for p in self.players):
            self._finish()

    # ---------- players' action ----------

    def buzz(self, pid: str) -> bool:
        """True if this buzz counts: the buzzer was free, the player not locked out."""
        q = self.question
        if self.phase != "question" or not q or not q.armed or q.answering or pid in q.locked:
            return False
        if not self.player(pid):
            return False
        q.answering = pid
        q.armed = False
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
                {"id": p.id, "name": p.name, "guest": p.guest, "score": p.score, "connected": p.connected, "camera": p.camera}
                for p in self.players
            ],
            "turn": picker,
            "question": None,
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
                "revealed": q.revealed,
                "armed": q.armed,
                "answering": q.answering,
                "locked": sorted(q.locked),
                "text": data["text"] if visible else None,
                "image": media(data["image"]) if visible and data["image"] else None,
                "hints": [media(h) for h in data["hints"][: (len(data["hints"]) if host else q.hints)]],
                "hintsShown": q.hints,
                "hintsTotal": len(data["hints"]),
                "answer": data["answer"] if host else None,
            }
        return out
