<script lang="ts">
	import { reveal } from '$lib/minecraft/reveal';
	import LinkItem from './LinkItem.svelte';
	import { countStates, filterLinks, FILTERS, type Filter, type Link, type Quota, type Sort } from './logic';

	/** The owner's links with search, state filter and sorting. */
	let {
		links,
		origin,
		onChange,
		onDelete
	}: {
		links: Link[];
		origin: string;
		onChange: (link: Link) => void;
		onDelete: (id: number, quota: Quota) => void;
	} = $props();

	let query = $state('');
	let filter = $state<Filter>('all');
	let sort = $state<Sort>('new');

	const counts = $derived(countStates(links));
	const shown = $derived(filterLinks(links, query, filter, sort));
</script>

<div class="tools" use:reveal>
	<label class="search">
		<span class="visually-hidden">Links durchsuchen</span>
		<input class="input" type="search" placeholder="Suchen: Code oder Ziel" bind:value={query} />
	</label>
	<div class="filters" role="group" aria-label="Nach Zustand filtern">
		{#each FILTERS as f (f.id)}
			{#if f.id === 'all' || counts[f.id]}
				<button class="chip" class:on={filter === f.id} aria-pressed={filter === f.id} onclick={() => (filter = f.id)}>
					{f.label} <span class="n">{counts[f.id]}</span>
				</button>
			{/if}
		{/each}
	</div>
	<label class="sort">
		<span>Sortieren</span>
		<select class="input" bind:value={sort}>
			<option value="new">Neueste</option>
			<option value="clicks">Meiste Aufrufe</option>
			<option value="recent">Zuletzt geöffnet</option>
		</select>
	</label>
</div>

{#if shown.length}
	<ul class="list">
		{#each shown as link (link.id)}
			<li><LinkItem {link} {origin} {onChange} {onDelete} /></li>
		{/each}
	</ul>
{:else}
	<div class="box flat none" use:reveal>
		<p>Kein Link passt zu {query.trim() ? `„${query.trim()}“` : 'diesem Filter'}.</p>
		<button
			class="btn small"
			type="button"
			onclick={() => {
				query = '';
				filter = 'all';
			}}>Alle zeigen</button
		>
	</div>
{/if}

<style>
	.tools {
		display: flex;
		flex-wrap: wrap;
		align-items: center;
		gap: 10px 18px;
		margin-bottom: 18px;
	}

	.search {
		flex: 1 1 240px;
	}

	.search .input {
		width: calc(100% - var(--px) * 2);
	}

	.filters {
		display: flex;
		flex-wrap: wrap;
		gap: 4px;
	}

	.chip {
		border: 0;
		font: inherit;
		font-size: 0.85rem;
		font-weight: 700;
		cursor: pointer;
	}

	.chip.on {
		background: var(--ink);
		color: var(--paper);
	}

	.chip .n {
		font-variant-numeric: tabular-nums;
		opacity: 0.7;
	}

	.sort {
		display: flex;
		align-items: center;
		gap: 8px;
		font-weight: 700;
		font-size: 0.9rem;
	}

	.sort .input {
		width: auto;
		padding-block: 8px;
	}

	.list {
		display: grid;
		gap: 14px;
		margin: 0;
		padding: 0;
		list-style: none;
	}

	.none {
		display: flex;
		flex-wrap: wrap;
		align-items: center;
		justify-content: space-between;
		gap: 10px;
		background: var(--white);
		color: var(--ink);
	}

	.none p {
		margin: 0;
		font-weight: 650;
	}

	.none .btn {
		margin-block: 0;
	}
</style>
