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

Shared layout: `src/routes/+layout.svelte` (header, footer, page transitions), `src/routes/Header.svelte` (navigation), `src/routes/layout.css` (design system).

`[slug]` routes are prerendered once per project through `entries()` in their `+page.ts`, which reads the registry. Unknown slugs return 404.

### Adding a Page

1. Create `src/routes/<name>/+page.svelte`; use `PageHero` for the title block and `.wrap.section` for content sections.
2. Add a link in `src/routes/Header.svelte` (`links` array, `match` decides when it is highlighted).
3. Links inside the site should end with `/` (`trailingSlash: 'always'`).

## Design System

Defined in [`src/routes/layout.css`](../app/src/routes/layout.css). Style: warm paper background, pixel look with notched outlines instead of rounded corners, Minecraft colours as accents. Inspired by craftattack.one.

### Tokens

| Token | Value / use |
|---|---|
| `--paper`, `--paper-2`, `--shade` | background, secondary background, warm shadow |
| `--ink`, `--ink-soft`, `--white` | text, secondary text, card background |
| `--grass` `--diamond` `--gold` `--redstone` `--lava` `--sky` `--amethyst` `--pink` `--dirt` `--ender` | accent colours ("tones") |
| `--line` | outlines, borders, separator lines |
| `--hard` | hard offset shadows (buttons, hovered cards) |
| `--on-tone` | text on tone-coloured backgrounds (always dark) |
| `--dots` | hero dot grid |
| `--px` | pixel unit of outlines (3px) |
| `--outline`, `--outline-thin` | notched pixel border (box-shadow) |
| `--shadow`, `--shadow-lift` | resting card shadow, hover shadow |
| `--ease`, `--fast`, `--slow` | motion |
| `--wrap`, `--gutter`, `--space-block`, `--gap` | layout |
| `--font-display` | Monocraft (headings, numbers, labels) |
| `--font-body` | Bricolage Grotesque (text) |

### Dark Mode

- The dark theme redefines the colour tokens (`--paper`, `--paper-2`, `--shade`, `--ink`, `--ink-soft`, `--white`, `--line`, `--hard`, `--dots`); tones stay the same.
- Without a choice it follows the system (`prefers-color-scheme`). The sun/moon button in `Header.svelte` sets `data-theme="light|dark"` on `<html>` and stores it in `localStorage` (`theme`).
- An inline script in `src/app.html` applies the stored theme before the first paint, so there is no flash.
- In `layout.css` the dark tokens exist twice: inside `@media (prefers-color-scheme: dark)` for `:root:not([data-theme='light'])` and for `:root[data-theme='dark']`. Change both when adjusting dark colours.
- Rules for new styles: use `--line` (not `--ink`) for borders and outline shadows, `--hard` for offset shadows, `--on-tone` for text on `--tone` backgrounds, `--white` for card backgrounds. Then both themes work automatically.

### Tones

`data-tone="<name>"` sets `--tone` (the colour) and `--tone-soft` (a light tint) for an element and its children. Components use these instead of fixed colours, e.g. tile strips, board headers, bars and swatches.

### Utility Classes

| Class | Use |
|---|---|
| `.wrap` | centred content column with side gutter |
| `.section` | vertical spacing between sections |
| `.section-title` | heading row (`h2` + optional `small`) |
| `.card` | white pixel card; `a.card` lifts on hover |
| `.chip` (+ `.dot`, `.dot.pulse`) | small label / status pill |
| `.btn` (+ `data-tone`) | button or link button |
| `.input` | text input |
| `.grid` | responsive grid; minimum column width via `--min` |
| `.swatch` | small coloured pixel square in `--tone` |
| `.skeleton` | loading placeholder with shimmer |
| `.reveal` | fade-in; stagger with `style:--i={index}` |
| `.mono`, `.num`, `.muted`, `.visually-hidden` | typography helpers |

### Motion

- Page changes and theme switches cross-fade via the View Transitions API (`onNavigate` in `+layout.svelte`, `toggleTheme` in `Header.svelte`); the header keeps its place (`view-transition-name`).
- Hover lifts, `.reveal` and growing bars use `--ease`.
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

### Components

| Component | Use |
|---|---|
| `PlayerHead` | cached player head, falls back to a Steve placeholder |
| `StatTile` | key figure with tone strip, label, value and hint; long values shrink |
| `StatusChip` | Live / Server offline / Archiviert + update time |
| `BoardCard` | top-10 leaderboard of one metric with medal ranks |
| `StatList` | stat list with XP-bar style bars; filter from 25 rows, paginated |
| `DownloadButton` | world download with size; disabled "Welt wird vorbereitet …" state |
| `Skeleton` | grid of loading placeholders |
| `src/lib/components/PageHero` | page title block (eyebrow, title, lead, extra content) |

### Labels and Formatting

- Custom stats are grouped on the player page by unit (actions, distances, times, damage) because their values are not comparable.
- Unknown stat ids (e.g. from mods) are shown with a readable name derived from the id (`create:andesite_alloy` → `Andesite Alloy`).
- To translate another stat, add it to `CUSTOM_LABELS` in `labels.ts`.
