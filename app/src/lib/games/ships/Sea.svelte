<script lang="ts">
	import { tr } from '$lib/i18n';
	import { label, SIZE, columnLabel } from './rules';
	import type { Chart } from './types';

	/**
	 * One 10 × 10 sea in the pixel look: the own fleet (or the opponent's after the end), shots,
	 * sunk ships, what scans showed, the cells the opponent scanned, the Lagekarte's numbers on
	 * the edges, and the preview while aiming or placing. Cells that just changed (`fresh`)
	 * animate once: a hit bursts, a miss ripples, a scan sweeps. Keyboard: the sea is one grid
	 * with a cursor (arrow keys, Enter or Space to pick); the page handles R and Escape itself.
	 */
	let {
		name,
		ships = [],
		hits = [],
		misses = [],
		wrecks = [],
		seenShips = [],
		seenWater = [],
		scanned = [],
		chart = null,
		preview = null,
		selected = [],
		ghost = null,
		fresh = [],
		cursor = $bindable<number | null>(null),
		interactive = false,
		blocked,
		onpick,
		onhover
	}: {
		/** what the sea is, for screen readers ("Dein Meer") */
		name: string;
		/** ships drawn in full (own fleet, placement, or the opponent's at the end) */
		ships?: { cells: number[]; sunk?: boolean }[];
		hits?: number[];
		misses?: number[];
		/** sunk ships of the opponent (drawn as wrecks) */
		wrecks?: { cells: number[] }[];
		seenShips?: number[];
		seenWater?: number[];
		/** cells the opponent's scans looked at (own sea) */
		scanned?: number[];
		chart?: Chart | null;
		preview?: { cells: number[]; tone: 'attack' | 'scan' | 'bad' } | null;
		/** cells already chosen (the first cell of a Doppelschuss) */
		selected?: number[];
		/** a ship being placed */
		/** the ship in hand while placing; `pivot` is the part it is held by (and turns around) */
		ghost?: { cells: number[]; pivot?: number; ok: boolean } | null;
		fresh?: number[];
		cursor?: number | null;
		interactive?: boolean;
		/** cells that can't be picked right now (shown, but no pointer) */
		blocked?: (cell: number) => boolean;
		onpick?: (cell: number) => void;
		onhover?: (cell: number | null) => void;
	} = $props();

	const uid = $props.id();

	/** per cell: the ship part drawn there (which end, which way) */
	const parts = $derived.by(() => {
		const map = new Map<number, { pos: 'start' | 'mid' | 'end' | 'solo'; dir: 'h' | 'v'; sunk: boolean }>();
		for (const ship of ships) {
			const dir = ship.cells.length > 1 && ship.cells[1] - ship.cells[0] === SIZE ? 'v' : 'h';
			ship.cells.forEach((c, i) => {
				const pos = ship.cells.length === 1 ? 'solo' : i === 0 ? 'start' : i === ship.cells.length - 1 ? 'end' : 'mid';
				map.set(c, { pos, dir, sunk: !!ship.sunk });
			});
		}
		return map;
	});

	const sets = $derived({
		hits: new Set(hits),
		misses: new Set(misses),
		wrecks: new Set(wrecks.flatMap((w) => w.cells)),
		seenShips: new Set(seenShips),
		seenWater: new Set(seenWater),
		scanned: new Set(scanned),
		preview: new Set(preview?.cells ?? []),
		selected: new Set(selected),
		ghost: new Set(ghost?.cells ?? []),
		fresh: new Set(fresh)
	});

	/** chart lines whose segments are all found already (hits and sightings) */
	const found = $derived.by(() => {
		if (!chart) return null;
		const known = (c: number) => sets.hits.has(c) || sets.seenShips.has(c);
		return {
			rows: chart.rows.map((n, y) => Array.from({ length: SIZE }, (_, x) => y * SIZE + x).filter(known).length >= n),
			cols: chart.cols.map((n, x) => Array.from({ length: SIZE }, (_, y) => y * SIZE + x).filter(known).length >= n)
		};
	});

	function describe(c: number): string {
		const parts_: string[] = [label(c)];
		if (sets.wrecks.has(c)) parts_.push(tr('versenkt', 'sunk'));
		else if (sets.hits.has(c)) parts_.push(tr('Treffer', 'hit'));
		else if (sets.misses.has(c)) parts_.push(tr('Wasser', 'water'));
		else if (sets.seenShips.has(c)) parts_.push(tr('Schiffsteil gesichtet', 'ship part sighted'));
		else if (sets.seenWater.has(c)) parts_.push(tr('kein Schiff', 'no ship'));
		if (parts.has(c)) parts_.push(parts.get(c)?.sunk ? tr('eigenes Schiff, versenkt', 'own ship, sunk') : tr('eigenes Schiff', 'own ship'));
		if (sets.scanned.has(c)) parts_.push(tr('vom Gegner gescannt', 'scanned by the opponent'));
		return parts_.join(', ');
	}

	function onkeydown(event: KeyboardEvent) {
		if (!interactive) return;
		const moves: Record<string, number> = { ArrowLeft: -1, ArrowRight: 1, ArrowUp: -SIZE, ArrowDown: SIZE };
		if (event.key in moves) {
			event.preventDefault();
			const at = cursor ?? 0;
			const step = moves[event.key];
			const x = at % SIZE;
			if ((step === -1 && x === 0) || (step === 1 && x === SIZE - 1)) return;
			const next = at + step;
			if (next < 0 || next >= SIZE * SIZE) return;
			cursor = next;
			onhover?.(next);
		} else if ((event.key === 'Enter' || event.key === ' ') && cursor !== null) {
			event.preventDefault();
			if (!blocked?.(cursor)) onpick?.(cursor);
		}
	}

	function onfocus() {
		if (cursor === null) {
			cursor = 44;
			onhover?.(44);
		}
	}
</script>

<div class="frame" class:charted={!!chart}>
	<!-- svelte-ignore a11y_no_noninteractive_tabindex -->
	<div
		class="sea"
		class:interactive
		role="grid"
		aria-label={name}
		tabindex={interactive ? 0 : undefined}
		aria-activedescendant={interactive && cursor !== null ? `${uid}-${cursor}` : undefined}
		{onkeydown}
		{onfocus}
		onpointerleave={() => onhover?.(null)}
	>
		<div class="corner" aria-hidden="true"></div>
		{#each { length: SIZE }, x (x)}
			<div class="head col" aria-hidden="true">{columnLabel(x)}</div>
		{/each}
		{#if chart}<div class="corner" aria-hidden="true"></div>{/if}
		{#each { length: SIZE }, y (y)}
			<div class="head row" aria-hidden="true">{y + 1}</div>
			{#each { length: SIZE }, x (x)}
				{@const c = y * SIZE + x}
				{@const part = parts.get(c)}
				<!-- svelte-ignore a11y_click_events_have_key_events -->
				<div
					id="{uid}-{c}"
					role="gridcell"
					tabindex="-1"
					aria-label={describe(c)}
					class="cell"
					class:alt={(x + y) % 2 === 1}
					class:ship={!!part}
					class:hit={sets.hits.has(c)}
					class:miss={sets.misses.has(c)}
					class:wreck={sets.wrecks.has(c)}
					class:seen={sets.seenShips.has(c) && !sets.hits.has(c)}
					class:clear={sets.seenWater.has(c) && !sets.misses.has(c)}
					class:scanned={sets.scanned.has(c)}
					class:pv={sets.preview.has(c)}
					class:pv-attack={sets.preview.has(c) && preview?.tone === 'attack'}
					class:pv-scan={sets.preview.has(c) && preview?.tone === 'scan'}
					class:pv-bad={sets.preview.has(c) && preview?.tone === 'bad'}
					class:picked={sets.selected.has(c)}
					class:ghost={sets.ghost.has(c)}
					class:ghost-bad={sets.ghost.has(c) && ghost && !ghost.ok}
					class:pivot={sets.ghost.has(c) && ghost?.pivot === c}
					class:fresh={sets.fresh.has(c)}
					class:cursor={interactive && cursor === c}
					class:blocked={interactive && blocked?.(c)}
					onclick={() => {
						if (!interactive || blocked?.(c)) return;
						cursor = c;
						onpick?.(c);
					}}
					onpointerenter={() => interactive && onhover?.(c)}
				>
					{#if part}
						<span
							class="hull"
							class:sunk-ship={part.sunk}
							class:start={part.pos === 'start'}
							class:end={part.pos === 'end'}
							class:v={part.dir === 'v'}
						></span>
					{/if}
				</div>
			{/each}
			{#if chart && found}
				<div class="count" class:done={found.rows[y]} aria-label={tr(`Zeile ${y + 1}: ${chart.rows[y]} Schiffsteile`, `Row ${y + 1}: ${chart.rows[y]} ship parts`)}>{chart.rows[y]}</div>
			{/if}
		{/each}
		{#if chart && found}
			<div class="corner" aria-hidden="true"></div>
			{#each chart.cols as n, x (x)}
				<div class="count" class:done={found.cols[x]} aria-label={tr(`Spalte ${columnLabel(x)}: ${n} Schiffsteile`, `Column ${columnLabel(x)}: ${n} ship parts`)}>{n}</div>
			{/each}
			<div class="corner" aria-hidden="true"></div>
		{/if}
	</div>
</div>

<style>
	.frame {
		--water: #3f78cf;
		--water-deep: #3870c4;
		--grid-line: rgb(255 255 255 / 0.13);
		--steel: #9aa6b2;
		--steel-dark: #5f6b77;
		--steel-light: #c9d2db;
		--burn: #3a2f2b;
		--splash: rgb(255 255 255 / 0.85);
		--clear: #79a5e6;
		--head-w: 22px;
		width: 100%;
		max-width: var(--sea-max, 480px);
	}

	@media (prefers-color-scheme: dark) {
		:global(:root:not([data-theme='light'])) .frame {
			--water: #183a6e;
			--water-deep: #15335f;
			--grid-line: rgb(255 255 255 / 0.07);
			--clear: #2a5594;
		}
	}

	:global(:root[data-theme='dark']) .frame {
		--water: #183a6e;
		--water-deep: #15335f;
		--grid-line: rgb(255 255 255 / 0.07);
		--clear: #2a5594;
	}

	.sea {
		display: grid;
		grid-template-columns: var(--head-w) repeat(10, minmax(0, 1fr));
		padding: 4px 6px 6px 2px;
		background: var(--white);
		box-shadow: var(--outline), var(--drop);
		margin: 4px 10px 10px 4px;
		outline: none;
	}

	.charted .sea {
		grid-template-columns: var(--head-w) repeat(10, minmax(0, 1fr)) var(--head-w);
	}

	.sea.interactive:focus-visible {
		box-shadow: var(--outline), var(--drop), 0 0 0 4px var(--focus);
	}

	.head,
	.count {
		display: grid;
		place-items: center;
		min-height: 18px;
		font-size: 0.72rem;
		font-weight: 800;
		color: var(--ink-soft);
	}

	.count {
		color: var(--ink);
		background: color-mix(in srgb, var(--amethyst) 30%, transparent);
		box-shadow: inset 0 0 0 1px color-mix(in srgb, var(--amethyst) 60%, transparent);
	}

	.count.done {
		opacity: 0.45;
		text-decoration: line-through 2px;
	}

	/* ----- a cell: water with a faint grid ----- */
	.cell {
		--cell-water: var(--water);
		position: relative;
		aspect-ratio: 1;
		background: var(--cell-water);
		box-shadow: inset -1px -1px 0 var(--grid-line), inset 1px 1px 0 var(--grid-line);
	}

	/* every other cell a shade deeper, like a pixel sea */
	.cell.alt {
		--cell-water: var(--water-deep);
	}

	.interactive .cell {
		cursor: crosshair;
	}

	.interactive .cell.blocked {
		cursor: not-allowed;
	}

	/* ----- ships: steel with a bevel on the water; the ends are cut in pixel steps ----- */
	.hull {
		position: absolute;
		inset: 0;
		background: var(--steel);
		box-shadow:
			inset 0 3px 0 var(--steel-light),
			inset 0 -3px 0 var(--steel-dark);
	}

	.hull.v {
		box-shadow:
			inset 3px 0 0 var(--steel-light),
			inset -3px 0 0 var(--steel-dark);
	}

	.hull.start:not(.v) {
		clip-path: polygon(30% 0, 100% 0, 100% 100%, 30% 100%, 30% 80%, 12% 80%, 12% 20%, 30% 20%);
	}

	.hull.end:not(.v) {
		clip-path: polygon(0 0, 85% 0, 85% 15%, 100% 15%, 100% 85%, 85% 85%, 85% 100%, 0 100%);
	}

	.hull.start.v {
		clip-path: polygon(20% 30%, 20% 12%, 80% 12%, 80% 30%, 100% 30%, 100% 100%, 0 100%, 0 30%);
	}

	.hull.end.v {
		clip-path: polygon(0 0, 100% 0, 100% 85%, 85% 85%, 85% 100%, 15% 100%, 15% 85%, 0 85%);
	}

	.hull.sunk-ship {
		--steel: #6b5f58;
		--steel-light: #857870;
		--steel-dark: var(--burn);
	}

	/* ----- shots ----- */
	/* markers lie above the hull */
	.miss::after {
		content: '';
		position: absolute;
		z-index: 1;
		inset: 38%;
		background: var(--splash);
		box-shadow:
			0 -6px 0 -1px var(--splash),
			0 6px 0 -1px var(--splash),
			-6px 0 0 -1px var(--splash),
			6px 0 0 -1px var(--splash);
		opacity: 0.85;
	}

	.hit::after {
		content: '';
		position: absolute;
		z-index: 1;
		inset: 22%;
		background: var(--lava);
		box-shadow:
			inset 0 0 0 3px var(--redstone),
			0 0 0 2px #16120f;
	}

	.hit:not(.ship):not(.wreck) {
		--cell-water: color-mix(in srgb, var(--redstone) 55%, #16120f);
	}

	/* a sunk ship of the opponent: a dark wreck with a red cross */
	.wreck {
		--cell-water: var(--burn);
		box-shadow: inset 0 0 0 2px #16120f;
	}

	.wreck::after {
		inset: 18%;
		background:
			linear-gradient(45deg, transparent 42%, var(--redstone) 42% 58%, transparent 58%),
			linear-gradient(-45deg, transparent 42%, var(--redstone) 42% 58%, transparent 58%);
		box-shadow: none;
	}

	/* ----- what scans showed: a sighted segment (gold mark) or empty water (lighter) ----- */
	.clear {
		--cell-water: var(--clear);
	}

	.clear::after {
		content: '';
		position: absolute;
		inset: 44%;
		background: rgb(255 255 255 / 0.35);
	}

	.seen {
		--cell-water: color-mix(in srgb, var(--gold) 30%, var(--water));
		box-shadow: inset 0 0 0 2px var(--gold);
	}

	.seen::after {
		content: '';
		position: absolute;
		inset: 32%;
		background: var(--gold);
		clip-path: polygon(50% 0, 100% 50%, 50% 100%, 0 50%);
	}

	/* the opponent looked here: a violet corner mark on the own sea */
	.scanned::before {
		content: '';
		position: absolute;
		top: 2px;
		left: 2px;
		width: 30%;
		height: 30%;
		background: var(--amethyst);
		clip-path: polygon(0 0, 100% 0, 0 100%);
		z-index: 1;
	}

	/* ----- aiming and placing ----- */
	.pv::before,
	.ghost::before {
		content: '';
		position: absolute;
		inset: 0;
		z-index: 2;
	}

	.pv-attack::before {
		background: color-mix(in srgb, var(--redstone) 45%, transparent);
		box-shadow: inset 0 0 0 2px var(--redstone);
	}

	.pv-scan::before {
		background: color-mix(in srgb, var(--gold) 55%, transparent);
		box-shadow: inset 0 0 0 3px var(--gold);
	}

	.pv-bad::before {
		background: repeating-linear-gradient(45deg, rgb(0 0 0 / 0.35) 0 3px, transparent 3px 6px);
	}

	.picked::before {
		content: '';
		position: absolute;
		inset: 0;
		z-index: 2;
		box-shadow: inset 0 0 0 3px var(--redstone);
		background: color-mix(in srgb, var(--redstone) 30%, transparent);
	}

	.ghost::before {
		background: color-mix(in srgb, var(--grass) 60%, transparent);
		box-shadow: inset 0 0 0 2px var(--grass);
	}

	.ghost-bad::before {
		background: color-mix(in srgb, var(--redstone) 55%, transparent);
		box-shadow: inset 0 0 0 2px var(--redstone);
	}

	/* the part the ship is held by: a square in its middle */
	.pivot::after {
		content: '';
		position: absolute;
		inset: 34%;
		z-index: 3;
		background: var(--on-tone);
		box-shadow: 0 0 0 2px var(--white);
	}

	/* the keyboard's cell, only while the sea has keyboard focus */
	.sea:focus-visible .cursor {
		outline: 3px solid var(--focus);
		outline-offset: -3px;
		z-index: 3;
	}

	/* ----- fresh cells animate once (hit: burst, miss: ripple, scan: sweep) ----- */
	.fresh.hit::after {
		animation: burst 520ms steps(4, end);
	}

	.fresh.miss::after {
		animation: ripple 520ms steps(4, end);
	}

	.fresh.wreck,
	.fresh .hull.sunk-ship {
		animation: sink 640ms steps(4, end);
	}

	.fresh.seen,
	.fresh.clear,
	.fresh.scanned {
		animation: sweep 700ms steps(5, end);
	}

	@keyframes burst {
		0% {
			transform: scale(0.3);
			background: #fff6e0;
		}
		50% {
			transform: scale(1.35);
		}
		100% {
			transform: scale(1);
		}
	}

	@keyframes ripple {
		0% {
			transform: scale(0.2);
			opacity: 0;
		}
		60% {
			transform: scale(1.4);
			opacity: 1;
		}
		100% {
			transform: scale(1);
		}
	}

	@keyframes sink {
		0%,
		100% {
			transform: translateY(0);
		}
		25% {
			transform: translateY(-2px);
		}
		50% {
			transform: translateY(2px);
		}
		75% {
			transform: translateY(-1px);
		}
	}

	@keyframes sweep {
		0% {
			filter: brightness(1.9);
		}
		100% {
			filter: none;
		}
	}

	@media (max-width: 480px) {
		.frame {
			--head-w: 16px;
		}

		.head,
		.count {
			font-size: 0.62rem;
		}

		.miss::after {
			box-shadow: none;
		}
	}

	@media (prefers-reduced-motion: reduce) {
		.fresh.hit::after,
		.fresh.miss::after,
		.fresh.wreck,
		.fresh .hull.sunk-ship,
		.fresh.seen,
		.fresh.clear,
		.fresh.scanned {
			animation: none;
		}
	}
</style>
