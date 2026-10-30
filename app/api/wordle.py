"""Wordle: one English five-letter word per day, six tries, feedback computed here.

The answer never leaves the server before the game is over. Answers come from `words/answers.txt`
(common words), guesses may be any word of `words/allowed.txt` or an answer; both lists are
described in docs/games.md.
"""

import os
import re

import daily
from errors import ApiError

ID = "wordle"
MODES = ("daily",)
LENGTH = 5
TRIES = 6
# Wordle #1
FIRST_DAY = "2026-10-25"

_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "words")
WORD = re.compile(r"[a-z]{5}")


def _load(name: str) -> list[str]:
    with open(os.path.join(_DIR, name), encoding="utf-8") as f:
        return [w for w in (line.strip().lower() for line in f) if WORD.fullmatch(w)]


ANSWERS = _load("answers.txt")
ALLOWED = set(_load("allowed.txt")) | set(ANSWERS)


def daily_key(day: str) -> str:
    return f"{ID}:{day}"


def answer(day: str) -> str:
    """The word of a day: the answers in a fixed secret order, none repeats before all were used."""
    order = sorted(ANSWERS)
    daily.rng(f"{ID}:order").shuffle(order)
    return order[(daily.number(day, FIRST_DAY) - 1) % len(order)]


def new_puzzle(mode: str, day: str, difficulty: str | None) -> tuple[str, str | None, dict]:
    return daily_key(day), None, {"answer": answer(day)}


def feedback(guess: str, solution: str) -> str:
    """One mark per letter: g = right place, y = in the word elsewhere, b = not (again) in the word.

    Repeated letters count like in the original: a letter is yellow only as often as it is left
    over in the answer after the greens.
    """
    marks = ["b"] * LENGTH
    left: dict[str, int] = {}
    for i, (g, s) in enumerate(zip(guess, solution)):
        if g == s:
            marks[i] = "g"
        else:
            left[s] = left.get(s, 0) + 1
    for i, g in enumerate(guess):
        if marks[i] != "g" and left.get(g, 0) > 0:
            marks[i] = "y"
            left[g] -= 1
    return "".join(marks)


def initial_state(data: dict) -> dict:
    return {"guesses": [], "marks": []}


def check(word: str) -> str:
    """The word as it counts, or the reason it doesn't."""
    word = str(word).strip().lower()
    if not WORD.fullmatch(word):
        raise ApiError(400, "Das Wort braucht genau fünf Buchstaben (A–Z).", field="word")
    if word not in ALLOWED:
        raise ApiError(422, "Dieses Wort kennen wir nicht.", field="word")
    return word


def play(state: dict, data: dict, word: str) -> tuple[dict, str | None]:
    """Adds a guess; returns the new state and "won"/"lost" once the game is over."""
    word = check(word)
    if len(state["guesses"]) >= TRIES:
        raise ApiError(409, "Alle Versuche sind schon aufgebraucht.")
    mark = feedback(word, data["answer"])
    state = {"guesses": [*state["guesses"], word], "marks": [*state["marks"], mark]}
    if mark == "g" * LENGTH:
        return state, "won"
    return state, "lost" if len(state["guesses"]) >= TRIES else None


def view(state: dict, data: dict, finished: bool, day: str) -> dict:
    """What the player sees: their own guesses with marks, the answer only after the game."""
    return {
        "number": daily.number(day, FIRST_DAY),
        "length": LENGTH,
        "tries": TRIES,
        "guesses": state["guesses"],
        "marks": state["marks"],
        "answer": data["answer"] if finished else None,
    }


def pattern(state: dict) -> list[str]:
    """For the activity panel: only the colours of the rows, never letters."""
    return list(state["marks"])
