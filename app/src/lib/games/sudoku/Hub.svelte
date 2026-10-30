<script lang="ts">
	import { tr } from '$lib/i18n';
	import GamePreview from '$lib/components/GamePreview.svelte';
	import { DIFFICULTY_NAMES, fmtTime } from '$lib/games/format';
	import type { GameRun } from '$lib/games/run.svelte';
	import StartGate from '$lib/games/StartGate.svelte';
	import type { SudokuPuzzle } from '$lib/games/types';

	/**
	 * What opening Sudoku shows: today's puzzle, pixelated until it is started, and a free game of a
	 * chosen level. Only `onplay` starts a clock; here the daily run is only looked at (peek).
	 */
	let { run, levels, tone, onplay }: { run: GameRun<SudokuPuzzle>; levels: string[]; tone: string; onplay: (choice: string) => void } = $props();

	const view = $derived(run.view);
	const status = $derived(view?.run.status);
	const level = $derived(view?.puzzle.difficulty ?? run.level);
</script>

<div class="hub">
	<section class="tile" aria-labelledby="daily-h">
		<header>
			<h2 id="daily-h" class="eyebrow">{tr('Tagesrätsel', 'Daily puzzle')}</h2>
			{#if level}<span class="tag">{DIFFICULTY_NAMES[level]}</span>{/if}
		</header>
		{#if view || run.waiting}
			<StartGate
				kind="sudoku"
				day={view?.today ?? run.today}
				{tone}
				busy={run.busy}
				title={status === 'won' ? tr('Geschafft', 'Done') : status === 'playing' ? tr('Läuft', 'Going') : status ? tr('Vorbei', 'Over') : undefined}
				label={status === 'playing' ? tr('Weiterspielen', 'Continue') : status ? tr('Ansehen', 'View') : 'Start'}
				note={status === 'won'
					? tr(`Gelöst in ${fmtTime(view?.run.durationMs)}`, `Solved in ${fmtTime(view?.run.durationMs)}`)
					: status === 'playing'
						? tr('Deine Zeit läuft seit dem Start.', 'Your time has been running since the start.')
						: status
							? tr('Morgen gibt es ein neues.', 'There’s a new one tomorrow.')
							: undefined}
				onstart={() => onplay('daily')}
			/>
		{:else}
			<div class="loading" aria-busy="true" aria-label={tr('Wird geladen', 'Loading')}><span class="skeleton"></span></div>
		{/if}
	</section>

	<section class="tile" aria-labelledby="free-h">
		<header>
			<h2 id="free-h" class="eyebrow">{tr('Freies Sudoku', 'Free Sudoku')}</h2>
		</header>
		<GamePreview id="sudoku" large />
		<p>{tr('Jederzeit, so oft du willst. Zählt nicht fürs Tagesrätsel und hat eigene Bestenlisten.', 'Any time, as often as you like. Doesn’t count for the daily puzzle and has leaderboards of its own.')}</p>
		<div class="levels" role="group" aria-label={tr('Stufe wählen', 'Choose a level')}>
			{#each levels as l (l)}
				<button class="btn small" data-tone={tone} onclick={() => onplay(l)}>{DIFFICULTY_NAMES[l]}</button>
			{/each}
		</div>
	</section>
</div>

<style>
	.hub {
		display: grid;
		grid-template-columns: minmax(0, 1.3fr) minmax(0, 1fr);
		align-items: start;
		gap: 24px 40px;
		width: 100%;
	}

	@media (max-width: 900px) {
		.hub {
			grid-template-columns: minmax(0, 1fr);
		}
	}

	.tile {
		display: grid;
		gap: 12px;
	}

	header {
		display: flex;
		flex-wrap: wrap;
		align-items: center;
		gap: 6px 12px;
	}

	h2 {
		margin: 0;
	}

	.tag {
		padding: 2px 8px;
		font-size: 0.85rem;
		font-weight: 800;
		box-shadow: inset 0 0 0 2px color-mix(in srgb, currentColor 30%, transparent);
	}

	p {
		margin: 0;
		font-weight: 600;
	}

	.levels {
		display: grid;
		grid-template-columns: repeat(2, minmax(0, 1fr));
		gap: 8px;
	}

	.tile :global(.gate) {
		margin-inline: 0;
	}

	.loading .skeleton {
		width: 100%;
		aspect-ratio: 1;
	}
</style>
