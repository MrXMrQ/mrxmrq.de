<script lang="ts">
	import { api, errorText } from '$lib/account.svelte';
	import PixelIcon from '$lib/minecraft/PixelIcon.svelte';
	import { reveal } from '$lib/minecraft/reveal';
	import { fmtDay, fmtTime, shiftDay } from './format';
	import type { BoardColumn, BoardData, BoardMeta, BoardRow } from './types';

	/**
	 * Every leaderboard of a game, grouped into tabs (from the API's board registry, so a new
	 * board needs no change here). Daily tabs can go back day by day. `refresh` reloads, e.g.
	 * after the player finished; `run` marks a guest's own entry.
	 */
	let {
		game,
		tone,
		refresh = 0,
		run = null
	}: {
		game: string;
		/** accent of the tabs and icons: the game's tone */
		tone?: string;
		refresh?: number;
		run?: string | null;
	} = $props();

	let boards = $state<BoardMeta[]>([]);
	let today = $state<string | null>(null);
	let metaError = $state<string | null>(null);
	let group = $state<string | null>(null);
	let day = $state<string | null>(null);
	let data = $state<Record<string, BoardData | { error: string } | undefined>>({});

	const groups = $derived([...new Set(boards.map((b) => b.group))]);
	const visible = $derived(boards.filter((b) => b.group === group));
	const daily = $derived(visible.length > 0 && visible.every((b) => b.daily) && !visible.some((b) => b.columns.some((c) => c.kind === 'days')));

	$effect(() => {
		api<{ boards: BoardMeta[]; today: string }>(`games/${game}/boards`)
			.then((res) => {
				boards = res.boards;
				today = res.today;
				day = res.today;
				group = res.boards[0]?.group ?? null;
			})
			.catch((err) => (metaError = errorText(err)));
	});

	// answers of an older request (another tab or day) must not replace newer ones
	let request = 0;

	$effect(() => {
		// dependencies: the boards shown, the day, refresh
		const shown = visible;
		const when = day;
		void refresh;
		const mine = ++request;
		for (const board of shown) {
			const params = new URLSearchParams();
			if (board.daily && when) params.set('day', when);
			if (run) params.set('run', run);
			api<BoardData>(`games/boards/${board.id}?${params}`)
				.then((res) => {
					if (mine === request) data[board.id] = res;
				})
				.catch((err) => {
					if (mine === request) data[board.id] = { error: errorText(err) };
				});
		}
	});

	function onTabKey(event: KeyboardEvent) {
		const keys: Record<string, number> = { ArrowRight: 1, ArrowLeft: -1, Home: -Infinity, End: Infinity };
		if (!(event.key in keys) || !groups.length) return;
		event.preventDefault();
		const index = groups.indexOf(group ?? '');
		const next = Math.max(0, Math.min(groups.length - 1, index + keys[event.key]));
		group = groups[next];
		document.getElementById(`board-tab-${game}-${next}`)?.focus();
	}

	function cell(row: BoardRow, column: BoardColumn): string {
		const value = row[column.key];
		if (column.kind === 'time') return fmtTime(value as number);
		if (column.kind === 'result') return value === 'won' ? 'gelöst' : 'nicht gelöst';
		if (column.kind === 'days') return value === 1 ? '1 Tag' : `${value ?? 0} Tage`;
		return value == null ? '–' : String(value);
	}
</script>

{#if metaError}
	<p class="box flat note">{metaError}</p>
{:else if !boards.length}
	<div class="loading" aria-busy="true"><span class="skeleton"></span><span class="skeleton"></span></div>
{:else}
	<div class="bar" data-tone={tone}>
		<!-- svelte-ignore a11y_interactive_supports_focus -->
		<div class="tabs" role="tablist" aria-label="Bestenlisten" tabindex="-1" onkeydown={onTabKey}>
			{#each groups as name, i (name)}
				{@const selected = name === group}
				<button
					id="board-tab-{game}-{i}"
					role="tab"
					class="tab"
					aria-selected={selected}
					aria-controls="board-panel-{game}"
					tabindex={selected ? 0 : -1}
					onclick={() => (group = name)}
				>
					{name}
				</button>
			{/each}
		</div>

		{#if daily && day && today}
			<div class="days" aria-label="Tag">
				<button class="btn small" onclick={() => (day = shiftDay(day!, -1))} aria-label="Einen Tag zurück">←</button>
				<span class="day mono">{day === today ? 'Heute' : fmtDay(day)}</span>
				<button class="btn small" disabled={day >= today} onclick={() => (day = shiftDay(day!, 1))} aria-label="Einen Tag vor">→</button>
			</div>
		{/if}
	</div>

	<div id="board-panel-{game}" class="grid boards" data-tone={tone} role="tabpanel" aria-label={group ?? ''}>
		{#each visible as board, i (board.id)}
			{@const result = data[board.id]}
			<section class="box board" style:--i={i % 3} use:reveal aria-label={board.title}>
				<header>
					<span class="icon"><PixelIcon name={board.guests ? 'user' : board.columns[0]?.kind === 'days' ? 'star' : 'clock'} size={24} /></span>
					<div>
						<h3>{board.title}</h3>
						<p>{board.subtitle}</p>
					</div>
				</header>

				{#if !result}
					<span class="skeleton line"></span><span class="skeleton line"></span>
				{:else if 'error' in result}
					<p class="empty">{result.error}</p>
				{:else if !result.rows.length}
					<p class="empty">{board.guests ? 'Noch kein Gast.' : 'Noch keiner.'}</p>
				{:else}
					<div class="cols" aria-hidden="true" style:--n={board.columns.length}>
						<span></span><span>Name</span>
						{#each board.columns as column (column.key)}<span class="right">{column.label}</span>{/each}
					</div>
					<ol style:--n={board.columns.length}>
						{#each result.rows as row (row.rank)}
							{@render line(board, row)}
						{/each}
						{#if result.me}
							<li class="gap" aria-hidden="true">…</li>
							{@render line(board, result.me)}
						{/if}
					</ol>
					{#if result.total > result.rows.length}
						<p class="more">{result.total} insgesamt</p>
					{/if}
				{/if}
			</section>
		{/each}
	</div>
{/if}

{#snippet line(board: BoardMeta, row: BoardRow)}
	<li class:me={row.me} class:failed={row.solved === false}>
		<span class="rank num">{row.rank}</span>
		<span class="who">
			<span class="name">{row.name}</span>
			{#if row.me}<span class="tag you">Du</span>{/if}
			{#if row.guest && !board.guests}<span class="tag">Gast</span>{/if}
		</span>
		{#each board.columns as column (column.key)}
			<span class="value" class:num={column.kind !== 'result'} class:result={column.kind === 'result'}>
				{#if column.kind === 'result'}<span aria-hidden="true">{row[column.key] === 'won' ? '✓' : '✗'}</span>{/if}
				{cell(row, column)}
			</span>
		{/each}
	</li>
{/snippet}

<style>
	.bar {
		display: flex;
		flex-wrap: wrap;
		align-items: center;
		justify-content: space-between;
		gap: 12px 20px;
		margin-bottom: 20px;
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
		transition: background var(--fast) var(--ease);
	}

	@media (hover: hover) {
		.tab:hover {
			background: var(--white);
		}
	}

	.tab:focus-visible {
		outline-offset: -3px;
	}

	.tab[aria-selected='true'] {
		background: var(--tone);
		color: var(--tone-fg);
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

	.boards {
		--min: 300px;
		align-items: start;
	}

	.board {
		padding: 16px;
	}

	header {
		display: flex;
		align-items: center;
		gap: 12px;
		margin-bottom: 12px;
	}

	.icon {
		display: grid;
		place-items: center;
		flex: none;
		width: 44px;
		height: 44px;
		background: var(--night);
		color: var(--tone);
	}

	h3 {
		margin: 0;
		font-size: var(--pix-3);
		line-height: 28px;
		text-transform: uppercase;
	}

	header p {
		margin: 2px 0 0;
		font-size: 0.92rem;
		font-weight: 600;
		opacity: 0.8;
	}

	.cols,
	li {
		display: grid;
		grid-template-columns: 2rem minmax(0, 1fr) repeat(var(--n, 1), minmax(4.5rem, auto));
		align-items: center;
		gap: 10px;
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

	li {
		min-height: 42px;
		border-top: 2px solid color-mix(in srgb, currentColor 14%, transparent);
	}

	li:first-child {
		border-top: 0;
	}

	li.me {
		background: color-mix(in srgb, var(--gold) 30%, transparent);
	}

	li.failed {
		opacity: 0.7;
	}

	li.gap {
		display: block;
		min-height: 0;
		padding: 2px 0;
		text-align: center;
		opacity: 0.6;
	}

	.rank {
		text-align: center;
		line-height: 28px;
	}

	/* medals: gold, silver, bronze with a Minecraft bevel (like the Minecraft boards) */
	li:nth-child(-n + 3):not(.gap) .rank {
		--medal: #e8a064;
		background: var(--medal);
		color: var(--on-tone);
		box-shadow:
			inset 0 2px 0 rgb(255 255 255 / 0.55),
			inset 0 -2px 0 rgb(0 0 0 / 0.22),
			0 0 0 2px var(--night);
		margin-inline: 2px;
	}

	li:first-child .rank {
		--medal: #ffd83f;
	}

	li:nth-child(2) .rank {
		--medal: #e4e8ef;
	}

	.who {
		display: flex;
		align-items: center;
		gap: 6px;
		min-width: 0;
	}

	.name {
		overflow: hidden;
		text-overflow: ellipsis;
		white-space: nowrap;
		font-weight: 700;
	}

	.tag {
		flex: none;
		padding: 1px 6px;
		background: var(--paper-2);
		box-shadow: var(--outline-thin);
		margin: 2px;
		font-size: 0.7rem;
		font-weight: 800;
		text-transform: uppercase;
	}

	.tag.you {
		background: var(--gold);
		color: var(--on-tone);
	}

	.value,
	.right {
		text-align: right;
		white-space: nowrap;
	}

	.result {
		font-size: 0.85rem;
		font-weight: 800;
	}

	.empty,
	.more {
		margin: 0;
		padding-block: 10px 2px;
		font-weight: 600;
		opacity: 0.8;
	}

	.line {
		height: 18px;
		margin-block: 12px;
	}

	.loading {
		display: grid;
		gap: 12px;
		max-width: 520px;
	}

	.loading .skeleton {
		height: 48px;
	}

	.note {
		max-width: 620px;
		font-weight: 600;
	}
</style>
