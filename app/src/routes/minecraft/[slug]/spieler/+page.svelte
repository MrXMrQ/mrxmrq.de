<script lang="ts">
	import { browser } from '$app/environment';
	import { page } from '$app/state';
	import { loadPlayer, loadSummary, projectHref } from '$lib/minecraft/api';
	import EventFeed from '$lib/minecraft/EventFeed.svelte';
	import FavList from '$lib/minecraft/FavList.svelte';
	import {
		customKind,
		fmtClock,
		fmtCustom,
		fmtDate,
		fmtDay,
		fmtDuration,
		fmtExtra,
		fmtMetric,
		fmtNumber,
		prettyId,
		timeAgo
	} from '$lib/minecraft/format';
	import HourChart from '$lib/minecraft/HourChart.svelte';
	import { CATEGORY_LABELS, categoryLabel, customLabel } from '$lib/minecraft/labels';
	import { Live } from '$lib/minecraft/live.svelte';
	import McFooter from '$lib/minecraft/McFooter.svelte';
	import { METRIC_ICONS } from '$lib/minecraft/PixelIcon.svelte';
	import PlayerHead from '$lib/minecraft/PlayerHead.svelte';
	import { reveal } from '$lib/minecraft/reveal';
	import StatList from '$lib/minecraft/StatList.svelte';
	import StatTile from '$lib/minecraft/StatTile.svelte';
	import type { FavouriteList, MetricDef, PlayerSummary, StatRow } from '$lib/minecraft/types';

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

	const isOnline = $derived(!project.archived && !!summary?.server.online.some((p) => p.uuid === uuid));
	const players = $derived(summary?.players ?? []);

	/** 1 + number of players with a higher value (ties share a rank). */
	const rankBy = (value: (p: PlayerSummary) => number) => {
		if (!player) return 0;
		const own = value(player);
		return 1 + players.filter((p) => value(p) > own).length;
	};
	const rank = (metricId: string) => rankBy((p) => p.values[metricId] ?? 0);
	const extraRank = (id: string) => rankBy((p) => p.extra?.[id] ?? 0);

	// Board metrics first (in board order), then the rest
	const metrics = $derived.by(() => {
		const list = summary?.metrics ?? [];
		const boards = summary?.boards ?? [];
		return [...list].sort((a, b) => (boards.indexOf(a.id) + 1 || 99) - (boards.indexOf(b.id) + 1 || 99));
	});

	// Stickers in the header: every leaderboard on the project page the player leads
	const crowns = $derived(
		metrics.filter(
			(m): m is MetricDef & { board: NonNullable<MetricDef['board']> } =>
				!!m.board &&
				!!summary?.boards.includes(m.id) &&
				players.length > 1 &&
				(player?.values[m.id] ?? 0) > 0 &&
				rank(m.id) === 1
		)
	);

	// ----- Spielverhalten -----
	const play = $derived(player?.play);
	const playedMinutes = $derived(play ? play.hours.reduce((a, b) => a + b, 0) : 0);
	const bestHour = $derived(play ? play.hours.indexOf(Math.max(...play.hours)) : -1);
	const totalPlaytime = $derived(players.reduce((s, p) => s + (p.values.playtime ?? 0), 0));

	const behaviour = $derived.by(() => {
		if (!player) return [];
		const v = (id: string) => player.values[id] ?? 0;
		const hours = v('playtime');
		const list: { label: string; text: string; tone: string; icon: string; hint?: string }[] = [];
		if (play?.sessions) {
			list.push({ label: 'Besuche', text: fmtNumber(play.sessions), tone: 'grass', icon: 'arrow', hint: 'laut Server-Logs' });
			list.push({ label: 'Ø pro Besuch', text: fmtDuration((playedMinutes * 60) / play.sessions), tone: 'sky', icon: 'clock' });
			list.push({ label: 'Längste Session', text: fmtDuration(play.longest * 60), tone: 'gold', icon: 'clock', hint: 'am Stück' });
		}
		if (bestHour >= 0 && playedMinutes > 0) {
			list.push({ label: 'Lieblingszeit', text: `${bestHour}–${(bestHour + 1) % 24} Uhr`, tone: 'amethyst', icon: 'star' });
		}
		if (totalPlaytime > 0 && players.length > 1) {
			list.push({ label: 'Anteil Spielzeit', text: `${fmtNumber((hours / totalPlaytime) * 100)} %`, tone: 'pink', icon: 'clock', hint: 'vom ganzen Server' });
		}
		if (hours >= 1) {
			list.push({
				label: 'Stirbt alle',
				text: v('deaths') ? fmtDuration((hours * 3600) / v('deaths')) : 'nie',
				tone: 'redstone',
				icon: 'skull',
				hint: v('deaths') ? 'Spielzeit pro Tod' : 'noch kein Tod'
			});
			list.push({ label: 'Blöcke pro Stunde', text: fmtNumber(v('blocks') / hours), tone: 'lava', icon: 'pickaxe' });
			list.push({ label: 'Reisetempo', text: `${fmtNumber(v('distance') / hours, 1)} km/h`, tone: 'diamond', icon: 'boot', hint: 'Strecke pro Spielstunde' });
		}
		if (v('deaths') > 0 && v('mobkills') > 0) {
			list.push({ label: 'Mobs pro Tod', text: fmtNumber(v('mobkills') / v('deaths'), v('mobkills') / v('deaths') < 100 ? 1 : 0), tone: 'grass', icon: 'sword' });
		}
		return list;
	});

	// ----- Lieblinge -----
	const FAVS: { id: FavouriteList; title: string; icon: string; tone: string; verb: string }[] = [
		{ id: 'mined', title: 'Meist abgebaut', icon: 'pickaxe', tone: 'gold', verb: 'abgebaut' },
		{ id: 'placed', title: 'Meist gesetzt', icon: 'star', tone: 'grass', verb: 'gesetzt' },
		{ id: 'killed', title: 'Meist erledigt', icon: 'sword', tone: 'redstone', verb: 'erledigt' },
		{ id: 'animals', title: 'Tiere', icon: 'heart', tone: 'pink', verb: 'erledigt' },
		{ id: 'crafted', title: 'Meist hergestellt', icon: 'arrow', tone: 'sky', verb: 'hergestellt' },
		{ id: 'killedBy', title: 'Erzfeinde', icon: 'skull', tone: 'ender', verb: 'passiert' }
	];

	// ----- Alle Statistiken (tabs) -----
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
		const names = detail?.names?.[category] ?? {};
		return entries.map(([key, value]) => ({
			key,
			label: custom ? customLabel(key) : (names[key] ?? prettyId(key)),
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
	const advName = (a: { id: string; title?: string }) => a.title ?? prettyId(a.id.split('/').at(-1) ?? a.id);

	const footerLinks = [
		{ href: '#stats', label: 'Stats' },
		{ href: '#mehr', label: 'Noch mehr Zahlen' },
		{ href: '#lieblinge', label: 'Lieblinge' },
		{ href: '#passiert', label: 'Zuletzt passiert' },
		{ href: '#details', label: 'Alle Statistiken' }
	];
</script>

<svelte:head>
	<title>{player?.name ?? 'Spieler'} · {project.name} · mrxmrq</title>
	<meta name="description" content="Stats, Lieblinge und Events von {player?.name ?? 'einem Spieler'} auf {project.name}" />
</svelte:head>

{#if !summary || !player}
	<section class="band hero" data-tone={project.tone}>
		<div class="wrap">
			<a class="btn small" href={projectHref(project.slug)}>← {project.name}</a>
			{#if !summary && summaryLive.loading}
				<div class="who loading" aria-busy="true">
					<span class="skeleton head-sk"></span>
					<div>
						<span class="skeleton line-sk"></span>
						<span class="skeleton line-sk short"></span>
					</div>
				</div>
			{:else}
				<div class="who">
					<div class="head-box"><img src="/minecraft/head-fallback.svg" alt="" width="112" height="112" /></div>
					<div>
						<p class="eyebrow">Spieler · {project.name}</p>
						<h1 class="h-hero">Nicht gefunden</h1>
						<p class="lead">
							{#if !summary}
								Für {project.name} gibt es gerade keine Daten.
							{:else if wantedName || wantedUuid}
								„{wantedName ?? wantedUuid}“ hat auf {project.name} noch keine Stats.
							{:else}
								Kein Spieler angegeben.
							{/if}
						</p>
						<a class="btn" data-tone="gold" href={projectHref(project.slug)}>Zur Übersicht</a>
					</div>
				</div>
			{/if}
		</div>
	</section>
{:else}
	<!-- ===== Header ===== -->
	<section class="band hero" data-tone={project.tone}>
		<div class="wrap">
			<a class="btn small" href={projectHref(project.slug)}>← {project.name}</a>
			<div class="who">
				<div class="head-box" class:online={isOnline}>
					<PlayerHead uuid={player.uuid} name={player.name} size={112} />
				</div>
				<div class="who-text">
					<p class="eyebrow">Spieler · {project.name}</p>
					<h1 class="h-hero name">{player.name}</h1>
					<ul class="facts">
						<li class="status" class:on={isOnline}>
							<span class="dot"></span>
							{#if project.archived}
								Projekt archiviert
							{:else if isOnline}
								Online{player.lastJoin ? ` seit ${fmtClock(player.lastJoin)} Uhr` : ''}
							{:else}
								Offline · zuletzt aktiv {timeAgo(player.lastSeen)}
							{/if}
						</li>
						{#if player.firstSeen}<li>Dabei seit {fmtDay(player.firstSeen)}</li>{/if}
						<li>{fmtNumber(player.values.playtime ?? 0, 1)} Std gespielt</li>
					</ul>
				</div>
			</div>
			{#if crowns.length}
				<ul class="crowns" aria-label="Bestenlisten auf Platz 1">
					{#each crowns as m, i (m.id)}
						<li class="sticker" data-tone={m.tone} style:--tilt="{i % 2 ? 3 : -4}deg" style:--i={i}>
							#1 {m.board.title}
						</li>
					{/each}
				</ul>
			{/if}
		</div>
	</section>

	<!-- ===== Stats ===== -->
	<section id="stats" class="band teeth" data-band="night" aria-labelledby="stats-h">
		<div class="wrap">
			<div class="band-head">
				<div>
					<h2 id="stats-h" class="h-band">Stats</h2>
					<p class="soft">Mit Platz unter allen {players.length} Spielern</p>
				</div>
			</div>
			<div class="grid tiles">
				{#each metrics as metric (metric.id)}
					<StatTile
						size="medium"
						label={metric.label}
						icon={METRIC_ICONS[metric.id] ?? 'star'}
						tone={metric.tone}
						value={player.values[metric.id] ?? 0}
						format={(n) => fmtMetric(n, metric)}
						hint={(player.values[metric.id] ?? 0) > 0 ? `Platz ${rank(metric.id)} von ${players.length}` : 'noch nichts'}
					/>
				{/each}
			</div>
		</div>
	</section>

	<!-- ===== Noch mehr Zahlen ===== -->
	{#if summary.extras?.length && player.extra}
		<section id="mehr" class="band teeth" data-tone="sky" aria-labelledby="mehr-h">
			<div class="wrap">
				<div class="band-head">
					<div>
						<h2 id="mehr-h" class="h-band">Noch mehr Zahlen</h2>
						<p class="soft">Alles, was sonst so zusammenkommt</p>
					</div>
				</div>
				<ul class="extras">
					{#each summary.extras as extra, i (extra.id)}
						{@const value = player.extra[extra.id] ?? 0}
						<li class="box flat extra" data-tone={extra.tone} style:--i={i % 4} use:reveal>
							<span class="extra-label">{extra.label}</span>
							<strong class="num">{fmtExtra(value, extra)}</strong>
							<span class="extra-rank num" title="Platz unter allen Spielern">
								{value > 0 ? `#${extraRank(extra.id)}` : '–'}
							</span>
						</li>
					{/each}
				</ul>
			</div>
		</section>
	{/if}

	<!-- ===== Spielverhalten ===== -->
	{#if behaviour.length}
		<section id="spielverhalten" class="band teeth" data-tone="diamond" aria-labelledby="verhalten-h">
			<div class="wrap">
				<div class="band-head">
					<div>
						<h2 id="verhalten-h" class="h-band">Spielverhalten</h2>
						<p class="soft">Wann und wie {player.name} spielt</p>
					</div>
				</div>
				<div class="behaviour">
					{#if play && playedMinutes > 0}
						<div class="box chart-box" data-tone="diamond" use:reveal>
							<h3>Wann spielt {player.name}?</h3>
							<p class="soft">Spielzeit nach Uhrzeit, aus den Server-Logs</p>
							<div class="chart-wrap" data-tone={project.tone}><HourChart hours={play.hours} /></div>
						</div>
					{/if}
					<div class="grid ratios">
						{#each behaviour as item (item.label)}
							<StatTile size="medium" label={item.label} text={item.text} tone={item.tone} icon={item.icon} hint={item.hint} />
						{/each}
					</div>
				</div>
			</div>
		</section>
	{/if}

	<!-- ===== Lieblinge ===== -->
	<section id="lieblinge" class="band teeth" data-tone="gold" aria-labelledby="lieblinge-h">
		<div class="wrap">
			<div class="band-head">
				<div>
					<h2 id="lieblinge-h" class="h-band">Lieblinge</h2>
					<p class="soft">Was {player.name} am meisten abbaut, hinstellt und erledigt</p>
				</div>
			</div>
			{#if detail?.favourites}
				<div class="grid favs">
					{#each FAVS as fav, i (fav.id)}
						<FavList title={fav.title} icon={fav.icon} tone={fav.tone} verb={fav.verb} items={detail.favourites[fav.id] ?? []} {i} />
					{/each}
				</div>
			{:else if detailLive?.error}
				<p class="soft">Die Lieblinge konnten nicht geladen werden.</p>
			{:else}
				<div class="grid favs" aria-busy="true">
					{#each { length: 3 }, i (i)}<span class="skeleton fav-sk"></span>{/each}
				</div>
			{/if}
		</div>
	</section>

	<!-- ===== Zuletzt passiert ===== -->
	<section id="passiert" class="band teeth" data-tone="ender" aria-labelledby="passiert-h">
		<div class="wrap">
			<div class="band-head">
				<div>
					<h2 id="passiert-h" class="h-band">Zuletzt passiert</h2>
					<p class="soft">Tode, Kills und Erfolge von {player.name}</p>
				</div>
			</div>
			{#if detail}
				<EventFeed slug={project.slug} events={detail.events ?? []} empty="Bei {player.name} ist noch nichts passiert." />
			{:else}
				<div class="grid" aria-busy="true" style:--min="300px">
					{#each { length: 4 }, i (i)}<span class="skeleton feed-sk"></span>{/each}
				</div>
			{/if}
		</div>
	</section>

	<!-- ===== Alle Statistiken ===== -->
	<section id="details" class="band teeth" aria-labelledby="details-h">
		<div class="wrap">
			<details class="all">
				<summary>
					<h2 id="details-h" class="h-band">Alle Statistiken</h2>
					<span class="soft">Jede einzelne Zahl und alle Erfolge · aufklappen</span>
				</summary>

				{#if !detail}
					<p class="soft">{detailLive?.error ? 'Details konnten nicht geladen werden.' : 'Wird geladen …'}</p>
				{:else}
					<div class="tabs" role="tablist" aria-label="Kategorien">
						{#each tabs as tab (tab.id)}
							<button role="tab" aria-selected={currentTab?.id === tab.id} onclick={() => (activeTab = tab.id)}>
								{tab.label}
							</button>
						{/each}
					</div>

					<div class="box panel" role="tabpanel">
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
									{#each doneAdvancements as adv (adv.id)}
										<div class="toast" data-frame={adv.frame ?? 'task'} title={adv.description}>
											<span class="frame" aria-hidden="true"></span>
											<span class="group">{advGroup(adv.id)}</span>
											<strong>{advName(adv)}</strong>
											{#if adv.date}<span class="date">{fmtDate(adv.date)}</span>{/if}
										</div>
									{/each}
									{#each openAdvancements as adv (adv.id)}
										<div class="toast open" title={adv.description}>
											<span class="frame" aria-hidden="true"></span>
											<span class="group">{advGroup(adv.id)} · in Arbeit</span>
											<strong>{advName(adv)}</strong>
										</div>
									{/each}
								</div>
							{:else if currentTab}
								<h3>
									<span class="swatch" data-tone={currentTab.id === 'minecraft:mined' ? 'lava' : 'grass'}></span>
									{currentTab.label}
								</h3>
								<StatList rows={rowsFor(currentTab.id)} tone={currentTab.id === 'minecraft:mined' ? 'lava' : 'grass'} />
							{/if}
						{/key}
					</div>
				{/if}
			</details>
		</div>
	</section>
{/if}

<McFooter slug={project.slug} links={player ? footerLinks : []} players={summary?.players} updatedAt={summary?.updatedAt} />

<style>
	/* ----- header ----- */
	.hero {
		overflow: hidden;
		padding-block: clamp(24px, 4vw, 40px) clamp(48px, 7vw, 80px);
	}

	.hero::after {
		content: '';
		position: absolute;
		inset: 0;
		background-image: radial-gradient(color-mix(in srgb, var(--band-fg) 16%, transparent) 1.5px, transparent 1.6px);
		background-size: 16px 16px;
		mask-image: linear-gradient(100deg, transparent 35%, #000 100%);
		-webkit-mask-image: linear-gradient(100deg, transparent 35%, #000 100%);
		pointer-events: none;
	}

	.hero .wrap {
		position: relative;
		z-index: 1;
	}

	.who {
		display: flex;
		flex-wrap: wrap;
		align-items: center;
		gap: 24px 36px;
		margin-top: clamp(24px, 4vw, 40px);
		animation: rise var(--slow) var(--ease) both;
	}

	.who-text {
		min-width: 0;
		flex: 1 1 320px;
	}

	.head-box {
		position: relative;
		display: grid;
		place-items: center;
		padding: 14px;
		background: var(--white);
		box-shadow: var(--outline), var(--drop);
		margin: var(--px) calc(var(--px) * 3) calc(var(--px) * 3) var(--px);
		rotate: -3deg;
		transition: rotate var(--slow) var(--ease);
	}

	.head-box:hover {
		rotate: 3deg;
	}

	.head-box :global(.head),
	.head-box img {
		display: block;
		width: clamp(84px, 16vw, 112px);
		height: auto;
		margin: 0;
		image-rendering: pixelated;
		box-shadow: none;
	}

	/* online: small pulsing badge on the head */
	.head-box.online::after {
		content: '';
		position: absolute;
		right: -10px;
		bottom: -10px;
		width: 22px;
		height: 22px;
		background: var(--grass);
		box-shadow: var(--outline);
		animation: blink 1.4s steps(2, jump-none) infinite;
	}

	.name {
		font-size: clamp(2.2rem, 8vw, 5.5rem);
	}

	.facts {
		display: flex;
		flex-wrap: wrap;
		gap: 8px 10px;
		margin: 18px 0 0;
		padding: 0;
		list-style: none;
	}

	.facts li {
		display: inline-flex;
		align-items: center;
		gap: 8px;
		padding: 4px 10px;
		background: var(--white);
		color: var(--ink);
		box-shadow: var(--outline-thin);
		margin: 2px;
		font-weight: 650;
		font-size: 0.95rem;
	}

	.status .dot {
		width: 10px;
		height: 10px;
		background: var(--redstone);
		box-shadow: 0 0 0 2px var(--line);
	}

	.status.on .dot {
		background: var(--grass);
		animation: blink 1.4s steps(2, jump-none) infinite;
	}

	.crowns {
		display: flex;
		flex-wrap: wrap;
		gap: 14px 18px;
		margin: 28px 0 0;
		padding: 0 0 0 4px;
		list-style: none;
	}

	.crowns li {
		font-size: 0.9rem;
		animation: pop 480ms var(--ease) both;
		animation-delay: calc(300ms + var(--i) * 80ms);
	}

	.lead {
		margin: 14px 0 18px;
		font-size: 1.15rem;
		font-weight: 550;
	}

	.loading {
		align-items: center;
	}

	.head-sk {
		width: 140px;
		height: 140px;
		opacity: 0.4;
	}

	.line-sk {
		width: min(60vw, 420px);
		height: 56px;
		margin-bottom: 14px;
		opacity: 0.4;
	}

	.line-sk.short {
		width: min(40vw, 260px);
		height: 28px;
	}

	/* ----- stats ----- */
	.tiles {
		--min: 220px;
		gap: 12px 16px;
	}

	@media (max-width: 560px) {
		.tiles {
			--min: 150px;
		}
	}

	/* ----- extras ----- */
	.extras {
		display: grid;
		grid-template-columns: repeat(auto-fill, minmax(min(250px, 100%), 1fr));
		gap: 10px 14px;
		margin: 0;
		padding: 0;
		list-style: none;
	}

	.extra {
		display: grid;
		grid-template-columns: minmax(0, 1fr) auto;
		align-items: center;
		gap: 2px 12px;
		padding: 12px 14px;
		background: var(--white);
		color: var(--ink);
		box-shadow: inset 6px 0 0 0 var(--tone), var(--outline);
		padding-left: 20px;
	}

	@media (max-width: 560px) {
		.extras {
			grid-template-columns: repeat(2, minmax(0, 1fr));
			gap: 8px;
		}

		.extra {
			padding: 10px 10px 10px 16px;
		}

		.extra strong {
			font-size: 1rem;
		}
	}

	.extra-label {
		grid-column: 1 / -1;
		font-size: 0.85rem;
		font-weight: 650;
		opacity: 0.8;
	}

	.extra strong {
		font-size: 1.25rem;
		font-weight: 400;
		white-space: nowrap;
	}

	.extra-rank {
		font-size: 0.85rem;
		padding: 1px 6px;
		background: var(--night);
		color: var(--night-fg);
	}

	/* ----- behaviour ----- */
	.behaviour {
		display: grid;
		gap: 24px;
	}

	.chart-box {
		background: var(--white);
		color: var(--ink);
	}

	.chart-box h3 {
		margin: 0;
		font-size: clamp(1.1rem, 2.4vw, 1.4rem);
		text-transform: uppercase;
	}

	.chart-box p {
		margin: 4px 0 8px;
		font-weight: 600;
		opacity: 0.75;
	}

	.chart-wrap {
		background: var(--paper);
		box-shadow: var(--outline-thin);
		margin: 2px;
	}

	.ratios {
		--min: 220px;
		gap: 12px 16px;
	}

	@media (max-width: 560px) {
		.ratios {
			--min: 150px;
		}
	}

	/* ----- favourites ----- */
	.favs {
		--min: 300px;
		gap: 20px;
	}

	.fav-sk {
		height: 260px;
		opacity: 0.35;
	}

	.feed-sk {
		height: 60px;
		opacity: 0.3;
	}

	/* ----- all stats ----- */
	.all summary {
		display: flex;
		flex-wrap: wrap;
		align-items: baseline;
		gap: 8px 20px;
		cursor: pointer;
		list-style: none;
	}

	.all summary::-webkit-details-marker {
		display: none;
	}

	.all summary .h-band::after {
		content: ' +';
		color: var(--grass);
	}

	.all[open] summary .h-band::after {
		content: ' −';
	}

	.all[open] summary {
		margin-bottom: 24px;
	}

	.all summary span {
		font-weight: 600;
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

	/* Advancement toast: pixel frame + category + name; frame colour by type */
	.toast {
		--frame: var(--gold);
		display: grid;
		grid-template-columns: auto 1fr;
		column-gap: 12px;
		align-items: center;
		padding: 10px 12px;
		background: var(--white);
		box-shadow: var(--outline-thin);
		margin: 2px;
	}

	.toast[data-frame='goal'] {
		--frame: var(--sky);
	}

	.toast[data-frame='challenge'] {
		--frame: var(--amethyst);
	}

	.frame {
		grid-row: span 3;
		width: 26px;
		height: 26px;
		background:
			linear-gradient(var(--frame) 0 0) center / 10px 10px no-repeat,
			var(--paper-2);
		box-shadow:
			var(--outline-thin),
			inset 0 0 0 3px color-mix(in srgb, var(--frame) 55%, var(--paper-2));
		margin: 2px;
	}

	.toast .group {
		font-family: var(--font-display);
		font-size: 0.68rem;
		color: color-mix(in srgb, var(--frame) 45%, var(--ink));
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
