<script lang="ts">
	import { tr } from '$lib/i18n';
	import { api, errorText } from '$lib/account.svelte';
	import { st } from '$lib/server-text';
	import PixelIcon from '$lib/minecraft/PixelIcon.svelte';
	import { reveal } from '$lib/minecraft/reveal';
	import { DIFFICULTY_NAMES, fmtDay, fmtShortDay, fmtTime, shiftDay } from './format';
	import type { BoardColumn, BoardData, BoardMeta, BoardRow } from './types';

	/**
	 * Every leaderboard of a game, grouped into tabs (from the API's board registry, so a new
	 * board needs no change here). Daily tabs can go back day by day. `refresh` reloads, e.g.
	 * after the player finished; `run` marks a guest's own entry. With `only` it shows that one tab
	 * and no tab bar (the Bestenliste page shows each game's "Allzeit" tab this way).
	 *
	 * Tabs and boxes fade with the scroll like the rest of the site. A box shows the top 10
	 * first; opened to its full length it stays still, so it does not fade while being read.
	 */
	let {
		game,
		tone,
		refresh = 0,
		run = null,
		only,
		prefer
	}: {
		game: string;
		/** accent of the tabs and icons: the game's tone */
		tone?: string;
		refresh?: number;
		run?: string | null;
		/** a board group (tab) to show alone */
		only?: string;
		/** a tab to open, also later when it changes (Wordle: the language being played) */
		prefer?: string;
	} = $props();

	let boards = $state<BoardMeta[]>([]);
	let today = $state<string | null>(null);
	let metaError = $state<string | null>(null);
	let group = $state<string | null>(null);
	let day = $state<string | null>(null);
	let data = $state<Record<string, BoardData | { error: string } | undefined>>({});
	// boxes opened beyond the top 10
	let open = $state<Record<string, boolean>>({});
	const FIRST = 10;

	const groups = $derived([...new Set(boards.map((b) => b.group))]);
	const visible = $derived(boards.filter((b) => b.group === group));
	/** several boards and all of them empty: one note says that better than a box each */
	const allEmpty = $derived(
		visible.length > 1 &&
			visible.every((b) => {
				const result = data[b.id];
				return !!result && !('error' in result) && result.rows.length === 0;
			})
	);
	const daily = $derived(visible.length > 0 && visible.every((b) => b.daily) && !visible.some((b) => b.columns.some((c) => c.kind === 'days')));

	$effect(() => {
		api<{ boards: BoardMeta[]; today: string }>(`games/${game}/boards`)
			.then((res) => {
				boards = res.boards;
				today = res.today;
				day = res.today;
				group = only ?? res.boards[0]?.group ?? null;
			})
			.catch((err) => (metaError = errorText(err)));
	});

	$effect(() => {
		const wanted = prefer;
		if (!only && wanted && boards.some((b) => b.group === wanted)) group = wanted;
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
		if (column.kind === 'date') return value ? fmtShortDay(String(value)) : '–';
		if (column.kind === 'level') return DIFFICULTY_NAMES[String(value)] ?? '–';
		if (column.kind === 'days') return value === 1 ? tr('1 Tag', '1 day') : tr(`${value ?? 0} Tage`, `${value ?? 0} days`);
		return value == null ? '–' : String(value);
	}

	/** Widths of the value columns: counts and levels are short, times, days and dates need more room. */
	function widths(board: BoardMeta): string {
		return board.columns.map((c) => (c.kind === 'count' || c.kind === 'level' ? 'var(--count)' : 'var(--wide)')).join(' ');
	}
</script>

{#if metaError}
	<p class="box flat note" use:reveal>{metaError}</p>
{:else if !boards.length}
	<div class="loading" aria-busy="true"><span class="skeleton"></span><span class="skeleton"></span></div>
{:else}
	{#if !only}
		<div class="bar" data-tone={tone} use:reveal>
			<!-- svelte-ignore a11y_interactive_supports_focus -->
			<div class="tabs" role="tablist" aria-label={tr('Bestenlisten', 'Leaderboards')} tabindex="-1" onkeydown={onTabKey}>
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
						{st(name)}
					</button>
				{/each}
			</div>

			{#if daily && day && today}
				<div class="days" aria-label={tr('Tag', 'Day')}>
					<button class="btn small" onclick={() => (day = shiftDay(day!, -1))} aria-label={tr('Einen Tag zurück', 'One day back')}>←</button>
					<span class="day mono">{day === today ? tr('Heute', 'Today') : fmtDay(day)}</span>
					<button class="btn small" disabled={day >= today} onclick={() => (day = shiftDay(day!, 1))} aria-label={tr('Einen Tag vor', 'One day ahead')}>→</button>
				</div>
			{/if}
		</div>
	{/if}

	<div id="board-panel-{game}" class="grid boards" data-tone={tone} role={only ? undefined : 'tabpanel'} aria-label={st(group) ?? ''}>
		{#if allEmpty}
			<p class="box flat note">{#if !daily}{tr('Noch keine Einträge.', 'No entries yet.')}{:else if day === today}{tr('Heute hat noch niemand gelöst. Du kannst die Liste anführen.', 'Nobody has solved it yet today. You can lead the list.')}{:else}{tr('An diesem Tag hat niemand gelöst.', 'Nobody solved it on this day.')}{/if}</p>
		{/if}
		{#each allEmpty ? [] : visible as board (board.id)}
			{@const result = data[board.id]}
			<section class="box board" class:many={board.columns.length > 2} aria-label={st(board.title)} use:reveal={!open[board.id]}>
				<header>
					<span class="icon"><PixelIcon name={board.guests ? 'user' : board.columns[0]?.key === 'mines' ? 'mine' : board.columns[0]?.kind === 'days' ? 'star' : 'clock'} size={24} /></span>
					<div>
						<h3>{st(board.title)}</h3>
						<p>{st(board.subtitle)}</p>
					</div>
				</header>

				{#if !result}
					<span class="skeleton line"></span><span class="skeleton line"></span>
				{:else if 'error' in result}
					<p class="empty">{result.error}</p>
				{:else if !result.rows.length}
					<p class="empty">{board.guests ? tr('Noch kein Gast.', 'No guest yet.') : tr('Noch keiner.', 'Nobody yet.')}</p>
				{:else}
					{@const full = !!open[board.id]}
					{@const rows = full ? result.rows : result.rows.slice(0, FIRST)}
					{@const me = result.me ?? (full ? null : (result.rows.find((r) => r.me && r.rank > FIRST) ?? null))}
					<div class="cols" aria-hidden="true" style:--values={widths(board)}>
						<span></span><span>{tr('Name', 'Name')}</span>
						{#each board.columns as column (column.key)}<span class="right">{st(column.label)}</span>{/each}
					</div>
					<ol style:--values={widths(board)}>
						{#each rows as row (row.rank)}
							{@render line(board, row)}
						{/each}
						{#if me}
							<li class="gap" aria-hidden="true">…</li>
							{@render line(board, me)}
						{/if}
					</ol>
					<div class="foot">
						{#if result.rows.length > FIRST}
							<button class="more-btn" aria-expanded={full} onclick={() => (open[board.id] = !full)}>
								{full ? tr('Nur die Top 10', 'Only the top 10') : tr(`Alle ${result.rows.length} anzeigen`, `Show all ${result.rows.length}`)}
							</button>
						{/if}
						{#if result.total > result.rows.length}
							<span class="more">{tr(`${result.total} insgesamt`, `${result.total} in total`)}</span>
						{/if}
					</div>
				{/if}
			</section>
		{/each}
	</div>
{/if}

{#snippet line(board: BoardMeta, row: BoardRow)}
	<li class:me={row.me}>
		<span class="rank num">{row.rank}</span>
		<span class="who">
			<span class="name">{st(row.name)}</span>
			{#if row.me}<span class="tag you">{tr('Du', 'You')}</span>{/if}
			{#if row.guest && !board.guests}<span class="tag">{tr('Gast', 'Guest')}</span>{/if}
		</span>
		{#each board.columns as column (column.key)}
			<span class="value" class:num={column.kind !== 'level'} class:label={column.kind === 'level'}>{cell(row, column)}</span>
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

	/* wide enough for name and two figures side by side */
	.boards {
		--min: 420px;
		align-items: start;
	}

	.board {
		--wide: 6.5rem;
		--count: 4.5rem;
		container: board / inline-size;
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
		/* fixed value columns, so every row and the header line up */
		grid-template-columns: 2rem minmax(0, 1fr) var(--values, var(--wide));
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

	li:nth-child(1):not(.gap) .rank {
		--medal: #ffd83f;
	}

	li:nth-child(2):not(.gap) .rank {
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

	.label {
		font-size: 0.85rem;
		font-weight: 800;
	}

	/* phones: narrower figures, so the name keeps its room */
	@media (max-width: 480px) {
		.board {
			--wide: 5rem;
			--count: 4rem;
		}

		.cols,
		li {
			grid-template-columns: 1.75rem minmax(0, 1fr) var(--values, var(--wide));
			gap: 8px;
		}
	}

	/* three figures or more on a narrow board: the name gets its own line, the figures go below */
	@container board (max-width: 430px) {
		.many li {
			row-gap: 0;
			padding-block: 4px;
		}

		.many .rank {
			grid-row: span 2;
		}

		.many .who {
			grid-column: 2 / -1;
		}

		.many .who + .value {
			grid-column-start: 3;
		}
	}

	.foot {
		display: flex;
		flex-wrap: wrap;
		align-items: center;
		justify-content: space-between;
		gap: 8px 16px;
	}

	.foot:empty {
		display: none;
	}

	.more-btn {
		margin-top: 10px;
		padding: 4px 10px;
		border: 0;
		background: var(--paper-2);
		color: var(--ink);
		box-shadow: var(--outline-thin);
		font-weight: 800;
		cursor: pointer;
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
