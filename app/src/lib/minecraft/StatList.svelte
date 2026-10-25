<script lang="ts">
	import { fmtNumber } from './format';
	import type { StatRow } from './types';

	/**
	 * All stats of one category as a compact list: sections (e.g. Aktionen, Strecken) flow through
	 * columns like a newspaper, one line per stat; a faint bar behind each line shows its share
	 * of the biggest value in its section. Long lists get a filter and are shown in pages.
	 */
	let {
		sections,
		pageSize = 60
	}: { sections: { title: string; tone: string; rows: StatRow[] }[]; pageSize?: number } = $props();

	/** from this many rows on there is a filter */
	const FILTER_FROM = 25;

	let query = $state('');
	let pages = $state(1);

	const total = $derived(sections.reduce((n, s) => n + s.rows.length, 0));

	// sorted and filtered per section; the page limit counts across all sections
	const shown = $derived.by(() => {
		const q = query.trim().toLowerCase();
		let left = pages * pageSize;
		return sections
			.map((section) => {
				const sorted = [...section.rows].sort((a, b) => b.value - a.value);
				const max = Math.max(1, ...sorted.map((r) => r.value));
				const rows = q ? sorted.filter((r) => r.label.toLowerCase().includes(q)) : sorted;
				const visible = rows.slice(0, Math.max(0, left));
				left -= visible.length;
				return { ...section, max, count: rows.length, rows: visible };
			})
			.filter((s) => s.rows.length);
	});
	const hidden = $derived(
		sections.reduce((n, s) => n + s.rows.length, 0) - shown.reduce((n, s) => n + s.rows.length, 0)
	);
	const matching = $derived(shown.reduce((n, s) => n + s.count, 0));
</script>

<div class="stats">
	{#if total > FILTER_FROM}
		<div class="toolbar">
			<label>
				<span class="visually-hidden">Filtern</span>
				<input class="input" type="search" placeholder="Filtern …" bind:value={query} />
			</label>
			<span class="total">{fmtNumber(query.trim() ? matching : total)} {query.trim() ? 'Treffer' : 'Werte'}</span>
		</div>
	{/if}

	{#if shown.length}
		<div class="cols">
			{#each shown as section (section.title)}
				<section class="group" data-tone={section.tone} aria-label={section.title}>
					{#if sections.length > 1}
						<h3><span class="swatch"></span>{section.title}<span class="count">{section.count}</span></h3>
					{/if}
					<ul>
						{#each section.rows as row, i (row.key)}
							<li style:--p={row.value / section.max} style:--i={Math.min(i, 12)}>
								<span class="label">{row.label}</span>
								<span class="value num">{row.display}</span>
							</li>
						{/each}
					</ul>
				</section>
			{/each}
		</div>
		{#if hidden > 0 && !query.trim()}
			<button class="btn small more" onclick={() => pages++}>Mehr anzeigen ({fmtNumber(hidden)})</button>
		{/if}
	{:else}
		<p class="empty">Keine Einträge.</p>
	{/if}
</div>

<style>
	.toolbar {
		display: flex;
		flex-wrap: wrap;
		align-items: center;
		justify-content: space-between;
		gap: 8px 16px;
		margin-bottom: 14px;
	}

	.toolbar label {
		flex: 0 1 280px;
	}

	.toolbar .input {
		width: 100%;
		margin: 2px;
		padding: 6px 12px;
		box-shadow: var(--outline-thin);
	}

	.total {
		font-size: 0.85rem;
		font-weight: 700;
		color: var(--ink-soft);
	}

	/* sections run through the columns; a heading never stays alone at a column's end */
	.cols {
		columns: 3 260px;
		column-gap: 32px;
	}

	.group + .group {
		margin-top: 18px;
	}

	h3 {
		display: flex;
		align-items: center;
		gap: 8px;
		margin: 0 0 6px;
		padding-bottom: 6px;
		border-bottom: 2px solid var(--tone);
		font-size: var(--pix-2);
		line-height: 20px;
		text-transform: uppercase;
		break-after: avoid;
	}

	.swatch {
		width: 10px;
		height: 10px;
		box-shadow: var(--outline-thin);
	}

	.count {
		margin-left: auto;
		font-family: var(--font-body);
		font-size: 0.78rem;
		font-weight: 700;
		color: var(--ink-soft);
	}

	ul {
		margin: 0;
		padding: 0;
		list-style: none;
	}

	/* one line per stat; the faint bar behind it is its share of the section's biggest value */
	li {
		display: flex;
		align-items: baseline;
		justify-content: space-between;
		gap: 12px;
		padding: 4px 6px;
		background: linear-gradient(
				90deg,
				color-mix(in srgb, var(--tone) 24%, transparent) calc(var(--p) * 100%),
				transparent 0
			)
			no-repeat;
		background-size: 100% calc(100% - 2px);
		break-inside: avoid;
		animation: rise var(--slow) var(--ease) both;
		animation-delay: calc(var(--i) * 20ms);
	}

	li:hover {
		background-color: color-mix(in srgb, var(--ink) 6%, transparent);
	}

	.label {
		min-width: 0;
		font-size: 0.9rem;
		font-weight: 600;
		line-height: 20px;
		overflow-wrap: anywhere;
	}

	.value {
		line-height: 20px;
		white-space: nowrap;
	}

	.more {
		margin: 16px 0 0;
	}

	.empty {
		margin: 0;
		font-weight: 600;
		opacity: 0.7;
	}
</style>
