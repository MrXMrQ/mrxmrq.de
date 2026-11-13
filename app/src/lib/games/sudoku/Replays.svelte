<script lang="ts">
	import { tick } from 'svelte';
	import { tr } from '$lib/i18n';
	import { account, api, errorText } from '$lib/account.svelte';
	import { st } from '$lib/server-text';
	import { reveal } from '$lib/minecraft/reveal';
	import { DIFFICULTY_NAMES, fmtDay, fmtShortDay, fmtTime, shiftDay } from '../format';
	import ReplayPlayer, { type ReplayData } from './ReplayPlayer.svelte';

	/**
	 * Finished Sudokus to watch again (app/api/games.py, /sudoku/replays): a day's daily Sudoku, or
	 * the latest free ones by level. Accounts on the leaderboards only; today's daily replays
	 * unlock once the viewer has finished today's puzzle. `refresh` reloads after an own game.
	 */
	let { refresh = 0 }: { refresh?: number } = $props();

	interface Row {
		id: string;
		name: string;
		mode: 'daily' | 'free';
		day: string;
		difficulty: string;
		solved: boolean;
		durationMs: number | null;
		moves: number | null;
		mistakes: number;
		checks: number;
		me: boolean;
	}

	const LEVELS = ['easy', 'medium', 'hard', 'expert', 'malte'];

	let mode = $state<'daily' | 'free'>('daily');
	let day = $state<string | null>(null);
	let today = $state<string | null>(null);
	let level = $state<string | null>(null);
	let rows = $state<Row[] | null>(null);
	let locked = $state<string | null>(null);
	let error = $state<string | null>(null);
	let open = $state<ReplayData | null>(null);
	let opening = $state<string | null>(null);
	let player = $state<HTMLElement>();
	let request = 0;

	$effect(() => {
		void refresh;
		void account.user?.name;
		const params = new URLSearchParams({ mode });
		if (mode === 'daily' && day) params.set('day', day);
		if (mode === 'free' && level) params.set('level', level);
		const mine = ++request;
		error = null;
		api<{ today: string; day?: string; locked: string | null; replays: Row[] }>(`games/sudoku/replays?${params}`)
			.then((res) => {
				if (mine !== request) return;
				today = res.today;
				day ??= res.day ?? null;
				locked = res.locked;
				rows = res.replays;
			})
			.catch((err) => mine === request && ((error = errorText(err)), (rows = [])));
	});

	async function watch(row: Row) {
		opening = row.id;
		try {
			open = await api<ReplayData>(`games/sudoku/replays/${row.id}`);
			await tick();
			player?.scrollIntoView({ behavior: 'smooth', block: 'start' });
		} catch (err) {
			error = errorText(err);
		} finally {
			opening = null;
		}
	}
</script>

{#if open}
	<div class="open" bind:this={player}>
		<ReplayPlayer replay={open} onclose={() => (open = null)} />
	</div>
{/if}

<div class="bar" use:reveal>
	<div class="tabs" role="group" aria-label={tr('Welche Replays', 'Which replays')}>
		<button class="tab" aria-pressed={mode === 'daily'} onclick={() => (mode = 'daily')}>{tr('Tages-Sudoku', 'Daily Sudoku')}</button>
		<button class="tab" aria-pressed={mode === 'free'} onclick={() => (mode = 'free')}>{tr('Freie Sudokus', 'Free Sudokus')}</button>
	</div>
	{#if mode === 'daily' && day && today}
		<div class="days" aria-label={tr('Tag', 'Day')}>
			<button class="btn small" onclick={() => (day = shiftDay(day!, -1))} aria-label={tr('Einen Tag zurück', 'One day back')}>←</button>
			<span class="day mono">{day === today ? tr('Heute', 'Today') : fmtDay(day)}</span>
			<button class="btn small" disabled={day >= today} onclick={() => (day = shiftDay(day!, 1))} aria-label={tr('Einen Tag vor', 'One day ahead')}>→</button>
		</div>
	{:else if mode === 'free'}
		<div class="tabs levels" role="group" aria-label={tr('Stufe', 'Level')}>
			<button class="tab" aria-pressed={level === null} onclick={() => (level = null)}>{tr('Alle', 'All')}</button>
			{#each LEVELS as l (l)}
				<button class="tab" aria-pressed={level === l} onclick={() => (level = l)}>{DIFFICULTY_NAMES[l]}</button>
			{/each}
		</div>
	{/if}
</div>

<section class="box list" aria-label="Replays" use:reveal={false}>
	{#if rows === null}
		<span class="skeleton line"></span><span class="skeleton line"></span>
	{:else if locked}
		<p class="empty">🔒 {st(locked)} <a href="/games/sudoku/?play=daily">{tr('Zum Tages-Sudoku →', 'To the daily Sudoku →')}</a></p>
	{:else if error}
		<p class="empty">{error}</p>
	{:else if !rows.length}
		<p class="empty">
			{mode === 'daily' ? tr('Für diesen Tag gibt es noch kein Replay.', 'No replay for this day yet.') : tr('Noch keine Replays von freien Sudokus.', 'No replays of free Sudokus yet.')}
		</p>
	{:else}
		<div class="table">
			<div class="cols" aria-hidden="true">
				<span></span><span>{tr('Name', 'Name')}</span><span class="right level">{tr('Stufe', 'Level')}</span><span class="right">{tr('Zeit', 'Time')}</span><span class="right wide">{tr('Züge', 'Moves')}</span><span></span>
			</div>
			<ol>
				{#each rows as row, i (row.id)}
					<li class:me={row.me} class:failed={!row.solved}>
						<span class="rank num">{row.solved && mode === 'daily' ? i + 1 : ''}</span>
						<span class="who">
							<span class="name">{st(row.name)}</span>
							{#if row.me}<span class="tag you">{tr('Du', 'You')}</span>{/if}
							<span class="sub">{mode === 'free' ? fmtShortDay(row.day) : ''}{#if !row.solved}{mode === 'free' ? ' · ' : ''}✗ {tr('aufgegeben', 'given up')}{/if}</span>
						</span>
						<span class="value label level">{DIFFICULTY_NAMES[row.difficulty] ?? row.difficulty}</span>
						<span class="value num">{row.solved ? fmtTime(row.durationMs) : '–'}</span>
						<span class="value num wide">{row.moves ?? '–'}</span>
						<button class="btn small watch" data-tone="sky" disabled={opening === row.id} onclick={() => watch(row)} aria-label={tr(`Replay von ${row.name} ansehen`, `Watch ${row.name}’s replay`)}>
							▶<span class="watch-text"> {tr('Ansehen', 'Watch')}</span>
						</button>
					</li>
				{/each}
			</ol>
		</div>
	{/if}
</section>

<style>
	.open {
		margin-bottom: 24px;
		scroll-margin-top: calc(var(--header-h) + 16px);
	}

	.bar {
		display: flex;
		flex-wrap: wrap;
		align-items: center;
		justify-content: space-between;
		gap: 12px 20px;
		margin-bottom: 16px;
	}

	.tabs {
		display: flex;
		flex-wrap: wrap;
		gap: 2px;
		padding: 4px;
		background: var(--paper-2);
		color: var(--ink);
		box-shadow: var(--outline-thin);
		margin: 2px;
	}

	.tab {
		min-height: 40px;
		padding: 6px 12px;
		border: 0;
		background: none;
		color: inherit;
		font-family: var(--font-display);
		font-size: var(--pix-2);
		line-height: 1;
		cursor: pointer;
	}

	.levels .tab {
		min-height: 34px;
		padding-inline: 9px;
	}

	@media (hover: hover) {
		.tab:hover:not([aria-pressed='true']) {
			background: var(--white);
		}
	}

	.tab[aria-pressed='true'] {
		background: var(--sky);
		color: var(--on-tone);
		box-shadow: var(--bevel);
	}

	.days {
		display: flex;
		align-items: center;
		gap: 4px;
	}

	.days .btn {
		margin-block: 0 8px;
	}

	.day {
		min-width: 9ch;
		text-align: center;
		line-height: 1;
	}

	.list {
		padding: 16px;
	}

	/* one grid for the header and every row (subgrid): each column is as wide as its widest cell,
	   so labels and values line up whatever the button or a time needs */
	.table {
		display: grid;
		grid-template-columns: 2rem minmax(0, 1fr) repeat(4, auto);
		column-gap: 16px;
	}

	.cols,
	ol,
	li {
		display: grid;
		grid-column: 1 / -1;
		grid-template-columns: subgrid;
		align-items: center;
	}

	.cols {
		padding-bottom: 4px;
		font-size: 0.72rem;
		font-weight: 800;
		letter-spacing: 0.04em;
		text-transform: uppercase;
		opacity: 0.65;
	}

	ol {
		margin: 0;
		padding: 0;
		list-style: none;
	}

	.watch {
		justify-self: end;
	}

	li {
		min-height: 48px;
		padding-block: 3px;
		border-top: 2px solid color-mix(in srgb, currentColor 14%, transparent);
	}

	li:first-child {
		border-top: 0;
	}

	li.me {
		background: color-mix(in srgb, var(--gold) 30%, transparent);
	}

	li.failed .value {
		opacity: 0.7;
	}

	.rank {
		text-align: center;
	}

	.who {
		display: flex;
		flex-wrap: wrap;
		align-items: center;
		gap: 2px 6px;
		min-width: 0;
	}

	.name {
		overflow: hidden;
		text-overflow: ellipsis;
		white-space: nowrap;
		font-weight: 700;
	}

	.sub {
		flex-basis: 100%;
		font-size: 0.8rem;
		font-weight: 650;
		opacity: 0.75;
	}

	.sub:empty {
		display: none;
	}

	.tag {
		flex: none;
		padding: 1px 6px;
		background: var(--gold);
		color: var(--on-tone);
		box-shadow: var(--outline-thin);
		margin: 2px;
		font-size: 0.7rem;
		font-weight: 800;
		text-transform: uppercase;
	}

	.value,
	.right {
		text-align: right;
		white-space: nowrap;
	}

	.label {
		font-size: 0.85rem;
		font-weight: 800;
	}

	.watch {
		margin-block: 0 6px;
	}

	.empty {
		margin: 0;
		padding-block: 8px;
		font-weight: 650;
	}

	.empty a {
		color: inherit;
		font-weight: 800;
	}

	.line {
		display: block;
		height: 18px;
		margin-block: 12px;
	}

	/* phones: the button keeps only its arrow, the moves go */
	@media (max-width: 560px) {
		.table {
			grid-template-columns: 1.5rem minmax(0, 1fr) repeat(3, auto);
			column-gap: 10px;
		}

		.wide,
		.watch-text {
			display: none;
		}
	}

	/* small phones: the name needs the room more than the level */
	@media (max-width: 420px) {
		.table {
			grid-template-columns: 1.5rem minmax(0, 1fr) repeat(2, auto);
		}

		.level {
			display: none;
		}
	}
</style>
