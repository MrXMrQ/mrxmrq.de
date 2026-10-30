"""Stadt, Land, Fluss: the rules without any state: lobby settings, category lists and their
templates, the letters, the comparison of answers, the approval threshold and the scoring of a
round. Plain functions, so they can be tested alone; slfgame.py keeps the state.

Nobody votes on their own answers: an answer is judged by the other players alone, so with two
players the other one decides, whatever the percentage.
"""

import random
import re
import unicodedata
from dataclasses import dataclass
from string import ascii_uppercase

from errors import ApiError

ROUNDS = (3, 5, 10, 15)
ROUND_TIMES = (60, 90, 120, 180, 240, 300)
VOTE_TIMES = (60, 90, 120, 180, 300)
APPROVALS = (50, 66, 75, 100)
# who ends a round early; the timer ends it in any case
STOP_RULES = ("stop", "all", "timer")
CATEGORIES_MIN = 3
CATEGORIES_MAX = 12
CATEGORY_MAX = 28
ANSWER_MAX = 60
LETTERS = tuple(ascii_uppercase)
LETTERS_MIN = 3
# stay in the game, but are drawn less often: they make most categories a matter of luck
HARD_LETTERS = frozenset("QXY")
HARD_WEIGHT = 1
LETTER_WEIGHT = 4

POINTS_UNIQUE = 10
POINTS_DUPLICATE = 5

# A new template is one more entry here: the lobby lists them from GET /api/slf/templates.
TEMPLATES = (
    {
        "id": "classic",
        "name": "Klassisch",
        "nameEn": "Classic",
        "categories": ["Stadt", "Land", "Fluss", "Name", "Tier", "Beruf"],
        "categoriesEn": ["City", "Country", "River", "Name", "Animal", "Job"],
    },
    {
        "id": "food",
        "name": "Essen & Trinken",
        "nameEn": "Food & drinks",
        "categories": ["Gericht", "Getränk", "Obst", "Gemüse", "Süßigkeit"],
        "categoriesEn": ["Dish", "Drink", "Fruit", "Vegetable", "Sweet"],
    },
    {
        "id": "pop",
        "name": "Popkultur",
        "nameEn": "Pop culture",
        "categories": ["Film", "Serie", "Videospiel", "Musiker", "Schauspieler", "Marke"],
        "categoriesEn": ["Film", "TV series", "Video game", "Musician", "Actor", "Brand"],
    },
    {
        "id": "gaming",
        "name": "Gaming",
        "nameEn": "Gaming",
        "categories": ["Videospiel", "Spielcharakter", "Entwicklerstudio", "Item", "Boss"],
        "categoriesEn": ["Video game", "Game character", "Game studio", "Item", "Boss"],
    },
    {
        "id": "funny",
        "name": "Lustig & kreativ",
        "nameEn": "Funny & creative",
        "categories": ["Ausrede", "Etwas Peinliches", "Etwas im Kühlschrank", "Grund fürs Zuspätkommen"],
        "categoriesEn": ["Excuse", "Something embarrassing", "Something in the fridge", "Reason for being late"],
    },
    {
        "id": "mixed",
        "name": "Gemischt",
        "nameEn": "Mixed",
        "categories": ["Stadt", "Tier", "Gericht", "Film", "Videospiel", "Ausrede"],
        "categoriesEn": ["City", "Animal", "Dish", "Film", "Video game", "Excuse"],
    },
)


@dataclass
class Settings:
    """What the host chose for a match. A rematch starts from the same object."""

    categories: list[str]
    template: str | None = "classic"  # None: changed by hand
    rounds: int = 5
    round_seconds: int = 120
    vote_seconds: int = 120
    approval: int = 66
    stop_rule: str = "stop"
    letters: tuple[str, ...] = LETTERS
    repeat_letters: bool = False

    def view(self) -> dict:
        return {
            "categories": list(self.categories),
            "template": self.template,
            "rounds": self.rounds,
            "roundSeconds": self.round_seconds,
            "voteSeconds": self.vote_seconds,
            "approval": self.approval,
            "stopRule": self.stop_rule,
            "letters": "".join(self.letters),
            "repeatLetters": self.repeat_letters,
        }


def template(template_id: str) -> dict | None:
    return next((t for t in TEMPLATES if t["id"] == template_id), None)


def default_settings(lang: str = "de") -> Settings:
    classic = TEMPLATES[0]
    return Settings(list(classic["categoriesEn" if lang == "en" else "categories"]))


def _choice(value, allowed: tuple, field: str, message: str):
    if type(value) is not type(allowed[0]) or value not in allowed:
        raise ApiError(400, message, field=field)
    return value


def clean(text: str) -> str:
    """Text as it is kept and shown: no control characters, single spaces, no spaces around."""
    text = re.sub(r"\s+", " ", unicodedata.normalize("NFC", text))
    return "".join(c for c in text if unicodedata.category(c)[0] != "C").strip()


def check_categories(raw) -> list[str]:
    """The categories in the host's order; ApiError for the first problem. The list may be too
    short while the host works on it (an own list starts empty): `categories_ready` is for the start."""
    if not isinstance(raw, list) or not all(isinstance(c, str) for c in raw):
        raise ApiError(400, "Ungültige Kategorien.", field="categories")
    names = [clean(c) for c in raw]
    if len(names) > CATEGORIES_MAX:
        raise ApiError(400, f"Es braucht {CATEGORIES_MIN} bis {CATEGORIES_MAX} Kategorien.", field="categories")
    seen = set()
    for name in names:
        if not name:
            raise ApiError(400, "Eine Kategorie hat keinen Namen.", field="categories")
        if len(name) > CATEGORY_MAX:
            raise ApiError(400, f"Ein Kategorie-Name hat höchstens {CATEGORY_MAX} Zeichen.", field="categories")
        key = compare_key(name)
        if not key or key in seen:
            raise ApiError(400, f"Die Kategorie „{name}“ gibt es schon." if key else "Eine Kategorie hat keinen Namen.", field="categories")
        seen.add(key)
    return names


def categories_ready(names: list[str]) -> bool:
    return CATEGORIES_MIN <= len(names) <= CATEGORIES_MAX


def check_letters(raw) -> tuple[str, ...]:
    if not isinstance(raw, str):
        raise ApiError(400, "Ungültige Buchstaben.", field="letters")
    letters = tuple(sorted({c.upper() for c in raw}))
    if any(c not in LETTERS for c in letters):
        raise ApiError(400, "Ungültige Buchstaben.", field="letters")
    if len(letters) < LETTERS_MIN:
        raise ApiError(400, f"Es braucht mindestens {LETTERS_MIN} Buchstaben.", field="letters")
    return letters


def apply_settings(settings: Settings, changes: dict) -> None:
    """Takes what the host changed; ApiError (and nothing changed) if any of it isn't allowed."""
    new = {}
    if "categories" in changes:
        new["categories"] = check_categories(changes["categories"])
        chosen = changes.get("template")
        new["template"] = chosen if isinstance(chosen, str) and template(chosen) else None
    if "rounds" in changes:
        new["rounds"] = _choice(changes["rounds"], ROUNDS, "rounds", "Diese Rundenzahl gibt es nicht.")
    if "roundSeconds" in changes:
        new["round_seconds"] = _choice(changes["roundSeconds"], ROUND_TIMES, "roundSeconds", "Diese Rundenzeit gibt es nicht.")
    if "voteSeconds" in changes:
        new["vote_seconds"] = _choice(changes["voteSeconds"], VOTE_TIMES, "voteSeconds", "Diese Abstimmungszeit gibt es nicht.")
    if "approval" in changes:
        new["approval"] = _choice(changes["approval"], APPROVALS, "approval", "Diese Zustimmung gibt es nicht.")
    if "stopRule" in changes:
        new["stop_rule"] = _choice(changes["stopRule"], STOP_RULES, "stopRule", "Diese Stopp-Regel gibt es nicht.")
    if "letters" in changes:
        new["letters"] = check_letters(changes["letters"])
    if "repeatLetters" in changes:
        if not isinstance(changes["repeatLetters"], bool):
            raise ApiError(400, "Ungültige Einstellung.", field="repeatLetters")
        new["repeat_letters"] = changes["repeatLetters"]
    for key, value in new.items():
        setattr(settings, key, value)


# ---------- letters ----------


def draw_letter(pool: tuple[str, ...], used: list[str], repeat: bool, rng: random.Random) -> str:
    """The letter of the next round. Without `repeat` none comes twice until all were played; then
    the pool starts anew, without the letter just played (two equal rounds in a row feel broken)."""
    if repeat:
        left = list(pool)
    else:
        cycle = used[len(used) - len(used) % len(pool):]
        left = [c for c in pool if c not in cycle and (cycle or not used or c != used[-1])]
    return rng.choices(left, [HARD_WEIGHT if c in HARD_LETTERS else LETTER_WEIGHT for c in left])[0]


# ---------- answers ----------


def _plain(text: str) -> str:
    """Lower case and without accents, the German umlauts as ae, oe, ue (casefold makes ß ss)."""
    text = re.sub(r"[äöü]", lambda m: {"ä": "ae", "ö": "oe", "ü": "ue"}[m[0]], unicodedata.normalize("NFC", text).casefold())
    return "".join(c for c in unicodedata.normalize("NFKD", text) if not unicodedata.combining(c))


def compare_key(text: str) -> str:
    """Two answers (or category names) are the same if this is: case, accents, spaces and
    punctuation don't matter, so Bär = baer and St. Pauli = st pauli."""
    return "".join(c for c in _plain(text) if c.isalnum())


def starts_with(text: str, letter: str) -> bool:
    """Whether an answer begins with the letter: Ä counts as A, É as E; quotes and such before the
    first letter don't count."""
    first = next((c for c in text if c.isalnum()), "")
    if not first:
        return False
    return unicodedata.normalize("NFKD", first)[0].casefold() == letter.casefold()


def check_answers(raw, count: int) -> list[str]:
    """What a browser sent for the fields of one round."""
    if not isinstance(raw, list) or len(raw) != count or not all(isinstance(a, str) for a in raw):
        raise ApiError(400, "Ungültige Antworten.")
    if any(len(a) > ANSWER_MAX * 2 for a in raw):
        raise ApiError(400, f"Eine Antwort hat höchstens {ANSWER_MAX} Zeichen.")
    return [clean(a)[:ANSWER_MAX] for a in raw]


def rule_of(text: str, letter: str) -> str:
    """"ok": the answer goes to the vote; "empty" or "letter" (wrong first letter): it can't count."""
    if not compare_key(text):
        return "empty"
    return "ok" if starts_with(text, letter) else "letter"


# ---------- votes and points ----------


def required_votes(eligible: int, percent: int) -> int:
    """Approvals an answer needs: ceil(eligible × percent / 100), in whole numbers so that 75 % of
    4 is exactly 3. Never rounded down, and at least one."""
    return max(1, -(-eligible * percent // 100))


def score_round(answers: dict[str, list[str]], votes: dict[tuple[str, int], dict[str, bool]], voters: int, percent: int, letter: str) -> dict:
    """The points of a round: one result per player and category, from the locked answers, the
    votes per (player, category) and `voters`, how many may vote on an answer (everyone fixed when
    the round locked, without its owner). A voter without a vote is simply not among the approvals,
    and the threshold stays. Only approved answers are compared with each other, so a rejected one
    never costs anyone points.

    Returns {player: [result per category]}; deterministic, nothing is changed."""
    required = required_votes(voters, percent)
    out = {pid: [] for pid in answers}
    approved: dict[tuple[int, str], int] = {}
    for pid, texts in answers.items():
        for cat, text in enumerate(texts):
            rule = rule_of(text, letter)
            ballots = votes.get((pid, cat), {}) if rule == "ok" else {}
            yes = sum(1 for v in ballots.values() if v)
            no = len(ballots) - yes
            passed = rule == "ok" and yes >= required
            status = rule if rule != "ok" else "approved" if passed else "rejected"
            out[pid].append({"text": text, "status": status, "yes": yes, "no": no, "missing": voters - yes - no if rule == "ok" else 0, "points": 0})
            if passed:
                key = (cat, compare_key(text))
                approved[key] = approved.get(key, 0) + 1
    for results in out.values():
        for cat, result in enumerate(results):
            if result["status"] == "approved":
                twins = approved[(cat, compare_key(result["text"]))]
                result["status"] = "duplicate" if twins > 1 else "unique"
                result["points"] = POINTS_DUPLICATE if twins > 1 else POINTS_UNIQUE
    return {"required": required, "voters": voters, "players": out}


def places(scores: dict[str, int]) -> dict[str, int]:
    """Equal points share a place; the next place is left out (1, 1, 3)."""
    return {pid: 1 + sum(1 for other in scores.values() if other > score) for pid, score in scores.items()}
