<script lang="ts" generics="P extends { difficulty: string }">
	import { tr } from '$lib/i18n';
	import type { Snippet } from 'svelte';
	import GamePreview from '$lib/components/GamePreview.svelte';
	import { DIFFICULTY_NAMES, fmtTime } from './format';
	import type { GameRun } from './run.svelte';
	import StartGate from './StartGate.svelte';
	import type { RunView } from './types';
	import type { VeilKind } from './veil';

	/**
	 * What opening a game with a daily puzzle and free games shows (Sudoku, Pixelsweeper): today's
	 * puzzle, pixelated until it is started and the real board from then on (`board`), and a free game
	 * of a chosen level. Only `onplay` starts a clock; here the daily run is only looked at (peek).
	 */
	let {
		run,
		kind,
		shape,
		tone,
		freeTitle,
		freeText,
		lostText,
		levels,
		onplay,
		board
	}: {
		run: GameRun<P>;
		kind: VeilKind;
		/** the size of the daily board for the picture before the start (Pixelsweeper) */
		shape?: { columns: number; rows: number };
		tone: string;
		freeTitle: string;
		freeText: string;
		/** the line under a daily that wasn't solved */
		lostText: string;
		levels: { id: string; detail?: string }[];
		onplay: (choice: string) => void;
		/** the started daily, as it stands */
		board: Snippet<[RunView<P>]>;
	} = $props();

	const view = $derived(run.view);
	const status = $derived(view?.run.status);
	const level = $derived(view?.puzzle.difficulty ?? run.level);
	const going = $derived(status === 'playing');
</script>

<div class="hub">
	<section class="tile" aria-labelledby="daily-h">
		<header>
			<h2 id="daily-h" class="eyebrow">{tr('Tagesrätsel', 'Daily puzzle')}</h2>
			{#if level}<span class="tag">{DIFFICULTY_NAMES[level]}</span>{/if}
		</header>
		{#if view}
			<div class="played">{@render board(view)}</div>
			<p>
				{#if going}{tr('Deine Zeit läuft seit dem Start.', 'Your time has been running since the start.')}
				{:else if status === 'won'}{tr(`Gelöst in ${fmtTime(view.run.durationMs)}`, `Solved in ${fmtTime(view.run.durationMs)}`)}
				{:else}{lostText}{/if}
			</p>
			<button class="btn" data-tone={tone} disabled={run.busy} onclick={() => onplay('daily')}>{going ? tr('Weiterspielen', 'Continue') : tr('Ansehen', 'View')}</button>
		{:else}
			<StartGate {kind} {shape} day={run.today} {tone} busy={run.busy} onstart={() => onplay('daily')} />
		{/if}
	</section>

	<section class="tile" aria-labelledby="free-h">
		<header>
			<h2 id="free-h" class="eyebrow">{freeTitle}</h2>
		</header>
		<GamePreview id={run.game} large themed />
		<p>{freeText}</p>
		<div class="levels" class:pairs={levels.length % 3 !== 0} style:--columns={levels.length % 3 === 0 ? 3 : 2} role="group" aria-label={tr('Stufe wählen', 'Choose a level')}>
			{#each levels as l (l.id)}
				<button class="btn small" data-tone={tone} onclick={() => onplay(l.id)}>
					{DIFFICULTY_NAMES[l.id]}
					{#if l.detail}<span class="detail">{l.detail}</span>{/if}
				</button>
			{/each}
		</div>
	</section>
</div>

<style>
	.hub {
		display: grid;
		grid-template-columns: minmax(0, 1.3fr) minmax(0, 1fr);
		align-items: start;
		gap: 32px 72px;
		width: 100%;
	}

	@media (max-width: 900px) {
		.hub {
			grid-template-columns: minmax(0, 1fr);
		}
	}

	/* one column as wide as the tile: the start gate's max-width needs it, or it runs into the next tile */
	.tile {
		display: grid;
		grid-template-columns: minmax(0, 1fr);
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
		grid-template-columns: repeat(var(--columns), minmax(0, 1fr));
		gap: 8px;
	}

	.levels .btn {
		flex-direction: column;
		gap: 2px;
	}

	/* in pairs, an odd level at the end (Sudoku's Malte mode) takes the whole row; three levels
	   (Pixelsweeper) share one row */
	.levels.pairs .btn:last-child:nth-child(odd) {
		grid-column: 1 / -1;
	}

	/* small text in the body font: the pixel font is only sharp at its own sizes */
	.detail {
		font-family: var(--font-body);
		font-size: 0.75rem;
		font-weight: 700;
		opacity: 0.8;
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
