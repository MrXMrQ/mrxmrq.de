<script lang="ts">
	import { tr } from '$lib/i18n';
	import { step, touch, type ZipRules } from './logic';

	/**
	 * The Zip grid: drag through the cells (mouse, pen or finger) or use the arrow keys. The path
	 * is drawn as a thick line over the cells; walls are bars on the cell edges.
	 */
	let {
		rules,
		path,
		solution = null,
		disabled = false,
		onchange
	}: {
		rules: ZipRules;
		path: number[];
		solution?: number[] | null;
		disabled?: boolean;
		onchange: (path: number[]) => void;
	} = $props();

	let dragging = false;

	const shown = $derived(solution ?? path);
	const onPath = $derived(new Set(shown));
	const points = $derived(shown.map((cell) => `${(cell % rules.size) + 0.5},${Math.floor(cell / rules.size) + 0.5}`).join(' '));
	const walls = $derived(
		[...rules.walls].map((key) => {
			const [a, b] = key.split('-').map(Number);
			const [ra, ca] = [Math.floor(a / rules.size), a % rules.size];
			// vertical bar between left/right neighbours, horizontal between rows
			return b - a === 1 ? { x1: ca + 1, y1: ra, x2: ca + 1, y2: ra + 1 } : { x1: ca, y1: ra + 1, x2: ca + 1, y2: ra + 1 };
		})
	);

	function cellAt(event: PointerEvent): number | null {
		const el = document.elementFromPoint(event.clientX, event.clientY)?.closest<HTMLElement>('[data-zip]');
		return el ? Number(el.dataset.zip) : null;
	}

	function down(event: PointerEvent) {
		if (disabled) return;
		const cell = cellAt(event);
		if (cell === null) return;
		dragging = true;
		(event.currentTarget as HTMLElement).setPointerCapture(event.pointerId);
		const next = touch(rules, path, cell);
		if (next !== path) onchange(next);
	}

	function moveTo(event: PointerEvent) {
		if (!dragging || disabled) return;
		const cell = cellAt(event);
		if (cell === null || cell === path[path.length - 1]) return;
		// dragging back over the previous cell takes the last step back
		const next = path.length > 1 && cell === path[path.length - 2] ? path.slice(0, -1) : touch(rules, path, cell);
		if (next !== path) onchange(next);
	}

	function up() {
		dragging = false;
	}

	function onkeydown(event: KeyboardEvent) {
		if (disabled) return;
		if (event.key.startsWith('Arrow')) {
			event.preventDefault();
			const next = step(rules, path, event.key);
			if (next !== path) onchange(next);
		} else if (event.key === 'Backspace') {
			event.preventDefault();
			onchange(path.slice(0, -1));
		}
	}

	function label(cell: number) {
		const n = rules.numbers.get(cell);
		const y = Math.floor(cell / rules.size) + 1;
		const x = (cell % rules.size) + 1;
		const where = tr(`Zeile ${y}, Spalte ${x}`, `Row ${y}, column ${x}`);
		const at = shown.indexOf(cell);
		return `${where}${n ? `, ${tr('Zahl', 'number')} ${n}` : ''}${at >= 0 ? `, ${tr('Schritt', 'step')} ${at + 1}` : ''}`;
	}
</script>

<!-- svelte-ignore a11y_no_noninteractive_tabindex, a11y_no_noninteractive_element_interactions -->
<div
	class="board"
	class:disabled
	style:--size={rules.size}
	role="application"
	aria-label={tr(
		`Zip-Raster, ${rules.size} mal ${rules.size}. Pfeiltasten ziehen den Pfad, Rücktaste nimmt einen Schritt zurück.`,
		`Zip grid, ${rules.size} by ${rules.size}. Arrow keys draw the path, Backspace takes a step back.`
	)}
	tabindex="0"
	onpointerdown={down}
	onpointermove={moveTo}
	onpointerup={up}
	onpointercancel={up}
	{onkeydown}
>
	<div class="cells">
		{#each { length: rules.size * rules.size }, cell (cell)}
			{@const n = rules.numbers.get(cell)}
			<span class="cell" class:on={onPath.has(cell)} data-zip={cell} aria-label={label(cell)} role="img">
				{#if n}<span class="dot" class:reached={onPath.has(cell)}>{n}</span>{/if}
			</span>
		{/each}
	</div>
	<svg viewBox="0 0 {rules.size} {rules.size}" aria-hidden="true">
		{#if shown.length > 1}
			<polyline class="path" class:solution={!!solution} {points} />
		{/if}
		{#if shown.length}
			{@const end = shown[shown.length - 1]}
			<rect class="head" x={(end % rules.size) + 0.3} y={Math.floor(end / rules.size) + 0.3} width="0.4" height="0.4" />
		{/if}
		{#each walls as wall, i (i)}
			<line class="wall" {...wall} />
		{/each}
	</svg>
</div>

<style>
	.board {
		--cell: clamp(32px, min(calc(var(--room, 520px) / var(--size)), calc((100vw - 2 * var(--gutter) - 24px) / var(--size))), 74px);
		position: relative;
		width: calc(var(--cell) * var(--size) + 8px);
		padding: 4px;
		background: var(--ink);
		box-shadow: var(--drop);
		touch-action: none;
		user-select: none;
		cursor: pointer;
	}

	.board:focus-visible {
		outline: 3px solid var(--pink);
		outline-offset: 4px;
	}

	.board.disabled {
		cursor: default;
	}

	.cells {
		display: grid;
		grid-template-columns: repeat(var(--size), var(--cell));
	}

	.cell {
		display: grid;
		place-items: center;
		height: var(--cell);
		background: var(--white);
		box-shadow: inset 0 0 0 1px color-mix(in srgb, var(--ink) 18%, transparent);
	}

	.cell.on {
		background: color-mix(in srgb, var(--pink) 28%, var(--white));
	}

	.dot {
		position: relative;
		z-index: 2;
		display: grid;
		place-items: center;
		width: 64%;
		height: 64%;
		background: var(--ink);
		color: var(--paper);
		box-shadow: var(--bevel);
		font-family: var(--font-display);
		font-size: var(--pix-2);
		line-height: 1;
	}

	.dot.reached {
		background: var(--pink);
		color: var(--on-tone);
	}

	svg {
		position: absolute;
		inset: 4px;
		width: calc(100% - 8px);
		height: calc(100% - 8px);
		pointer-events: none;
		z-index: 1;
	}

	.path {
		fill: none;
		stroke: var(--pink);
		stroke-width: 0.34;
		stroke-linecap: square;
		stroke-linejoin: miter;
	}

	.path.solution {
		stroke: color-mix(in srgb, var(--pink) 70%, var(--ink-soft));
	}

	.head {
		fill: var(--pink);
		stroke: var(--ink);
		stroke-width: 0.06;
	}

	.wall {
		stroke: var(--ink);
		stroke-width: 0.12;
		stroke-linecap: square;
	}
</style>
