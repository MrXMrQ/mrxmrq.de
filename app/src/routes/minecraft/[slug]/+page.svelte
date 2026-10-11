<script lang="ts">
	import { resolve } from '$app/paths';
	import PageHero from '$lib/components/PageHero.svelte';
	import { loadProjects, loadSummary, playerHref } from '$lib/minecraft/api';
	import BoardCard from '$lib/minecraft/BoardCard.svelte';
	import DownloadButton from '$lib/minecraft/DownloadButton.svelte';
	import { fmtDate, fmtMetric, fmtNumber, timeAgo } from '$lib/minecraft/format';
	import { Live } from '$lib/minecraft/live.svelte';
	import { getGroup } from '$lib/minecraft/registry';
	import PlayerHead from '$lib/minecraft/PlayerHead.svelte';
	import Skeleton from '$lib/minecraft/Skeleton.svelte';
	import StatTile from '$lib/minecraft/StatTile.svelte';
	import StatusChip from '$lib/minecraft/StatusChip.svelte';
	import type { MetricDef } from '$lib/minecraft/types';

	let { data } = $props();
	const project = $derived(data.project);

	const live = $derived(new Live(() => loadSummary(project.slug)));
	$effect(() => live.start());

	const summary = $derived(live.data);

	// Download info lives in the project index
	const index = new Live(loadProjects);
	$effect(() => index.start());
	const download = $derived(index.data?.find((p) => p.slug === project.slug)?.download);
	const metricById = $derived(new Map((summary?.metrics ?? []).map((m) => [m.id, m])));
	const pick = (ids: string[] = []) =>
		ids.map((id) => metricById.get(id)).filter((m): m is MetricDef => !!m);
	const boards = $derived(pick(summary?.boards));
	const highlights = $derived(pick(summary?.highlights));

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

<PageHero
	eyebrow="Minecraft · {getGroup(project.group)?.name ?? project.short}"
	title={project.name}
	lead={project.description}
>
	<div class="hero-meta">
		<a class="btn" href={resolve('/minecraft/')}>← Alle Projekte</a>
		{#if summary}
			<StatusChip
				archived={project.archived}
				reachable={summary.server.reachable}
				count={summary.server.count}
				max={summary.server.max}
				updatedAt={summary.updatedAt}
			/>
		{/if}
	</div>
	{#if download}
		<div class="download reveal">
			<DownloadButton {download} />
			<span class="muted">
				{download.pending ? 'Wird gerade gepackt – gleich verfügbar' : `Stand ${fmtDate(download.updatedAt)}`}{download.note
					? ` · ${download.note}`
					: ''}
			</span>
		</div>
	{/if}
</PageHero>

{#if !summary}
	<section class="wrap section">
		{#if live.loading}
			<Skeleton count={4} height={104} min={180} />
			<div class="spacer"></div>
			<Skeleton count={3} height={320} min={300} />
		{:else}
			<div class="card">
				<p class="mono">Keine Daten verfügbar.</p>
				<p class="muted">Der Stats-Exporter hat für dieses Projekt noch nichts geliefert.</p>
			</div>
		{/if}
	</section>
{:else}
	<section class="wrap section">
		<div class="section-title"><h2>Auf einen Blick</h2></div>
		<div class="grid tiles">
			{#if !project.archived}
				<StatTile
					label="Online"
					value={summary.server.reachable ? `${summary.server.count}/${summary.server.max}` : 'offline'}
					tone={summary.server.reachable ? 'grass' : 'redstone'}
				/>
			{/if}
			<StatTile label="Spieler" value={fmtNumber(summary.totals.players)} tone="sky" i={1} />
			{#each highlights as metric, i (metric.id)}
				<StatTile
					label="{metric.label} gesamt"
					value={fmtMetric(summary.totals[metric.id] ?? 0, metric)}
					tone={metric.tone}
					i={i + 2}
				/>
			{/each}
		</div>
	</section>

	{#if !project.archived}
	<section class="wrap section">
		<div class="section-title">
			<h2>Gerade online</h2>
			<small>{summary.server.count} Spieler</small>
		</div>
		{#if summary.server.online.length}
			<div class="online">
				{#each summary.server.online as player (player.uuid)}
					<a class="chip reveal" data-tone="grass" href={playerHref(project.slug, player.name)}>
						<PlayerHead uuid={player.uuid} name={player.name} size={22} />
						{player.name}
					</a>
				{/each}
			</div>
		{:else}
			<p class="muted empty-note">
				{summary.server.reachable ? 'Gerade ist niemand online.' : 'Der Server ist gerade nicht erreichbar.'}
			</p>
		{/if}
	</section>
	{/if}

	{#if boards.length}
		<section class="wrap section">
			<div class="section-title">
				<h2>Bestenlisten</h2>
				<small>Top 10</small>
			</div>
			<div class="grid" style:--min="300px">
				{#each boards as metric, i (metric.id)}
					<BoardCard slug={project.slug} {metric} players={summary.players} {i} />
				{/each}
			</div>
		</section>
	{/if}

	<section class="wrap section">
		<div class="section-title">
			<h2>Alle Spieler</h2>
			<small>{summary.players.length} insgesamt</small>
		</div>

		<label class="search">
			<span class="visually-hidden">Spieler suchen</span>
			<input class="input" type="search" placeholder="Spieler suchen …" bind:value={query} />
		</label>

		<div class="card table-wrap">
			<table>
				<thead>
					<tr>
						<th class="sticky" aria-sort={ariaSort('name')}>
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
							<td class="sticky">
								<a class="player" href={playerHref(project.slug, player.name)}>
									<PlayerHead uuid={player.uuid} name={player.name} size={22} />
									{player.name}
								</a>
							</td>
							{#each summary.metrics as metric (metric.id)}
								<td class="n num" class:active={sortKey === metric.id}>
									{fmtMetric(player.values[metric.id] ?? 0, metric)}
								</td>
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
		margin-top: 8px;
	}

	.tiles {
		--min: 190px;
	}

	@media (max-width: 560px) {
		.tiles {
			--gap: 12px;
			--min: 130px;
		}
	}

	.download {
		display: flex;
		flex-wrap: wrap;
		align-items: center;
		gap: 4px 14px;
		margin-top: 10px;
		font-size: 0.82rem;
	}

	.spacer {
		height: var(--space-block);
	}

	.online {
		display: flex;
		flex-wrap: wrap;
		gap: 8px;
	}

	.online .chip {
		padding: 4px 12px 4px 4px;
		font-weight: 600;
	}

	.empty-note {
		margin: 0;
	}

	.search .input {
		margin-bottom: 18px;
	}

	.table-wrap {
		padding: 0;
		overflow-x: auto;
	}

	table {
		width: 100%;
		border-collapse: collapse;
		font-size: 0.88rem;
	}

	th,
	td {
		padding: 9px 14px;
		text-align: left;
		white-space: nowrap;
	}

	thead th {
		background: var(--paper-2);
		box-shadow: inset 0 -2px 0 0 var(--line);
	}

	th button {
		all: unset;
		cursor: pointer;
		font-family: var(--font-display);
		font-size: 0.75rem;
		transition: color var(--fast) var(--ease);
	}

	th button:hover {
		color: var(--ink-soft);
	}

	th[aria-sort] button::after {
		content: ' ▼';
	}

	th[aria-sort='ascending'] button::after {
		content: ' ▲';
	}

	th button:focus-visible {
		outline: 2px solid var(--ink);
		outline-offset: 2px;
	}

	.sticky {
		position: sticky;
		left: 0;
		z-index: 1;
		background: var(--white);
		box-shadow: inset -2px 0 0 0 var(--paper-2);
	}

	thead .sticky {
		background: var(--paper-2);
		box-shadow:
			inset 0 -2px 0 0 var(--line),
			inset -2px 0 0 0 var(--shade);
	}

	.n {
		text-align: right;
	}

	td.active {
		background: color-mix(in srgb, var(--gold) 14%, transparent);
	}

	tbody tr {
		transition: background var(--fast) var(--ease);
	}

	tbody tr + tr td {
		border-top: 1px solid var(--paper-2);
	}

	tbody tr:hover,
	tbody tr:hover .sticky {
		background: var(--paper);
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
		text-underline-offset: 3px;
	}
</style>
