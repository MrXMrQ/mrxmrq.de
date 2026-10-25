"""Snake with results the server can check: the browser sends the steering, never the score.

The game is deterministic: a 20 × 15 board, apples placed by a xorshift32 generator seeded by the
server, one move per tick. The browser records on which tick the direction changed; at the end
the server replays those inputs and gets score and survival time itself. The same engine runs in
the browser (src/lib/games/snake/engine.ts); fixtures/snake-vectors.json keeps both in step.

A replay can't tell a bot from a person, but it can tell when a game was faster than real time:
the run must have lasted at least about as long on the server's clock as the game says.
"""

import re

from errors import ApiError

ID = "snake"
MODES = ("endless",)
WIDTH, HEIGHT = 20, 15
START = ((4, 7), (3, 7), (2, 7))  # head first
DIRECTIONS = {"u": (0, -1), "d": (0, 1), "l": (-1, 0), "r": (1, 0)}
OPPOSITE = {"u": "d", "d": "u", "l": "r", "r": "l"}
MAX_TICKS = 120_000
MAX_INPUTS = 8_000
# leeway for the clock check: network delay and timer jitter
CLOCK_SLACK = 0.9
CLOCK_GRACE_MS = 3_000

_INPUT = re.compile(r"([0-9a-z]{1,6})([udlr])")


def tick_ms(score: int) -> int:
    """Faster with every apple: 140 ms per move at the start, 60 ms from 20 apples on."""
    return max(60, 140 - 4 * score)


def xorshift(x: int) -> int:
    x ^= (x << 13) & 0xFFFFFFFF
    x ^= x >> 17
    x ^= (x << 5) & 0xFFFFFFFF
    return x


def parse(text: str) -> list[tuple[int, str]]:
    """Inputs as the browser sends them: "<ticks since the last change in base 36><u|d|l|r>",
    separated by commas, e.g. "3u,a0l"."""
    if not text:
        return []
    parts = str(text).split(",")
    if len(parts) > MAX_INPUTS:
        raise ApiError(400, "Zu viele Eingaben.")
    inputs, tick = [], 0
    for i, part in enumerate(parts):
        m = _INPUT.fullmatch(part)
        if not m:
            raise ApiError(400, "Ungültige Eingaben.")
        delta = int(m.group(1), 36)
        if i > 0 and delta == 0:
            raise ApiError(400, "Ungültige Eingaben.")
        tick += delta
        inputs.append((tick, m.group(2)))
    return inputs


class Game:
    """One round, move by move (the browser engine is the same class)."""

    def __init__(self, seed: int):
        self.rng = (seed & 0xFFFFFFFF) or 1
        self.snake = list(START)
        self.body = set(self.snake)
        self.direction = "r"
        self.score = 0
        self.ticks = 0
        self.duration_ms = 0
        self.alive = True
        self.full = False
        self.apple = self._place()

    def _place(self) -> tuple[int, int] | None:
        free = [(x, y) for y in range(HEIGHT) for x in range(WIDTH) if (x, y) not in self.body]
        if not free:
            return None
        self.rng = xorshift(self.rng)
        return free[self.rng % len(free)]

    def step(self, turn: str | None = None) -> bool:
        """One move, after an optional turn (turning back is ignored); False once it is over."""
        if not self.alive:
            return False
        if turn and turn != OPPOSITE[self.direction]:
            self.direction = turn
        self.ticks += 1
        self.duration_ms += tick_ms(self.score)
        dx, dy = DIRECTIONS[self.direction]
        hx, hy = self.snake[0]
        head = (hx + dx, hy + dy)
        eats = head == self.apple
        if not eats:
            self.body.discard(self.snake.pop())
        if not (0 <= head[0] < WIDTH and 0 <= head[1] < HEIGHT) or head in self.body:
            self.alive = False
            return False
        self.snake.insert(0, head)
        self.body.add(head)
        if eats:
            self.score += 1
            self.apple = self._place()
            if self.apple is None:  # the whole board is snake
                self.alive = False
                self.full = True
                return False
        return True

    def outcome(self) -> dict:
        return {"score": self.score, "ticks": self.ticks, "durationMs": self.duration_ms, "alive": self.alive, "full": self.full}


def simulate(seed: int, inputs: list[tuple[int, str]], ticks: int) -> dict:
    """Plays `ticks` moves (or until the snake dies) and returns the outcome."""
    game = Game(seed)
    turns = dict(inputs)
    while game.ticks < ticks and game.step(turns.get(game.ticks)):
        pass
    return game.outcome()


def replay(seed: int, text: str, ticks, elapsed_ms: int) -> dict:
    """Checks a finished game: inputs in order, the game ends where the browser says, not faster
    than real time. Returns the outcome."""
    if not isinstance(ticks, int) or not 1 <= ticks <= MAX_TICKS:
        raise ApiError(400, "Ungültige Spieldauer.")
    inputs = parse(text)
    if inputs and inputs[-1][0] >= ticks:
        raise ApiError(400, "Ungültige Eingaben.")
    result = simulate(seed, inputs, ticks)
    if result["ticks"] != ticks:
        raise ApiError(422, "Der Spielverlauf passt nicht zusammen.")
    if elapsed_ms < result["durationMs"] * CLOCK_SLACK - CLOCK_GRACE_MS:
        raise ApiError(422, "Diese Runde war schneller als die Zeit erlaubt.")
    return result


def view(state: dict, finished: bool) -> dict:
    return {"width": WIDTH, "height": HEIGHT, "seed": state["seed"]}
