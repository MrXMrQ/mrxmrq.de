<script lang="ts">
	import type { StatRow } from './types';

	/** Stat rows with a thin bar (share of the biggest value); `wide` lays long lists out in columns. */
	let {
		rows,
		tone = 'grass',
		pageSize = 30,
		wide = false
	}: { rows: StatRow[]; tone?: string; pageSize?: number; wide?: boolean } = $props();

	let query = $state('');
	let pages = $state(1);
	const limit = $derived(pages * pageSize);

	const sorted = $derived([...rows].sort((a, b) => b.value - a.value));
	const filtered = $derived(
		query ? sorted.filter((r) => r.label.toLowerCase().includes(query.toLowerCase())) : sorted
	);
	const max = $derived(Math.max(1, ...sorted.map((r) => r.value)));
</script>

<div class="stat-list" data-tone={tone}>
	{#if rows.length > 25}
		<label>
			<span class="visually-hidden">Filtern</span>
			<input class="input" type="search" placeholder="Filtern …" bind:value={query} />
		</label>
	{/if}

	{#if filtered.length}
		<ul class:wide>
			{#each filtered.slice(0, limit) as row, i (row.key)}
				<li style:--i={Math.min(i, 12)}>
					<div class="line">
						<span class="label">{row.label}</span>
						<span class="value num">{row.display}</span>
					</div>
					<span class="xp"><span class="fill" style:width="{(row.value / max) * 100}%"></span></span>
				</li>
			{/each}
		</ul>
		{#if filtered.length > limit}
			<button class="btn small more" onclick={() => pages++}>
				Mehr anzeigen ({filtered.length - limit})
			</button>
		{/if}
	{:else}
		<p class="empty">Keine Einträge.</p>
	{/if}
</div>

<style>
	label .input {
		width: min(100%, 280px);
		margin: 2px 2px 10px;
		padding: 7px 12px;
		box-shadow: var(--outline-thin);
	}

	ul {
		list-style: none;
		margin: 0;
		padding: 0;
		display: grid;
	}

	ul.wide {
		grid-template-columns: repeat(auto-fill, minmax(min(260px, 100%), 1fr));
		column-gap: 28px;
	}

	li {
		padding: 8px 2px 9px;
		border-top: 2px solid color-mix(in srgb, var(--ink) 7%, transparent);
		animation: rise var(--slow) var(--ease) both;
		animation-delay: calc(var(--i) * 25ms);
		transition: background var(--fast) var(--ease);
	}

	ul:not(.wide) li:first-child {
		border-top: 0;
	}

	li:hover {
		background: color-mix(in srgb, var(--tone) 10%, transparent);
	}

	.line {
		display: flex;
		align-items: baseline;
		justify-content: space-between;
		gap: 14px;
	}

	.label {
		min-width: 0;
		font-size: 0.95rem;
		font-weight: 600;
		line-height: 1.3;
		overflow-wrap: anywhere;
	}

	.value {
		white-space: nowrap;
	}

	/* thin bar: the share of the biggest value in this list */
	.xp {
		display: block;
		height: 4px;
		margin-top: 6px;
		background: color-mix(in srgb, var(--ink) 8%, transparent);
	}

	.fill {
		display: block;
		height: 100%;
		min-width: 2px;
		background: var(--tone);
		transform-origin: left;
		animation: grow var(--slow) var(--ease) both;
		animation-delay: calc(var(--i) * 25ms + 80ms);
	}

	.more {
		margin: 14px 0 0;
	}

	.empty {
		margin: 0;
		font-weight: 600;
		opacity: 0.7;
	}

	@keyframes grow {
		from {
			transform: scaleX(0);
		}
	}
</style>
