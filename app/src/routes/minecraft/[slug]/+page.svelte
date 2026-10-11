<script lang="ts">
	import { resolve } from '$app/paths';
	import PageHero from '$lib/components/PageHero.svelte';
	import { loadSummary, playerHref } from '$lib/minecraft/api';
	import BoardCard from '$lib/minecraft/BoardCard.svelte';
	import { fmtMetric, fmtNumber, timeAgo } from '$lib/minecraft/format';
	import { Live } from '$lib/minecraft/live.svelte';
	import PlayerHead from '$lib/minecraft/PlayerHead.svelte';
	import StatTile from '$lib/minecraft/StatTile.svelte';
	import StatusChip from '$lib/minecraft/StatusChip.svelte';
	import type { MetricDef } from '$lib/minecraft/types';

	let { data } = $props();
	const project = $derived(data.project);

	const live = $derived(new Live(() => loadSummary(project.slug)));
	$effect(() => live.start());

	const summary = $derived(live.data);
	const metricById = $derived(new Map((summary?.metrics ?? []).map((m) => [m.id, m])));
	const boards = $derived(
		(summary?.boards ?? []).map((id) => metricById.get(id)).filter((m): m is MetricDef => !!m)
	);
	const highlights = $derived(
		(summary?.highlights ?? []).map((id) => metricById.get(id)).filter((m): m is MetricDef => !!m)
	);

	// All players table
	let query = $state('');
	let sortKey = $state('name');
	let sortDesc = $state(false);

	function sortBy(key: string) {
		if (sortKey === key) sortDesc = !sortDesc;
		else {
			sortKey = key;
			sortDesc = key !== 'name';
		}
	}

	const rows = $derived.by(() => {
		const q = query.trim().toLowerCase();
		const list = (summary?.players ?? []).filter((p) => p.name.toLowerCase().includes(q));
		const value = (p: (typeof list)[number]) =>
			sortKey === 'name' ? p.name.toLowerCase() : sortKey === 'lastSeen' ? p.lastSeen : p.values[sortKey];
		return list.sort((a, b) => {
			const [x, y] = [value(a), value(b)];
			const cmp = x < y ? -1 : x > y ? 1 : 0;
			return sortDesc ? -cmp : cmp;
		});
	});

	const ariaSort = (key: string) =>
		sortKey === key ? (sortDesc ? 'descending' : 'ascending') : undefined;
</script>

<svelte:head>
	<title>{project.name} · Minecraft · mrxmrq</title>
	<meta name="description" content="Bestenlisten und Spieler-Statistiken von {project.name}" />
</svelte:head>

<PageHero eyebrow="Minecraft · {project.short}" title="Stats · {project.name}" lead={project.description}>
	<div class="hero-meta">
		<a class="btn" href={resolve('/minecraft/')}>← Alle Projekte</a>
		{#if summary}
			<StatusChip
				reachable={summary.server.reachable}
				count={summary.server.count}
				max={summary.server.max}
				updatedAt={summary.updatedAt}
			/>
		{/if}
	</div>
</PageHero>

{#if !summary}
	<section class="wrap section">
		<div class="card" data-tone="white">
			{#if live.loading}
				<p class="mono">Zahlen werden geladen …</p>
			{:else}
				<p class="mono">Keine Daten verfügbar.</p>
				<p class="muted">Der Stats-Exporter hat für dieses Projekt noch nichts geliefert. ({live.error})</p>
			{/if}
		</div>
	</section>
{:else}
	<section class="wrap section">
		<div class="section-title"><h2>Auf einen Blick</h2></div>
		<div class="grid" style:--min="200px">
			<StatTile
				label="Online"
				value={summary.server.reachable ? `${summary.server.count}/${summary.server.max}` : 'offline'}
				tone={summary.server.reachable ? 'grass' : 'redstone'}
			/>
			<StatTile label="Spieler" value={fmtNumber(summary.totals.players)} tone="sky" />
			{#each highlights as metric (metric.id)}
				<StatTile
					label="{metric.label} gesamt"
					value={fmtMetric(summary.totals[metric.id] ?? 0, metric)}
					tone={metric.tone}
				/>
			{/each}
		</div>
	</section>

	<section class="wrap section">
		<div class="section-title">
			<h2>Gerade online</h2>
			<small>{summary.server.count} Spieler</small>
		</div>
		{#if summary.server.online.length}
			<div class="online">
				{#each summary.server.online as player (player.uuid)}
					<a class="chip" data-tone="white" href={playerHref(project.slug, player.name)}>
						<PlayerHead uuid={player.uuid} name={player.name} size={24} />
						{player.name}
					</a>
				{/each}
			</div>
		{:else}
			<p class="muted">
				{summary.server.reachable ? 'Gerade ist niemand online.' : 'Der Server ist gerade nicht erreichbar.'}
			</p>
		{/if}
	</section>

	<section class="wrap section">
		<div class="section-title">
			<h2>Bestenlisten</h2>
			<small>Top 10</small>
		</div>
		<div class="grid" style:--min="300px">
			{#each boards as metric (metric.id)}
				<BoardCard slug={project.slug} {metric} players={summary.players} />
			{/each}
		</div>
	</section>

	<section class="wrap section">
		<div class="section-title">
			<h2>Alle Spieler</h2>
			<small>{summary.players.length} insgesamt</small>
		</div>

		<label class="search">
			<span class="visually-hidden">Spieler suchen</span>
			<input type="search" placeholder="Spieler suchen …" bind:value={query} />
		</label>

		<div class="card table-wrap" data-tone="white">
			<table>
				<thead>
					<tr>
						<th aria-sort={ariaSort('name')}>
							<button onclick={() => sortBy('name')}>Spieler</button>
						</th>
						{#each summary.metrics as metric (metric.id)}
							<th class="n" aria-sort={ariaSort(metric.id)}>
								<button onclick={() => sortBy(metric.id)}>{metric.label}</button>
							</th>
						{/each}
						<th class="n" aria-sort={ariaSort('lastSeen')}>
							<button onclick={() => sortBy('lastSeen')}>Zuletzt aktiv</button>
						</th>
					</tr>
				</thead>
				<tbody>
					{#each rows as player (player.uuid)}
						<tr>
							<td>
								<a class="player" href={playerHref(project.slug, player.name)}>
									<PlayerHead uuid={player.uuid} name={player.name} size={24} />
									{player.name}
								</a>
							</td>
							{#each summary.metrics as metric (metric.id)}
								<td class="n num">{fmtMetric(player.values[metric.id] ?? 0, metric)}</td>
							{/each}
							<td class="n muted">{timeAgo(player.lastSeen)}</td>
						</tr>
					{:else}
						<tr><td colspan={summary.metrics.length + 2} class="muted">Kein Spieler gefunden.</td></tr>
					{/each}
				</tbody>
			</table>
		</div>
	</section>
{/if}

<style>
	.hero-meta {
		display: flex;
		flex-wrap: wrap;
		align-items: center;
		gap: 8px 16px;
	}

	.online {
		display: flex;
		flex-wrap: wrap;
		gap: 8px;
	}

	.online .chip {
		padding: 6px 12px 6px 6px;
		font-weight: 600;
	}

	.search input {
		width: min(100%, 360px);
		padding: 10px 14px;
		border: 0;
		background: var(--white);
		box-shadow: var(--outline);
		margin: var(--px) var(--px) 20px;
	}

	.table-wrap {
		padding: 0;
		overflow-x: auto;
	}

	table {
		width: 100%;
		border-collapse: collapse;
		font-size: 0.9rem;
	}

	th,
	td {
		padding: 8px 12px;
		text-align: left;
		white-space: nowrap;
	}

	th {
		background: var(--ink);
		color: var(--paper);
		position: sticky;
		top: 0;
	}

	th button {
		all: unset;
		cursor: pointer;
		font-family: var(--font-display);
		font-size: 0.8rem;
	}

	th[aria-sort] button::after {
		content: ' ▼';
	}

	th[aria-sort='ascending'] button::after {
		content: ' ▲';
	}

	th button:focus-visible {
		outline: 2px solid var(--paper);
	}

	.n {
		text-align: right;
	}

	tbody tr:nth-child(even) {
		background: var(--paper);
	}

	tbody tr:hover {
		background: var(--paper-2);
	}

	.player {
		display: inline-flex;
		align-items: center;
		gap: 10px;
		font-weight: 600;
		text-decoration: none;
	}

	.player:hover {
		text-decoration: underline;
	}
</style>
