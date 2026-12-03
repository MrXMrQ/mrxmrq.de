"""Wordle: one five-letter word per day and language, six tries, feedback computed here.

The answer never leaves the server before the game is over. English is the original game:
answers come from `words/answers.txt` (common words), guesses may be any word of
`words/allowed.txt` or an answer. German (`de`) is a second puzzle of the day with its own word
and the letters ä, ö, ü (`words/de-answers.txt`, `words/de-allowed.txt`). All lists are
described in docs/games.md. A run's language is its `difficulty` (NULL for English, "de").
"""

import os
import re
import unicodedata

import daily
from errors import ApiError

ID = "wordle"
MODES = ("daily",)
LENGTH = 5
TRIES = 6
# Wordle #1 (both languages count from here)
FIRST_DAY = "2026-10-25"

_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "words")
WORD = re.compile(r"[a-z]{5}")
WORD_DE = re.compile(r"[a-zäöü]{5}")
# the languages besides English, as a run's difficulty
LANGUAGES = ("de",)


def _load(name: str, pattern: re.Pattern = WORD) -> list[str]:
    with open(os.path.join(_DIR, name), encoding="utf-8") as f:
        return [w for w in (unicodedata.normalize("NFC", line.strip().lower()) for line in f) if pattern.fullmatch(w)]


ANSWERS = _load("answers.txt")
ALLOWED = set(_load("allowed.txt")) | set(ANSWERS)
ANSWERS_DE = _load("de-answers.txt", WORD_DE)
ALLOWED_DE = set(_load("de-allowed.txt", WORD_DE)) | set(ANSWERS_DE)


def language(value: str | None) -> str | None:
    """The language a start asks for: None for English, or one of LANGUAGES."""
    if value in (None, "", "en"):
        return None
    if value not in LANGUAGES:
        raise ApiError(400, "Diese Sprache gibt es hier nicht.")
    return value


def daily_key(day: str, lang: str | None = None) -> str:
    return f"{ID}:{lang}:{day}" if lang else f"{ID}:{day}"


def answer(day: str, lang: str | None = None) -> str:
    """The word of a day: the answers in a fixed secret order, none repeats before all were used."""
    answers, seed = (ANSWERS_DE, f"{ID}:de:order") if lang == "de" else (ANSWERS, f"{ID}:order")
    order = sorted(answers)
    daily.rng(seed).shuffle(order)
    return order[(daily.number(day, FIRST_DAY) - 1) % len(order)]


def new_puzzle(mode: str, day: str, difficulty: str | None) -> tuple[str, str | None, dict]:
    """The daily puzzle of a language (`difficulty`); German keeps its language in the data."""
    data = {"answer": answer(day, difficulty)}
    if difficulty:
        data["lang"] = difficulty
    return daily_key(day, difficulty), difficulty, data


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


def check(word: str, lang: str | None = None) -> str:
    """The word as it counts, or the reason it doesn't."""
    word = unicodedata.normalize("NFC", str(word).strip().lower())
    german = lang == "de"
    if not (WORD_DE if german else WORD).fullmatch(word):
        if german:
            raise ApiError(400, "Das Wort braucht genau fünf Buchstaben (A–Z, Ä, Ö, Ü).", field="word")
        raise ApiError(400, "Das Wort braucht genau fünf Buchstaben (A–Z).", field="word")
    if word not in (ALLOWED_DE if german else ALLOWED):
        raise ApiError(422, "Dieses Wort kennen wir nicht.", field="word")
    return word


def play(state: dict, data: dict, word: str) -> tuple[dict, str | None]:
    """Adds a guess; returns the new state and "won"/"lost" once the game is over."""
    word = check(word, data.get("lang"))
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
        "lang": data.get("lang", "en"),
        "length": LENGTH,
        "tries": TRIES,
        "guesses": state["guesses"],
        "marks": state["marks"],
        "answer": data["answer"] if finished else None,
    }


def pattern(state: dict) -> list[str]:
    """For the activity panel: only the colours of the rows, never letters."""
    return list(state["marks"])
