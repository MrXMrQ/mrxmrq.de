<script lang="ts">
	import { browser } from '$app/environment';
	import { page } from '$app/state';
	import { loadPlayer, loadSummary, projectHref } from '$lib/minecraft/api';
	import { customKind, fmtCustom, fmtDate, fmtMetric, fmtNumber, prettyId, timeAgo } from '$lib/minecraft/format';
	import { CATEGORY_LABELS, categoryLabel, customLabel } from '$lib/minecraft/labels';
	import { Live } from '$lib/minecraft/live.svelte';
	import PlayerHead from '$lib/minecraft/PlayerHead.svelte';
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
		<div class="card" data-tone="white">
			<p class="mono">
				{summaryLive.loading ? 'Zahlen werden geladen …' : 'Keine Daten verfügbar.'}
			</p>
		</div>
	</section>
{:else if !player}
	<section class="wrap section">
		<div class="card" data-tone="white">
			<h1>Spieler nicht gefunden</h1>
			<p>
				{#if wantedName || wantedUuid}
					„{wantedName ?? wantedUuid}“ hat auf {project.name} noch keine Stats.
				{:else}
					Kein Spieler angegeben.
				{/if}
			</p>
			<a class="btn" data-tone="grass" href={projectHref(project.slug)}>Zur Übersicht</a>
		</div>
	</section>
{:else}
	<section class="wrap profile">
		<div class="avatar card" data-tone={project.tone}>
			<PlayerHead uuid={player.uuid} name={player.name} size={96} />
		</div>
		<div class="who">
			<p class="eyebrow mono">{project.short} · Spieler</p>
			<h1>{player.name}</h1>
			<div class="chips">
				<span class="chip" data-tone="white" style:--dot={isOnline ? 'var(--grass)' : 'var(--redstone)'}>
					<span class="dot"></span>
					{isOnline ? 'Online' : 'Offline'}
				</span>
				<span class="chip" data-tone="white">zuletzt aktiv {timeAgo(player.lastSeen)}</span>
			</div>
		</div>
	</section>

	<section class="wrap section">
		<div class="section-title"><h2>Kennzahlen</h2></div>
		<div class="grid" style:--min="150px">
			{#each summary.metrics as metric (metric.id)}
				<StatTile
					label={metric.label}
					value={fmtMetric(player.values[metric.id] ?? 0, metric)}
					hint="#{rank(metric.id)} von {summary.players.length}{metric.board ? ` · ${metric.board.title}` : ''}"
					tone={metric.tone}
				/>
			{/each}
		</div>
	</section>

	<section class="wrap section">
		<div class="section-title"><h2>Statistiken</h2></div>

		{#if !detail}
			<p class="mono">{detailLive?.error ? 'Details konnten nicht geladen werden.' : 'Details werden geladen …'}</p>
		{:else}
			<div class="tabs" role="tablist">
				{#each tabs as tab (tab.id)}
					<button
						class="btn"
						role="tab"
						data-tone={currentTab?.id === tab.id ? 'gold' : 'white'}
						aria-selected={currentTab?.id === tab.id}
						onclick={() => (activeTab = tab.id)}
					>
						{tab.label}
					</button>
				{/each}
			</div>

			<div class="panel" role="tabpanel">
				{#if currentTab?.id === 'minecraft:custom'}
					<div class="grid" style:--min="300px">
						{#each customGroups as group (group.kind)}
							<div>
								<h3>{group.title}</h3>
								<StatList rows={group.rows} tone={group.tone} />
							</div>
						{/each}
					</div>
				{:else if currentTab?.id === 'combat'}
					<div class="grid" style:--min="300px">
						<div>
							<h3>Getötet</h3>
							<StatList rows={rowsFor('minecraft:killed')} tone="amethyst" />
						</div>
						<div>
							<h3>Getötet von</h3>
							<StatList rows={rowsFor('minecraft:killed_by')} tone="redstone" />
						</div>
					</div>
				{:else if currentTab?.id === 'advancements'}
					<p class="muted">
						{doneAdvancements.length} erledigt · {openAdvancements.length} begonnen
					</p>
					<div class="grid" style:--min="260px">
						{#each doneAdvancements as adv (adv.id)}
							<div class="adv card" data-tone="white">
								<span class="group">{advGroup(adv.id)}</span>
								<strong>{advName(adv.id)}</strong>
								{#if adv.date}<span class="muted">{fmtDate(adv.date)}</span>{/if}
							</div>
						{/each}
						{#each openAdvancements as adv (adv.id)}
							<div class="adv card open" data-tone="paper">
								<span class="group">{advGroup(adv.id)} · in Arbeit</span>
								<strong>{advName(adv.id)}</strong>
							</div>
						{/each}
					</div>
				{:else if currentTab}
					{#key currentTab.id}
						<StatList
							rows={rowsFor(currentTab.id)}
							tone={currentTab.id === 'minecraft:mined' ? 'lava' : 'grass'}
						/>
					{/key}
				{/if}
			</div>
		{/if}
	</section>
{/if}

<style>
	.top {
		padding-top: 24px;
	}

	.profile {
		display: flex;
		align-items: center;
		gap: 24px;
		flex-wrap: wrap;
		padding-top: 24px;
	}

	.avatar {
		padding: 16px;
		margin: 0 12px 12px 4px;
	}

	.who h1 {
		margin: 0 0 8px;
		overflow-wrap: anywhere;
	}

	.eyebrow {
		margin: 0 0 8px;
		font-size: 0.85rem;
		color: var(--ink-soft);
	}

	.chips {
		display: flex;
		flex-wrap: wrap;
		gap: 4px 8px;
	}

	.tabs {
		display: flex;
		flex-wrap: wrap;
		gap: 4px;
		margin-bottom: 20px;
	}

	.tabs .btn {
		font-size: 0.8rem;
		padding: 8px 12px;
	}

	.adv {
		display: flex;
		flex-direction: column;
		gap: 2px;
		padding: 12px 16px;
		box-shadow: var(--outline);
		margin: var(--px);
	}

	.adv.open {
		opacity: 0.7;
	}

	.adv .group {
		font-family: var(--font-display);
		font-size: 0.75rem;
		color: var(--ink-soft);
	}

	.adv .muted {
		font-size: 0.8rem;
	}
</style>
