# Plan: mrxmrq.de – Grundgerüst + Minecraft-Projekt-Stats (Start: Craft Attack 14)

## Context

`mrxmrq.de` (`/home/server/development/mrxmrq.de`) ist noch das unveränderte **SvelteKit-Demo-Template**. Das kann komplett weg. Die Seite bekommt diese Zielstruktur:

| Navbar-Punkt | Route | Inhalt | In diesem Plan |
|---|---|---|---|
| **Portfolio** | `/` | Startseite, Portfolio über mich | nur Platzhalter („kommt bald“) |
| **Game Download** | `/games/` | Spiele-Downloads | nur Platzhalter („kommt bald“) |
| **Minecraft** | `/minecraft/` | Liste aller registrierten Projekte → Projekt → Leaderboards, Spieler-Stats | **voll umgesetzt** |

Der Minecraft-Teil orientiert sich an https://craftattack.one/stats/, nur schlichter. Die Anforderungen:
- **Skalierbar:** Es gibt beliebig viele Projekte, deren Welten alle unter `/home/server/worlds/<name>` liegen, jeweils mit eigenen Stats und Bestenlisten. Zum Start ist nur **Craft Attack 14** registriert (Vanilla 26.3, Container `craftattack14`, Welt `worlds/minecraft-craft-attack-14`).
- **Ohne Login:** Alles ist öffentlich und nur lesbar. Es gibt keine Accounts, keine Cookies und kein Auth-Backend.
- Aktualisierung **alle 5 Min**, dazu eine **Online-Liste**.
- **Deployment wie in `DEV.md`:** `npm run build` testet, `docker compose up -d --build` deployt alles. Dazu sind keine manuellen Zusatzschritte nötig.
- Die Umsetzung erfolgt als **Serie kleiner Commits** auf dem Feature-Branch, den der User anlegt. Jeder Commit für sich baut erfolgreich.

Ausgangslage:
- Die Website ist statisch (`adapter-static` in `app/vite.config.ts`, `prerender` + `trailingSlash: 'always'` in `app/src/routes/+layout.ts`).
- Sie läuft in einem gehärteten nginx-Container (`read_only`, `cap_drop: ALL`, Netz `cf-web` → cloudflared), siehe `app/docker-compose.yml`, `app/Dockerfile`, `app/nginx.conf`.
- Ab MC 26.x liegen die Stats in `world/players/stats/<uuid>.json` und die Advancements in `world/players/advancements/<uuid>.json`. Ältere 1.21.x-Server nutzen dafür `world/stats/` und `world/advancements/`. Namen stehen in `usercache.json`. Minecraft schreibt diese Dateien beim Autosave (~5 Min).

## Architektur

```
app/projects.json  (Registry: welche Projekte, welche Welt, welche Bestenlisten)
   │ build-time (Prerender-Routen, Projektliste)      │ runtime (ins Image kopiert)
   ▼                                                  ▼
SvelteKit-Build → nginx-Image          stats-exporter (Node, alle 5 Min, pro Projekt)
                                         ├─ liest /worlds/<world>/… (read-only)
                                         ├─ Server List Ping → <host>:<port>
                                         └─ cacht Köpfe von mc-heads.net
                                                   │ JSON + PNG
                                                   ▼
                                    Volume stats-data ──(ro)──▶ nginx /data/…
Browser: /minecraft/ → /minecraft/<slug>/ → /minecraft/<slug>/spieler/?name=…
```

- **Registry `app/projects.json`:** Ein Projekt zu registrieren bedeutet, einen Eintrag zu ergänzen, bei Bedarf das Server-Netz in Compose einzutragen und `docker compose up -d --build` auszuführen.
  ```json
  [{
    "slug": "ca14", "name": "Craft Attack 14", "short": "CA14",
    "description": "Vanilla 26.3 · Staffel 14", "tone": "grass",
    "world": "minecraft-craft-attack-14",
    "server": { "host": "craftattack14", "port": 25565 },
    "preset": "vanilla",
    "boards": ["playtime", "diamonds", "deaths", "blocks", "mobkills", "distance"],
    "active": true
  }]
  ```
- **Metrik-Registry** (`app/stats-exporter/metrics.mjs`): Jede Metrik ist deklarativ beschrieben, mit `id`, `label`, Boardtitel, Untertitel, Ton, Einheit, Divisor und Quelle(n). Quelle kann sein: ein einzelner Key, eine Summe mehrerer Keys, eine ganze Kategorie oder ein Suffix-Match. Das Preset `vanilla` liefert die Standardmetriken. Ein Projekt kann in `projects.json` eigene `metrics` ergänzen, z. B. Modded-Stat-IDs.
- **Exporter:** Er hat keine Abhängigkeiten außer Node-stdlib. Er erkennt das Layout selbst (`world/players/stats` oder `world/stats`) und liest **nie** die `players/data/*.dat` (Position und Inventar). Fehler in einem Projekt brechen die anderen nicht ab. Geschrieben wird atomar (erst tmp, dann rename).
- **Website** bleibt statisch, der Webcontainer bekommt keinen Zugriff auf die Welt. Die Seiten sind vorgerenderte Hüllen und holen ihre Daten per `fetch` von `/data/…`.

**Datenformat** (im Volume, von nginx unter `/data/` ausgeliefert):
- `projects.json`: alle aktiven Projekte mit Kurzstatus (`reachable`, online x/max, Spielerzahl, `updatedAt`)
- `<slug>/summary.json`: `updatedAt`, `server{reachable, online[{name,uuid}], max}`, `totals`, `metrics[]` (Definitionen samt Labels und Tönen), `boards[]`, `players[]{uuid, name, lastSeen, values{metricId}}`
- `<slug>/players/<uuid>.json`: die Rohkategorien (`custom`, `mined`, `killed`, `killed_by`, `crafted`, `used`, `broken`, `picked_up`, `dropped`, auch Modded) und die Advancements (ID, erledigt, Datum, ohne `recipes/`)
- `heads/<uuid>.png`: projektübergreifender Kopf-Cache, einmal pro Tag erneuert, mit Steve-Platzhalter als Fallback. Besucher stellen keine Anfragen an Dritte.

**Vanilla-Metriken:**
- playtime = `custom/play_time` / 72000 → h
- deaths, mobkills, playerkills
- diamonds = mined `diamond_ore` + `deepslate_diamond_ore`
- blocks = Summe `mined`
- distance = Summe `custom/*_one_cm` / 100000 → km
- jumps, damage_dealt
- advancements

**Bestenlisten CA14** (wie auf craftattack.one): Dauerzocker · Diamantenbank · Friedhof · Abrissbirne · Monsterjäger · Weltenbummler.

**Design** (Tokens von craftattack.one):
- Farben: `--paper #fff6e0` (Hintergrund), `--ink #16120f`, `--grass #6fdc5a`, `--diamond #4be3d6`, `--gold #ffd23f`, `--redstone #ff6452`, `--lava #ff9a2e`, `--sky #8ccdff`, `--amethyst #c88ae6`, `--pink #f0b6e4`, `--ender #2d1c36`
- Pixel-Look: `--px: 4px`, `--outline` (Rahmen aus 4 Box-Shadows), `--drop` (versetzter Schatten), Hover `translate(-2px,-3px)`
- `--wrap: 1180px`, `--gutter: clamp(16px, 4vw, 40px)`
- Schriften: **Monocraft** für Überschriften und Zahlen (OFL, TTF samt Lizenz in `static/fonts/`, weil es kein npm-Paket gibt) und **Bricolage Grotesque** für Fließtext (`@fontsource-variable/bricolage-grotesque`)

## Commit-Serie (Branch vom User angelegt)

Jeder Commit lässt `npm run check` und `npm run build` grün. Die Commit-Präfixe folgen dem bestehenden Stil (`init:`, `docs:`).

1. **`docs: add minecraft stats implementation plan`**
   - `PLAN-stats.md` im Repo-Root (Kopie dieses Plans)
2. **`chore: remove SvelteKit demo template`**
   - Löschen: `Counter.svelte`, `about/`, `src/lib/images/*`, die Demo-Inhalte in `+page.svelte`, `Header.svelte` und `+layout.svelte`
   - Deps raus: `@neoconfetti/svelte`, `@fontsource/fira-mono`
   - Danach gibt es nur eine minimale Startseite.
3. **`feat(design): add pixel design system and fonts`**
   - `layout.css` neu: Tokens, Reset, Typo, Utilities `.wrap`, `.card`, `[data-tone]`, `.chip`, `.btn`, `.section-title`
   - Monocraft nach `static/fonts/`, `@fontsource-variable/bricolage-grotesque` als Dependency
   - `app.html`: `lang="de"`
4. **`feat(layout): add navbar and placeholder pages`**
   - `Header.svelte`: Wortmarke „mrxmrq“ und die Nav **Portfolio · Game Download · Minecraft** mit `aria-current` (Präfix-Match), handy-tauglich
   - Footer
   - Platzhalter: `/` (Portfolio) und `/games/` mit „kommt bald“
   - `/minecraft/` als leere Hülle
5. **`feat(stats-exporter): add project registry and metric presets`**
   - `app/projects.json` (CA14)
   - `app/stats-exporter/metrics.mjs` (Preset `vanilla`, Auflösen der Quellen)
6. **`feat(stats-exporter): export player stats to JSON`**
   - `app/stats-exporter/exporter.mjs`: Layout-Erkennung, Namen aus usercache/whitelist/ops, Metriken, `summary.json`, `players/*.json`, `projects.json`, atomares Schreiben, Schleife über `INTERVAL_SEC`, Modus `ONCE`
   - npm-Script `stats:dev`: Ausgabe nach `static/data`
   - `static/data` kommt in `.gitignore` und `.dockerignore`.
7. **`feat(stats-exporter): add server list ping and head cache`**
   - `app/stats-exporter/slp.mjs` (Handshake und Status über TCP mit VarInt, Timeout 3 s)
   - Kopf-Cache mit Fallback
8. **`feat(docker): run stats exporter alongside web`**
   - `app/stats-exporter/Dockerfile`: `node:24-alpine`, User `node`, Healthcheck auf das Alter von `projects.json` (< 15 Min)
   - `docker-compose.yml`:
     - Service `stats-exporter` mit `read_only`, `cap_drop: ALL`, `no-new-privileges`, `${WORLDS_DIR:-/home/server/worlds}:/worlds:ro`, Volume `stats-data` und Netz `craftattack14-net` (external)
     - `web` mountet `stats-data` read-only unter `/usr/share/nginx/html/data`.
   - `nginx.conf`: `location /data/` mit `Cache-Control: no-cache` und wiederholten Security-Headern, weiter nur GET/HEAD
   - `.env.example`: `WORLDS_DIR`
   - Durch den Default ist für das Deployment keine `.env`-Änderung nötig.
9. **`feat(minecraft): add data layer and base components`**
   - `src/lib/minecraft/`:
     - `types.ts`
     - `registry.ts`: Build-Zeit-Import von `projects.json`
     - `api.ts`: `loadProjects`, `loadSummary`, `loadPlayer`, Polling alle 60 s
     - `format.ts`: de-DE, h/km, „vor X Min“, Item-ID → lesbarer Name
     - `labels.ts`: deutsche Labels der Vanilla-Custom-Stats
   - Komponenten: `PlayerHead`, `StatTile`, `StatusChip`, `BoardCard`, `StatList`
10. **`feat(minecraft): list registered projects`**
    - `/minecraft/`: Grid aus Projektkarten mit Name, Beschreibung, Tönung und Live-Status (online x/y, Spieler, „aktualisiert vor …“)
11. **`feat(minecraft): add project overview with leaderboards`**
    - `/minecraft/[slug]/` mit `entries()` aus der Registry. Inhalt:
      - Hero mit Breadcrumb und Status-Chip
      - „Auf einen Blick“ (4 Kacheln)
      - „Gerade online“
      - „Bestenlisten“ (Top 10 je Board)
      - „Alle Spieler“ (Suche, sortierbare Spalten aus den Metriken)
    - Lade- und Fehlerzustände
12. **`feat(minecraft): add player detail page`**
    - `/minecraft/[slug]/spieler/?name=|uuid=`:
      - Kopf, Online-Badge, „zuletzt gesehen“
      - Kacheln mit dem Rang je Board
      - Tabs: Allgemein · Abgebaut · Kämpfe · Hergestellt · Benutzt · Erfolge. Unbekannte Kategorien werden automatisch zu eigenen Tabs.
      - Bei unbekanntem Spieler gibt es eine Meldung.
13. **`docs: document minecraft stats and project registration`**
    - `DEV.md` bekommt diese Punkte:
      - ein Projekt registrieren
      - eigene Metriken
      - `npm run stats:dev`
      - Exporter-Logs
      - Deploy weiterhin nur per `docker compose up -d --build`

Nach dem Start der Umsetzung merke ich mir in der Memory: Das Template war ein Wegwerf-Template, und das ist die Zielstruktur der Seite (Portfolio / Game Download / Minecraft, Portfolio und Games kommen später).

## Kritische Dateien
- Neu:
  - `app/projects.json`
  - `app/stats-exporter/{metrics.mjs,exporter.mjs,slp.mjs,Dockerfile}`
  - `app/src/lib/minecraft/*`
  - `app/src/routes/minecraft/{+page.svelte,[slug]/+page.ts,[slug]/+page.svelte,[slug]/spieler/+page.svelte}`
  - `app/src/routes/games/+page.svelte`
  - `app/static/fonts/*`
- Geändert:
  - `app/src/routes/{layout.css,+layout.svelte,Header.svelte,+page.svelte}`
  - `app/src/app.html`
  - `app/package.json` / `package-lock.json`
  - `app/docker-compose.yml`, `app/nginx.conf`
  - `app/.env.example`, `app/.gitignore`, `app/.dockerignore`
  - `DEV.md`
- Gelöscht: `app/src/routes/{Counter.svelte,about/}`, `app/src/lib/images/*`

## Verifikation
1. **Nach jedem Commit:** `npm run check` und `npm run build` laufen grün.
2. **Exporter:** `npm run stats:dev` erzeugt `static/data/{projects.json,ca14/summary.json,ca14/players/*.json,heads/*}`. Die Werte werden stichprobenartig mit den Rohdaten von MrXMrQ und DunkleMelone verglichen. Ein temporärer zweiter Eintrag, nur lokal und nicht committet (z. B. `minecraft-fabric` mit altem `world/stats`-Layout), prüft Layout-Erkennung und Mehrprojekt-Betrieb.
3. **UI:** Mit `npm run dev -- --host` werden `/`, `/games/`, `/minecraft/`, `/minecraft/ca14/` und `/minecraft/ca14/spieler/?name=DunkleMelone` angesehen, auch in Handybreite, zusammen mit dem Fall eines unbekannten Spielers.
4. **Deploy:** `docker compose up -d --build` startet beide Container, beide werden healthy. `docker compose logs stats-exporter` zeigt die Läufe. Ein `wget` im Webcontainer auf `/data/ca14/summary.json` liefert JSON. Danach wird https://mrxmrq.de/minecraft/ ohne Login geprüft.
5. **Live:** Ein Spieler betritt den Server. Nach spätestens 5 Min steht er unter „Gerade online“, und seine Werte steigen nach dem nächsten Autosave.
