"""Pixel-Quiz boards: the question format, importing it (JSON, or ZIP with images) and presets.

The format is the one of the original Jeopardy-X-Quizduell project, plus optional rounds:

    {"board_name": "…", "categories": [{"name": "…", "questions": [
        {"type": "text" | "image" | "mix", "text": "…", "answer": "…",
         "value": 100, "image_main": "bird.png", "hints": ["a.png", "b.png"]}]}]}

or {"board_name": "…", "rounds": [{"categories": […]}, {"categories": […]}]}. Values are the
base values of round 1 (100 · position if missing); round 2 counts double.

Images come in the same ZIP as the JSON and are matched by file name (paths are ignored, so
"/images/example/bird.png" finds bird.png). They are checked by their first bytes, renamed to
random names and kept in MEDIA_DIR/<lobby>/ only as long as the lobby exists.
"""

import io
import json
import os
import re
import secrets
import shutil
import zipfile

from errors import ApiError

# next to the database (/data/quiz-media in the container, .dev-data/quiz-media locally)
MEDIA_DIR = os.environ.get("QUIZ_MEDIA_DIR") or os.path.join(
    os.path.dirname(os.environ.get("ACCOUNTS_DB", "/data/accounts.db")) or ".", "quiz-media"
)
PRESET_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "quiz-presets")

ROUNDS = (1, 2)
CATEGORIES = (2, 6)
QUESTIONS = (3, 5)
TEXT_MAX = 300
ANSWER_MAX = 200
NAME_MAX = 40
VALUE_MAX = 10_000
HINTS_MAX = 4
IMAGE_MAX = 2 * 1024 * 1024
MEDIA_MAX = 15 * 1024 * 1024
UPLOAD_MAX = 20 * 1024 * 1024
FILES_MAX = 200
TYPES = ("text", "image", "mix")

# first bytes of the allowed image types -> (MIME type, file extension)
_MAGIC = (
    (b"\x89PNG\r\n\x1a\n", "image/png", "png"),
    (b"\xff\xd8\xff", "image/jpeg", "jpg"),
    (b"GIF87a", "image/gif", "gif"),
    (b"GIF89a", "image/gif", "gif"),
)


def image_type(data: bytes) -> tuple[str, str] | None:
    for magic, mime, ext in _MAGIC:
        if data.startswith(magic):
            return mime, ext
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "image/webp", "webp"
    return None


def _text(value, what: str, limit: int, required: bool = True) -> str:
    if value is None and not required:
        return ""
    if not isinstance(value, (str, int, float)) or isinstance(value, bool):
        raise ApiError(400, f"{what} fehlt oder ist kein Text.")
    text = re.sub(r"\s+", " ", str(value)).strip()
    if required and not text:
        raise ApiError(400, f"{what} ist leer.")
    if len(text) > limit:
        raise ApiError(400, f"{what} ist zu lang (höchstens {limit} Zeichen).")
    return text


def _between(items, what: str, low_high: tuple[int, int]) -> list:
    low, high = low_high
    if not isinstance(items, list) or not low <= len(items) <= high:
        raise ApiError(400, f"{what}: {low} bis {high} erwartet.")
    return items


class _Images:
    """Uploaded image files by name, handed out under random names as the board uses them."""

    def __init__(self, files: dict[str, bytes]):
        self.files = {name.lower(): data for name, data in files.items()}
        self.used: dict[str, dict] = {}  # file name -> {"name", "mime", "data"}

    def take(self, ref, where: str) -> str:
        if not isinstance(ref, str) or not ref.strip():
            raise ApiError(400, f"{where}: Bildname fehlt.")
        name = ref.replace("\\", "/").rsplit("/", 1)[-1].lower()
        if name in self.used:
            return self.used[name]["name"]
        data = self.files.get(name)
        if data is None:
            raise ApiError(400, f"{where}: Bild „{name}“ fehlt (als JSON mit Bildern bitte eine ZIP-Datei hochladen).")
        kind = image_type(data)
        if not kind:
            raise ApiError(400, f"Bild „{name}“ ist kein PNG, JPEG, WebP oder GIF.")
        if len(data) > IMAGE_MAX:
            raise ApiError(400, f"Bild „{name}“ ist größer als {IMAGE_MAX // (1024 * 1024)} MB.")
        mime, ext = kind
        self.used[name] = {"name": f"{secrets.token_hex(16)}.{ext}", "mime": mime, "data": data}
        if sum(len(m["data"]) for m in self.used.values()) > MEDIA_MAX:
            raise ApiError(400, f"Alle Bilder zusammen dürfen höchstens {MEDIA_MAX // (1024 * 1024)} MB haben.")
        return self.used[name]["name"]


def _question(raw, position: int, images: _Images, where: str) -> dict:
    if not isinstance(raw, dict):
        raise ApiError(400, f"{where}: Frage ist kein Objekt.")
    kind = raw.get("type", "text")
    if kind not in TYPES:
        raise ApiError(400, f"{where}: Typ muss text, image oder mix sein.")
    value = raw.get("value", 100 * position)
    if not isinstance(value, int) or isinstance(value, bool) or not 1 <= value <= VALUE_MAX:
        raise ApiError(400, f"{where}: Punktwert muss eine Zahl von 1 bis {VALUE_MAX} sein.")
    question = {
        "type": kind,
        "text": _text(raw.get("text"), f"{where}: Fragetext", TEXT_MAX, required=kind == "text"),
        "answer": _text(raw.get("answer"), f"{where}: Antwort", ANSWER_MAX),
        "value": value,
        "image": None,
        "hints": [],
    }
    if kind in ("image", "mix"):
        question["image"] = images.take(raw.get("image_main"), where)
    if kind == "mix":
        hints = raw.get("hints", [])
        if not isinstance(hints, list) or len(hints) > HINTS_MAX:
            raise ApiError(400, f"{where}: höchstens {HINTS_MAX} Hinweisbilder.")
        question["hints"] = [images.take(h, where) for h in hints]
    return question


def _round(raw, number: int, images: _Images) -> dict:
    if not isinstance(raw, dict):
        raise ApiError(400, f"Runde {number} ist kein Objekt.")
    categories = []
    for c, cat in enumerate(_between(raw.get("categories"), f"Runde {number}, Kategorien", CATEGORIES), 1):
        if not isinstance(cat, dict):
            raise ApiError(400, f"Runde {number}, Kategorie {c} ist kein Objekt.")
        name = _text(cat.get("name"), f"Runde {number}, Kategorie {c}: Name", NAME_MAX)
        questions = _between(cat.get("questions"), f"Kategorie „{name}“, Fragen", QUESTIONS)
        categories.append({
            "name": name,
            "questions": [_question(q, i, images, f"„{name}“, Frage {i}") for i, q in enumerate(questions, 1)],
        })
    return {"categories": categories}


def parse(data, files: dict[str, bytes] | None = None) -> tuple[dict, list[dict]]:
    """A board from its JSON (and the uploaded image files): the board as the game uses it, and
    the images it needs ({"name", "mime", "data"} with their random names)."""
    if not isinstance(data, dict):
        raise ApiError(400, "Das Board muss ein JSON-Objekt sein.")
    images = _Images(files or {})
    rounds = data["rounds"] if "rounds" in data else [{"categories": data.get("categories")}]
    board = {
        "name": _text(data.get("board_name") or data.get("name") or "Pixel-Quiz", "Board-Name", NAME_MAX),
        "rounds": [_round(r, n, images) for n, r in enumerate(_between(rounds, "Runden", ROUNDS), 1)],
    }
    return board, list(images.used.values())


def read_upload(body: bytes, content_type: str) -> tuple[dict, list[dict]]:
    """An uploaded board: plain JSON, or a ZIP with one JSON file and the images."""
    if len(body) > UPLOAD_MAX:
        raise ApiError(413, f"Die Datei ist größer als {UPLOAD_MAX // (1024 * 1024)} MB.")
    if body[:4] == b"PK\x03\x04" or "zip" in content_type:
        return _read_zip(body)
    try:
        data = json.loads(body.decode("utf-8-sig"))
    except (UnicodeDecodeError, ValueError):
        raise ApiError(400, "Das ist kein gültiges JSON.") from None
    return parse(data)


def _read_zip(body: bytes) -> tuple[dict, list[dict]]:
    try:
        archive = zipfile.ZipFile(io.BytesIO(body))
        entries = [i for i in archive.infolist() if not i.is_dir()]
    except zipfile.BadZipFile:
        raise ApiError(400, "Das ist keine gültige ZIP-Datei.") from None
    # skip what macOS and editors leave behind; paths inside never matter
    entries = [i for i in entries if "__MACOSX" not in i.filename and not os.path.basename(i.filename).startswith(".")]
    if len(entries) > FILES_MAX:
        raise ApiError(400, "Die ZIP-Datei enthält zu viele Dateien.")
    # a ZIP bomb announces small files and unpacks huge ones: check the sizes, read with a cap
    if sum(i.file_size for i in entries) > UPLOAD_MAX + MEDIA_MAX:
        raise ApiError(413, "Die ZIP-Datei ist entpackt zu groß.")
    boards = [i for i in entries if i.filename.lower().endswith(".json")]
    if len(boards) != 1:
        raise ApiError(400, "Die ZIP-Datei braucht genau eine JSON-Datei mit dem Board.")
    files: dict[str, bytes] = {}
    try:
        for info in entries:
            limit = 1024 * 1024 if info in boards else IMAGE_MAX
            with archive.open(info) as f:
                data = f.read(limit + 1)
            if len(data) > limit:
                raise ApiError(413, f"„{os.path.basename(info.filename)}“ ist zu groß.")
            if info not in boards:
                files[os.path.basename(info.filename)] = data
        with archive.open(boards[0]) as f:
            text = f.read(1024 * 1024).decode("utf-8-sig")
    except (zipfile.BadZipFile, RuntimeError, OSError, EOFError):
        raise ApiError(400, "Die ZIP-Datei ist beschädigt oder verschlüsselt.") from None
    except UnicodeDecodeError:
        raise ApiError(400, "Die JSON-Datei ist nicht UTF-8.") from None
    try:
        data = json.loads(text)
    except ValueError:
        raise ApiError(400, "Die JSON-Datei in der ZIP ist kein gültiges JSON.") from None
    return parse(data, files)


def summary(board: dict) -> dict:
    """Name and shape of a board (for the setup page), without questions or answers."""
    return {
        "name": board["name"],
        "rounds": [[{"name": c["name"], "questions": len(c["questions"])} for c in r["categories"]] for r in board["rounds"]],
        "images": sum(1 for r in board["rounds"] for c in r["categories"] for q in c["questions"] if q["image"]),
    }


# ---------- presets ----------


def _load_presets() -> dict[str, dict]:
    presets = {}
    if not os.path.isdir(PRESET_DIR):
        return presets
    for file in sorted(os.listdir(PRESET_DIR)):
        if file.endswith(".json"):
            with open(os.path.join(PRESET_DIR, file), encoding="utf-8") as f:
                board, media = parse(json.load(f))
            assert not media, "presets are text only"
            presets[file[:-5]] = board
    return presets


PRESETS = _load_presets()


def preset(preset_id: str) -> dict:
    board = PRESETS.get(preset_id)
    if not board:
        raise ApiError(404, "Dieses Preset gibt es nicht.")
    return board


def presets() -> list[dict]:
    return [{"id": pid, **summary(board)} for pid, board in PRESETS.items()]


# ---------- stored images ----------

_SAFE = re.compile(r"[0-9a-f]{32}\.(png|jpg|gif|webp)")


def store(lobby_id: str, media: list[dict]) -> None:
    folder = os.path.join(MEDIA_DIR, lobby_id)
    remove(lobby_id)
    if not media:
        return
    os.makedirs(folder, exist_ok=True)
    for m in media:
        with open(os.path.join(folder, m["name"]), "wb") as f:
            f.write(m["data"])


def media_path(lobby_id: str, name: str) -> str | None:
    if not re.fullmatch(r"[A-Za-z0-9]{1,16}", lobby_id) or not _SAFE.fullmatch(name):
        return None
    path = os.path.join(MEDIA_DIR, lobby_id, name)
    return path if os.path.isfile(path) else None


def remove(lobby_id: str) -> None:
    shutil.rmtree(os.path.join(MEDIA_DIR, lobby_id), ignore_errors=True)


def purge() -> None:
    """Images of lobbies from before a restart: the lobbies are gone, so are their images."""
    shutil.rmtree(MEDIA_DIR, ignore_errors=True)
