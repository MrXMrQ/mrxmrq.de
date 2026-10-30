<script lang="ts">
	import { tr } from '$lib/i18n';
	import GamePreview from '$lib/components/GamePreview.svelte';
	import { DIFFICULTY_NAMES, fmtTime } from '$lib/games/format';
	import type { GameRun } from '$lib/games/run.svelte';
	import StartGate from '$lib/games/StartGate.svelte';
	import Board from '$lib/games/sudoku/Board.svelte';
	import type { SudokuPuzzle } from '$lib/games/types';

	/**
	 * What opening Sudoku shows: today's puzzle, pixelated until it is started and the real board from
	 * then on, and a free game of a chosen level. Only `onplay` starts a clock; here the daily run is
	 * only looked at (peek).
	 */
	let { run, levels, tone, onplay }: { run: GameRun<SudokuPuzzle>; levels: string[]; tone: string; onplay: (choice: string) => void } = $props();

	const view = $derived(run.view);
	const status = $derived(view?.run.status);
	const level = $derived(view?.puzzle.difficulty ?? run.level);
	const going = $derived(status === 'playing');
	const NOTHING = new Set<number>();
</script>

<div class="hub">
	<section class="tile" aria-labelledby="daily-h">
		<header>
			<h2 id="daily-h" class="eyebrow">{tr('Tagesrätsel', 'Daily puzzle')}</h2>
			{#if level}<span class="tag">{DIFFICULTY_NAMES[level]}</span>{/if}
		</header>
		{#if view}
			<div class="played">
				<Board
					givens={view.puzzle.givens}
					entries={view.puzzle.entries}
					notes={view.puzzle.notes}
					selected={null}
					conflicts={NOTHING}
					wrong={NOTHING}
					solution={going ? null : view.puzzle.solution}
					disabled
					onselect={() => {}}
				/>
			</div>
			<p>
				{#if going}{tr('Deine Zeit läuft seit dem Start.', 'Your time has been running since the start.')}
				{:else if status === 'won'}{tr(`Gelöst in ${fmtTime(view.run.durationMs)}`, `Solved in ${fmtTime(view.run.durationMs)}`)}
				{:else}{tr('Aufgegeben. Morgen gibt es ein neues.', 'Given up. There’s a new one tomorrow.')}{/if}
			</p>
			<button class="btn" data-tone={tone} disabled={run.busy} onclick={() => onplay('daily')}>{going ? tr('Weiterspielen', 'Continue') : tr('Ansehen', 'View')}</button>
		{:else}
			<StartGate kind="sudoku" day={run.today} {tone} busy={run.busy} onstart={() => onplay('daily')} />
		{/if}
	</section>

	<section class="tile" aria-labelledby="free-h">
		<header>
			<h2 id="free-h" class="eyebrow">{tr('Freies Sudoku', 'Free Sudoku')}</h2>
		</header>
		<GamePreview id="sudoku" large themed />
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

	/* the board of the game, a size smaller: --room is what it measures itself by */
	.played {
		--room: 420px;
	}

	.tile > .btn {
		justify-self: start;
	}
</style>
