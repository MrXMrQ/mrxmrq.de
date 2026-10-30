# /aio/

A small secret: `/aio/` is a shared pixel universe for the 5" LCD of the operator's Corsair iCUE LINK TITAN II RX LCD, shown by iCUE's iFrame widget. Whoever finds the page changes what the cooler shows, and flies a little ship over it.

Nothing links to it on purpose: no tab, no footer link, not in the sitemap, `noindex` as a tag and a header. Keep it that way; `+layout.svelte` leaves out header and footer here, so the page has nothing to scroll. The page shows no text and no hints either: finding things is the point.

```
browser or LCD ──WS /api/aio/ws/scene──▶ api (aioroutes.py)   the scene in memory only
```

## What is hidden

**Space**, the main world (`space.ts`):

| Find | What everybody sees | Message |
|---|---|---|
| click into space | a comet spirals into the hole, tears along, jets shoot out, the disk flares | `comet` (x, y), feeds the fire |
| the black hole | a shockwave bends the sky across the whole screen | `pulse` |
| the astronaut cat | a somersault and hearts | `pet` |
| the cat, 9 times | it has had enough and races across the screen on a rainbow | `zoom` from the server |
| the moon | it looks back, smiles and winks | `moon` |
| the odd stars in the upper left | a cat's head lights up as a constellation | `constellation` |
| the UFO, every few minutes for some seconds | it beams up the cat, and brings it back | `abduct` |
| your ship into the shadow | it is gone for 4 s, the hole burps | `swallow` |
| the rock with the very small fire | warp to the campfire | `world` |
| keys: ↑ ↑ ↓ ↓ ← → ← → b a | the disk (or the fire) turns into a rainbow for 20 s | `rainbow` |
| the fire reaches 99 | three shockwaves and huge jets; at the campfire fireworks | `full` from the server |

**Campfire**, the world behind the rock (`campfire.ts`): the fire (`log`), the cat (`pet`, also 9 times), the sky (`lantern`) and the moon (`snow`) as before, and new: the window (`window`, a second cat looks out), the door (`door`, somebody waves), the big fir (`owl`, stays a while, then flies off), the chimney (`smoke`, hearts), the frog in the grass (`frog`), and the blue star that doesn't belong (`world`, back to space). After 10 minutes the server brings everybody back to space, so the LCD finds home.

**In the calendar**, by the viewer's clock: on 31 October the moon is a pumpkin, in December the cat wears a hat, at 11:11 and 23:11 shooting stars fall for a minute.

## State

The server keeps `fire` (also what feeds the disk), `snow` and `world`, and a count of pets. `fire` burns from 100 down to its embers in 8 hours; the server keeps it with the time it was set, browsers burn it down themselves with `burn` from `state`, so it costs no traffic. A restart of the api starts at 45. All of it is memory only and nothing belongs to a person, so the Datenschutzerklärung needs no section for it.

Ships: a page sends `move` (0 to 1 across the window) at most ten times a second, the server sends all that moved in one `ships` message, at most ten times a second. A ship disappears 5 s after its last move, so the LCD, which has no pointer, has no ship of its own.

No IP limits, so no IP addresses: a connection may act every 250 ms, the scene takes 20 actions per second in total, 100 connections and 32 ships per message. A full scene or a dropped connection only means the page keeps animating and `GameSocket` keeps trying to reconnect.

`SCENE_VERSION` is in `aioroutes.py` and `world.ts`: raise both when the messages change. A page that hears another version reloads itself, or the LCD would show the old page forever.

## Drawing

Both worlds extend `Stage` (`world.ts`): a canvas at a low resolution scaled by a whole number (at least 180 scene pixels on the short side; the LCD's 1280×720 is 320×180 at scale 4), at 30 fps (6 with `prefers-reduced-motion`).

The black hole is computed, not painted (`blackhole.ts`, tested against the critical distance `3√3 M` and Einstein's `4M/b`). Rays are traced once through the Schwarzschild geometry (`u'' = 3u² − u`), and each pixel stores what it sees: which part of the sky, bent around the hole, or the shadow, and which rings of the disk, in front and bent over the top. A frame then only looks that up, so moving sky and planets (`sky.ts`, a seamless 512×512 tile that drifts) really bend around the hole: the ringed planet comes by about every 6 minutes and closes into an Einstein ring. The disk's rings turn at their own Kepler speed; its left side is brighter because it turns towards the camera. About 6 % of one core in headless Chrome.

Comets follow a fixed path that depends only on where they started, so they arrive at the same time on every screen without any syncing.

## The LCD

The LCD is 720×1280 and installed sideways, so the page sees 1280×720. iCUE's widget takes the address `https://mrxmrq.de/aio/`. It embeds the page in an iframe, which is why nginx leaves out `X-Frame-Options` for `/aio/` only.

Inside the iframe the page's origin stays `mrxmrq.de`, so the WebSocket's origin check passes. Local storage may be blocked there (third-party storage); the page needs none, the language falls back by itself.

## Tests

```bash
cd app/api && .venv/bin/python -m unittest test_aio
cd .. && npm run test:aio    # the physics, the cheat code, the calendar
```
