<script lang="ts">
	import { tr } from '$lib/i18n';
	import type { QuizGame } from './types';

	/** The board of the current round: categories and their values; the host picks by clicking. */
	let {
		board,
		host,
		onpick
	}: {
		board: QuizGame['board'];
		host: boolean;
		onpick: (cat: number, q: number) => void;
	} = $props();

	const rows = $derived(Math.max(...board.categories.map((c) => c.questions.length)));
</script>

<div class="board" style:--cols={board.categories.length} style:--rows={rows} role="grid" aria-label="Board {board.name}">
	{#each board.categories as category, c (c)}
		<div class="col" role="row">
			<div class="cat" role="columnheader">{category.name}</div>
			{#each category.questions as question, q (q)}
				<button
					class="field"
					class:used={question.used}
					class:host
					role="gridcell"
					disabled={!host || question.used}
					aria-label={`${category.name}, ${question.value} ${tr('Punkte', 'points')}${question.used ? tr(', gespielt', ', played') : ''}`}
					onclick={() => onpick(c, q)}
				>
					{#if !question.used}<span class="value">{question.value}</span>{/if}
				</button>
			{/each}
		</div>
	{/each}
</div>

<style>
	.board {
		/* as big as the screen leaves under the header and above the contestants */
		--field: clamp(40px, calc((var(--room, 520px) - 290px) / (var(--rows) + 0.8)), 84px);
		display: grid;
		grid-template-columns: repeat(var(--cols), minmax(0, 1fr));
		gap: 6px;
		width: min(100%, 980px);
	}

	.col {
		display: grid;
		grid-template-rows: auto;
		gap: 6px;
		min-width: 0;
	}

	/* the same height in every column, so the fields line up; long names get three lines */
	.cat {
		display: grid;
		place-items: center;
		height: 52px;
		overflow: hidden;
		padding: 4px 6px;
		background: var(--lapis);
		color: #fff6e0;
		box-shadow: var(--bevel), var(--outline-thin);
		margin: 2px;
		font-size: 0.82rem;
		font-weight: 800;
		line-height: 1.2;
		text-align: center;
		text-transform: uppercase;
		overflow-wrap: break-word;
		hyphens: auto;
	}

	.field {
		height: var(--field);
		padding: 0;
		border: 0;
		background: color-mix(in srgb, var(--lapis) 80%, var(--night));
		color: var(--gold);
		box-shadow: var(--bevel), var(--outline-thin);
		margin: 2px;
		cursor: default;
		transition: transform var(--fast) var(--ease), background var(--fast) var(--ease);
	}

	.field.host:not(:disabled) {
		cursor: pointer;
	}

	@media (hover: hover) {
		.field.host:not(:disabled):hover {
			transform: translateY(-3px);
			background: var(--lapis);
		}
	}

	.field.used {
		background: color-mix(in srgb, var(--ink) 10%, transparent);
		box-shadow: var(--outline-thin);
	}

	.value {
		font-family: var(--font-display);
		font-size: var(--pix-3);
		line-height: 28px;
		text-shadow: 2px 2px 0 rgb(0 0 0 / 0.35);
	}

	@media (max-width: 720px) {
		.value {
			font-size: var(--pix-2);
			line-height: 1;
		}

		/* six columns leave 55px for a name: phones get one row per category instead, with the
		   whole name above its fields (only a word longer than the screen may still break) */
		.board {
			grid-template-columns: minmax(0, 1fr);
			gap: 8px;
		}

		.col {
			grid-template-columns: repeat(var(--rows), minmax(0, 1fr));
			gap: 4px;
		}

		.cat {
			grid-column: 1 / -1;
			height: auto;
			min-height: 26px;
			padding: 3px 8px;
			font-size: 0.75rem;
			overflow-wrap: anywhere;
		}

		.field {
			height: 42px;
		}
	}

	.field:disabled {
		opacity: 1;
	}
</style>
