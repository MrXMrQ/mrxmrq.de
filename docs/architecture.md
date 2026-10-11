# Architecture

## Overview

```
                    build time                                  runtime
┌────────────────────────────────────┐      ┌──────────────────────────────────────────┐
│ app/projects.json                  │      │ /home/server/worlds/<server>/ (read-only)│
│   ├─▶ SvelteKit prerender          │      │ Minecraft servers (Docker networks)      │
│   │     (one page per project)     │      │ mc-heads.net                             │
│   └─▶ copied into exporter image   │      └───────────────┬──────────────────────────┘
└───────────────┬────────────────────┘                      │
                │                                           ▼
                ▼                              ┌──────────────────────────┐
     ┌────────────────────┐   /data/ (ro)      │ stats-exporter (Node)    │
     │ web (nginx)        │◀───────────────────│ every N minutes          │
     │ static pages       │  volume stats-data │ JSON, heads, world zips  │
     └─────────┬──────────┘                    └──────────────────────────┘
               │ cf-web network
               ▼
     cloudflared ──▶ https://mrxmrq.de ──▶ browser fetches /data/… every 60 s
```

Two containers, both defined in [`app/docker-compose.yml`](../app/docker-compose.yml):

| Service | Image | Purpose |
|---|---|---|
| `web` | [`app/Dockerfile`](../app/Dockerfile): Node build stage → `nginxinc/nginx-unprivileged` | serves the prerendered site and the `stats-data` volume under `/data/` |
| `stats-exporter` | [`app/stats-exporter/Dockerfile`](../app/stats-exporter/Dockerfile): `node:24-alpine` + `zip` | reads worlds, pings servers, writes data into `stats-data` |
| `stats-init` | same image as the exporter | one-shot at start: `chown` of `stats-data` to the exporter user, then exits |

The website never touches the worlds; the exporter never serves anything. They only share the `stats-data` volume (exporter writes, nginx reads).

## Why Static

The site was already a hardened static deployment (read-only nginx, no capabilities). Keeping it static means no server-side code is reachable from the internet. All dynamic parts are plain JSON files that the exporter regenerates; the pages fetch them client-side.

Consequence: pages exist per project at build time (from `projects.json`), but their content updates without a rebuild. Adding or removing a project needs a rebuild; new players and new stats do not.

## Containers

### web

- SvelteKit with `adapter-static`, `prerender = true`, `trailingSlash: 'always'` ([`app/vite.config.ts`](../app/vite.config.ts), [`app/src/routes/+layout.ts`](../app/src/routes/+layout.ts))
- nginx ([`app/nginx.conf`](../app/nginx.conf)):
  - `GET`/`HEAD` only
  - security headers (`nosniff`, `X-Frame-Options: DENY`, referrer and permissions policy), repeated in each `location` because `add_header` there replaces the server-level headers
  - `/data/`: `Cache-Control: no-cache` so stats are always fresh (ETag revalidation)
  - `/data/**.zip`: additionally `Content-Disposition: attachment`
- `read_only: true`, `cap_drop: ALL`, `no-new-privileges`, tmpfs for `/tmp`
- network `cf-web` (external, shared with cloudflared); no published ports

### stats-exporter

- [`app/stats-exporter/exporter.mjs`](../app/stats-exporter/exporter.mjs) (main loop), [`metrics.mjs`](../app/stats-exporter/metrics.mjs) (metric definitions and stat paths), [`slp.mjs`](../app/stats-exporter/slp.mjs) (Server List Ping), [`downloads.mjs`](../app/stats-exporter/downloads.mjs) (world zips)
- Node standard library only, no npm dependencies; the `zip` binary for downloads
- runs as user `node` (uid 1000, can read the world files)
- `read_only: true`, `cap_drop: ALL`, `no-new-privileges`
- mounts `${WORLDS_DIR}` read-only at `/worlds`, `stats-data` at `/out`
- joins the Docker network of each running Minecraft server to ping it; that network also provides internet access for downloading heads
- healthcheck: `/out/projects.json` younger than 3 × `STATS_INTERVAL_MINUTES` + 1 min

## Exporter Run Cycle

Every `STATS_INTERVAL_MINUTES` (and once at start):

1. Read `projects.json`; skip projects with `"active": false`.
2. For each project:
   - **running**: read stats + advancements of every player, compute metrics, ping the server, write `summary.json` and one file per player
   - **archived**: keep the existing `summary.json`; only if none exists, export once without ping
   - errors are logged per project and never stop the others
3. Write `projects.json` (index with status and download info).
4. Clean up: delete data folders of projects no longer listed (only folders containing a `summary.json`), delete heads no project uses.
5. Download missing or outdated heads (`STATS_HEAD_REFRESH_HOURS`).
6. Build world zips that are missing or outdated (`STATS_WORLD_DOWNLOAD_HOURS`; archived projects only once), then update `projects.json` again.

If a run is still busy when the next one is due (large zip), the next one is skipped. All files are written to a temporary name and renamed, so nginx never serves a half-written file.

What the exporter reads from a world:

- `server.properties` → `level-name`
- `<level>/players/stats/*.json` and `<level>/players/advancements/*.json` (26.x), or `<level>/stats/` and `<level>/advancements/` (older)
- `usercache.json`, `whitelist.json`, `ops.json` → player names

It never reads `playerdata`/`players/data` (inventories, positions).

## Data Format

Everything lives in the `stats-data` volume and is served under `/data/`.

```
/data/
├── projects.json                 index for the project list
├── heads/<uuid>.png              cached player heads (64 px)
└── <slug>/
    ├── summary.json              project overview and leaderboard data
    ├── players/<uuid>.json       full stats of one player
    └── <slug>-welt.zip           world download (if enabled)
```

### `projects.json`

```jsonc
[
	{
		"slug": "ca1", "name": "Craft Attack 1", "short": "CA1", "description": "…",
		"tone": "grass", "group": "craft-attack", "archived": false,
		"ok": true,                              // false: export failed / no data
		"updatedAt": "2026-10-11T15:00:00.000Z",
		"players": 12,
		"server": { "reachable": true, "online": 3, "max": 10 },
		"download": { "file": "ca1/ca1-welt.zip", "size": 544713, "updatedAt": "…", "note": "…" }
		// or { "pending": true, "note": "…" } before the zip exists, or null
	}
]
```

### `<slug>/summary.json`

```jsonc
{
	"slug": "ca1",
	"name": "Craft Attack 1",
	"updatedAt": "…",
	"server": { "reachable": true, "online": [{ "name": "MrXMrQ", "uuid": "…" }], "count": 1, "max": 10 },
	"totals": { "players": 12, "playtime": 427.6, "deaths": 169, … },  // sum over all players
	"metrics": [{ "id": "playtime", "label": "Spielzeit", "unit": "h", "decimals": 1, "tone": "gold",
	              "board": { "title": "Dauerzocker", "subtitle": "Meiste Spielzeit" } }, …],
	"boards": ["playtime", "diamonds", …],
	"highlights": ["playtime", "deaths"],
	"players": [{ "uuid": "…", "name": "MrXMrQ", "lastSeen": "…", "values": { "playtime": 106.7, … } }]
}
```

### `<slug>/players/<uuid>.json`

The player entry from `summary.json` plus:

```jsonc
{
	"stats": { "minecraft:custom": { "minecraft:jump": 388, … }, "minecraft:mined": { … }, … },  // raw, as in the world
	"advancements": [{ "id": "minecraft:story/mine_stone", "done": true, "date": "2026-10-11 16:07:17 +0200" }]
}
```

## Server List Ping

[`slp.mjs`](../app/stats-exporter/slp.mjs) implements the Minecraft Java status protocol (handshake + status request over TCP, VarInt-framed). It returns online count, max players and the player sample (names + UUIDs). Timeout: 3 s. No RCON, no credentials. Servers with more online players than the sample size (usually 12) show the correct count but only part of the names.

## Frontend Data Loading

- [`src/lib/minecraft/registry.ts`](../app/src/lib/minecraft/registry.ts) imports `projects.json` at build time (groups, slugs, names, prerender entries).
- [`src/lib/minecraft/api.ts`](../app/src/lib/minecraft/api.ts) fetches `/data/…` with `cache: 'no-cache'`.
- [`src/lib/minecraft/live.svelte.ts`](../app/src/lib/minecraft/live.svelte.ts) (`Live`) wraps a loader in Svelte 5 state (`data`, `error`, `loading`) and refreshes every 60 s while the page is open.
- The player page reads `?name=`/`?uuid=` only in the browser (query parameters are not available while prerendering).

## Security and Privacy

- Public, read-only site: no accounts, cookies, forms or server-side code.
- Both containers are read-only, run without Linux capabilities and with `no-new-privileges`.
- Worlds are mounted read-only into the exporter only.
- Published data: player names, UUIDs, stats, advancements, last activity. Not published: positions, inventories, IPs.
- World zips exclude player data.
- Visitors never contact third parties: fonts are self-hosted, heads are cached by the exporter.
- Minecraft servers are reached only over their internal Docker networks; no RCON password is used.

## Deployment

```bash
cd app
docker compose up -d --build
```

Builds the images and recreates changed containers. Start order: `stats-init` (makes the `stats-data` volume writable for the exporter's non-root user, regardless of which container created it; runs as root with only the `CHOWN` capability, no network, read-only) → `stats-exporter` → `web`. Every network listed for `stats-exporter` must exist (see [docs/minecraft.md](minecraft.md#troubleshooting)).

`app/.dockerignore` keeps `static/data` (local development data) out of the web image; if it ended up there, Docker would copy it into a newly created volume.
