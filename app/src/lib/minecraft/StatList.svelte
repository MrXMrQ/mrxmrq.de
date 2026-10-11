<script lang="ts">
	import type { StatRow } from './types';

	let {
		rows,
		tone = 'grass',
		pageSize = 30
	}: { rows: StatRow[]; tone?: string; pageSize?: number } = $props();

	let query = $state('');
	let pages = $state(1);
	const limit = $derived(pages * pageSize);

	const sorted = $derived([...rows].sort((a, b) => b.value - a.value));
	const filtered = $derived(
		query ? sorted.filter((r) => r.label.toLowerCase().includes(query.toLowerCase())) : sorted
	);
	const max = $derived(Math.max(1, ...sorted.map((r) => r.value)));
</script>

{#if rows.length > 10}
	<label class="search">
		<span class="visually-hidden">Filtern</span>
		<input type="search" placeholder="Filtern …" bind:value={query} />
	</label>
{/if}

{#if filtered.length}
	<ul data-tone={tone}>
		{#each filtered.slice(0, limit) as row (row.key)}
			<li>
				<span class="bar" style:width="{(row.value / max) * 100}%"></span>
				<span class="label">{row.label}</span>
				<span class="value num">{row.display}</span>
			</li>
		{/each}
	</ul>
	{#if filtered.length > limit}
		<button class="btn" onclick={() => pages++}>
			Mehr anzeigen ({filtered.length - limit})
		</button>
	{/if}
{:else}
	<p class="muted">Keine Einträge.</p>
{/if}

<style>
	.search input {
		width: min(100%, 320px);
		padding: 8px 12px;
		border: 0;
		background: var(--white);
		box-shadow: var(--outline);
		margin: var(--px) var(--px) 16px;
	}

	ul {
		list-style: none;
		margin: 0;
		padding: 0;
		display: grid;
		gap: 6px;
	}

	li {
		position: relative;
		display: flex;
		justify-content: space-between;
		gap: 16px;
		padding: 6px 10px;
		background: var(--white);
		box-shadow: 0 0 0 2px var(--ink);
		margin: 2px;
		isolation: isolate;
	}

	.bar {
		position: absolute;
		inset: 0 auto 0 0;
		background: var(--bg);
		opacity: 0.55;
		z-index: -1;
	}

	.label {
		min-width: 0;
		overflow-wrap: anywhere;
	}

	.value {
		white-space: nowrap;
		font-size: 0.9rem;
	}

	.btn {
		margin-top: 16px;
	}
</style>
