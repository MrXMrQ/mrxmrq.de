# Minecraft Stats

How the `/minecraft/` section works and how to manage it. Everything is configured in two places:

- [`app/projects.json`](../app/projects.json): which projects exist, how they are grouped, what is tracked
- `app/.env`: global settings (paths, intervals)

Changes to `projects.json` need a rebuild: `docker compose up -d --build` in `app/`.

## Contents

- [Pages](#pages)
- [Settings (`.env`)](#settings-env)
- [`projects.json` Reference](#projectsjson-reference)
- [Register a New Server](#register-a-new-server)
- [Tracking Stats with Paths](#tracking-stats-with-paths)
- [Leaderboards and Highlights](#leaderboards-and-highlights)
- [Events and Server Logs](#events-and-server-logs)
- [Fun Facts](#fun-facts)
- [Extra Stats and Favourites](#extra-stats-and-favourites)
- [German Names](#german-names)
- [Archive, Hide, Remove](#archive-hide-remove)
- [World Downloads](#world-downloads)
- [Players and Whitelist](#players-and-whitelist)
- [Server Offline, Paused or Stopped](#server-offline-paused-or-stopped)
- [Local Development](#local-development)
- [Troubleshooting](#troubleshooting)

## Pages

| Route | Content |
|---|---|
| `/minecraft/` | totals, a "Läuft gerade" card per running server (players online, key figures), then one band per group with project cards; running projects before archived ones; quick download |
| `/minecraft/<slug>/` | built like a server page on craftattack.one: header with status and world download, "Auf einen Blick" (online, players, highlights), "Wusstest du?" fun facts, "Gerade online", "Letzte Events", the leaderboards, footer with links, all projects and all players |
| `/minecraft/<slug>/spieler/?name=<Name>` | one player: header (online since …, first join, #1 stickers), stats with rank, "Noch mehr Zahlen", "Spielverhalten" (play time per hour, sessions, ratios), "Lieblinge", "Zuletzt passiert", and all raw stats and advancements behind "Alle Statistiken"; `?uuid=` works too |

Pages are prerendered for every project in `projects.json`. Their data is loaded in the browser from `/data/` and refreshed every 60 seconds, so new stats appear without a rebuild.

## Settings (`.env`)

`app/.env` (template: `app/.env.example`) is read by Docker Compose.

| Variable | Default | Meaning |
|---|---|---|
| `WEB_CONTAINER_NAME` | – | name of the web container; the exporter is called `<name>-stats` |
| `WEB_PORT` | – | nginx port inside the container (healthcheck) |
| `WORLDS_DIR` | `/home/server/worlds` | folder containing all Minecraft server folders (mounted read-only) |
| `STATS_INTERVAL_MINUTES` | `5` | minutes between exporter runs |
| `STATS_HEAD_REFRESH_HOURS` | `24` | hours until player heads are downloaded again |
| `STATS_WORLD_DOWNLOADS` | `1` | `0` = build no world zips (existing ones stay) |
| `STATS_WORLD_DOWNLOAD_HOURS` | `24` | hours until the zip of a running project is rebuilt |
| `STATS_LOG_TIMEZONE` | `Europe/Berlin` | time zone of the timestamps in the server logs (the `TZ` of the Minecraft containers), used for event times and play times |

Apply changes with `docker compose up -d`.

Minecraft only writes stat files on autosave (about every 5 minutes) and when a player leaves, so the site can lag behind the game by a few minutes no matter how small the interval is.

## `projects.json` Reference

```json
{
	"groups": [ … ],
	"projects": [ … ]
}
```

### Groups

Groups are the sections on `/minecraft/`, shown in the order of this list.

```json
{ "id": "craft-attack", "name": "Craft Attack", "description": "Die Craft-Attack-Staffeln", "tone": "grass" }
```

| Field | Required | Meaning |
|---|---|---|
| `id` | yes | referenced by `project.group` |
| `name` | yes | section title |
| `description` | no | small text next to the title |
| `tone` | no | colour of the grass layer in the section separator (default `grass`) |

Projects without a known group appear in a section "Weitere" at the end.

### Projects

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
	"download": true,
	"downloadNote": "Paper 26.3 · wird täglich neu gepackt",
	"active": true
}
```

| Field | Required | Meaning |
|---|---|---|
| `slug` | yes | URL part (`/minecraft/<slug>/`) and data folder; lowercase, no spaces; never `heads` |
| `name` | yes | display name |
| `short` | yes | short badge on cards and pages, e.g. `CA1` |
| `description` | yes | one line under the name (version, season, …) |
| `group` | no | id of a group |
| `tone` | yes | card colour, see [tones](#tones) |
| `world` | yes | folder name below `WORLDS_DIR` (the server folder, not the `world` folder inside it) |
| `server.host` | for live status | container name of the server, reachable through its Docker network |
| `server.port` | no | port inside the container (default `25565`) |
| `server.hostPort` | no | published port on the host, only used by `npm run stats:dev` |
| `preset` | no | base metrics: `vanilla` (default) or `none` |
| `track` | no | additional or replaced metrics, see [Tracking Stats with Paths](#tracking-stats-with-paths) |
| `boards` | no | metric ids shown as top-10 leaderboards, see [Leaderboards](#leaderboards-and-highlights) |
| `highlights` | no | metric ids whose totals appear under "Auf einen Blick" |
| `download` | no | `true` offers the world as zip, see [World Downloads](#world-downloads) |
| `downloadNote` | no | hint next to the download, e.g. required mods |
| `archived` | no | `true` freezes the stats, see [Archive](#archive-hide-remove) |
| `active` | no | `false` hides the project completely (data is kept) |

### Tones

`grass`, `emerald`, `diamond`, `gold`, `redstone`, `lava`, `sky`, `amethyst`, `pink`, `lapis`, `dirt`, `ender`

## Register a New Server

1. **Server running?** Start the Minecraft server at least once so its folder and Docker network exist.
2. **Add the project** to `projects` in `app/projects.json` (see the reference above). Use the server folder name for `world` and the container name for `server.host`.
3. **Network**: so the exporter can ping the server, add the server's network to `app/docker-compose.yml`:

   ```yaml
   services:
     stats-exporter:
       networks:
         - craftattack1-net
         - my-new-server-net      # ← add

   networks:
     my-new-server-net:          # ← add
       external: true
   ```

   Archived projects are never pinged and do not need a network.

4. **Deploy**: `docker compose up -d --build` in `app/`.
5. **Check**: `docker compose logs -f stats-exporter` should show a line like `[slug] 3 players, online: 1`.

The exporter detects the stats layout itself: Minecraft 26.x stores stats in `world/players/stats/`, older versions in `world/stats/`. The world folder name is read from `level-name` in `server.properties`. A fresh world without players is fine (0 players).

## Tracking Stats with Paths

A metric sums **stat paths**. Paths are written the way the values appear in a player's stats file (`world/players/stats/<uuid>.json`, or `world/stats/<uuid>.json` on older versions):

```json
{ "stats": { "minecraft:mined": { "minecraft:diamond_ore": 12 }, "minecraft:custom": { "minecraft:jump": 388 } } }
```

| Path | Meaning |
|---|---|
| `mined/diamond_ore` | one stat (`category/key`) |
| `mined/*` | whole category |
| `custom/*_one_cm` | wildcard: all matching keys are summed |
| `!custom/fall_one_cm` | subtract the matches |
| `crafted/create:*` | everything a mod added to a category |
| `custom/cobblemon:captured` | a mod's own stat |
| `advancements` | completed advancements (recipe unlocks excluded) |
| `advancements/nether/*` | completed advancements matching a pattern |

Namespaces: a category without namespace means `minecraft:…`. A key without namespace matches that name in *any* namespace (`diamond_ore` also matches `othermod:diamond_ore`). Write `mod:key` to be exact.

Categories in vanilla: `custom`, `mined`, `crafted`, `used`, `broken`, `picked_up`, `dropped`, `killed`, `killed_by`.

### `track` entries

```json
"track": [
	{ "label": "Erze abgebaut", "paths": ["mined/*_ore"], "board": "Bergmann" },
	{ "label": "Nether-Erfolge", "paths": ["advancements/nether/*"] },
	{
		"id": "walked",
		"label": "Gelaufen",
		"paths": ["custom/walk_one_cm", "custom/sprint_one_cm"],
		"divide": 100000,
		"decimals": 1,
		"unit": "km",
		"tone": "sky",
		"board": { "title": "Wanderer", "subtitle": "Weiteste Strecke zu Fuß" }
	}
]
```

| Field | Required | Meaning |
|---|---|---|
| `label` | yes | name in tiles and tables |
| `paths` | yes | one path or a list of paths |
| `id` | no | defaults to the label in lowercase with dashes (`Erze abgebaut` → `erze-abgebaut`); an id that already exists in the preset replaces that metric |
| `divide` | no | divide the sum, e.g. `72000` ticks → hours, `100000` cm → km, `20` damage → hearts |
| `decimals` | no | rounding (default `0`) |
| `unit` | no | shown after the value |
| `tone` | no | colour; default rotates through the palette |
| `board` | no | a title string or `{ "title", "subtitle" }`; adds the metric as a leaderboard |

Useful units: play time is counted in ticks (20 per second), distances in centimetres, damage in tenths of a half heart.

Tip: to find the right path, open a player's stats file of that world, e.g. `jq '.stats["minecraft:custom"]' world/stats/<uuid>.json`.

### The `vanilla` preset

| id | Label | Paths | Leaderboard |
|---|---|---|---|
| `playtime` | Spielzeit (h) | `custom/play_time` ÷ 72000 | Dauerzocker |
| `diamonds` | Diamanten | `mined/diamond_ore`, `mined/deepslate_diamond_ore` | Diamantenbank |
| `deaths` | Tode | `custom/deaths` | Friedhof |
| `blocks` | Blöcke abgebaut | `mined/*` | Abrissbirne |
| `mobkills` | Mob-Kills | `custom/mob_kills` | Monsterjäger |
| `distance` | Strecke (km) | `custom/*_one_cm`, `!custom/fall_one_cm` ÷ 100000 | Weltenbummler |
| `totems` | Totems verbraucht | `used/totem_of_undying` | Unsterblich |
| `damage` | Schaden ausgeteilt (♥) | `custom/damage_dealt` ÷ 20 | Kampfmaschine |
| `food` | Mahlzeiten | `used/<every food>`, `custom/eat_cake_slice` | Vielfraß |
| `playerkills` | PvP-Kills | `custom/player_kills` | Kopfgeldjäger |
| `jumps` | Sprünge | `custom/jump` | Flummi |
| `advancements` | Fortschritte | `advancements` | Streber |

Defined in [`app/stats-exporter/metrics.mjs`](../app/stats-exporter/metrics.mjs). Use `"preset": "none"` to start without them.

## Leaderboards and Highlights

- **Leaderboards** (top 10 each): `boards` lists metric ids in display order. Without `boards`, a vanilla project shows the nine boards of craftattack.one: `playtime`, `diamonds`, `deaths`, `blocks`, `mobkills`, `distance`, `totems`, `damage`, `food`. Every `track` entry with a `board` is appended automatically.
- **Highlights**: `highlights` lists metric ids whose totals over all players appear under "Auf einen Blick", next to "Online" and "Spieler".
- The player page always shows every metric, with the player's rank. A player who leads one of the project's leaderboards gets a "#1 …" sticker in the header.
- The tone of a metric colours its leaderboard, its tile and its icon.

Example (Cobblemon): keep four vanilla boards and add three from the mod:

```json
"boards": ["playtime", "deaths", "mobkills", "distance"],
"track": [
	{ "id": "pokemon", "label": "Pokémon gefangen", "paths": ["custom/cobblemon:captured"], "board": "Pokéfänger" }
]
```

## Events and Server Logs

"Letzte Events" (project page) and "Zuletzt passiert" (player page) show, newest first:

| Event | Source |
|---|---|
| advancement ("hat den Fortschritt … erzielt", "das Ziel … erreicht", "die Aufgabe … gemeistert") | the player's advancement file, with the date it was finished; only vanilla advancements that are announced in chat; "1." badge: first player on the server |
| death (in German, killer linked if it was a player) | server logs |
| first join ("ist zum ersten Mal auf dem Server") | earliest of: first "joined the game" in the logs, first advancement criterion (the crafting table recipe is unlocked right on the first join) |

The exporter reads `logs/latest.log` and `logs/*.log.gz` of each server (vanilla/Paper/Fabric and Forge/NeoForge formats). Only lines of the server thread are looked at, and only these messages are used: joins, leaves, server stops, vanilla death messages (matched against every death message template of the game, so chat lines never match) and the "UUID of player …" line (to recognise old names). **Chat, commands and connection details such as IP addresses are never read into the output.**

From the joins and leaves it also computes per player: sessions, the longest session, the last join ("Online seit 14:03 Uhr") and minutes played per hour of the day (chart on the player page).

- Archived log files are parsed once per exporter process; `latest.log` on every run.
- Deaths only exist in the logs. Deaths that were exported once stay in `events.json` even after old log files were deleted. Play times are always computed from the logs that exist.
- `events.json` keeps the newest 300 events, each player file the player's newest 30.
- Death messages of mods are not shown (they do not match a vanilla template).
- Times in the logs are local times; set `STATS_LOG_TIMEZONE` if the servers do not run in `Europe/Berlin`.

## Fun Facts

"Wusstest du?" shows one fun fact at a time, "Noch einer" draws the next. The recipes live in [`app/src/lib/minecraft/facts.ts`](../app/src/lib/minecraft/facts.ts): each one says which player it is about (the most extreme one or a random one that qualifies) and how the sentence reads. Only the drawn recipe is computed, for exactly one player; recipes that apply to nobody are skipped. A shuffled deck makes every fact appear once before any repeats. After a refresh the current fact keeps its player and only updates its numbers.

To add a fact, add an entry to `RECIPES`: `pick` (`max`, `min`, `random`), `value(player)` (a number, or `null` if it does not apply) and `text(value, player)` with `{name}` where the name goes. Facts use the metric values, the extra stats, the favourites and the play times of `summary.json`.

## Extra Stats and Favourites

Besides the metrics, the exporter computes a fixed set of extra stats and favourite lists for every player ([`app/stats-exporter/extras.mjs`](../app/stats-exporter/extras.mjs)); they are the same for every project and need no configuration.

- **Noch mehr Zahlen**: blocks placed, animals killed, items crafted / picked up / dropped, tools worn out, fish, damage taken, animals bred, trades, raids, chests, enchantments, sleeps, bells, cake, note blocks, ender pearls, fireworks, ancient debris, emerald ore, distances (on foot, swum, elytra, ridden, fallen, climbed), time sneaked, time since the last death.
- **Lieblinge**: top 10 most mined, placed, killed (monsters), killed (animals), crafted and the mobs that killed the player most often ("Erzfeinde").

"Blöcke gesetzt" counts every placeable block in `used`; the list of placeable blocks comes from the loot tables of the game (see below).

## German Names

[`app/stats-exporter/minecraft-de.json`](../app/stats-exporter/minecraft-de.json) holds the German names of blocks, items, entities and advancements, the death message templates (English → German) and the placeable blocks. The exporter uses it for events, favourites and the stat lists of the player page; ids without a translation (mods) get a readable name from the id.

It is generated from a server jar and Mojang's official German language file. After a Minecraft update:

```bash
cd app
node scripts/build-mc-lang.mjs /home/server/worlds/minecraft-craft-attack-1/versions/26.3/paper-26.3.jar 26.3
```

(path and version of the new jar; needs `unzip` and internet access), then commit the file and deploy.

## Archive, Hide, Remove

| Goal | What to do | Result |
|---|---|---|
| **Archive** (e.g. finished season) | `"archived": true` | Stats are frozen at the last export. The world is no longer read and the server not pinged, so no errors when they are gone. Shown with an "Archiviert" badge after the running projects of its group. |
| **Hide** temporarily | `"active": false` | Pages disappear, data is kept. |
| **Remove** | delete the entry (and its network in `docker-compose.yml`) | The exporter deletes the project's data, its world zip and unused heads on its next run. |

Order for ending a project:

1. Set `"archived": true` (keep `"download": true` if the world should stay downloadable) and deploy.
2. Wait for the next exporter run (`docker compose logs stats-exporter`).
3. Now the world folder, the server service and its network can be deleted. Remove the network from `stats-exporter` in `app/docker-compose.yml` as well, otherwise the next deploy fails with "network not found".

A project can also be registered as archived right away: if it has no data yet, the exporter reads its world once (without ping) and freezes the result. When a new exporter version adds data fields, archived projects are read once more as long as their world still exists; their "Stand" date stays the same.

Clean-up only touches projects that are no longer in `projects.json`. Archived and hidden projects are never deleted.

## World Downloads

With `"download": true` the exporter packs the world into `<slug>-welt.zip`. The site shows a "Welt herunterladen" button with size and date on the project page and a quick download button on the project card. `downloadNote` adds a hint such as required mods.

- **Contents**: the world folder (plus `world_nether`/`world_the_end` if the server keeps them separately). Excluded: player data (`players/`, `playerdata/`, `stats/`, `advancements/`), `session.lock` and the DistantHorizons LOD cache.
- **Running projects**: rebuilt every `STATS_WORLD_DOWNLOAD_HOURS`. The world is packed while the server runs, so a region file that is being saved at that moment can be inconsistent (rare).
- **Archived projects**: packed once; the zip stays after the world is deleted.
- **Until the zip exists** the button shows "Welt wird vorbereitet …". Large worlds take a few minutes on the first run.
- Zips are built after the stats update, so they never delay the stats. A run that is still busy causes the next run to be skipped.
- `"download": false` (or removing the field) hides the button and deletes the zip.
- `STATS_WORLD_DOWNLOADS=0` stops building zips; existing ones stay available.

Sizes are roughly the world size, because region files are already compressed. The Fabric world is about 15 GB.

## Players and Whitelist

- A player appears automatically once they have joined the server and Minecraft has saved their stats (next autosave or when they leave), followed by the next exporter run.
- Being on the whitelist alone is not enough; there is no stats file until the first join.
- Names come from `usercache.json`, `whitelist.json` and `ops.json` of the server. Unknown players show the first 8 characters of their UUID.
- "Zuletzt aktiv" is the time the player's stats file was last written.
- Heads come from mc-heads.net and are cached in the data volume; a Steve placeholder is shown if a head cannot be loaded.

## Server Offline, Paused or Stopped

The stats come from files on disk, so they stay visible. The site shows "Server offline" and the last saved values. A paused container does not answer the ping, which times out after 3 seconds; a stopped one fails immediately. No errors, no action needed.

## Local Development

```bash
cd app
npm run stats:dev        # writes static/data (git-ignored)
npm run dev -- --host
```

`stats:dev` reads the worlds directly, pings servers through `localhost:<server.hostPort>` (projects without `hostPort` show as offline) and builds **no** world zips (they would end up in `build/`), so downloads show "Welt wird vorbereitet …" locally. To test real zips, run the exporter image once (`zip` is only installed there):

```bash
docker compose build stats-exporter
docker run --rm -e ONCE=1 \
  -v /home/server/worlds:/worlds:ro \
  -v "$PWD/static/data:/out" \
  app-stats-exporter
```

This packs every project with `"download": true`, including large worlds. Delete the zips from `static/data` afterwards, otherwise `npm run build` copies them into `build/`.

## Troubleshooting

| Symptom | Cause / fix |
|---|---|
| `docker compose up` fails with "network … not found" | a server network listed for `stats-exporter` does not exist; start that server once or remove the network from `app/docker-compose.yml` |
| Project page says "Keine Daten verfügbar" | the exporter has not run yet or cannot read the world; check `docker compose logs stats-exporter` |
| Log: `world not found in /worlds/<name>` | `world` in `projects.json` does not match a folder in `WORLDS_DIR` |
| Always "Server offline" for a running server | `server.host`/`port` wrong or the network is missing in `docker-compose.yml` |
| A new metric shows 0 for everyone | the path does not match; compare it with a player's stats file (namespaces!) |
| Download stays "Welt wird vorbereitet …" | first zip still being built (check logs for `world zip built`), `STATS_WORLD_DOWNLOADS=0`, or local development |
| Log: `previous run still busy, skipping` | a large world zip is being built; harmless |
| Stats lag behind the game | Minecraft only saves stats on autosave/logout |
| No deaths in "Letzte Events" | the server has no `logs/` folder (or it was deleted), or the deaths come from a mod; advancements and first joins still appear |
| Event times off by one or two hours | `STATS_LOG_TIMEZONE` does not match the `TZ` of the Minecraft container |
| English or technical names (e.g. `Andesite Alloy`) | mod content, or `minecraft-de.json` is older than the Minecraft version; regenerate it (see [German Names](#german-names)) |
| `stats-exporter` unhealthy | no successful run for 3 × `STATS_INTERVAL_MINUTES`; see logs |
