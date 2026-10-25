<script lang="ts">
	import HeroBlocks from '$lib/components/HeroBlocks.svelte';
	import Sky from '$lib/components/Sky.svelte';
	import { useFooter } from '$lib/footer.svelte';
	import BandDeco from '$lib/minecraft/BandDeco.svelte';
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
	import PixelIcon, { EXTRA_ICONS, METRIC_ICONS } from '$lib/minecraft/PixelIcon.svelte';
	import PlayerHead from '$lib/minecraft/PlayerHead.svelte';
	import { reveal } from '$lib/minecraft/reveal';
	import StatList from '$lib/minecraft/StatList.svelte';
	import StatTile from '$lib/minecraft/StatTile.svelte';
	import type { ExtraDef, FavouriteList, MetricDef, PlayerSummary, StatRow } from '$lib/minecraft/types';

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

	// ----- Noch mehr Zahlen: grouped by unit, each with the best value on the server -----
	const EXTRA_GROUPS = [
		{ title: 'Aktionen', kinds: ['count'] },
		{ title: 'Strecken', kinds: ['distance'] },
		{ title: 'Zeiten & Schaden', kinds: ['time', 'damage'] }
	];

	const extraGroups = $derived(
		EXTRA_GROUPS.map((g) => ({
			title: g.title,
			extras: (summary?.extras ?? []).filter((e) => g.kinds.includes(e.kind))
		})).filter((g) => g.extras.length)
	);

	const bestExtra = (id: string) => Math.max(0, ...players.map((p) => p.extra?.[id] ?? 0));
	const extraIcon = (extra: ExtraDef) => EXTRA_ICONS[extra.id] ?? EXTRA_ICONS[extra.kind] ?? 'star';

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
	type Fav = { id: FavouriteList; title: string; icon: string; tone: string; verb: string };
	// two clearly separated rows: what the player builds with, and what they fight
	const FAV_GROUPS: { title: string; lists: Fav[] }[] = [
		{
			title: 'Blöcke & Items',
			lists: [
				{ id: 'mined', title: 'Meist abgebaut', icon: 'pickaxe', tone: 'gold', verb: 'abgebaut' },
				{ id: 'placed', title: 'Meist gesetzt', icon: 'star', tone: 'grass', verb: 'gesetzt' },
				{ id: 'crafted', title: 'Meist hergestellt', icon: 'arrow', tone: 'sky', verb: 'hergestellt' }
			]
		},
		{
			title: 'Kreaturen',
			lists: [
				{ id: 'killed', title: 'Meist erledigt', icon: 'sword', tone: 'redstone', verb: 'erledigt' },
				{ id: 'animals', title: 'Tiere', icon: 'heart', tone: 'pink', verb: 'erledigt' },
				{ id: 'killedBy', title: 'Erzfeinde', icon: 'skull', tone: 'amethyst', verb: 'passiert' }
			]
		}
	];

	// ----- Alle Statistiken (tabs) -----
	interface Tab {
		id: string;
		label: string;
		tone: string;
		count: number;
	}

	const TAB_TONES: Record<string, string> = {
		'minecraft:custom': 'grass',
		'minecraft:mined': 'gold',
		combat: 'redstone',
		'minecraft:crafted': 'lava',
		'minecraft:used': 'sky',
		'minecraft:broken': 'dirt',
		'minecraft:picked_up': 'diamond',
		'minecraft:dropped': 'pink',
		advancements: 'amethyst'
	};

	let open = $state(false);

	const tabs = $derived.by<Tab[]>(() => {
		if (!detail) return [];
		const size = (cat: string) => Object.keys(detail.stats[cat] ?? {}).length;
		const tab = (id: string, label: string, count: number): Tab => ({ id, label, count, tone: TAB_TONES[id] ?? 'grass' });
		const list: Tab[] = [];
		if (size('minecraft:custom')) list.push(tab('minecraft:custom', 'Allgemein', size('minecraft:custom')));
		if (size('minecraft:mined')) list.push(tab('minecraft:mined', 'Abgebaut', size('minecraft:mined')));
		const fights = size('minecraft:killed') + size('minecraft:killed_by');
		if (fights) list.push(tab('combat', 'Kämpfe', fights));
		const shown = new Set(['minecraft:custom', 'minecraft:mined', 'minecraft:killed', 'minecraft:killed_by']);
		const rest = Object.keys(detail.stats).filter((c) => !shown.has(c) && size(c));
		const order = Object.keys(CATEGORY_LABELS);
		rest.sort((a, b) => (order.indexOf(a) + 1 || 99) - (order.indexOf(b) + 1 || 99));
		for (const cat of rest) list.push(tab(cat, categoryLabel(cat), size(cat)));
		list.push(tab('advancements', 'Erfolge', detail.advancements.filter((a) => a.done && visible(a)).length));
		return list;
	});

	let activeTab = $state('minecraft:custom');
	const currentTab = $derived(tabs.find((t) => t.id === activeTab) ?? tabs[0]);

	/** Tab strip like a native tablist: arrow keys, Home and End move between the tabs. */
	function onTabKey(event: KeyboardEvent) {
		const keys: Record<string, number> = { ArrowRight: 1, ArrowLeft: -1, Home: -Infinity, End: Infinity };
		if (!(event.key in keys) || !tabs.length) return;
		event.preventDefault();
		const index = tabs.findIndex((t) => t.id === currentTab?.id);
		const next = Math.max(0, Math.min(tabs.length - 1, index + keys[event.key]));
		selectTab(tabs[next].id, true);
	}

	function selectTab(id: string, focus = false) {
		activeTab = id;
		const el = document.getElementById(`tab-${tabs.findIndex((t) => t.id === id)}`);
		if (focus) el?.focus();
		// keep the chosen tab visible in the scrolling strip on phones
		el?.scrollIntoView({ block: 'nearest', inline: 'nearest', behavior: 'smooth' });
	}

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

	/** lists longer than this span the full width */
	const LONG_LIST = 15;

	const customGroups = $derived(
		CUSTOM_GROUPS.map((g) => ({
			...g,
			rows: rowsFor('minecraft:custom').filter((r) => customKind(r.key) === g.kind)
		})).filter((g) => g.rows.length)
	);

	// ----- Erfolge -----
	const ADV_GROUPS: Record<string, string> = {
		story: 'Minecraft',
		nether: 'Nether',
		end: 'Das Ende',
		adventure: 'Abenteuer',
		husbandry: 'Landwirtschaft'
	};
	const FRAME = {
		task: { label: 'Fortschritt', plural: 'Fortschritte', tone: 'grass', icon: 'star' },
		goal: { label: 'Ziel', plural: 'Ziele', tone: 'sky', icon: 'diamond' },
		challenge: { label: 'Aufgabe', plural: 'Aufgaben', tone: 'amethyst', icon: 'totem' }
	} as const;

	let advFilter = $state<'all' | 'done' | 'open'>('all');
	// Vanilla advancements without a title are the invisible tab roots; mods' roots too.
	const visible = (a: { id: string; title?: string }) =>
		!/(^|[:/])root$/.test(a.id) && (!!a.title || !a.id.startsWith('minecraft:'));
	const advancements = $derived(detail?.advancements.filter(visible) ?? []);
	const doneAdvancements = $derived(advancements.filter((a) => a.done));
	const openAdvancements = $derived(advancements.filter((a) => !a.done));
	const shownAdvancements = $derived(
		advFilter === 'done' ? doneAdvancements : advFilter === 'open' ? openAdvancements : [...doneAdvancements, ...openAdvancements]
	);
	const frameCounts = $derived(
		(['task', 'goal', 'challenge'] as const).map((f) => ({
			frame: f,
			count: doneAdvancements.filter((a) => (a.frame ?? 'task') === f).length
		}))
	);
	/** Tab of a vanilla advancement ("Nether"), or the mod it comes from ("Cobblemon"). */
	const advGroup = (id: string) => {
		const [namespace, path = ''] = id.split(':');
		if (namespace !== 'minecraft') return prettyId(namespace);
		const group = path.split('/')[0];
		return ADV_GROUPS[group] ?? prettyId(group);
	};
	const advName = (a: { id: string; title?: string }) => a.title ?? prettyId(a.id.split('/').at(-1) ?? a.id);

	const footerLinks = [
		{ href: '#stats', label: 'Stats' },
		{ href: '#mehr', label: 'Noch mehr Zahlen' },
		{ href: '#lieblinge', label: 'Lieblinge' },
		{ href: '#passiert', label: 'Zuletzt passiert' },
		{ href: '#details', label: 'Alle Statistiken' }
	];

	useFooter(() => ({
		links: player ? footerLinks : [],
		slug: project.slug,
		players: summary?.players,
		updatedAt: summary?.updatedAt
	}));
</script>

<svelte:head>
	<title>{player?.name ?? 'Spieler'} · {project.name} · mrxmrq</title>
	<meta name="description" content="Stats, Lieblinge und Events von {player?.name ?? 'einem Spieler'} auf {project.name}" />
</svelte:head>

<!-- long lists across the full width (in columns), the short ones side by side below -->
{#snippet statBoxes(groups: { title: string; tone: string; rows: StatRow[] }[])}
	{#each groups.filter((g) => g.rows.length > LONG_LIST) as group (group.title)}
		{@render statBox(group.title, group.tone, group.rows, true)}
	{/each}
	<div class="stat-boxes">
		{#each groups.filter((g) => g.rows.length <= LONG_LIST) as group (group.title)}
			{@render statBox(group.title, group.tone, group.rows)}
		{/each}
	</div>
{/snippet}

{#snippet statBox(title: string, tone: string, rows: StatRow[], wide = false)}
	<section class="box stat-box" class:wide aria-label={title}>
		<header data-tone={tone}>
			<h3>{title}</h3>
			<span class="num">{fmtNumber(rows.length)}</span>
		</header>
		<div class="stat-body"><StatList {rows} {tone} {wide} pageSize={wide ? 60 : 30} /></div>
	</section>
{/snippet}

{#if !summary || !player}
	<section class="band hero" data-tone={project.tone}>
		<Sky />
		<HeroBlocks />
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
		<Sky />
		<HeroBlocks />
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
						<li class="sticker" data-tone={m.tone} style:--i={i}>
							#1 {m.board.title}
						</li>
					{/each}
				</ul>
			{/if}
		</div>
	</section>

	<!-- ===== Stats ===== -->
	<section id="stats" class="band teeth" data-band="night" aria-labelledby="stats-h">
		<BandDeco stars seed={5} count={8} />
		<div class="wrap">
			<div class="band-head" use:reveal>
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
		<BandDeco seed={6} count={7} />
			<div class="wrap">
				<div class="band-head" use:reveal>
					<div>
						<h2 id="mehr-h" class="h-band">Noch mehr Zahlen</h2>
						<p class="soft">Alles, was sonst so zusammenkommt</p>
					</div>
				</div>
				{#each extraGroups as group (group.title)}
					<div class="extra-group">
						<p class="eyebrow group-title">{group.title}</p>
						<ul class="extras">
							{#each group.extras as extra, i (extra.id)}
								{@const value = player.extra[extra.id] ?? 0}
								{@const best = bestExtra(extra.id)}
								{@const place = value > 0 ? extraRank(extra.id) : 0}
								<li class="extra" class:zero={!value} data-tone={extra.tone} style:--i={i % 4} use:reveal>
									<span class="extra-icon"><PixelIcon name={extraIcon(extra)} size={16} /></span>
									<span class="extra-label">{extra.label}</span>
									<span class="extra-rank num" data-place={place && place <= 3 ? place : undefined} title="Platz unter allen Spielern">
										{place ? `#${place}` : '–'}
									</span>
									<strong class="num">{fmtExtra(value, extra)}</strong>
									<!-- how close to the best player on the server -->
									<span
										class="meter"
										style:--p={best ? value / best : 0}
										title={best ? `${fmtNumber((value / best) * 100)} % vom Besten (${fmtExtra(best, extra)})` : undefined}
									></span>
								</li>
							{/each}
						</ul>
					</div>
				{/each}
			</div>
		</section>
	{/if}

	<!-- ===== Spielverhalten ===== -->
	{#if behaviour.length}
		<section id="spielverhalten" class="band teeth" data-tone="diamond" aria-labelledby="verhalten-h">
		<BandDeco seed={7} count={6} />
			<div class="wrap">
				<div class="band-head" use:reveal>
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
		<BandDeco seed={8} count={7} />
		<div class="wrap">
			<div class="band-head" use:reveal>
				<div>
					<h2 id="lieblinge-h" class="h-band">Lieblinge</h2>
					<p class="soft">Was {player.name} am meisten abbaut, hinstellt und erledigt</p>
				</div>
			</div>
			{#if detail?.favourites}
				{@const favourites = detail.favourites}
				{#each FAV_GROUPS as group (group.title)}
					<div class="fav-group">
						<p class="eyebrow fav-group-title">{group.title}</p>
						<div class="grid favs">
							{#each group.lists as fav, i (fav.id)}
								<FavList title={fav.title} icon={fav.icon} tone={fav.tone} verb={fav.verb} items={favourites[fav.id] ?? []} {i} />
							{/each}
						</div>
					</div>
				{/each}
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
		<BandDeco stars seed={9} count={8} />
		<div class="wrap">
			<div class="band-head" use:reveal>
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
		<BandDeco seed={10} count={6} />
		<div class="wrap">
			<div class="band-head" use:reveal>
				<div>
					<h2 id="details-h" class="h-band">Alle Statistiken</h2>
					<p class="soft">Jede einzelne Zahl und alle Erfolge von {player.name}</p>
				</div>
				<button class="btn" data-tone="grass" aria-expanded={open} aria-controls="details-body" onclick={() => (open = !open)}>
					{open ? 'Zuklappen' : 'Aufklappen'}
					<span class="toggle" class:open aria-hidden="true"></span>
				</button>
			</div>

			{#if open}
				<div id="details-body" class="details-body">
					{#if !detail}
						<p class="soft">{detailLive?.error ? 'Details konnten nicht geladen werden.' : 'Wird geladen …'}</p>
					{:else}
						<!-- svelte-ignore a11y_interactive_supports_focus -->
						<div class="tabs" role="tablist" aria-label="Kategorien" tabindex="-1" onkeydown={onTabKey}>
							{#each tabs as tab, i (tab.id)}
								{@const selected = currentTab?.id === tab.id}
								<button
									id="tab-{i}"
									role="tab"
									class="tab"
									data-tone={tab.tone}
									aria-selected={selected}
									aria-controls="stat-panel"
									tabindex={selected ? 0 : -1}
									onclick={() => selectTab(tab.id)}
								>
									{tab.label}
									<span class="tab-count">{fmtNumber(tab.count)}</span>
								</button>
							{/each}
						</div>

						<div id="stat-panel" class="panel" role="tabpanel" aria-labelledby="tab-{tabs.findIndex((t) => t.id === currentTab?.id)}">
							{#key currentTab?.id}
								{#if currentTab?.id === 'minecraft:custom'}
									{@render statBoxes(customGroups)}
								{:else if currentTab?.id === 'combat'}
									{@render statBoxes([
										{ title: 'Erledigt', tone: 'amethyst', rows: rowsFor('minecraft:killed') },
										{ title: 'Erledigt von', tone: 'redstone', rows: rowsFor('minecraft:killed_by') }
									])}
								{:else if currentTab?.id === 'advancements'}
									<div class="adv-head">
										<div class="adv-counts">
											{#each frameCounts as { frame, count } (frame)}
												<span class="adv-count" data-tone={FRAME[frame].tone}>
													<PixelIcon name={FRAME[frame].icon} size={16} />
													<strong class="num">{count}</strong>
													{FRAME[frame].plural}
												</span>
											{/each}
										</div>
										<div class="filters" role="group" aria-label="Erfolge filtern">
											{#each [['all', 'Alle'], ['done', `Erledigt (${doneAdvancements.length})`], ['open', `In Arbeit (${openAdvancements.length})`]] as [id, label] (id)}
												<button class="filter" aria-pressed={advFilter === id} onclick={() => (advFilter = id as typeof advFilter)}>{label}</button>
											{/each}
										</div>
									</div>
									<ul class="adv-grid">
										{#each shownAdvancements as adv, i (adv.id)}
											{@const frame = FRAME[adv.frame ?? 'task']}
											<li class="adv" class:open={!adv.done} data-tone={frame.tone} style:--i={Math.min(i, 16)}>
												<span class="adv-icon"><PixelIcon name={frame.icon} size={20} /></span>
												<div class="adv-text">
													<span class="adv-meta">{advGroup(adv.id)} · {adv.done ? frame.label : 'in Arbeit'}</span>
													<strong>{advName(adv)}</strong>
													{#if adv.description}<span class="adv-desc">{adv.description}</span>{/if}
													{#if adv.done && adv.date}<span class="adv-date">{fmtDate(adv.date)}</span>{/if}
												</div>
											</li>
										{:else}
											<li class="adv-none">Hier ist noch nichts.</li>
										{/each}
									</ul>
								{:else if currentTab}
									{@render statBox(currentTab.label, currentTab.tone, rowsFor(currentTab.id), true)}
								{/if}
							{/key}
						</div>
					{/if}
				</div>
			{/if}
		</div>
	</section>
{/if}


<style>
	/* ----- header ----- */
	.hero {
		overflow: hidden;
		isolation: isolate;
		padding-block: clamp(24px, 4vw, 40px) clamp(48px, 7vw, 80px);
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

	/* long names (up to 16 characters) need smaller steps than project titles */
	.name {
		font-size: var(--pix-3);
		line-height: 28px;
		text-shadow: 2px 2px 0 color-mix(in oklab, var(--band-bg) 62%, #000);
	}

	@media (min-width: 480px) {
		.name {
			font-size: var(--pix-4);
			line-height: 1;
			text-shadow: 3px 3px 0 color-mix(in oklab, var(--band-bg) 62%, #000);
		}
	}

	@media (min-width: 760px) {
		.name {
			text-shadow: 4px 4px 0 color-mix(in oklab, var(--band-bg) 62%, #000);
		}
	}

	@media (min-width: 760px) {
		.name {
			font-size: var(--pix-6);
		}
	}

	@media (min-width: 1100px) {
		.name {
			font-size: var(--pix-8);
		}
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

	/* ----- extras: a tinted tile per number, each in its own tone ----- */
	.extra-group + .extra-group {
		margin-top: clamp(24px, 3.5vw, 36px);
	}

	/* group label with a line that runs to the edge (like the favourites) */
	.group-title,
	.fav-group-title {
		display: flex;
		align-items: center;
		gap: 14px;
		margin-bottom: 16px;
	}

	.group-title::after,
	.fav-group-title::after {
		content: '';
		flex: 1;
		height: 4px;
		background: color-mix(in srgb, var(--band-fg) 22%, transparent);
	}

	.extras {
		display: grid;
		grid-template-columns: repeat(auto-fill, minmax(min(250px, 100%), 1fr));
		gap: 12px 14px;
		margin: 0;
		padding: 0;
		list-style: none;
	}

	.extra {
		display: grid;
		grid-template-columns: 36px minmax(0, 1fr) auto;
		align-items: center;
		gap: 8px 12px;
		min-width: 0;
		padding: 12px 14px 14px;
		background: var(--tone-soft);
		color: var(--ink);
		box-shadow: inset 0 var(--px) 0 0 var(--tone), var(--outline);
		margin: var(--px);
		transition: transform var(--fast) var(--ease);
	}

	@media (hover: hover) {
		.extra:hover {
			transform: translateY(-3px);
		}
	}

	/* nothing yet: step back so the real numbers stand out */
	.extra.zero {
		background: color-mix(in srgb, var(--tone-soft) 45%, var(--white));
	}

	.extra.zero .extra-icon,
	.extra.zero strong {
		opacity: 0.55;
	}

	.extra-icon {
		display: grid;
		place-items: center;
		width: 36px;
		height: 36px;
		background: var(--tone);
		color: var(--tone-fg);
		box-shadow: var(--bevel), var(--outline-thin);
		margin: 2px;
	}

	.extra-label {
		font-size: 0.85rem;
		font-weight: 700;
		line-height: 1.25;
	}

	.extra strong {
		grid-column: 1 / -1;
		font-size: var(--pix-3);
		line-height: 28px;
		white-space: nowrap;
	}

	.extra-rank {
		align-self: start;
		padding: 3px 6px;
		background: var(--night);
		color: var(--night-fg);
	}

	/* medals like on the leaderboards */
	.extra-rank[data-place] {
		background: var(--medal);
		color: var(--on-tone);
		box-shadow:
			inset 0 2px 0 rgb(255 255 255 / 0.55),
			inset 0 -2px 0 rgb(0 0 0 / 0.22);
	}

	.extra-rank[data-place='1'] {
		--medal: #ffd83f;
	}

	.extra-rank[data-place='2'] {
		--medal: #e4e8ef;
	}

	.extra-rank[data-place='3'] {
		--medal: #e8a064;
	}

	/* XP-bar style share of the best value on the server */
	.meter {
		grid-column: 1 / -1;
		height: 8px;
		background:
			linear-gradient(90deg, transparent calc(100% - 2px), color-mix(in srgb, var(--ink) 22%, transparent) 0) 0 0 / 10% 100%,
			linear-gradient(var(--tone) 0 0) 0 0 / calc(var(--p) * 100%) 100% no-repeat,
			color-mix(in srgb, var(--ink) 12%, transparent);
		box-shadow: 0 0 0 2px color-mix(in srgb, var(--ink) 30%, transparent);
		margin: 2px;
	}

	@media (max-width: 560px) {
		.extras {
			grid-template-columns: repeat(2, minmax(0, 1fr));
			gap: 8px;
		}

		.extra {
			grid-template-columns: minmax(0, 1fr) auto;
			padding: 10px;
		}

		.extra-icon {
			display: none;
		}

		.extra strong {
			font-size: var(--pix-2);
			line-height: 24px;
			white-space: normal;
		}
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
		font-size: var(--pix-3);
		line-height: 28px;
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
	.fav-group + .fav-group {
		margin-top: clamp(28px, 4vw, 44px);
	}

	.favs {
		--min: 280px;
		gap: 20px 16px;
		align-items: start;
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
	.toggle {
		position: relative;
		width: 14px;
		height: 14px;
	}

	/* pixel plus that turns into a minus */
	.toggle::before,
	.toggle::after {
		content: '';
		position: absolute;
		background: currentColor;
		transition: transform var(--fast) var(--ease);
	}

	.toggle::before {
		inset: 5px 0;
	}

	.toggle::after {
		inset: 0 5px;
	}

	.toggle.open::after {
		transform: scaleY(0);
	}

	.details-body {
		animation: rise var(--slow) var(--ease) both;
	}

	/* one slim strip like the header tabs; scrolls sideways when it does not fit */
	.tabs {
		display: flex;
		gap: 2px;
		width: fit-content;
		max-width: calc(100% - 4px);
		margin: 2px 2px 28px;
		padding: 4px;
		flex-wrap: wrap;
		scrollbar-width: none;
		scroll-padding-inline: 8px;
		background: var(--paper-2);
		color: var(--ink);
		box-shadow: var(--outline-thin);
	}

	.tabs::-webkit-scrollbar {
		display: none;
	}

	/* phones: one row that scrolls sideways instead of a stack of rows */
	@media (max-width: 720px) {
		.tabs {
			flex-wrap: nowrap;
			overflow-x: auto;
		}
	}

	.tab {
		display: inline-flex;
		flex: none;
		align-items: center;
		gap: 8px;
		min-height: 40px;
		padding: 6px 12px;
		border: 0;
		background: none;
		color: inherit;
		font-family: var(--font-display);
		font-size: var(--pix-2);
		line-height: 1;
		white-space: nowrap;
		cursor: pointer;
		transition: background var(--fast) var(--ease);
	}

	@media (hover: hover) {
		.tab:hover {
			background: var(--white);
		}
	}

	.tab:focus-visible {
		outline-offset: -3px;
	}

	/* the open category in its tone, like the active header tab */
	.tab[aria-selected='true'] {
		background: var(--tone);
		color: var(--tone-fg);
		box-shadow: var(--bevel);
	}

	.tab-count {
		font-family: var(--font-body);
		font-size: 0.78rem;
		font-weight: 700;
		opacity: 0.6;
	}

	.stat-boxes {
		display: grid;
		grid-template-columns: repeat(auto-fill, minmax(min(280px, 100%), 1fr));
		gap: 0 20px;
		align-items: start;
	}

	.stat-box {
		padding: 0;
		margin-bottom: 24px;
	}

	.stat-box header {
		display: flex;
		align-items: center;
		justify-content: space-between;
		gap: 12px;
		padding: 10px 16px;
		background: var(--tone);
		color: var(--tone-fg);
		box-shadow: var(--bevel), 0 var(--px) 0 0 var(--line);
		margin-bottom: var(--px);
	}

	.stat-box h3 {
		margin: 0;
		line-height: 24px;
		text-transform: uppercase;
	}

	.stat-box header .num {
		font-family: var(--font-body);
		font-size: 0.85rem;
		font-weight: 700;
		opacity: 0.75;
	}

	.stat-body {
		padding: 10px 16px 16px;
	}

	/* ----- advancements ----- */
	.adv-head {
		display: flex;
		flex-wrap: wrap;
		align-items: center;
		justify-content: space-between;
		gap: 14px 24px;
		margin-bottom: 20px;
	}

	.adv-counts {
		display: flex;
		flex-wrap: wrap;
		gap: 10px;
	}

	.adv-count {
		display: inline-flex;
		align-items: center;
		gap: 8px;
		padding: 8px 12px;
		background: var(--tone);
		color: var(--tone-fg);
		box-shadow: var(--outline);
		margin: var(--px);
		font-weight: 700;
	}

	.filters {
		display: flex;
		flex-wrap: wrap;
		gap: 6px;
	}

	.filter {
		padding: 6px 12px;
		border: 0;
		background: var(--white);
		color: var(--ink);
		box-shadow: var(--outline-thin);
		margin: 2px;
		font-weight: 700;
		cursor: pointer;
		transition: background var(--fast) var(--ease);
	}

	.filter[aria-pressed='true'] {
		background: var(--night);
		color: var(--night-fg);
	}

	.adv-grid {
		display: grid;
		grid-template-columns: repeat(auto-fill, minmax(min(280px, 100%), 1fr));
		gap: 14px 16px;
		margin: 0;
		padding: 0;
		list-style: none;
	}

	.adv {
		display: grid;
		grid-template-columns: 44px minmax(0, 1fr);
		gap: 14px;
		align-items: start;
		padding: 14px;
		background: var(--white);
		color: var(--ink);
		box-shadow: inset 0 4px 0 0 var(--tone), var(--outline-thin);
		margin: 2px;
		padding-top: 16px;
		animation: rise var(--slow) var(--ease) both;
		animation-delay: calc(var(--i) * 30ms);
	}

	.adv-icon {
		display: grid;
		place-items: center;
		width: 44px;
		height: 44px;
		background: var(--tone);
		color: var(--tone-fg);
		box-shadow: var(--outline-thin);
		margin: 2px;
	}

	.adv-text {
		display: grid;
		gap: 3px;
		min-width: 0;
	}

	.adv-meta {
		font-size: 0.8rem;
		font-weight: 700;
		text-transform: uppercase;
		letter-spacing: 0.04em;
		opacity: 0.7;
	}

	.adv strong {
		font-size: 1.05rem;
		line-height: 1.25;
	}

	.adv-desc {
		font-size: 0.88rem;
		line-height: 1.4;
		opacity: 0.8;
	}

	.adv-date {
		margin-top: 4px;
		font-size: 0.8rem;
		font-weight: 600;
		opacity: 0.65;
	}

	/* not finished yet: dashed and pale */
	.adv.open {
		background: color-mix(in srgb, var(--white) 55%, transparent);
		box-shadow: inset 0 0 0 2px color-mix(in srgb, var(--ink) 30%, transparent);
		opacity: 0.85;
	}

	.adv.open .adv-icon {
		background: var(--paper-2);
		color: var(--ink-soft);
	}

	.adv-none {
		font-weight: 600;
	}
</style>
