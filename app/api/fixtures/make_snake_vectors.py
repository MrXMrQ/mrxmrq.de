"""Writes snake-vectors.json: games both Snake engines must play the same way (test_rules.py and
src/lib/games/snake/engine.test.ts). Run it after a rule change in snake.py and engine.ts:

    cd app/api && .venv/bin/python fixtures/make_snake_vectors.py

The hand-written games keep their inputs and get new results; the bots are played again. A bot heads
for the nearest apple on a free cell; `supers` decides whether it goes for super apples (one bot
ignores them, so a super apple also runs out).
"""

import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import snake  # noqa: E402

PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "snake-vectors.json")
BOTS = [(12345, 190, True), (987654321, 375, True), (4294967295, 204, True), (42, 300, False), (2024, 600, True)]


def base36(n: int) -> str:
    digits = "0123456789abcdefghijklmnopqrstuvwxyz"
    out = ""
    while True:
        n, r = divmod(n, 36)
        out = digits[r] + out
        if not n:
            return out


def bot(seed: int, ticks: int, supers: bool) -> str:
    game = snake.Game(seed)
    inputs = []
    while game.ticks < ticks and game.alive:
        target = game.super if supers and game.super else game.apple
        hx, hy = game.snake[0]
        tail = game.snake[-1]

        def score(d: str) -> tuple:
            dx, dy = snake.DIRECTIONS[d]
            x, y = hx + dx, hy + dy
            safe = 0 <= x < snake.WIDTH and 0 <= y < snake.HEIGHT and ((x, y) not in game.body or (x, y) == tail)
            return (not safe, abs(x - target[0]) + abs(y - target[1]) if target else 0)

        choices = [d for d in "udlr" if d != snake.OPPOSITE[game.direction]]
        best = min(choices, key=score)
        turn = best if best != game.direction else None
        if turn:
            inputs.append((game.ticks, turn))
        game.step(turn)
    last, parts = 0, []
    for tick, d in inputs:
        parts.append(f"{base36(tick - last)}{d}")
        last = tick
    return ",".join(parts)


def main() -> None:
    with open(PATH) as f:
        old = json.load(f)
    vectors = [v for v in old if not v["name"].startswith("bot")]
    for seed, ticks, supers in BOTS:
        name = f"bot {seed}" + ("" if supers else " ignoring super apples")
        vectors.append({"name": name, "seed": seed, "inputs": bot(seed, ticks, supers), "ticks": ticks})
    for v in vectors:
        v["result"] = snake.simulate(v["seed"], snake.parse(v["inputs"]), v["ticks"])
        if v["name"].startswith("bot"):
            v["ticks"] = v["result"]["ticks"]  # a bot's game ends where it died, as the browser sends it
    with open(PATH, "w") as f:
        json.dump(vectors, f, indent="\t")
        f.write("\n")
    for v in vectors:
        print(v["name"], v["result"])


if __name__ == "__main__":
    main()
