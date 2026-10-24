<script lang="ts">
	import type { StatRow } from './types';

	/** Stat rows with XP-bar style bars; `wide` lays long lists out in columns. */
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
		width: 100%;
		margin: 0 0 12px;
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
		padding: 9px 4px 10px;
		border-top: 2px solid color-mix(in srgb, var(--ink) 10%, transparent);
		animation: rise var(--slow) var(--ease) both;
		animation-delay: calc(var(--i) * 25ms);
		transition: background var(--fast) var(--ease);
	}

	ul:not(.wide) li:first-child {
		border-top: 0;
	}

	li:hover {
		background: color-mix(in srgb, var(--tone) 12%, transparent);
	}

	.line {
		display: flex;
		align-items: baseline;
		justify-content: space-between;
		gap: 14px;
	}

	.label {
		min-width: 0;
		font-weight: 600;
		overflow-wrap: anywhere;
	}

	.value {
		white-space: nowrap;
	}

	/* XP bar: pixel trough with notches every 10% */
	.xp {
		position: relative;
		display: block;
		height: 8px;
		margin: 7px 2px 0;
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
		margin-top: 16px;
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
