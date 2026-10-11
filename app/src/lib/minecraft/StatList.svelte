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
			<input class="mc-input" type="search" placeholder="Filtern …" bind:value={query} />
		</label>
	{/if}

	{#if filtered.length}
		<ul class="mc-inset">
			{#each filtered.slice(0, limit) as row, i (row.key)}
				<li style:--i={Math.min(i, 12)}>
					<div class="line mc-text">
						<span class="label">{row.label}</span>
						<span class="value">{row.display}</span>
					</div>
					<span class="xp"><span class="fill" style:width="{(row.value / max) * 100}%"></span></span>
				</li>
			{/each}
		</ul>
		{#if filtered.length > limit}
			<button class="mc-button more" onclick={() => pages++}>
				Mehr anzeigen ({filtered.length - limit})
			</button>
		{/if}
	{:else}
		<p class="empty">Keine Einträge.</p>
	{/if}
</div>

<style>
	label .mc-input {
		margin-bottom: 12px;
	}

	ul {
		list-style: none;
		margin: 0;
		padding: 6px;
		display: grid;
		gap: 2px;
	}

	li {
		padding: 7px 8px 8px;
		animation: rise var(--slow) var(--ease) both;
		animation-delay: calc(var(--i) * 25ms);
		transition: background var(--fast) var(--ease);
	}

	li:nth-child(even) {
		background: rgb(255 255 255 / 0.04);
	}

	li:hover {
		background: rgb(255 255 255 / 0.14);
	}

	.line {
		display: flex;
		justify-content: space-between;
		gap: 14px;
		font-family: var(--font-display);
		font-size: 0.78rem;
		line-height: 1.4;
	}

	.label {
		min-width: 0;
		overflow-wrap: anywhere;
	}

	.value {
		white-space: nowrap;
		color: color-mix(in srgb, var(--tone) 55%, #fff);
	}

	/* XP-bar: black frame, dark trough, notches every 10% */
	.xp {
		position: relative;
		display: block;
		height: 7px;
		margin-top: 5px;
		background: #1a1a1a;
		box-shadow: 0 0 0 1px #000;
	}

	.xp::after {
		content: '';
		position: absolute;
		inset: 0;
		background: repeating-linear-gradient(
			90deg,
			transparent 0 calc(10% - 1px),
			rgb(0 0 0 / 0.55) calc(10% - 1px) 10%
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
			var(--tone) 2px 5px,
			color-mix(in srgb, var(--tone) 70%, #000) 5px
		);
		transform-origin: left;
		animation: grow var(--slow) var(--ease) both;
		animation-delay: calc(var(--i) * 25ms + 80ms);
	}

	.more {
		margin-top: 12px;
	}

	.empty {
		margin: 0;
		color: var(--mc-text, var(--ink-soft));
	}

	@keyframes grow {
		from {
			transform: scaleX(0);
		}
	}
</style>
