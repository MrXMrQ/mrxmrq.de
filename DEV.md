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

- reads every project in `projects.json` from `WORLDS_DIR` (default `/home/server/worlds`, mounted read-only)
- pings each server (Server List Ping) for the online list
- caches player heads from mc-heads.net
- writes JSON every 5 minutes into the `stats-data` volume, which nginx serves under `/data/`

Minecraft itself only writes stat files on autosave (about every 5 minutes), so values can lag up to ~10 minutes.

### Register a Project

1. Add an entry to `app/projects.json`:

   ```json
   {
   	"slug": "ca14",
   	"name": "Craft Attack 14",
   	"short": "CA14",
   	"description": "Paper 26.3 · Staffel 14",
   	"tone": "grass",
   	"world": "minecraft-craft-attack-14",
   	"server": { "host": "craftattack14", "port": 25565, "hostPort": 25569 },
   	"preset": "vanilla",
   	"highlights": ["playtime", "deaths"],
   	"boards": ["playtime", "diamonds", "deaths", "blocks", "mobkills", "distance"],
   	"active": true
   }
   ```

   - `world`: folder name below `/home/server/worlds`
   - `server.host`/`port`: container name and internal port, reachable through the server's Docker network
   - `server.hostPort`: published port, only used by `npm run stats:dev`
   - `tone`: one of `grass`, `diamond`, `gold`, `redstone`, `lava`, `sky`, `amethyst`, `pink`, `dirt`, `ender`
   - `boards`: metric ids shown as top-10 leaderboards, `highlights`: totals shown under "Auf einen Blick"

2. Add the server's Docker network to `stats-exporter` in `app/docker-compose.yml` (under `services.stats-exporter.networks` and as `external: true` under `networks`). The network has to exist, so start the Minecraft server once before deploying.

3. Deploy with `docker compose up -d --build`.

### Metrics

Metrics live in `app/stats-exporter/metrics.mjs`. The `vanilla` preset provides `playtime`, `diamonds`, `deaths`, `blocks`, `mobkills`, `distance`, `playerkills`, `jumps`, `damage` and `advancements`. A project can add or override metrics via a `metrics` array in `projects.json`. Example for a modded server (look up the real stat ids in the world's `stats/<uuid>.json` files):

```json
"metrics": [
	{
		"id": "shiny",
		"label": "Shinys gefangen",
		"unit": "",
		"tone": "gold",
		"board": { "title": "Glitzerjäger", "subtitle": "Meiste Shinys" },
		"sources": [{ "stat": "cobblemon:custom", "key": "cobblemon:shinies_captured" }]
	}
]
```

Source types: `key`, `keys` (sum), `suffix` (+ `exclude`), whole category (only `stat`), or `{ "advancements": true }`.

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