# mrxmrq.de – Development Workflow

## Start Development Server

```bash
npm run dev -- --host
```

Then open the development server in your browser:

```text
http://<SERVER-IP>:5173
```

This is only intended for local development inside the LAN.

To see real Minecraft stats in development, export them once into `static/data` first (git-ignored):

```bash
npm run stats:dev
```

## Test Production Build

```bash
npm run build
```

If the build completes without errors, the current version is ready to be deployed.

## Deploy New Version

```bash
docker compose up -d --build
```

This will:

1. rebuild the Docker images (`web` and `stats-exporter`)
2. run the SvelteKit production build
3. recreate the containers if required
4. deploy the new version to `https://mrxmrq.de`

## Force Container Recreation

Usually not required:

```bash
docker compose up -d --build --force-recreate
```

## Check Container Status

```bash
docker compose ps
```

## View Logs

```bash
docker compose logs -f
```

## Minecraft Stats

The `/minecraft/` pages are static. Their data comes from the `stats-exporter` container:

- reads every project in `app/projects.json` from `WORLDS_DIR` (mounted read-only)
- pings each server (Server List Ping) for the online list
- caches player heads from mc-heads.net
- writes JSON into the `stats-data` volume, which nginx serves under `/data/`

Minecraft itself only writes stat files on autosave (about every 5 minutes), so values can lag a few minutes.

### Settings (`app/.env`)

| Variable | Default | Meaning |
|---|---|---|
| `WORLDS_DIR` | `/home/server/worlds` | folder containing all Minecraft server folders |
| `STATS_INTERVAL_MINUTES` | `5` | minutes between stat updates |
| `STATS_HEAD_REFRESH_HOURS` | `24` | hours until player heads are downloaded again |
| `STATS_WORLD_DOWNLOADS` | `1` | `0` = build no world zips (existing ones stay) |
| `STATS_WORLD_DOWNLOAD_HOURS` | `24` | hours until the zip of a running project is rebuilt |

Changes take effect with `docker compose up -d`.

### Register a Project

`app/projects.json` has two lists: `groups` (the sections on `/minecraft/`, in display order) and `projects`.

```json
"groups": [
	{ "id": "craft-attack", "name": "Craft Attack", "description": "Die Craft-Attack-Staffeln", "tone": "grass" },
	{ "id": "modded", "name": "Modded", "description": "Server mit Mods wie Fabric, Cobblemon oder Create", "tone": "amethyst" }
]
```

1. Add an entry to `projects`:

   ```json
   {
   	"slug": "ca1",
   	"name": "Craft Attack 1",
   	"short": "CA1",
   	"description": "Paper 26.3 · Staffel 1",
   	"group": "craft-attack",
   	"tone": "grass",
   	"world": "minecraft-craft-attack-1",
   	"server": { "host": "craftattack1", "port": 25565, "hostPort": 25569 },
   	"preset": "vanilla",
   	"highlights": ["playtime", "deaths"],
   	"active": true
   }
   ```

   - `world`: folder name below `WORLDS_DIR`
   - `group`: id from `groups`; projects without a known group appear under "Weitere" (a group's `tone` colours the grass of its separator)
   - `download` (optional): `true` offers the world as zip, `downloadNote` adds a hint like required mods
   - `server.host`/`port`: container name and internal port, reachable through the server's Docker network
   - `server.hostPort`: published port, only used by `npm run stats:dev`
   - `tone`: `grass`, `diamond`, `gold`, `redstone`, `lava`, `sky`, `amethyst`, `pink`, `dirt` or `ender`
   - `preset`: `vanilla` (default metrics below) or `none`
   - `highlights`: totals shown under "Auf einen Blick"
   - `boards` (optional): leaderboards to show; default `playtime`, `diamonds`, `deaths`, `blocks`, `mobkills`, `distance`

2. Add the server's Docker network to `stats-exporter` in `app/docker-compose.yml` (under `services.stats-exporter.networks` and as `external: true` under `networks`). The network has to exist, so start the Minecraft server once before deploying.

3. Deploy with `docker compose up -d --build`.

### Track Your Own Stats

Add a `track` list to a project. Each entry sums **stat paths**, written like the stats file of a player (`world/players/stats/<uuid>.json`, or `world/stats/` on older versions):

```json
"track": [
	{ "label": "Erze abgebaut", "paths": ["mined/*_ore"], "board": "Bergmann" },
	{ "label": "Nether-Erfolge", "paths": ["advancements/nether/*"] },
	{ "label": "Gelaufen", "paths": ["custom/walk_one_cm", "custom/sprint_one_cm"], "divide": 100000, "decimals": 1, "unit": "km" }
]
```

| Path | Meaning |
|---|---|
| `mined/diamond_ore` | one stat (`category/key`) |
| `mined/*` | whole category |
| `custom/*_one_cm` | wildcard, all matches are summed |
| `!custom/fall_one_cm` | subtract matches |
| `advancements` | completed advancements (recipes excluded) |
| `advancements/nether/*` | completed advancements matching a pattern |

Without a namespace, categories mean `minecraft:…` and keys match in any namespace. Write `mod:key` to be exact (useful on modded servers).

Optional fields: `id` (default: from label), `divide`, `decimals`, `unit`, `tone` (default: rotates through the palette), `board` (a title string or `{ "title", "subtitle" }`; adds the metric as a leaderboard). An entry with the `id` of a preset metric replaces it.

The `vanilla` preset provides `playtime`, `diamonds`, `deaths`, `blocks`, `mobkills`, `distance`, `playerkills`, `jumps`, `damage` and `advancements` (see `app/stats-exporter/metrics.mjs`).

### Archive or Remove a Project

| Goal | Steps |
|---|---|
| **Archive** (keep stats, e.g. finished season) | set `"archived": true` in `projects.json`. The last export is frozen: the world is no longer read and the server not pinged. The project stays on `/minecraft/` with an "Archiviert" badge. Afterwards you may delete the world, the server service and its network from `stats-exporter` in `app/docker-compose.yml`. |
| **Hide** temporarily | set `"active": false`. Pages disappear, data is kept. |
| **Remove** completely | delete the entry from `projects.json` and its network from `app/docker-compose.yml`. The exporter deletes the project's data and unused heads on its next run. |

A project can be registered as archived right away: if it has no data yet, the exporter reads its world once (without ping) and freezes the result. So keep the world until the exporter has run once after archiving.

A stopped or paused Minecraft server is no problem: the page shows "Server offline" and the last saved stats.

### World Downloads

Projects with `"download": true` get `<slug>-welt.zip` (served as `/data/<slug>/<slug>-welt.zip`), linked on the project card and page. Player data (inventories, positions, stats, advancements), `session.lock` and the DistantHorizons cache are excluded.

- running projects: rebuilt every `STATS_WORLD_DOWNLOAD_HOURS`
- archived projects: packed once; the zip stays after the world is deleted
- zips are built after the stats update; large worlds take a few minutes
- `"download": false` (or removing the field) deletes the zip

`npm run stats:dev` does not build zips (they would be copied into `build/`).

### Exporter Logs

```bash
docker compose logs -f stats-exporter
```

## Quick Reference

```bash
# Development
npm run stats:dev
npm run dev -- --host

# Test production build
npm run build

# Deploy
docker compose up -d --build
```