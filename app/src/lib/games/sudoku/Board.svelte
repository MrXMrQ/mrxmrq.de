<script lang="ts">
	import { tr } from '$lib/i18n';
	import { box, col, row } from './logic';

	/**
	 * The 9 × 9 board. Highlights the selected cell, its row, column and box, and every cell with
	 * the same digit, also as a note; rule conflicts and cells the check found wrong are marked
	 * (not by colour only).
	 */
	let {
		givens,
		entries,
		notes,
		selected,
		conflicts,
		wrong,
		solution = null,
		disabled = false,
		onselect
	}: {
		givens: string;
		entries: string;
		notes: number[];
		selected: number | null;
		conflicts: Set<number>;
		wrong: Set<number>;
		solution?: string | null;
		disabled?: boolean;
		onselect: (i: number) => void;
	} = $props();

	const digit = $derived(selected !== null && entries[selected] !== '0' ? entries[selected] : null);

	function related(i: number) {
		if (selected === null || i === selected) return false;
		return row(i) === row(selected) || col(i) === col(selected) || box(i) === box(selected);
	}

	function label(i: number) {
		const value = entries[i];
		const where = tr(`Zeile ${row(i) + 1}, Spalte ${col(i) + 1}`, `Row ${row(i) + 1}, column ${col(i) + 1}`);
		if (givens[i] !== '0') return `${where}: ${value}, ${tr('vorgegeben', 'given')}`;
		if (value === '0') {
			const marks = [1, 2, 3, 4, 5, 6, 7, 8, 9].filter((d) => notes[i] & (1 << (d - 1)));
			return marks.length
				? `${where}: ${tr('leer, Notizen', 'empty, notes')} ${marks.join(' ')}`
				: `${where}: ${tr('leer', 'empty')}`;
		}
		const problems = [conflicts.has(i) && tr('Konflikt', 'conflict'), wrong.has(i) && tr('falsch', 'wrong')].filter(Boolean).join(', ');
		return `${where}: ${value}${problems ? `, ${problems}` : ''}`;
	}
</script>

<div class="board" role="grid" aria-label="Sudoku">
	{#each { length: 9 }, r (r)}
		<div class="line" role="row">
			{#each { length: 9 }, c (c)}
				{@const i = r * 9 + c}
				{@const value = entries[i]}
				{@const given = givens[i] !== '0'}
				<button
					role="gridcell"
					class="cell"
					class:given
					class:selected={i === selected}
					class:related={related(i)}
					class:same={digit !== null && value === digit && i !== selected}
					class:conflict={conflicts.has(i)}
					class:wrong={wrong.has(i)}
					class:revealed={!!solution && value === '0'}
					class:right-edge={c === 2 || c === 5}
					class:bottom-edge={r === 2 || r === 5}
					aria-label={label(i)}
					aria-selected={i === selected}
					tabindex={i === (selected ?? 0) ? 0 : -1}
					data-cell={i}
					{disabled}
					onclick={() => onselect(i)}
				>
					{#if value !== '0'}
						<span class="digit">{value}</span>
					{:else if solution}
						<span class="digit">{solution[i]}</span>
					{:else if notes[i]}
						<span class="notes" aria-hidden="true">
							{#each [1, 2, 3, 4, 5, 6, 7, 8, 9] as d (d)}
								{@const marked = (notes[i] & (1 << (d - 1))) !== 0}
								<span class:same={marked && String(d) === digit}>{marked ? d : ''}</span>
							{/each}
						</span>
					{/if}
				</button>
			{/each}
		</div>
	{/each}
</div>

<style>
	/* digits the player entered: blue, lighter on the dark theme's dark cells */
	.board {
		--entry: var(--lapis);
		--cell-line: color-mix(in srgb, var(--ink) 22%, var(--white));
		--box-line: var(--ink);
	}

	@media (prefers-color-scheme: dark) {
		:global(:root:not([data-theme='light'])) .board {
			--entry: var(--sky);
		}
	}

	:global(:root[data-theme='dark']) .board {
		--entry: var(--sky);
	}

	.board {
		/* the board takes what the screen height leaves, but never gets tiny */
		--cell: clamp(30px, min(calc(var(--room, 600px) / 9.6), calc((100vw - 2 * var(--gutter) - 24px) / 9)), 62px);
		display: grid;
		width: fit-content;
		padding: 4px;
		background: var(--box-line);
		box-shadow: var(--drop);
	}

	.line {
		display: flex;
	}

	.cell {
		position: relative;
		display: grid;
		place-items: center;
		width: var(--cell);
		height: var(--cell);
		padding: 0;
		border: 0;
		/* cell lines and box lines follow the theme: dark on light cells, light on dark ones */
		border-right: 2px solid var(--cell-line);
		border-bottom: 2px solid var(--cell-line);
		background: var(--white);
		color: var(--ink);
		cursor: pointer;
		-webkit-tap-highlight-color: transparent;
	}

	/* the 3 × 3 boxes */
	.cell.right-edge {
		border-right: 4px solid var(--box-line);
	}

	.cell.bottom-edge {
		border-bottom: 4px solid var(--box-line);
	}

	.line:last-child .cell {
		border-bottom: 0;
	}

	.cell:last-child {
		border-right: 0;
	}

	.cell:focus-visible {
		outline: 3px solid var(--lapis);
		outline-offset: -3px;
		z-index: 1;
	}

	.cell.related {
		background: color-mix(in srgb, var(--sky) 22%, var(--white));
	}

	.cell.same {
		background: color-mix(in srgb, var(--sky) 55%, var(--white));
	}

	.cell.selected {
		background: var(--sky);
		color: var(--on-tone);
	}

	.digit {
		font-family: var(--font-display);
		font-size: var(--pix-3);
		line-height: 28px;
		color: var(--entry);
	}

	.given .digit {
		color: var(--ink);
	}

	.selected .digit {
		color: var(--on-tone);
	}

	@media (max-height: 760px), (max-width: 420px) {
		.digit {
			font-size: var(--pix-2);
			line-height: 1;
		}
	}

	/* problems: red tint and an underline, so they don't depend on colour alone */
	.cell.conflict .digit,
	.cell.wrong .digit {
		color: var(--redstone);
		text-decoration: underline 3px;
		text-underline-offset: 4px;
	}

	.cell.wrong {
		background: color-mix(in srgb, var(--redstone) 25%, var(--white));
	}

	.cell.revealed .digit {
		color: var(--ink-soft);
	}

	.notes {
		display: grid;
		grid-template-columns: repeat(3, 1fr);
		width: 100%;
		height: 100%;
		padding: 2px;
		font-size: clamp(9px, calc(var(--cell) / 4.4), 13px);
		font-weight: 700;
		line-height: 1;
		color: var(--ink-soft);
	}

	.notes span {
		display: grid;
		place-items: center;
	}

	/* a note matching the selected digit gets the same tint as cells holding it */
	.notes .same {
		background: color-mix(in srgb, var(--sky) 55%, var(--white));
		color: var(--ink);
	}

	.cell:disabled {
		cursor: default;
	}
</style>
