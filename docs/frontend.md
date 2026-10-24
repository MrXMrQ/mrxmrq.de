# Frontend

SvelteKit 2 + Svelte 5 (runes), TypeScript, built with `adapter-static`. All pages are prerendered; dynamic data comes from `/data/` (see [architecture.md](architecture.md)).

## Routes

| Route | File | Content |
|---|---|---|
| `/` | `src/routes/+page.svelte` | Portfolio (placeholder) |
| `/games/` | `src/routes/games/+page.svelte` | Game Download (placeholder) |
| `/minecraft/` | `src/routes/minecraft/+page.svelte` | project list, grouped |
| `/minecraft/[slug]/` | `src/routes/minecraft/[slug]/` | project overview |
| `/minecraft/[slug]/spieler/` | `src/routes/minecraft/[slug]/spieler/` | player page (`?name=` / `?uuid=`) |

Shared layout: `src/routes/+layout.svelte` (header, footer, page transitions), `src/routes/Header.svelte` (navigation), `src/routes/layout.css` (design system). The Minecraft pages end with their own `McFooter`; the small site footer is hidden there.

`[slug]` routes are prerendered once per project through `entries()` in their `+page.ts`, which reads the registry. Unknown slugs return 404.

### Adding a Page

1. Create `src/routes/<name>/+page.svelte`; use `PageHero` for the title block and `.wrap.section` for content sections.
2. Add a link in `src/routes/Header.svelte` (`links` array, `match` decides when it is highlighted).
3. Links inside the site should end with `/` (`trailingSlash: 'always'`).

## Design System

Defined in [`src/routes/layout.css`](../app/src/routes/layout.css). Style: warm paper background, pixel look with notched outlines instead of rounded corners, Minecraft colours as accents. Inspired by craftattack.one.

The Minecraft pages are built from **bands**: full-width sections, each in one colour, separated by pixel teeth. Inside them sit **boxes** (pixel cards with a stepped drop shadow), often filled with a tone. Order used on a project page: hero in the project tone → night (key figures) → gold (fun fact) → grass (online) → ender (events) → paper (leaderboards) → ender footer with a grass edge.

### Tokens

| Token | Value / use |
|---|---|
| `--paper`, `--paper-2`, `--shade` | background, secondary background, warm shadow |
| `--ink`, `--ink-soft`, `--white` | text, secondary text, card background |
| `--grass` `--diamond` `--gold` `--redstone` `--lava` `--sky` `--amethyst` `--pink` `--dirt` `--ender` | accent colours ("tones") |
| `--line` | outlines, borders, separator lines |
| `--hard` | hard offset shadows (buttons, hovered cards) |
| `--night`, `--night-fg` | the dark band (`data-band="night"`) and its text |
| `--drop` | stepped pixel drop shadow of boxes and buttons |
| `--teeth` | height of the pixel teeth between bands |
| `--on-tone` | text on tone-coloured backgrounds (always dark) |
| `--dots` | hero dot grid |
| `--px` | pixel unit of outlines (3px) |
| `--outline`, `--outline-thin` | notched pixel border (box-shadow) |
| `--shadow`, `--shadow-lift` | resting card shadow, hover shadow |
| `--ease`, `--fast`, `--slow` | motion |
| `--wrap`, `--gutter`, `--space-block`, `--space-band`, `--gap` | layout |
| `--font-display` | Monocraft (headings, numbers, labels) |
| `--font-body` | Bricolage Grotesque (text) |

### Dark Mode

- The dark theme redefines the colour tokens (`--paper`, `--paper-2`, `--shade`, `--ink`, `--ink-soft`, `--white`, `--line`, `--hard`, `--dots`); tones stay the same.
- Without a choice it follows the system (`prefers-color-scheme`). The sun/moon button in `Header.svelte` sets `data-theme="light|dark"` on `<html>` and stores it in `localStorage` (`theme`).
- An inline script in `src/app.html` applies the stored theme before the first paint, so there is no flash.
- In `layout.css` the dark tokens exist twice: inside `@media (prefers-color-scheme: dark)` for `:root:not([data-theme='light'])` and for `:root[data-theme='dark']`. Change both when adjusting dark colours.
- Rules for new styles: use `--line` (not `--ink`) for borders and outline shadows, `--hard` for offset shadows, `--on-tone` for text on `--tone` backgrounds, `--white` for card backgrounds. Then both themes work automatically.

### Tones

`data-tone="<name>"` sets `--tone` (the colour), `--tone-soft` (a light tint) and `--tone-fg` (text on the tone: dark, light for `ender` and `dirt`) for an element and its children. Components use these instead of fixed colours, e.g. boards, tiles, bars and swatches.

In the dark theme, bands become deep tints of their tone (light text); tone-filled boxes keep their bright colour.

### Utility Classes

| Class | Use |
|---|---|
| `.wrap` | centred content column with side gutter |
| `.section` | vertical spacing between sections |
| `.section-title` | heading row (`h2` + optional `small`) |
| `.band` (+ `data-tone` / `data-band="night"`, `.teeth`, `.tight`) | full-width coloured section; `.teeth` bites into the band above |
| `.band-head`, `.h-band`, `.h-hero`, `.eyebrow` | band heading row, uppercase display headings, small uppercase label |
| `.box` (+ `data-tone`, `.flat`, `.lift`) | pixel box with drop shadow; filled with the tone if it has one |
| `.sticker` | tilted label (`--tilt`) |
| `.soft` | secondary text inside bands (follows the band colour) |
| `.card` | white pixel card; `a.card` lifts on hover |
| `.chip` (+ `.dot`, `.dot.pulse`) | small label / status pill |
| `.btn` (+ `data-tone`) | button or link button |
| `.input` | text input |
| `.grid` | responsive grid; minimum column width via `--min` |
| `.swatch` | small coloured pixel square in `--tone` |
| `.skeleton` | loading placeholder with shimmer |
| `.reveal` | fade-in; stagger with `style:--i={index}` |
| `use:reveal` (`$lib/minecraft/reveal.ts`) | fade-in when scrolled into view (`.rv`/`.rv.in`); stagger with `--i` |
| `.mono`, `.num`, `.muted`, `.visually-hidden` | typography helpers |

### Motion

- Page changes and theme switches cross-fade via the View Transitions API (`onNavigate` in `+layout.svelte`, `toggleTheme` in `Header.svelte`); the header keeps its place (`view-transition-name`).
- Hover lifts, `.reveal` and growing bars use `--ease`.
- Minecraft pages: floating pixel blocks in the hero (`McHero`), numbers count up (`CountUp`), boxes fade in on scroll (`use:reveal`), new events flash in, online heads pop in, the fun fact swaps with a short flip.
- `prefers-reduced-motion: reduce` disables all animations and transitions.

### Fonts

- Monocraft: `static/fonts/Monocraft.ttf` (OFL), loaded with `@font-face` and preloaded in `src/app.html`.
- Bricolage Grotesque: `@fontsource-variable/bricolage-grotesque` (dev dependency, bundled at build time).

## Minecraft Code (`src/lib/minecraft/`)

| File | Content |
|---|---|
| `types.ts` | types for the registry, `/data/` JSON and UI rows |
| `registry.ts` | build-time import of `projects.json`: `registry`, `groups`, `getProject`, `getGroup`, `groupedProjects` |
| `api.ts` | `loadProjects`, `loadSummary`, `loadPlayer`, URL helpers (`headUrl`, `downloadUrl`, `projectHref`, `playerHref`) |
| `live.svelte.ts` | `Live` class: reactive data + periodic refresh (`$effect(() => live.start())`) |
| `format.ts` | German number/date formatting, ticks → duration, cm → m/km, bytes, item ids → readable names |
| `labels.ts` | German labels for stat categories and `minecraft:custom` stats |
| `facts.ts` | fun fact recipes and `FactDeck` (draws and computes one fact at a time), see [minecraft.md](minecraft.md#fun-facts) |
| `reveal.ts` | scroll reveal action |

### Components

| Component | Use |
|---|---|
| `McHero` | coloured page header with floating pixel blocks (eyebrow, title, lead, extra content) |
| `McFooter` | footer of the Minecraft pages: page links, all projects, players with search |
| `PlayerHead` | cached player head, falls back to a Steve placeholder |
| `StatTile` | key figure in a tone box with icon, label, counting number (or text) and hint |
| `CountUp` | number that counts up to its value |
| `PixelIcon` | 8×8 pixel icons; `METRIC_ICONS` maps metric ids to icons |
| `BoardCard` | top-10 leaderboard of one metric in its tone, with ranks |
| `FunFact` | "Wusstest du?" box with "Noch einer" |
| `EventFeed` | event list (deaths, advancements, first joins) with "Mehr anzeigen" |
| `FavList` | one favourite list ("Meist abgebaut", …) |
| `HourChart` | minutes played per hour of the day |
| `StatList` | stat list with XP-bar style bars; filter from 25 rows, paginated |
| `DownloadButton` | world download with size; disabled "Welt wird vorbereitet …" state |
| `src/lib/components/PageHero` | page title block of the other pages (eyebrow, title, lead, extra content) |

### Labels and Formatting

- Custom stats are grouped on the player page by unit (actions, distances, times, damage) because their values are not comparable.
- Blocks, items and mobs get their German name from the player file (`names`, written by the exporter from `minecraft-de.json`). Unknown ids (e.g. from mods) are shown with a readable name derived from the id (`create:andesite_alloy` → `Andesite Alloy`).
- To translate another stat, add it to `CUSTOM_LABELS` in `labels.ts`.
