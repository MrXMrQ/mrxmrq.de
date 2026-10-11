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

<div class="stat-list" data-tone={tone}>
	{#if rows.length > 25}
		<label>
			<span class="visually-hidden">Filtern</span>
			<input class="input" type="search" placeholder="Filtern …" bind:value={query} />
		</label>
	{/if}

	{#if filtered.length}
		<ul>
			{#each filtered.slice(0, limit) as row, i (row.key)}
				<li style:--i={Math.min(i, 12)}>
					<div class="line">
						<span class="label">{row.label}</span>
						<span class="value num">{row.display}</span>
					</div>
					<span class="track"><span class="fill" style:width="{(row.value / max) * 100}%"></span></span>
				</li>
			{/each}
		</ul>
		{#if filtered.length > limit}
			<button class="btn more" onclick={() => pages++}>
				Mehr anzeigen ({filtered.length - limit})
			</button>
		{/if}
	{:else}
		<p class="muted">Keine Einträge.</p>
	{/if}
</div>

<style>
	label .input {
		margin-bottom: 14px;
	}

	ul {
		list-style: none;
		margin: 0;
		padding: 0;
		display: grid;
		gap: 10px;
	}

	li {
		animation: rise var(--slow) var(--ease) both;
		animation-delay: calc(var(--i) * 25ms);
	}

	.line {
		display: flex;
		justify-content: space-between;
		gap: 16px;
		font-size: 0.92rem;
	}

	.label {
		min-width: 0;
		overflow-wrap: anywhere;
	}

	.value {
		white-space: nowrap;
		font-size: 0.85rem;
	}

	.track {
		display: block;
		height: 6px;
		margin-top: 4px;
		background: var(--paper-2);
	}

	.fill {
		display: block;
		height: 100%;
		min-width: 2px;
		background: var(--tone);
		box-shadow: inset 0 -2px 0 0 color-mix(in srgb, var(--ink) 20%, transparent);
		transform-origin: left;
		animation: grow var(--slow) var(--ease) both;
		animation-delay: calc(var(--i) * 25ms + 80ms);
	}

	.more {
		margin-top: 18px;
	}

	@keyframes grow {
		from {
			transform: scaleX(0);
		}
	}
</style>
