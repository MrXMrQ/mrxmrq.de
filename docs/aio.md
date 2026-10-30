# /aio/

A small secret: `/aio/` is a cozy pixel scene for the 5" LCD of the operator's Corsair iCUE LINK TITAN II RX LCD, shown by iCUE's iFrame widget. The scene is shared, so whoever finds the page changes what the cooler shows.

Nothing links to it on purpose: no tab, no footer link, not in the sitemap, `noindex` as a tag and a header. Keep it that way; `+layout.svelte` leaves out header and footer here, so the page has nothing to scroll.

```
browser or LCD ──WS /api/aio/ws/scene──▶ api (aioroutes.py)   the scene in memory only
```

## The scene

What people can do (the sky and the moon, fire and cat are transparent buttons over the canvas):

| Click | What everybody sees | Server |
|---|---|---|
| fire | sparks, the fire grows | `log`: `fire` +12, at most 100; `event` + `state` |
| cat | it wakes up for 6 s, hearts | `pet`: `event` |
| sky | a lantern rises at that spot | `lantern` with `x` (0 to 1 across the screen): `event` |
| moon | snow falls and settles slowly, or melts | `snow`: `state` |

The fire burns from 100 down to its embers in 8 hours and starts at 45 after a restart of the api. The server keeps `fire` with the time it was set and computes the rest; browsers burn it down themselves with `burn` from `state`, so it costs no traffic. All of it is memory only and nothing belongs to a person, so the Datenschutzerklärung needs no section for it.

No IP limits, so no IP addresses: a connection may act every 250 ms, the scene takes 20 actions per second in total and 200 connections. A full scene or a dropped connection only means the page keeps animating and `GameSocket` keeps trying to reconnect.

## Drawing

`src/lib/aio/scene.ts` draws on a canvas with whole-number pixel scaling (at least 180 scene pixels on the short side; the LCD's 1280×720 is 320×180 at scale 4). Sky and land are layers drawn once per resize, in one version without and one with snow, cross-faded by the snow amount. Fire, light, lanterns and particles are drawn at 30 fps (6 with `prefers-reduced-motion`). The composition is made for landscape; in other shapes the sky or the land around the same middle grows.

## The LCD

The LCD is 720×1280 and installed sideways, so the page sees 1280×720. iCUE's widget takes the address `https://mrxmrq.de/aio/`. It embeds the page in an iframe, which is why nginx leaves out `X-Frame-Options` for `/aio/` only.

Inside the iframe the page's origin stays `mrxmrq.de`, so the WebSocket's origin check passes. Local storage may be blocked there (third-party storage); the page needs none, the language falls back by itself.

## Tests

```bash
cd app/api && .venv/bin/python -m unittest test_aio
```
