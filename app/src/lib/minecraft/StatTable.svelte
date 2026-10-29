<script lang="ts" module>
	import { i18n, tr } from '$lib/i18n';
	export interface Column {
		id: string;
		label: string;
		tone: string;
	}

	export interface TableRow {
		key: string;
		label: string;
		values: Record<string, number>;
	}
</script>

<script lang="ts">
	import { untrack } from 'svelte';
	import { fmtNumber } from './format';

	/**
	 * One row per block, item or mob, one column per stat category (like Minecraft's own
	 * statistics screen). Click a column to sort by it; on phones only the chosen column is
	 * shown and chips switch between them. Search and pages for long tables.
	 */
	let {
		columns,
		rows,
		name,
		noun,
		pageSize = 50
	}: {
		columns: Column[];
		rows: TableRow[];
		/** header of the first column ("Block / Item") */
		name: string;
		/** what the rows are, plural ("Blöcke & Items") */
		noun: string;
		pageSize?: number;
	} = $props();

	// starts with the first column; the table is created anew for each tab
	let sortBy = $state(untrack(() => columns[0]?.id) ?? 'name');
	let query = $state('');
	let pages = $state(1);

	const total = (row: TableRow) => columns.reduce((n, c) => n + (row.values[c.id] ?? 0), 0);

	const sorted = $derived.by(() => {
		const q = query.trim().toLowerCase();
		const list = q ? rows.filter((r) => r.label.toLowerCase().includes(q)) : rows;
		const by = sortBy;
		return [...list].sort((a, b) =>
			by === 'name'
				? a.label.localeCompare(b.label, i18n.lang)
				: (b.values[by] ?? 0) - (a.values[by] ?? 0) || total(b) - total(a) || a.label.localeCompare(b.label, i18n.lang)
		);
	});
	const visible = $derived(sorted.slice(0, pages * pageSize));

	function sort(id: string) {
		sortBy = id;
		pages = 1;
	}
</script>

<div class="box table-box" class:narrow={columns.length <= 3}>
	<div class="toolbar">
		<label>
			<span class="visually-hidden">{tr(`${noun} suchen`, `Search ${noun}`)}</span>
			<input class="input" type="search" placeholder={tr('Suchen …', 'Search …')} bind:value={query} oninput={() => (pages = 1)} />
		</label>
		<span class="total">{fmtNumber(sorted.length)} {noun}</span>
	</div>

	<!-- phones: one column at a time -->
	<div class="picker" role="group" aria-label={tr('Spalte wählen', 'Choose column')}>
		{#each columns as col (col.id)}
			<button class="pick" data-tone={col.tone} aria-pressed={sortBy === col.id} onclick={() => sort(col.id)}>{col.label}</button>
		{/each}
	</div>

	{#if visible.length}
		<table>
			<thead>
				<tr>
					<th scope="col" class="name-col" aria-sort={sortBy === 'name' ? 'ascending' : undefined}>
						<button onclick={() => sort('name')}>{name}</button>
					</th>
					{#each columns as col (col.id)}
						<th scope="col" class="val" class:active={sortBy === col.id} data-tone={col.tone} aria-sort={sortBy === col.id ? 'descending' : undefined}>
							<button onclick={() => sort(col.id)}>{col.label}</button>
						</th>
					{/each}
				</tr>
			</thead>
			<tbody>
				{#each visible as row (row.key)}
					<tr>
						<th scope="row">{row.label}</th>
						{#each columns as col (col.id)}
							{@const v = row.values[col.id] ?? 0}
							<td class="val num" class:active={sortBy === col.id} class:zero={!v} data-tone={col.tone}>{v ? fmtNumber(v) : '–'}</td>
						{/each}
					</tr>
				{/each}
			</tbody>
		</table>
		{#if sorted.length > visible.length}
			<button class="btn small more" onclick={() => pages++}>Mehr anzeigen ({fmtNumber(sorted.length - visible.length)})</button>
		{/if}
	{:else}
		<p class="empty">{tr('Nichts gefunden.', 'Nothing found.')}</p>
	{/if}
</div>

<style>
	.table-box {
		padding: clamp(14px, 2.5vw, 22px);
	}

	/* few columns: no wide gap between the names and the numbers */
	.table-box.narrow {
		max-width: 760px;
	}

	.toolbar {
		display: flex;
		flex-wrap: wrap;
		align-items: center;
		justify-content: space-between;
		gap: 8px 16px;
		margin-bottom: 16px;
	}

	.toolbar label {
		flex: 0 1 300px;
	}

	.toolbar .input {
		width: 100%;
		margin: 2px;
		padding: 7px 12px;
		box-shadow: var(--outline-thin);
	}

	.total {
		font-size: 0.85rem;
		font-weight: 700;
		color: var(--ink-soft);
	}

	table {
		width: 100%;
		border-collapse: collapse;
		font-variant-numeric: tabular-nums;
	}

	/* headers: small bold labels (the pixel font would be too wide for six columns) */
	thead th {
		position: sticky;
		top: var(--header-h);
		z-index: 1;
		padding: 0 0 8px;
		background: var(--white);
		text-align: right;
		vertical-align: bottom;
	}

	thead button {
		width: 100%;
		padding: 8px 10px;
		border: 0;
		background: none;
		color: var(--ink-soft);
		font-size: 0.75rem;
		font-weight: 800;
		line-height: 1.2;
		text-align: inherit;
		text-transform: uppercase;
		letter-spacing: 0.04em;
		cursor: pointer;
		box-shadow: inset 0 -3px 0 0 color-mix(in srgb, var(--tone, var(--ink)) 45%, transparent);
		transition:
			background var(--fast) var(--ease),
			color var(--fast) var(--ease);
	}

	thead button:hover {
		color: var(--ink);
		background: color-mix(in srgb, var(--tone, var(--ink)) 12%, transparent);
	}

	.name-col {
		text-align: left;
	}

	.name-col button {
		box-shadow: inset 0 -3px 0 0 color-mix(in srgb, var(--ink) 20%, transparent);
	}

	/* the column it is sorted by, in its tone */
	thead .active button,
	.name-col[aria-sort] button {
		background: var(--tone, var(--paper-2));
		color: var(--tone-fg, var(--ink));
		box-shadow: var(--bevel);
	}

	tbody tr {
		border-top: 2px solid color-mix(in srgb, var(--ink) 8%, transparent);
		transition: background var(--fast) var(--ease);
	}

	tbody tr:hover {
		background: color-mix(in srgb, var(--ink) 5%, transparent);
	}

	tbody th {
		padding: 7px 10px;
		font-weight: 650;
		line-height: 1.3;
		text-align: left;
	}

	td {
		padding: 7px 10px;
		line-height: 22px;
		text-align: right;
		white-space: nowrap;
	}

	td.active {
		background: color-mix(in srgb, var(--tone) 16%, transparent);
	}

	td.zero {
		color: var(--ink-soft);
		opacity: 0.45;
	}

	.picker {
		display: none;
	}

	.more {
		margin: 16px 0 0;
	}

	.empty {
		margin: 0;
		font-weight: 600;
		opacity: 0.7;
	}

	/* phones and small tablets: name + the chosen column, chips to switch */
	@media (max-width: 760px) {
		.picker {
			display: flex;
			flex-wrap: wrap;
			gap: 6px;
			margin-bottom: 14px;
		}

		.pick {
			padding: 6px 10px;
			border: 0;
			background: var(--paper-2);
			color: var(--ink);
			box-shadow: var(--outline-thin);
			margin: 2px;
			font-size: 0.8rem;
			font-weight: 800;
			text-transform: uppercase;
			cursor: pointer;
		}

		.pick[aria-pressed='true'] {
			background: var(--tone);
			color: var(--tone-fg);
			box-shadow: var(--bevel), var(--outline-thin);
		}

		.val:not(.active) {
			display: none;
		}

		thead {
			display: none;
		}
	}
</style>
