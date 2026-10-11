<script lang="ts">
	import { browser } from '$app/environment';
	import { page } from '$app/state';
	import { loadPlayer, loadSummary, projectHref } from '$lib/minecraft/api';
	import { customKind, fmtCustom, fmtDate, fmtMetric, fmtNumber, prettyId, timeAgo } from '$lib/minecraft/format';
	import { CATEGORY_LABELS, categoryLabel, customLabel } from '$lib/minecraft/labels';
	import { Live } from '$lib/minecraft/live.svelte';
	import PlayerHead from '$lib/minecraft/PlayerHead.svelte';
	import Skeleton from '$lib/minecraft/Skeleton.svelte';
	import StatList from '$lib/minecraft/StatList.svelte';
	import StatTile from '$lib/minecraft/StatTile.svelte';
	import type { StatRow } from '$lib/minecraft/types';

	let { data } = $props();
	const project = $derived(data.project);

	// Query params are only available in the browser (the page is prerendered).
	const wantedName = $derived(browser ? page.url.searchParams.get('name') : null);
	const wantedUuid = $derived(browser ? page.url.searchParams.get('uuid') : null);

	const summaryLive = $derived(new Live(() => loadSummary(project.slug)));
	$effect(() => summaryLive.start());
	const summary = $derived(summaryLive.data);

	const player = $derived(
		summary?.players.find((p) =>
			wantedUuid ? p.uuid === wantedUuid : p.name.toLowerCase() === wantedName?.toLowerCase()
		)
	);
	const uuid = $derived(player?.uuid);

	const detailLive = $derived(uuid ? new Live(() => loadPlayer(project.slug, uuid)) : null);
	$effect(() => detailLive?.start());
	const detail = $derived(detailLive?.data);

	const isOnline = $derived(!!summary?.server.online.some((p) => p.uuid === uuid));

	function rank(metricId: string): number {
		const value = player?.values[metricId] ?? 0;
		return 1 + (summary?.players.filter((p) => p.values[metricId] > value).length ?? 0);
	}

	// ----- Tabs -----
	interface Tab {
		id: string;
		label: string;
	}

	const tabs = $derived.by<Tab[]>(() => {
		if (!detail) return [];
		const has = (cat: string) => Object.keys(detail.stats[cat] ?? {}).length > 0;
		const list: Tab[] = [];
		if (has('minecraft:custom')) list.push({ id: 'minecraft:custom', label: 'Allgemein' });
		if (has('minecraft:mined')) list.push({ id: 'minecraft:mined', label: 'Abgebaut' });
		if (has('minecraft:killed') || has('minecraft:killed_by')) list.push({ id: 'combat', label: 'Kämpfe' });
		const shown = new Set(['minecraft:custom', 'minecraft:mined', 'minecraft:killed', 'minecraft:killed_by']);
		const rest = Object.keys(detail.stats).filter((c) => !shown.has(c) && has(c));
		const order = Object.keys(CATEGORY_LABELS);
		rest.sort((a, b) => (order.indexOf(a) + 1 || 99) - (order.indexOf(b) + 1 || 99));
		for (const cat of rest) list.push({ id: cat, label: categoryLabel(cat) });
		list.push({ id: 'advancements', label: 'Erfolge' });
		return list;
	});

	let activeTab = $state('minecraft:custom');
	const currentTab = $derived(tabs.find((t) => t.id === activeTab) ?? tabs[0]);

	function rowsFor(category: string): StatRow[] {
		const entries = Object.entries(detail?.stats[category] ?? {});
		const custom = category === 'minecraft:custom';
		return entries.map(([key, value]) => ({
			key,
			label: custom ? customLabel(key) : prettyId(key),
			value,
			display: custom ? fmtCustom(key, value) : fmtNumber(value)
		}));
	}

	const CUSTOM_GROUPS = [
		{ kind: 'count', title: 'Aktionen', tone: 'grass' },
		{ kind: 'distance', title: 'Strecken', tone: 'sky' },
		{ kind: 'time', title: 'Zeiten', tone: 'gold' },
		{ kind: 'damage', title: 'Schaden', tone: 'redstone' }
	] as const;

	const customGroups = $derived(
		CUSTOM_GROUPS.map((g) => ({
			...g,
			rows: rowsFor('minecraft:custom').filter((r) => customKind(r.key) === g.kind)
		})).filter((g) => g.rows.length)
	);

	const doneAdvancements = $derived(detail?.advancements.filter((a) => a.done) ?? []);
	const openAdvancements = $derived(detail?.advancements.filter((a) => !a.done) ?? []);
	const advGroup = (id: string) => prettyId(id.split(':')[1]?.split('/')[0] ?? '');
	const advName = (id: string) => prettyId(id.split('/').at(-1) ?? id);
</script>

<svelte:head>
	<title>{player?.name ?? 'Spieler'} · {project.name} · mrxmrq</title>
</svelte:head>

<section class="wrap top">
	<a class="btn" href={projectHref(project.slug)}>← {project.name}</a>
</section>

{#if !summary}
	<section class="wrap section">
		{#if summaryLive.loading}
			<Skeleton count={1} height={150} min={600} />
			<div class="spacer"></div>
			<Skeleton count={5} height={104} min={170} />
		{:else}
			<div class="card"><p class="mono">Keine Daten verfügbar.</p></div>
		{/if}
	</section>
{:else if !player}
	<section class="wrap section">
		<div class="card notfound reveal">
			<img src="/minecraft/head-fallback.svg" alt="" width="56" height="56" />
			<div>
				<h1>Spieler nicht gefunden</h1>
				<p class="muted">
					{#if wantedName || wantedUuid}
						„{wantedName ?? wantedUuid}“ hat auf {project.name} noch keine Stats.
					{:else}
						Kein Spieler angegeben.
					{/if}
				</p>
				<a class="btn" data-tone="grass" href={projectHref(project.slug)}>Zur Übersicht</a>
			</div>
		</div>
	</section>
{:else}
	<section class="wrap profile-wrap">
		<div class="card profile reveal" data-tone={project.tone}>
			<div class="avatar">
				<PlayerHead uuid={player.uuid} name={player.name} size={88} />
			</div>
			<div class="who">
				<p class="eyebrow mono">{project.short} · Spieler</p>
				<h1>{player.name}</h1>
				<div class="chips">
					{#if project.archived}
						<span class="chip" style:--dot="var(--ink-soft)"><span class="dot"></span>Archiviert</span>
					{:else}
						<span class="chip" style:--dot={isOnline ? 'var(--grass)' : 'var(--redstone)'}>
							<span class="dot" class:pulse={isOnline}></span>
							{isOnline ? 'Online' : 'Offline'}
						</span>
					{/if}
					<span class="chip">zuletzt aktiv {timeAgo(player.lastSeen)}</span>
				</div>
			</div>
		</div>
	</section>

	<section class="wrap section">
		<div class="section-title"><h2>Kennzahlen</h2></div>
		<div class="grid tiles">
			{#each summary.metrics as metric, i (metric.id)}
				<StatTile
					label={metric.label}
					value={fmtMetric(player.values[metric.id] ?? 0, metric)}
					hint="#{rank(metric.id)} von {summary.players.length}{metric.board ? ` · ${metric.board.title}` : ''}"
					tone={metric.tone}
					{i}
				/>
			{/each}
		</div>
	</section>

	<section class="wrap section">
		<div class="section-title"><h2>Statistiken</h2></div>

		{#if !detail}
			{#if detailLive?.error}
				<p class="muted">Details konnten nicht geladen werden.</p>
			{:else}
				<Skeleton count={3} height={260} min={300} />
			{/if}
		{:else}
			<div class="tabs" role="tablist" aria-label="Kategorien">
				{#each tabs as tab (tab.id)}
					<button
						role="tab"
						aria-selected={currentTab?.id === tab.id}
						onclick={() => (activeTab = tab.id)}
					>
						{tab.label}
					</button>
				{/each}
			</div>

			<div class="card panel" role="tabpanel">
				{#key currentTab?.id}
					{#if currentTab?.id === 'minecraft:custom'}
						<div class="grid" style:--min="280px">
							{#each customGroups as group (group.kind)}
								<div>
									<h3><span class="swatch" data-tone={group.tone}></span>{group.title}</h3>
									<StatList rows={group.rows} tone={group.tone} />
								</div>
							{/each}
						</div>
					{:else if currentTab?.id === 'combat'}
						<div class="grid" style:--min="280px">
							<div>
								<h3><span class="swatch" data-tone="amethyst"></span>Getötet</h3>
								<StatList rows={rowsFor('minecraft:killed')} tone="amethyst" />
							</div>
							<div>
								<h3><span class="swatch" data-tone="redstone"></span>Getötet von</h3>
								<StatList rows={rowsFor('minecraft:killed_by')} tone="redstone" />
							</div>
						</div>
					{:else if currentTab?.id === 'advancements'}
						<p class="adv-summary">
							<strong>{doneAdvancements.length}</strong> erledigt ·
							<strong>{openAdvancements.length}</strong> begonnen
						</p>
						<div class="grid adv-grid" style:--min="240px">
							{#each doneAdvancements as adv, i (adv.id)}
								<div class="toast reveal" style:--i={Math.min(i, 12)}>
									<span class="frame" aria-hidden="true"></span>
									<span class="group">{advGroup(adv.id)}</span>
									<strong>{advName(adv.id)}</strong>
									{#if adv.date}<span class="date">{fmtDate(adv.date)}</span>{/if}
								</div>
							{/each}
							{#each openAdvancements as adv (adv.id)}
								<div class="toast open">
									<span class="frame" aria-hidden="true"></span>
									<span class="group">{advGroup(adv.id)} · in Arbeit</span>
									<strong>{advName(adv.id)}</strong>
								</div>
							{/each}
						</div>
					{:else if currentTab}
						<h3>
							<span class="swatch" data-tone={currentTab.id === 'minecraft:mined' ? 'lava' : 'grass'}></span>
							{currentTab.label}
						</h3>
						<StatList
							rows={rowsFor(currentTab.id)}
							tone={currentTab.id === 'minecraft:mined' ? 'lava' : 'grass'}
						/>
					{/if}
				{/key}
			</div>
		{/if}
	</section>
{/if}

<style>
	.top {
		padding-top: 24px;
	}

	.spacer {
		height: var(--space-block);
	}

	.profile-wrap {
		padding-top: 20px;
	}

	.profile {
		display: flex;
		align-items: center;
		gap: 24px;
		flex-wrap: wrap;
		padding: 0;
		overflow: hidden;
	}

	.avatar {
		align-self: stretch;
		display: grid;
		place-items: center;
		padding: 20px 28px;
		background-color: var(--tone);
		background-image: radial-gradient(color-mix(in srgb, var(--ink) 14%, transparent) 1.5px, transparent 1.6px);
		background-size: 10px 10px;
		box-shadow: 2px 0 0 0 var(--line);
	}

	.who {
		padding: 20px 20px 20px 0;
		min-width: 0;
	}

	.who h1 {
		margin: 0 0 10px;
		overflow-wrap: anywhere;
	}

	.eyebrow {
		margin: 0 0 6px;
		font-size: 0.75rem;
		color: var(--ink-soft);
	}

	.chips {
		display: flex;
		flex-wrap: wrap;
		gap: 4px 8px;
	}

	.tiles {
		--min: 190px;
	}

	@media (max-width: 560px) {
		.profile {
			flex-direction: column;
			align-items: stretch;
			gap: 0;
		}

		.avatar {
			box-shadow: 0 2px 0 0 var(--line);
		}

		.who {
			padding: 18px 20px 20px;
		}

		.tiles {
			--gap: 12px;
			--min: 130px;
		}
	}

	.notfound {
		display: flex;
		align-items: flex-start;
		gap: 20px;
	}

	.notfound img {
		image-rendering: pixelated;
		box-shadow: var(--outline-thin);
		margin: 2px;
	}

	.notfound h1 {
		font-size: clamp(1.4rem, 3vw, 2rem);
	}

	/* Segmented tab control, same look as the main navigation */
	.tabs {
		display: flex;
		flex-wrap: wrap;
		gap: 2px;
		padding: 4px;
		margin: 2px 2px 18px;
		background: var(--paper-2);
		box-shadow: var(--outline-thin);
		width: fit-content;
		max-width: calc(100% - 4px);
	}

	.tabs button {
		border: 0;
		background: none;
		padding: 7px 12px;
		font-family: var(--font-display);
		font-size: 0.78rem;
		cursor: pointer;
		transition:
			background var(--fast) var(--ease),
			color var(--fast) var(--ease);
	}

	.tabs button:hover {
		background: var(--white);
	}

	.tabs button[aria-selected='true'] {
		background: var(--ink);
		color: var(--paper);
	}

	.panel {
		padding: clamp(16px, 3vw, 28px);
	}

	.panel h3 {
		display: flex;
		align-items: center;
		gap: 8px;
		margin-bottom: 10px;
	}

	.panel h3 .swatch {
		width: 10px;
		height: 10px;
	}

	.adv-summary {
		margin-bottom: 16px;
		color: var(--ink-soft);
	}

	.adv-summary strong {
		font-family: var(--font-display);
		font-weight: 400;
		color: var(--ink);
	}

	.adv-grid {
		--gap: 12px;
	}

	/* Advancement toast: pixel frame + category + name */
	.toast {
		display: grid;
		grid-template-columns: auto 1fr;
		column-gap: 12px;
		align-items: center;
		padding: 10px 12px;
		background: var(--white);
		box-shadow: var(--outline-thin);
		margin: 2px;
	}

	.frame {
		grid-row: span 3;
		width: 26px;
		height: 26px;
		background:
			linear-gradient(var(--gold) 0 0) center / 10px 10px no-repeat,
			var(--paper-2);
		box-shadow:
			var(--outline-thin),
			inset 0 0 0 3px color-mix(in srgb, var(--gold) 55%, var(--paper-2));
		margin: 2px;
	}

	.toast .group {
		font-family: var(--font-display);
		font-size: 0.68rem;
		color: color-mix(in srgb, var(--gold) 45%, var(--ink));
	}

	.toast strong {
		font-size: 0.92rem;
		line-height: 1.3;
	}

	.toast .date {
		font-size: 0.75rem;
		color: var(--ink-soft);
	}

	.toast.open {
		background: var(--paper);
		color: var(--ink-soft);
	}

	.toast.open .frame {
		background: var(--paper-2);
		box-shadow: var(--outline-thin);
	}

	.toast.open .group {
		color: var(--ink-soft);
	}
</style>
