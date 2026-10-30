# /aio1/, /aio2/, /aio3/

A small secret: three pixel-art scenes for the 5" LCD of the operator's Corsair iCUE LINK TITAN II RX LCD, shown by iCUE's iFrame widget. Each is one shared world: whoever finds the page changes what its screens show, and the LCD is one of them when iCUE shows that page.

Nothing links to them on purpose: no tab, no footer link, not in the sitemap, `noindex` as a tag and a header. Keep it that way; `+layout.svelte` leaves out header and footer here, so the pages have nothing to scroll.

```
browser or LCD ──WS /api/aio/ws/<world>──▶ api (aioroutes.py)   the scenes in memory only
```

Each page has three or four interactions, and each of them should make sense in its world. The worlds know nothing of each other.

## The worlds

| Page | World | Click | What everybody sees | Message |
|---|---|---|---|---|
| `/aio1/` | `house`: campfire and cabin at night | fire | sparks, the fire grows | `log` |
| | | cat | it wakes up, hearts | `pet` |
| | | sky | a lantern rises at that spot | `lantern` (x) |
| | | moon | snow falls and settles, or melts | `snow` |
| `/aio2/` | `space`: a black hole, a cat in a space suit watches from its rock | space | a star falls in along a slow spiral and feeds the disk, which stays brighter | `star` (x, y) |
| | | black hole | time almost stops for some seconds, the picture gets a little colder | `slow` |
| | | cat | it waves, hearts | `pet` |
| `/aio3/` | `gold`: a knight and a cat at a fire under a golden tree | fire | sparks, the fire grows | `log` |
| | | knight | he stands up and rejoices with both arms in the air | `praise` |
| | | cat | it sits up, hearts | `pet` |
| | | tree | it lights up and lets its leaves rain | `leaves` |

`/aio3/` is a love letter to Dark Souls and Elden Ring, and only that: all of it is drawn here, no names, logos or assets of the games (the same reason Kniffel is called Pixel-Pasch).

## State

The server keeps per world `fire` (in space what feeds the disk) and `snow`. `fire` burns from 100 down to its embers in 8 hours; the server keeps it with the time it was set, browsers burn it down themselves with `burn` from `state`, so it costs no traffic. A restart of the api starts at 45. All of it is memory only and nothing belongs to a person, so the Datenschutzerklärung needs no section for it.

No IP limits, so no IP addresses: a connection may act every 250 ms, a world takes 20 actions per second in total and 100 connections. A full world or a dropped connection only means the page keeps animating and `GameSocket` keeps trying to reconnect. `WORLDS` in `aioroutes.py` says what can be done where.

`SCENE_VERSION` is in `aioroutes.py` and `world.ts`: raise both when the messages change. A page that hears another version reloads itself, or the LCD would show the old page forever.

## Drawing

All worlds extend `Stage` (`world.ts`): a canvas at a low resolution scaled by a whole number (at least 180 scene pixels on the short side; the LCD's 1280×720 is 320×180 at scale 4), at 30 fps (6 with `prefers-reduced-motion`). What stays still is drawn once per resize. `/aio2/` runs at the refresh rate of the screen on a canvas of real pixels (`smooth` in `Stage`), because its stars move slower than a scene pixel can show: a scene pixel is four real ones on the LCD, and a step that big reads as stutter. `Scene.svelte` is the page around a world: the WebSocket and the buttons over the canvas, which a world describes with its `spots`. The cursor stays the normal one. `flame.ts` is the fire of `/aio1/` and `/aio3/`.

The black hole is computed, not painted (`blackhole.ts`, tested against the critical distance `3√3 M` and Einstein's `4M/b`). Rays are traced once through the Schwarzschild geometry (`u'' = 3u² − u`), and each pixel stores what it sees: which part of the sky, bent around the hole, or the shadow, and which rings of the disk, in front and bent over the top. A frame then only looks that up, so the disk and the slowly drifting sky (`sky.ts`, a seamless 512×512 tile that fades from one whole pixel to the next) really bend around the hole. The stars are a list in front of that tile, faster the brighter they are. They run the same bend backwards (`imagesOf`): each has an image on its own side of the hole and a small one bent around it, which shrinks away towards the shadow. A falling star and its trail are pixel art in whole scene pixels, the end of the trail thinning out. They are drawn over the disk and pass behind the black shadow on the far side, pixel by pixel, so only what can be seen ever hides them. Once a star has fallen in, its trail runs out behind it. It is calm on purpose: the inner edge of the disk turns once in 12 s, nothing shakes. A star's path depends only on where it started, so it arrives at the same time on every screen.

## The LCD

The LCD is 720×1280 and installed sideways, so the pages see 1280×720. iCUE's widget takes the address, for example `https://mrxmrq.de/aio1/`. It embeds the page in an iframe, which is why nginx leaves out `X-Frame-Options` for these pages only.

Inside the iframe the page's origin stays `mrxmrq.de`, so the WebSocket's origin check passes. Local storage may be blocked there (third-party storage); the pages need none, the language falls back by itself.

## Tests

```bash
cd app/api && .venv/bin/python -m unittest test_aio
cd .. && npm run test:aio    # the physics of the black hole
```
