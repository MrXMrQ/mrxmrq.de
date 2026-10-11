<script lang="ts">
	import { playerHref } from './api';
	import { fmtMetric } from './format';
	import PlayerHead from './PlayerHead.svelte';
	import type { MetricDef, PlayerSummary } from './types';

	let {
		slug,
		metric,
		players,
		limit = 10
	}: { slug: string; metric: MetricDef; players: PlayerSummary[]; limit?: number } = $props();

	const top = $derived(
		players
			.filter((p) => p.values[metric.id] > 0)
			.sort((a, b) => b.values[metric.id] - a.values[metric.id])
			.slice(0, limit)
	);
</script>

<article class="card board">
	<header data-tone={metric.tone}>
		<h3>{metric.board?.title ?? metric.label}</h3>
		<p>{metric.board?.subtitle ?? metric.label}</p>
	</header>

	{#if top.length}
		<ol>
			{#each top as player, i (player.uuid)}
				<li>
					<span class="rank num">{i + 1}</span>
					<PlayerHead uuid={player.uuid} name={player.name} size={24} />
					<a href={playerHref(slug, player.name)}>{player.name}</a>
					<span class="value num">{fmtMetric(player.values[metric.id], metric)}</span>
				</li>
			{/each}
		</ol>
	{:else}
		<p class="empty muted">Noch keine Einträge.</p>
	{/if}
</article>

<style>
	.board {
		padding: 0;
		background: var(--white);
		display: flex;
		flex-direction: column;
	}

	header {
		background: var(--bg);
		color: var(--fg);
		padding: 14px 18px 12px;
		box-shadow: 0 var(--px) 0 0 var(--ink);
		margin-bottom: var(--px);
	}

	h3 {
		margin: 0 0 2px;
	}

	header p {
		margin: 0;
		font-size: 0.875rem;
	}

	ol {
		list-style: none;
		margin: 0;
		padding: 8px 0;
	}

	li {
		display: flex;
		align-items: center;
		gap: 10px;
		padding: 6px 18px;
	}

	li:nth-child(-n + 3) .rank {
		background: var(--gold);
	}

	.rank {
		width: 28px;
		text-align: center;
		font-size: 0.85rem;
		box-shadow: var(--outline);
		margin: var(--px);
		flex: none;
	}

	a {
		flex: 1;
		min-width: 0;
		overflow: hidden;
		text-overflow: ellipsis;
		white-space: nowrap;
		text-decoration: none;
		font-weight: 600;
	}

	a:hover {
		text-decoration: underline;
	}

	.value {
		font-size: 0.9rem;
		white-space: nowrap;
	}

	.empty {
		padding: 16px 18px;
		margin: 0;
	}
</style>
