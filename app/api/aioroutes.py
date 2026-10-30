"""The shared scene of /aio/ (see docs/aio.md): one universe for everybody who has the page open, and
one of them is the LCD of an AIO cooler. A black hole with a lot of hidden things, and behind one of
them a campfire world. Everything somebody does appears on all screens at once, every visitor flies
a little ship over them.

Nothing here is personal: the scene lives in memory, a restart of the api starts a new one, and
no IP address is used. So the limits are per connection and for the whole scene, which keeps the
worst case at some extra comets in the sky.
"""

import asyncio
import itertools
import time

from fastapi import APIRouter, WebSocket

import rooms

router = APIRouter(prefix="/api/aio")

# the browser's src/lib/aio/world.ts knows it too: a page from an older deploy reloads itself, or
# the LCD would keep showing it forever
SCENE_VERSION = 2

# the fire of the campfire world, which is also what feeds the black hole
FIRE_START = 45.0
FIRE_MAX = 100.0
FIRE_LOG = 12.0
# reaching this is an event; a full fire that burnt a moment is still the same full fire
FIRE_FULL = 99.0
# from full down to the embers in 8 hours: an LCD that nobody feeds still looks alive
FIRE_BURN_PER_SECOND = FIRE_MAX / (8 * 3600)

WORLDS = ("space", "campfire")
# the campfire is a visit: the LCD finds its way back to the black hole
WORLD_SECONDS = 10 * 60
# the cat has had enough attention after this many pets in a row
ZOOM_PETS = 9

SOCKETS_MAX = 100
ACTION_SECONDS = 0.25
MOVE_SECONDS = 0.1
SWALLOW_SECONDS = 4.0
SHIPS_MAX = 32
SCENE_ACTIONS_PER_SECOND = 20

# what only needs to be shown to everybody
EVENTS = frozenset({"pulse", "moon", "abduct", "constellation", "rainbow", "window", "door", "owl", "smoke", "frog"})


class Scene:
    def __init__(self) -> None:
        self.fire = FIRE_START
        self.fire_at = time.monotonic()
        self.snow = False
        self.world = WORLDS[0]
        self.pets = 0
        self.window = 0.0
        self.actions = 0

    def fire_now(self, now: float) -> float:
        return max(0.0, self.fire - (now - self.fire_at) * FIRE_BURN_PER_SECOND)

    def add_log(self, now: float) -> bool:
        """Feeds the fire; True if this is what filled it up."""
        before = self.fire_now(now)
        self.fire, self.fire_at = min(FIRE_MAX, before + FIRE_LOG), now
        return before < FIRE_FULL <= self.fire

    def pet(self) -> bool:
        """One more pet; True if that was one too many."""
        self.pets += 1
        return self.pets % ZOOM_PETS == 0

    def allow(self, now: float) -> bool:
        """One more action for the whole scene in this second?"""
        if now - self.window > 1:
            self.window, self.actions = now, 0
        self.actions += 1
        return self.actions <= SCENE_ACTIONS_PER_SECOND

    def state(self, now: float) -> dict:
        return {
            "type": "state",
            "scene": SCENE_VERSION,
            "fire": round(self.fire_now(now), 2),
            "burn": FIRE_BURN_PER_SECOND,
            "snow": self.snow,
            "world": self.world,
        }


scene = Scene()
sockets: set[WebSocket] = set()
ship_ids = itertools.count(1)
moves: dict[int, tuple[float, float]] = {}
flushing = False
world_timer: asyncio.TimerHandle | None = None
tasks: set[asyncio.Task] = set()


def _later(work) -> None:
    task = asyncio.ensure_future(work)
    tasks.add(task)
    task.add_done_callback(tasks.discard)


async def _broadcast(*messages: dict) -> None:
    for message in messages:
        await asyncio.gather(*(rooms.send(socket, message) for socket in sockets))


def _spot(raw: object) -> float | None:
    """A place on the screen, 0 to 1 across it; None if it isn't such a number."""
    if isinstance(raw, bool) or not isinstance(raw, (int, float)) or not 0 <= raw <= 1:
        return None
    return round(raw, 3)


async def _flush_moves() -> None:
    """All ships that moved go out together, ten times a second at most."""
    global flushing
    await asyncio.sleep(MOVE_SECONDS)
    flushing = False
    ships = [[ship, x, y] for ship, (x, y) in list(moves.items())[:SHIPS_MAX]]
    moves.clear()
    await _broadcast({"type": "ships", "ships": ships})


def _move(ship: int, msg: dict) -> None:
    global flushing
    x, y = _spot(msg.get("x")), _spot(msg.get("y"))
    if x is None or y is None:
        return
    moves[ship] = (x, y)
    if not flushing:
        flushing = True
        _later(_flush_moves())


async def _go_home() -> None:
    global world_timer
    world_timer = None
    scene.world = WORLDS[0]
    await _broadcast(scene.state(time.monotonic()))


def _switch_world() -> None:
    global world_timer
    if world_timer:
        world_timer.cancel()
        world_timer = None
    scene.world = WORLDS[1] if scene.world == WORLDS[0] else WORLDS[0]
    if scene.world != WORLDS[0]:
        world_timer = asyncio.get_running_loop().call_later(WORLD_SECONDS, lambda: _later(_go_home()))


async def _feed(now: float, event: dict) -> None:
    full = scene.add_log(now)
    await _broadcast(event, *([{"type": "event", "kind": "full"}] if full else []), scene.state(now))


async def _action(msg: dict) -> None:
    now = time.monotonic()
    kind = msg.get("type")
    if not isinstance(kind, str):
        return
    if kind == "log" and scene.allow(now):
        await _feed(now, {"type": "event", "kind": "log"})
    elif kind == "comet":
        x, y = _spot(msg.get("x")), _spot(msg.get("y"))
        if x is not None and y is not None and scene.allow(now):
            await _feed(now, {"type": "event", "kind": "comet", "x": x, "y": y})
    elif kind == "lantern":
        x = _spot(msg.get("x"))
        if x is not None and scene.allow(now):
            await _broadcast({"type": "event", "kind": "lantern", "x": x})
    elif kind == "pet" and scene.allow(now):
        await _broadcast({"type": "event", "kind": "zoom" if scene.pet() else "pet"})
    elif kind == "snow" and scene.allow(now):
        scene.snow = not scene.snow
        await _broadcast(scene.state(now))
    elif kind == "world" and scene.allow(now):
        _switch_world()
        await _broadcast(scene.state(now))
    elif kind in EVENTS and scene.allow(now):
        await _broadcast({"type": "event", "kind": kind})


@router.websocket("/ws/scene")
async def watch(socket: WebSocket):
    if not rooms.origin_ok(socket) or len(sockets) >= SOCKETS_MAX:
        await socket.close(code=1008)
        return
    await socket.accept()
    sockets.add(socket)
    ship = next(ship_ids)
    acted = moved = swallowed = 0.0

    async def handle(msg: dict) -> None:
        nonlocal acted, moved, swallowed
        now = time.monotonic()
        kind = msg.get("type")
        if kind == "ping":
            await rooms.send(socket, {"type": "pong"})
        elif kind == "move":
            if now - moved >= MOVE_SECONDS:
                moved = now
                _move(ship, msg)
        elif kind == "swallow":
            # flying to the hole to click it goes through its shadow: this must not eat the click
            if now - swallowed >= SWALLOW_SECONDS and scene.allow(now):
                swallowed = now
                await _broadcast({"type": "event", "kind": "swallow"})
        elif now - acted >= ACTION_SECONDS:
            acted = now
            await _action(msg)

    try:
        await rooms.send(socket, scene.state(time.monotonic()) | {"you": ship})
        await rooms.serve(socket, handle)
    finally:
        sockets.discard(socket)
