"""Realtime building blocks shared by the multiplayer games (Pixel-Quiz, Schach, Pixel-Pasch): room
codes, guest names, finding a seat, the WebSocket's origin check, sending and closing, and the
receive loop with its limits.

A room's state is only ever touched from the event loop, so handlers never race; each game
keeps its own rooms and rules and calls `serve()` for every connection.
"""

import asyncio
import json
import logging
import re
import secrets
import time
from collections.abc import Awaitable, Callable, Container, Iterable
from typing import Any
from urllib.parse import urlsplit

from fastapi import WebSocket, WebSocketDisconnect
from starlette.websockets import WebSocketDisconnected

import db
import security
from errors import ApiError

log = logging.getLogger("uvicorn.error")

MESSAGE_MAX = 32 * 1024
MESSAGES_PER_SECOND = 30
HELLO_TIMEOUT = 10
# no look-alikes (0/O, 1/I), so a code can be read out over voice chat
_CODE = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"
GUEST_NAME = re.compile(r"[A-Za-z0-9ÄÖÜäöüß_ .-]{2,16}")


def code(taken: Container[str], length: int = 6) -> str:
    while True:
        new = "".join(secrets.choice(_CODE) for _ in range(length))
        if new not in taken:
            return new


def guest_name(raw: str | None) -> str:
    """The display name of a guest (no account), or an ApiError for the form's name field."""
    name = re.sub(r"\s+", " ", raw or "").strip()
    if not GUEST_NAME.fullmatch(name):
        raise ApiError(400, "Der Name braucht 2 bis 16 Zeichen: Buchstaben, Ziffern, Leerzeichen, _ . -", field="name")
    return name


def find_seat(seats: Iterable[Any], token: str, user_id: int | None) -> Any:
    """The seat a connection belongs to: by its seat token (only the HMAC is kept, in
    `token_hash`), or by the account of the session (`user_id`). None if it has none here."""
    present = [s for s in seats if s is not None]
    if token:
        token_hash = security.hash_secret(token)
        for seat in present:
            if seat.token_hash and security.same_secret(token_hash, seat.token_hash):
                return seat
    if user_id is not None:
        for seat in present:
            if seat.user_id == user_id:
                return seat
    return None


def gone_accounts(seats: Iterable[Any]) -> list[Any]:
    """Seats whose account was deleted while they sat in a lobby (on the site, or with admin.py from
    another process, so the rooms can't be told). A game stores its accounts: it can't start with these."""
    return [s for s in seats if s is not None and s.user_id is not None and not db.user_by_id(s.user_id)]


def origin_ok(socket: WebSocket) -> bool:
    """Browsers don't apply CORS to WebSockets: only the site itself may connect."""
    origin = socket.headers.get("origin")
    return not origin or urlsplit(origin).netloc == socket.headers.get("host")


async def send(socket: WebSocket | None, message: dict) -> None:
    if socket is None:
        return
    try:
        await socket.send_text(json.dumps(message, separators=(",", ":")))
    except Exception:  # closed in the meantime; the receive loop cleans up
        pass


async def close(socket: WebSocket | None, message: dict | None = None) -> None:
    if socket is None:
        return
    if message:
        await send(socket, message)
    try:
        await socket.close()
    except Exception:
        pass


async def hello(socket: WebSocket) -> dict:
    """The first message (who is connecting), within a few seconds; {} if it isn't an object."""
    text = await asyncio.wait_for(socket.receive_text(), timeout=HELLO_TIMEOUT)
    try:
        msg = json.loads(text)
    except RecursionError:
        return {}
    return msg if isinstance(msg, dict) else {}


async def serve(socket: WebSocket, handle: Callable[[dict], Awaitable[None]]) -> None:
    """Receives JSON objects until the socket closes and hands each one to `handle`. Messages over
    the size or rate limit are dropped; an ApiError goes back to this socket as an error. Ends
    when the browser leaves or the server closed the socket (another window took the seat). Anything
    else that goes wrong with one message stays with that message."""
    window, count = 0.0, 0
    try:
        while True:
            text = await socket.receive_text()
            now = time.monotonic()
            if now - window > 1:
                window, count = now, 0
            count += 1
            if count > MESSAGES_PER_SECOND or len(text) > MESSAGE_MAX:
                continue
            try:
                msg = json.loads(text)
                if not isinstance(msg, dict):
                    raise ApiError(400, "Ungültige Nachricht.")
                await handle(msg)
            except ApiError as err:
                await send(socket, {"type": "error", "error": err.message})
            except (ValueError, RecursionError):
                await send(socket, {"type": "error", "error": "Ungültige Nachricht."})
            except (WebSocketDisconnect, WebSocketDisconnected):
                raise
            except Exception as err:  # a bug or a message nobody expected: the connection stays
                log.error("websocket message failed: %s", type(err).__name__)
                await send(socket, {"type": "error", "error": "Da ist etwas schiefgelaufen. Bitte versuch es später nochmal."})
    except (WebSocketDisconnect, WebSocketDisconnected):
        pass
