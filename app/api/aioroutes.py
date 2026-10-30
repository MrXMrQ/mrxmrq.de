"""The shared scene of /aio/ (see docs/aio.md): one campfire for everybody who has the page open, and
one of them is the LCD of an AIO cooler. Visitors put wood on the fire, pet the cat, let lanterns
rise and switch the snow; a WebSocket shows it to all of them at once.

Nothing here is personal: the scene lives in memory, a restart of the api lights a new fire, and
no IP address is used. So the limits are per connection and for the whole scene, which keeps the
worst case at some extra lanterns in the sky.
"""

import asyncio
import time

from fastapi import APIRouter, WebSocket

import rooms

router = APIRouter(prefix="/api/aio")

FIRE_START = 45.0
FIRE_MAX = 100.0
FIRE_LOG = 12.0
# a full fire is down to its embers after 8 hours: an LCD that nobody feeds still looks alive
FIRE_BURN_PER_SECOND = FIRE_MAX / (8 * 3600)

SOCKETS_MAX = 200
ACTION_SECONDS = 0.25
SCENE_ACTIONS_PER_SECOND = 20


class Scene:
    def __init__(self) -> None:
        self.fire = FIRE_START
        self.fire_at = time.monotonic()
        self.snow = False
        self.window = 0.0
        self.actions = 0

    def fire_now(self, now: float) -> float:
        return max(0.0, self.fire - (now - self.fire_at) * FIRE_BURN_PER_SECOND)

    def add_log(self, now: float) -> None:
        self.fire, self.fire_at = min(FIRE_MAX, self.fire_now(now) + FIRE_LOG), now

    def allow(self, now: float) -> bool:
        """One more action for the whole scene in this second?"""
        if now - self.window > 1:
            self.window, self.actions = now, 0
        self.actions += 1
        return self.actions <= SCENE_ACTIONS_PER_SECOND

    def state(self, now: float) -> dict:
        return {"type": "state", "fire": round(self.fire_now(now), 2), "burn": FIRE_BURN_PER_SECOND, "snow": self.snow}


scene = Scene()
sockets: set[WebSocket] = set()


async def _broadcast(*messages: dict) -> None:
    for message in messages:
        await asyncio.gather(*(rooms.send(socket, message) for socket in sockets))


def _spot(raw: object) -> float | None:
    """Where a lantern rises, 0 to 1 across the screen; None if it isn't such a number."""
    if isinstance(raw, bool) or not isinstance(raw, (int, float)) or not 0 <= raw <= 1:
        return None
    return round(raw, 3)


async def _action(msg: dict) -> None:
    now = time.monotonic()
    kind = msg.get("type")
    if kind == "log" and scene.allow(now):
        scene.add_log(now)
        await _broadcast({"type": "event", "kind": "log"}, scene.state(now))
    elif kind == "pet" and scene.allow(now):
        await _broadcast({"type": "event", "kind": "pet"})
    elif kind == "lantern" and (x := _spot(msg.get("x"))) is not None and scene.allow(now):
        await _broadcast({"type": "event", "kind": "lantern", "x": x})
    elif kind == "snow" and scene.allow(now):
        scene.snow = not scene.snow
        await _broadcast(scene.state(now))


@router.websocket("/ws/scene")
async def watch(socket: WebSocket):
    if not rooms.origin_ok(socket) or len(sockets) >= SOCKETS_MAX:
        await socket.close(code=1008)
        return
    await socket.accept()
    sockets.add(socket)
    last = 0.0

    async def handle(msg: dict) -> None:
        nonlocal last
        now = time.monotonic()
        if msg.get("type") == "ping":
            await rooms.send(socket, {"type": "pong"})
        elif now - last >= ACTION_SECONDS:
            last = now
            await _action(msg)

    try:
        await rooms.send(socket, scene.state(time.monotonic()))
        await rooms.serve(socket, handle)
    finally:
        sockets.discard(socket)
