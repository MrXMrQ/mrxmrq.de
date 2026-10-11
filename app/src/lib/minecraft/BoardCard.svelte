<script lang="ts">
	import { playerHref } from './api';
	import { fmtMetric } from './format';
	import PlayerHead from './PlayerHead.svelte';
	import type { MetricDef, PlayerSummary } from './types';

	let {
		slug,
		metric,
		players,
		limit = 10,
		i = 0
	}: { slug: string; metric: MetricDef; players: PlayerSummary[]; limit?: number; i?: number } =
		$props();

	const top = $derived(
		players
			.filter((p) => p.values[metric.id] > 0)
			.sort((a, b) => b.values[metric.id] - a.values[metric.id])
			.slice(0, limit)
	);
</script>

<article class="card board reveal" data-tone={metric.tone} style:--i={i}>
	<header>
		<span class="icon"></span>
		<div>
			<h3>{metric.board?.title ?? metric.label}</h3>
			<p>{metric.board?.subtitle ?? metric.label}</p>
		</div>
	</header>

	{#if top.length}
		<ol>
			{#each top as player, rank (player.uuid)}
				<li>
					<a href={playerHref(slug, player.name)} class:first={rank === 0}>
						<span class="rank num" data-rank={rank + 1}>{rank + 1}</span>
						<PlayerHead uuid={player.uuid} name={player.name} size={22} />
						<span class="name">{player.name}</span>
						<span class="value num">{fmtMetric(player.values[metric.id], metric)}</span>
					</a>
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
		display: flex;
		flex-direction: column;
	}

	header {
		display: flex;
		align-items: center;
		gap: 14px;
		padding: 16px 18px 14px;
		background: var(--tone-soft);
		box-shadow: 0 2px 0 0 var(--line);
		margin-bottom: 2px;
	}

	.icon {
		width: 22px;
		height: 22px;
		flex: none;
		background: var(--tone);
		box-shadow: var(--outline-thin);
		margin: 2px;
	}

	h3 {
		margin: 0;
	}

	header p {
		margin: 0;
		font-size: 0.82rem;
		color: var(--ink-soft);
	}

	ol {
		list-style: none;
		margin: 0;
		padding: 6px;
	}

	a {
		display: flex;
		align-items: center;
		gap: 10px;
		padding: 7px 10px;
		text-decoration: none;
		transition:
			background var(--fast) var(--ease),
			transform var(--fast) var(--ease);
	}

	a:hover {
		background: var(--paper);
		transform: translateX(3px);
	}

	a.first {
		background: color-mix(in srgb, var(--tone) 12%, var(--white));
	}

	.rank {
		width: 24px;
		flex: none;
		text-align: center;
		font-size: 0.8rem;
		color: var(--ink-soft);
	}

	.rank[data-rank='1'],
	.rank[data-rank='2'],
	.rank[data-rank='3'] {
		color: var(--on-tone);
		box-shadow: var(--outline-thin);
		margin: 2px;
	}

	.rank[data-rank='1'] { background: var(--gold); }
	.rank[data-rank='2'] { background: #dcdcdc; }
	.rank[data-rank='3'] { background: #e5a46a; }

	.name {
		flex: 1;
		min-width: 0;
		overflow: hidden;
		text-overflow: ellipsis;
		white-space: nowrap;
		font-weight: 600;
	}

	.value {
		font-size: 0.85rem;
		white-space: nowrap;
	}

	.empty {
		padding: 18px;
		margin: 0;
	}
</style>
