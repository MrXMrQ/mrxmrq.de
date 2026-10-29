<script lang="ts">
	import { tr } from '$lib/i18n';
	import { playerHref } from './api';
	import { fmtMetric } from './format';
	import PixelIcon from './PixelIcon.svelte';
	import PlayerHead from './PlayerHead.svelte';
	import { reveal } from './reveal';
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

<section class="box board" data-tone={metric.tone} style:--i={i % 3} use:reveal aria-label={metric.board?.title ?? metric.label}>
	<header>
		<span class="icon"><PixelIcon name={metric.id} size={24} /></span>
		<div>
			<h3>{metric.board?.title ?? metric.label}</h3>
			<p>{metric.board?.subtitle ?? metric.label}</p>
		</div>
	</header>

	{#if top.length}
		<ol>
			{#each top as player, rank (player.uuid)}
				<li style:--r={rank}>
					<span class="rank num">{rank + 1}</span>
					<PlayerHead uuid={player.uuid} name="" size={28} />
					<a class="name" href={playerHref(slug, player.name)}>{player.name}</a>
					<span class="value num">{fmtMetric(player.values[metric.id], metric)}</span>
				</li>
			{/each}
		</ol>
	{:else}
		<p class="empty">{tr('Noch keiner.', 'Nobody yet.')}</p>
	{/if}
</section>

<style>
	.board {
		display: flex;
		flex-direction: column;
		padding: 16px;
	}

	header {
		display: flex;
		align-items: center;
		gap: 12px;
		margin-bottom: 12px;
	}

	.icon {
		display: grid;
		place-items: center;
		flex: none;
		width: 44px;
		height: 44px;
		background: var(--night);
		color: var(--tone);
		transition: transform var(--fast) var(--ease);
	}

	.board:hover .icon {
		transform: translateY(-3px);
	}

	h3 {
		margin: 0;
		font-size: var(--pix-3);
		line-height: 28px;
		text-transform: uppercase;
	}

	header p {
		margin: 2px 0 0;
		font-size: 0.92rem;
		font-weight: 600;
		opacity: 0.8;
	}

	ol {
		margin: 0;
		padding: 0;
		list-style: none;
	}

	li {
		position: relative;
		display: grid;
		grid-template-columns: 2rem 28px minmax(0, 1fr) auto;
		align-items: center;
		gap: 10px;
		height: 44px;
		border-top: 2px solid color-mix(in srgb, currentColor 18%, transparent);
		transition: background var(--fast) var(--ease);
	}

	li:first-child {
		border-top: 0;
	}

	li :global(.head) {
		margin: 0;
		box-shadow: 0 0 0 2px var(--on-tone);
	}

	/* the whole row is the link */
	.name {
		min-width: 0;
		overflow: hidden;
		text-overflow: ellipsis;
		white-space: nowrap;
		font-weight: 700;
		text-decoration: none;
	}

	.name::after {
		content: '';
		position: absolute;
		inset: 0;
	}

	@media (hover: hover) {
		li:has(.name:hover) {
			background: color-mix(in srgb, currentColor 9%, transparent);
		}

		.name:hover {
			text-decoration: underline 2px;
			text-underline-offset: 3px;
		}
	}

	.rank {
		text-align: center;
		line-height: 28px;
	}

	/* medals: gold, silver, bronze with a Minecraft bevel */
	li:nth-child(-n + 3) .rank {
		--medal: #e8a064;
		background: var(--medal);
		color: var(--on-tone);
		box-shadow:
			inset 0 2px 0 rgb(255 255 255 / 0.55),
			inset 0 -2px 0 rgb(0 0 0 / 0.22),
			0 0 0 2px var(--night);
		margin-inline: 2px;
	}

	li:first-child .rank {
		--medal: #ffd83f;
	}

	li:nth-child(2) .rank {
		--medal: #e4e8ef;
	}

	/* dark tones: light icon tiles and ranks instead of black ones */
	[data-tone='ender'] .icon,
	[data-tone='dirt'] .icon,
	[data-tone='lapis'] .icon {
		background: #fff6e0;
	}

	[data-tone='ender'] li :global(.head),
	[data-tone='dirt'] li :global(.head),
	[data-tone='lapis'] li :global(.head) {
		box-shadow: 0 0 0 2px #fff6e0;
	}

	.value {
		text-align: right;
		white-space: nowrap;
	}

	.empty {
		margin: 0;
		padding-block: 12px;
		font-weight: 600;
	}
</style>
