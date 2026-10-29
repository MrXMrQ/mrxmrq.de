<script lang="ts">
	import { tr } from '$lib/i18n';
	import { MARK_NAMES, type Mark } from './logic';

	/** The six rows: guesses with their marks, the word being typed, empty rows. */
	let {
		tries,
		length,
		guesses,
		marks,
		typed,
		shake = false
	}: {
		tries: number;
		length: number;
		guesses: string[];
		marks: string[];
		typed: string;
		shake?: boolean;
	} = $props();

	const rows = $derived(
		Array.from({ length: tries }, (_, r) => {
			if (r < guesses.length) return { word: guesses[r], marks: marks[r], kind: 'done' as const };
			if (r === guesses.length) return { word: typed, marks: '', kind: 'current' as const };
			return { word: '', marks: '', kind: 'empty' as const };
		})
	);

	function label(row: { word: string; marks: string; kind: string }, r: number) {
		if (row.kind !== 'done')
			return row.kind === 'current'
				? tr(`Zeile ${r + 1}, Eingabe: ${row.word || 'leer'}`, `Row ${r + 1}, typing: ${row.word || 'empty'}`)
				: tr(`Zeile ${r + 1}, leer`, `Row ${r + 1}, empty`);
		const letters = [...row.word].map((l, i) => `${l.toUpperCase()} ${MARK_NAMES[row.marks[i] as Mark]}`);
		return tr(`Zeile ${r + 1}: ${letters.join(', ')}`, `Row ${r + 1}: ${letters.join(', ')}`);
	}
</script>

<div class="grid" style:--length={length} role="group" aria-label={tr('Rateversuche', 'Guesses')}>
	{#each rows as row, r (r)}
		<div class="row" class:shake={shake && row.kind === 'current'} role="img" aria-label={label(row, r)}>
			{#each { length }, i (i)}
				{@const letter = row.word[i] ?? ''}
				{@const mark = row.marks[i] ?? ''}
				<span class="tile {mark}" class:filled={!!letter} class:done={row.kind === 'done'} style:--i={i}>
					{letter}
					{#if mark === 'g' || mark === 'y'}<span class="corner" aria-hidden="true"></span>{/if}
				</span>
			{/each}
		</div>
	{/each}
</div>

<style>
	.grid {
		/* as big as the screen height allows, so grid and keyboard fit without scrolling */
		--tile: clamp(40px, calc((var(--room, 560px) - 164px) / 6.4), 62px);
		display: grid;
		gap: 6px;
		justify-content: center;
	}

	/* phones: the games row and the keyboard need more of the height */
	@media (max-width: 720px) {
		.grid {
			--tile: clamp(34px, calc((var(--room, 560px) - 250px) / 6.4), 56px);
		}
	}

	.row {
		display: grid;
		grid-template-columns: repeat(var(--length), var(--tile));
		gap: 6px;
	}

	.tile {
		position: relative;
		display: grid;
		place-items: center;
		height: var(--tile);
		background: color-mix(in srgb, var(--white) 55%, transparent);
		color: var(--ink);
		box-shadow: inset 0 0 0 2px color-mix(in srgb, var(--ink) 25%, transparent);
		font-family: var(--font-display);
		font-size: var(--pix-3);
		line-height: 28px;
		text-transform: uppercase;
	}

	@media (max-height: 760px), (max-width: 380px) {
		.tile {
			font-size: var(--pix-2);
			line-height: 1;
		}
	}

	.tile.filled {
		box-shadow: inset 0 0 0 2px color-mix(in srgb, var(--ink) 65%, transparent);
		animation: pop 140ms var(--ease);
	}

	/* played letters: dark grey (absent), green and gold, in both themes */
	.tile.done {
		background: #3b3a48;
		color: #fff6e0;
		box-shadow: var(--bevel);
		animation: colour-in 320ms var(--ease) both;
		animation-delay: calc(var(--i) * 90ms);
	}

	.tile.g {
		background: var(--grass);
		color: var(--on-tone);
	}

	.tile.y {
		background: var(--gold);
		color: var(--on-tone);
	}

	/* a second sign besides the colour: a full corner for "right", a notch for "elsewhere" */
	.corner {
		position: absolute;
		top: 4px;
		right: 4px;
		width: 8px;
		height: 8px;
		background: var(--on-tone);
		opacity: 0.55;
	}

	.y .corner {
		width: 8px;
		height: 3px;
	}

	.shake {
		animation: shake 320ms steps(6, jump-none);
	}

	@keyframes colour-in {
		from {
			background: color-mix(in srgb, var(--white) 55%, transparent);
			color: var(--ink);
		}
	}

	@keyframes shake {
		25% {
			translate: -6px 0;
		}
		50% {
			translate: 6px 0;
		}
		75% {
			translate: -3px 0;
		}
	}
</style>
