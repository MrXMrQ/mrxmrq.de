"""The shared scenes of /aio1/ to /aio3/ (see docs/aio.md): each is one small world for everybody who
has its page open, and one of them may be the LCD of an AIO cooler. What somebody does there
appears on all its screens at once.

Nothing here is personal: the scenes live in memory, a restart of the api starts them anew, and
no IP address is used. So the limits are per connection and per scene, which keeps the worst case
at some extra lanterns in the sky.
"""

import asyncio
import time

from fastapi import APIRouter, WebSocket

import rooms

router = APIRouter(prefix="/api/aio")

# the browser's src/lib/aio/world.ts knows it too: a page from an older deploy reloads itself, or
# the LCD would keep showing it forever
SCENE_VERSION = 4

# what can be done in each world: a campfire, a black hole, a bonfire under the golden tree
WORLDS = {
    "house": frozenset({"log", "pet", "lantern", "snow"}),
    "space": frozenset({"star", "pet", "slow"}),
    "gold": frozenset({"log", "pet", "praise", "leaves"}),
}

# what keeps a world going: a fire, or what falls into the black hole
FIRE_START = 45.0
FIRE_MAX = 100.0
FIRE_LOG = 12.0
# from full down to the embers in 8 hours: an LCD that nobody feeds still looks alive
FIRE_BURN_PER_SECOND = FIRE_MAX / (8 * 3600)

SOCKETS_MAX = 100
ACTION_SECONDS = 0.25
SCENE_ACTIONS_PER_SECOND = 20


class Scene:
    def __init__(self, actions: frozenset[str]) -> None:
        self.actions = actions
        self.sockets: set[WebSocket] = set()
        self.fire = FIRE_START
        self.fire_at = time.monotonic()
        self.snow = False
        self.window = 0.0
        self.count = 0

    def fire_now(self, now: float) -> float:
        return max(0.0, self.fire - (now - self.fire_at) * FIRE_BURN_PER_SECOND)

    def add_log(self, now: float) -> None:
        self.fire, self.fire_at = min(FIRE_MAX, self.fire_now(now) + FIRE_LOG), now

    def allow(self, now: float) -> bool:
        """One more action for the whole scene in this second?"""
        if now - self.window > 1:
            self.window, self.count = now, 0
        self.count += 1
        return self.count <= SCENE_ACTIONS_PER_SECOND

    def state(self, now: float) -> dict:
        return {
            "type": "state",
            "scene": SCENE_VERSION,
            "fire": round(self.fire_now(now), 2),
            "burn": FIRE_BURN_PER_SECOND,
            "snow": self.snow,
        }

    async def broadcast(self, *messages: dict) -> None:
        for message in messages:
            await asyncio.gather(*(rooms.send(socket, message) for socket in self.sockets))


scenes = {name: Scene(actions) for name, actions in WORLDS.items()}


def _spot(raw: object) -> float | None:
    """A place on the screen, 0 to 1 across it; None if it isn't such a number."""
    if isinstance(raw, bool) or not isinstance(raw, (int, float)) or not 0 <= raw <= 1:
        return None
    return round(raw, 3)


async def _action(scene: Scene, msg: dict) -> None:
    now = time.monotonic()
    kind = msg.get("type")
    if not isinstance(kind, str) or kind not in scene.actions:
        return
    x, y = _spot(msg.get("x")), _spot(msg.get("y"))
    if (kind == "lantern" and x is None) or (kind == "star" and (x is None or y is None)):
        return
    if not scene.allow(now):
        return
    if kind == "log":
        scene.add_log(now)
        await scene.broadcast({"type": "event", "kind": kind}, scene.state(now))
    elif kind == "star":
        scene.add_log(now)
        await scene.broadcast({"type": "event", "kind": kind, "x": x, "y": y}, scene.state(now))
    elif kind == "lantern":
        await scene.broadcast({"type": "event", "kind": kind, "x": x})
    elif kind == "snow":
        scene.snow = not scene.snow
        await scene.broadcast(scene.state(now))
    else:
        await scene.broadcast({"type": "event", "kind": kind})


@router.websocket("/ws/{world}")
async def watch(socket: WebSocket, world: str):
    scene = scenes.get(world)
    if scene is None or not rooms.origin_ok(socket) or len(scene.sockets) >= SOCKETS_MAX:
        await socket.close(code=1008)
        return
    await socket.accept()
    scene.sockets.add(socket)
    last = 0.0

    async def handle(msg: dict) -> None:
        nonlocal last
        now = time.monotonic()
        if msg.get("type") == "ping":
            await rooms.send(socket, {"type": "pong"})
        elif now - last >= ACTION_SECONDS:
            last = now
            await _action(scene, msg)

    try:
        await rooms.send(socket, scene.state(time.monotonic()))
        await rooms.serve(socket, handle)
    finally:
        scene.sockets.discard(socket)
