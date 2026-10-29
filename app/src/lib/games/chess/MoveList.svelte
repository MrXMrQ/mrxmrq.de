<script lang="ts">
	import { tr } from '$lib/i18n';
	import { germanSan } from './board';

	/**
	 * The moves in German notation, two per row. Clicking one shows the position after it;
	 * the buttons step through the game. `shown` is the ply on the board (san.length: the latest).
	 */
	let { san, shown, onshow }: { san: string[]; shown: number; onshow: (ply: number) => void } = $props();

	let list = $state<HTMLOListElement>();
	const rows = $derived(Array.from({ length: Math.ceil(san.length / 2) }, (_, i) => [san[2 * i], san[2 * i + 1]] as const));

	// a new move: the list scrolls itself to the end (never the page)
	$effect(() => {
		void san.length;
		if (list && shown === san.length) list.scrollTop = list.scrollHeight;
	});
</script>

<div class="moves">
	<ol class="list" bind:this={list} aria-label={tr('Züge', 'Moves')}>
		{#each rows as [white, black], i (i)}
			<li>
				<span class="no num">{i + 1}.</span>
				<button class="move" class:on={shown === 2 * i + 1} onclick={() => onshow(2 * i + 1)}>{germanSan(white)}</button>
				{#if black}
					<button class="move" class:on={shown === 2 * i + 2} onclick={() => onshow(2 * i + 2)}>{germanSan(black)}</button>
				{/if}
			</li>
		{:else}
			<li class="empty">{tr('Noch keine Züge', 'No moves yet')}</li>
		{/each}
	</ol>
	<div class="steps" role="group" aria-label={tr('Durch die Partie blättern', 'Step through the game')}>
		<button onclick={() => onshow(0)} disabled={shown === 0} aria-label={tr('Zum Anfang', 'To the start')}>«</button>
		<button onclick={() => onshow(Math.max(0, shown - 1))} disabled={shown === 0} aria-label={tr('Ein Zug zurück', 'One move back')}>‹</button>
		<button onclick={() => onshow(Math.min(san.length, shown + 1))} disabled={shown === san.length} aria-label={tr('Ein Zug vor', 'One move ahead')}>›</button>
		<button onclick={() => onshow(san.length)} disabled={shown === san.length} aria-label={tr('Zum aktuellen Zug', 'To the current move')}>»</button>
	</div>
</div>

<style>
	.moves {
		display: grid;
		gap: 6px;
		background: var(--white);
		color: var(--ink);
		box-shadow: var(--outline-thin);
		margin: 2px;
	}

	.list {
		display: grid;
		align-content: start;
		max-height: 220px;
		min-height: 120px;
		overflow-y: auto;
		margin: 0;
		padding: 6px;
		list-style: none;
		font-variant-numeric: tabular-nums;
	}

	li {
		display: grid;
		grid-template-columns: 2.6rem 1fr 1fr;
		align-items: center;
	}

	li:nth-child(even) {
		background: color-mix(in srgb, var(--ink) 5%, transparent);
	}

	.no {
		padding-left: 4px;
		color: var(--ink-soft);
		font-size: 0.85rem;
	}

	.move {
		padding: 4px 6px;
		border: 0;
		background: transparent;
		color: inherit;
		font: inherit;
		font-weight: 700;
		text-align: left;
		cursor: pointer;
	}

	.move:hover {
		background: color-mix(in srgb, var(--gold) 35%, transparent);
	}

	.move.on {
		background: var(--gold);
		color: var(--on-tone);
	}

	.empty {
		display: block;
		padding: 8px;
		color: var(--ink-soft);
		font-weight: 600;
	}

	.steps {
		display: grid;
		grid-template-columns: repeat(4, 1fr);
		border-top: 2px solid color-mix(in srgb, var(--ink) 12%, transparent);
	}

	.steps button {
		padding: 6px 0;
		border: 0;
		background: transparent;
		color: var(--ink);
		font-size: 1.2rem;
		font-weight: 800;
		cursor: pointer;
	}

	.steps button:disabled {
		opacity: 0.3;
		cursor: default;
	}

	.steps button:not(:disabled):hover {
		background: color-mix(in srgb, var(--ink) 8%, transparent);
	}

	@media (min-width: 1100px) {
		.list {
			max-height: min(360px, calc(var(--room, 600px) - 260px));
		}
	}
</style>
