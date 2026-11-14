<script lang="ts">
	import { tr } from '$lib/i18n';
	import { fmtNumber } from './format';
	import PixelIcon from './PixelIcon.svelte';
	import { reveal } from './reveal';
	import type { Favourite } from './types';

	/** One favourite list ("Meist abgebaut", …): numbered top entries, like on craftattack.one. */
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
</script>

<section class="box fav" style:--i={i % 3} use:reveal aria-label={title}>
	<header>
		<span class="icon" data-tone={tone}><PixelIcon name={icon} size={24} /></span>
		<h3>{title}</h3>
	</header>
	{#if top.length}
		<ol>
			{#each top as fav, rank (fav.key)}
				<li>
					<span class="rank num">{rank + 1}</span>
					<span class="name">{fav.name}</span>
					<span class="count num">{fmtNumber(fav.count)}</span>
				</li>
			{/each}
		</ol>
	{:else}
		<p class="empty">{tr(`Noch nichts ${verb}.`, `Nothing ${verb} yet.`)}</p>
	{/if}
</section>

<style>
	.fav {
		padding: 16px;
	}

	header {
		display: flex;
		align-items: center;
		gap: 12px;
		margin-bottom: 12px;
	}

	/* dark tile, the icon in the list's colour */
	.icon {
		display: grid;
		place-items: center;
		flex: none;
		width: 40px;
		height: 40px;
		background: var(--night);
		color: var(--tone);
	}

	h3 {
		margin: 0;
		text-transform: uppercase;
	}

	ol {
		margin: 0;
		padding: 0;
		list-style: none;
	}

	li {
		display: grid;
		grid-template-columns: 28px minmax(0, 1fr) auto;
		align-items: center;
		gap: 10px;
		min-height: 44px;
		border-top: 2px solid color-mix(in srgb, var(--ink) 14%, transparent);
		transition: background var(--fast) var(--ease);
	}

	li:first-child {
		border-top: 0;
	}

	li:hover {
		background: color-mix(in srgb, var(--gold) 16%, transparent);
	}

	.rank {
		text-align: center;
		line-height: 28px;
	}

	/* top three: dark badge with a gold number */
	li:nth-child(-n + 3) .rank {
		background: var(--night);
		color: var(--gold);
	}

	.name {
		padding-block: 6px;
		font-weight: 650;
		line-height: 1.2;
		overflow-wrap: anywhere;
	}

	.count {
		white-space: nowrap;
	}

	.empty {
		margin: 0;
		padding-block: 10px;
		font-weight: 600;
	}
</style>
