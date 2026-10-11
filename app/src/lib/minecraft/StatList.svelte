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
					<span class="xp"><span class="fill" style:width="{(row.value / max) * 100}%"></span></span>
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
		margin-bottom: 12px;
	}

	ul {
		list-style: none;
		margin: 0;
		padding: 0;
		display: grid;
		gap: 2px;
	}

	li {
		padding: 7px 8px 9px;
		animation: rise var(--slow) var(--ease) both;
		animation-delay: calc(var(--i) * 25ms);
		transition: background var(--fast) var(--ease);
	}

	li:hover {
		background: var(--paper);
	}

	.line {
		display: flex;
		justify-content: space-between;
		gap: 14px;
		font-size: 0.9rem;
	}

	.label {
		min-width: 0;
		overflow-wrap: anywhere;
	}

	.value {
		white-space: nowrap;
		font-size: 0.82rem;
	}

	/* XP-bar: pixel trough with notches every 10% */
	.xp {
		position: relative;
		display: block;
		height: 8px;
		margin: 6px 2px 0;
		background: var(--paper-2);
		box-shadow: var(--outline-thin);
	}

	.xp::after {
		content: '';
		position: absolute;
		inset: 0;
		background: repeating-linear-gradient(
			90deg,
			transparent 0 calc(10% - 2px),
			color-mix(in srgb, var(--ink) 18%, transparent) calc(10% - 2px) 10%
		);
		pointer-events: none;
	}

	.fill {
		display: block;
		height: 100%;
		min-width: 2px;
		background: linear-gradient(
			to bottom,
			color-mix(in srgb, var(--tone) 55%, #fff) 0 2px,
			var(--tone) 2px 6px,
			color-mix(in srgb, var(--tone) 72%, #000) 6px
		);
		transform-origin: left;
		animation: grow var(--slow) var(--ease) both;
		animation-delay: calc(var(--i) * 25ms + 80ms);
	}

	.more {
		margin-top: 14px;
	}

	@keyframes grow {
		from {
			transform: scaleX(0);
		}
	}
</style>
