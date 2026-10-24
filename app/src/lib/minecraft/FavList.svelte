<script lang="ts">
	import { fmtNumber } from './format';
	import PixelIcon from './PixelIcon.svelte';
	import { reveal } from './reveal';
	import type { Favourite } from './types';

	/** One favourite list ("Meist abgebaut", …) with the top entries as bars. */
	let {
		title,
		icon,
		tone,
		items,
		verb,
		limit = 5,
		i = 0
	}: { title: string; icon: string; tone: string; items: Favourite[]; verb: string; limit?: number; i?: number } =
		$props();

	const top = $derived(items.slice(0, limit));
	const max = $derived(Math.max(1, ...top.map((f) => f.count)));
</script>

<section class="box fav" data-tone={tone} style:--i={i % 3} use:reveal aria-label={title}>
	<header>
		<span class="icon"><PixelIcon name={icon} size={20} /></span>
		<h3>{title}</h3>
	</header>
	{#if top.length}
		<p class="hero-item">
			<strong>{top[0].name}</strong>
			<span class="num">{fmtNumber(top[0].count)}×</span>
		</p>
		<ol>
			{#each top.slice(1) as fav (fav.key)}
				<li>
					<span class="name">{fav.name}</span>
					<span class="num">{fmtNumber(fav.count)}</span>
					<span class="bar" style:--w={fav.count / max}></span>
				</li>
			{/each}
		</ol>
	{:else}
		<p class="empty">Noch nichts {verb}.</p>
	{/if}
</section>

<style>
	.fav {
		display: flex;
		flex-direction: column;
		gap: 12px;
	}

	header {
		display: flex;
		align-items: center;
		gap: 10px;
	}

	.icon {
		display: grid;
		place-items: center;
		width: 36px;
		height: 36px;
		flex: none;
		background: var(--night);
		color: var(--tone);
	}

	h3 {
		margin: 0;
		font-size: 1.15rem;
		text-transform: uppercase;
	}

	.hero-item {
		display: flex;
		flex-wrap: wrap;
		align-items: baseline;
		justify-content: space-between;
		gap: 4px 12px;
		margin: 0;
		padding: 10px 12px;
		background: color-mix(in srgb, var(--white) 70%, transparent);
		color: var(--ink);
		box-shadow: var(--outline-thin);
		margin-inline: 2px;
	}

	.hero-item strong {
		font-size: 1.2rem;
		line-height: 1.2;
	}

	.hero-item .num {
		font-size: 1.1rem;
	}

	ol {
		display: grid;
		gap: 8px;
		margin: 0;
		padding: 0;
		list-style: none;
	}

	li {
		display: grid;
		grid-template-columns: minmax(0, 1fr) auto;
		gap: 2px 10px;
		font-weight: 600;
		font-size: 0.95rem;
	}

	.name {
		overflow: hidden;
		text-overflow: ellipsis;
		white-space: nowrap;
	}

	.bar {
		grid-column: 1 / -1;
		height: 6px;
		width: calc(var(--w) * 100%);
		min-width: 4px;
		background: var(--night);
		opacity: 0.7;
		transform-origin: left;
		animation: grow 700ms var(--ease) both;
	}

	.empty {
		margin: 0;
		font-weight: 600;
	}

	/* dark tones: light details */
	[data-tone='ender'] .icon,
	[data-tone='dirt'] .icon,
	[data-tone='ender'] .bar,
	[data-tone='dirt'] .bar {
		background: #fff6e0;
	}

	@keyframes grow {
		from {
			transform: scaleX(0);
		}
	}
</style>
