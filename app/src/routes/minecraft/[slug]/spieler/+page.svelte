<script lang="ts">
	import { texts, tr, withTexts } from '$lib/i18n';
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
	import { categoryLabel, customLabel } from '$lib/minecraft/labels';
	import { Live } from '$lib/minecraft/live.svelte';
	import PixelIcon, { EXTRA_ICONS, METRIC_ICONS } from '$lib/minecraft/PixelIcon.svelte';
	import PlayerHead from '$lib/minecraft/PlayerHead.svelte';
	import { reveal } from '$lib/minecraft/reveal';
	import StatTable, { type Column, type TableRow } from '$lib/minecraft/StatTable.svelte';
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

	// ----- Noch mehr Zahlen -----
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
			list.push({ label: tr('Besuche', 'Visits'), text: fmtNumber(play.sessions), tone: 'grass', icon: 'arrow', hint: tr('laut Server-Logs', 'from the server logs') });
			list.push({ label: tr('Ø pro Besuch', 'Ø per visit'), text: fmtDuration((playedMinutes * 60) / play.sessions), tone: 'sky', icon: 'clock' });
			list.push({ label: tr('Längste Session', 'Longest session'), text: fmtDuration(play.longest * 60), tone: 'gold', icon: 'clock', hint: tr('am Stück', 'in one go') });
		}
		if (bestHour >= 0 && playedMinutes > 0) {
			list.push({ label: tr('Lieblingszeit', 'Favourite time'), text: tr(`${bestHour}–${(bestHour + 1) % 24} Uhr`, `${bestHour}:00–${(bestHour + 1) % 24}:00`), tone: 'amethyst', icon: 'star' });
		}
		if (totalPlaytime > 0 && players.length > 1) {
			list.push({
				label: tr('Anteil Spielzeit', 'Share of play time'),
				text: `${fmtNumber((hours / totalPlaytime) * 100)} %`,
				tone: 'pink',
				icon: 'clock',
				hint: tr('vom ganzen Server', 'of the whole server')
			});
		}
		if (hours >= 1) {
			list.push({
				label: tr('Stirbt alle', 'Dies every'),
				text: v('deaths') ? fmtDuration((hours * 3600) / v('deaths')) : tr('nie', 'never'),
				tone: 'redstone',
				icon: 'skull',
				hint: v('deaths') ? tr('Spielzeit pro Tod', 'play time per death') : tr('noch kein Tod', 'no death yet')
			});
			list.push({ label: tr('Blöcke pro Stunde', 'Blocks per hour'), text: fmtNumber(v('blocks') / hours), tone: 'lava', icon: 'pickaxe' });
			list.push({
				label: tr('Reisetempo', 'Travel speed'),
				text: `${fmtNumber(v('distance') / hours, 1)} km/h`,
				tone: 'diamond',
				icon: 'boot',
				hint: tr('Strecke pro Spielstunde', 'distance per hour played')
			});
		}
		if (v('deaths') > 0 && v('mobkills') > 0) {
			list.push({ label: tr('Mobs pro Tod', 'Mobs per death'), text: fmtNumber(v('mobkills') / v('deaths'), v('mobkills') / v('deaths') < 100 ? 1 : 0), tone: 'grass', icon: 'sword' });
		}
		return list;
	});

	// ----- Lieblinge -----
	type Fav = { id: FavouriteList; title: string; icon: string; tone: string; verb: string };
	// two clearly separated rows: what the player builds with, and what they fight
	const fav = (id: FavouriteList, icon: string, tone: string, title: [string, string], verb: [string, string]): Fav =>
		withTexts({ id, icon, tone }, { title, verb });
	const FAV_GROUPS: { title: string; lists: Fav[] }[] = [
		withTexts(
			{
				lists: [
					fav('mined', 'pickaxe', 'gold', ['Meist abgebaut', 'Most mined'], ['abgebaut', 'mined']),
					fav('placed', 'star', 'grass', ['Meist gesetzt', 'Most placed'], ['gesetzt', 'placed']),
					fav('crafted', 'arrow', 'sky', ['Meist hergestellt', 'Most crafted'], ['hergestellt', 'crafted'])
				]
			},
			{ title: ['Blöcke & Items', 'Blocks & items'] }
		),
		withTexts(
			{
				lists: [
					fav('killed', 'sword', 'redstone', ['Meist erledigt', 'Most taken out'], ['erledigt', 'taken out']),
					fav('animals', 'heart', 'pink', ['Tiere', 'Animals'], ['erledigt', 'taken out']),
					fav('killedBy', 'skull', 'amethyst', ['Erzfeinde', 'Nemeses'], ['passiert', 'happened'])
				]
			},
			{ title: ['Kreaturen', 'Creatures'] }
		)
	];

	// ----- Alle Statistiken: built like Minecraft's own statistics screen -----
	interface Tab {
		id: 'general' | 'items' | 'mobs' | 'advancements';
		label: string;
		/** label on phones, where four tabs share two rows */
		short?: string;
		icon: string;
		tone: string;
		count: number;
	}

	/** categories about blocks and items: the columns of one table */
	const column = (id: string, tone: string, label: [string, string]): Column => withTexts({ id, tone }, { label });
	const ITEM_COLUMNS: Column[] = [
		column('minecraft:mined', 'gold', ['Abgebaut', 'Mined']),
		column('minecraft:crafted', 'lava', ['Hergestellt', 'Crafted']),
		column('minecraft:used', 'sky', ['Benutzt', 'Used']),
		column('minecraft:broken', 'dirt', ['Verbraucht', 'Broken']),
		column('minecraft:picked_up', 'diamond', ['Aufgesammelt', 'Picked up']),
		column('minecraft:dropped', 'pink', ['Fallen gelassen', 'Dropped'])
	];
	const MOB_COLUMNS: Column[] = [
		column('minecraft:killed', 'amethyst', ['Erledigt', 'Taken out']),
		column('minecraft:killed_by', 'redstone', ['Erledigt von', 'Taken out by'])
	];
	const KNOWN = new Set(['minecraft:custom', ...ITEM_COLUMNS.map((c) => c.id), ...MOB_COLUMNS.map((c) => c.id)]);

	let open = $state(false);

	/** One row per block, item or mob over the categories the player has stats in. */
	function table(cols: Column[]): { columns: Column[]; rows: TableRow[] } {
		const stats = detail?.stats ?? {};
		const columns = cols.filter((c) => Object.keys(stats[c.id] ?? {}).length);
		const keys = new Set(columns.flatMap((c) => Object.keys(stats[c.id] ?? {})));
		const rows = [...keys].map((key) => ({
			key,
			label: columns.map((c) => detail?.names?.[c.id]?.[key]).find(Boolean) ?? prettyId(key),
			values: Object.fromEntries(columns.map((c) => [c.id, stats[c.id]?.[key] ?? 0]))
		}));
		return { columns, rows };
	}

	// categories of mods or newer versions become extra columns of the item table
	const items = $derived(
		table([
			...ITEM_COLUMNS,
			...Object.keys(detail?.stats ?? {})
				.filter((c) => !KNOWN.has(c))
				.map((c) => ({ id: c, label: categoryLabel(c), tone: 'grass' }))
		])
	);
	const mobs = $derived(table(MOB_COLUMNS));

	const tabs = $derived.by<Tab[]>(() => {
		if (!detail) return [];
		const list: Tab[] = [
			{ id: 'general', label: tr('Allgemein', 'General'), icon: 'star', tone: 'grass', count: Object.keys(detail.stats['minecraft:custom'] ?? {}).length },
			{ id: 'items', label: tr('Blöcke & Items', 'Blocks & items'), short: 'Items', icon: 'cube', tone: 'gold', count: items.rows.length },
			{ id: 'mobs', label: tr('Kreaturen', 'Creatures'), icon: 'sword', tone: 'redstone', count: mobs.rows.length },
			{ id: 'advancements', label: tr('Erfolge', 'Advancements'), icon: 'totem', tone: 'amethyst', count: doneAdvancements.length }
		];
		return list.filter((t) => t.count || t.id === 'general');
	});

	let activeTab = $state<Tab['id']>('general');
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

	function selectTab(id: Tab['id'], focus = false) {
		activeTab = id;
		const el = document.getElementById(`tab-${tabs.findIndex((t) => t.id === id)}`);
		if (focus) el?.focus();
		// keep the chosen tab visible in the scrolling strip; only the strip moves, never the page
		const strip = el?.parentElement;
		if (el && strip) {
			const tab = el.getBoundingClientRect();
			const box = strip.getBoundingClientRect();
			if (tab.left < box.left || tab.right > box.right) {
				strip.scrollBy({ left: tab.left - box.left - (box.width - tab.width) / 2, behavior: 'smooth' });
			}
		}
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
		withTexts({ kind: 'count' as const, tone: 'grass', icon: 'star' }, { title: ['Aktionen', 'Actions'] }),
		withTexts({ kind: 'distance' as const, tone: 'sky', icon: 'boot' }, { title: ['Strecken', 'Distances'] }),
		withTexts({ kind: 'time' as const, tone: 'gold', icon: 'clock' }, { title: ['Zeiten', 'Times'] }),
		withTexts({ kind: 'damage' as const, tone: 'redstone', icon: 'heart' }, { title: ['Schaden', 'Damage'] })
	];

	const customGroups = $derived(
		CUSTOM_GROUPS.map((g) => ({
			...g,
			rows: rowsFor('minecraft:custom')
				.filter((r) => customKind(r.key) === g.kind)
				.sort((a, b) => b.value - a.value)
		})).filter((g) => g.rows.length)
	);

	// Allgemein: the longest group on the left, the others stacked on the right
	const generalColumns = $derived.by(() => {
		if (customGroups.length < 2) return [customGroups];
		const longest = customGroups.reduce((a, b) => (b.rows.length > a.rows.length ? b : a));
		return [[longest], customGroups.filter((g) => g !== longest)];
	});

	// ----- Erfolge -----
	const ADV_GROUPS: Record<string, string> = texts({
		story: ['Minecraft', 'Minecraft'],
		nether: ['Nether', 'Nether'],
		end: ['Das Ende', 'The End'],
		adventure: ['Abenteuer', 'Adventure'],
		husbandry: ['Landwirtschaft', 'Husbandry']
	});
	const FRAME = {
		task: withTexts({ tone: 'grass', icon: 'star' }, { label: ['Fortschritt', 'Advancement'], plural: ['Fortschritte', 'advancements'] }),
		goal: withTexts({ tone: 'sky', icon: 'diamond' }, { label: ['Ziel', 'Goal'], plural: ['Ziele', 'goals'] }),
		challenge: withTexts({ tone: 'amethyst', icon: 'totem' }, { label: ['Aufgabe', 'Challenge'], plural: ['Aufgaben', 'challenges'] })
	};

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

	const footerLinks = $derived([
		{ href: '#stats', label: 'Stats' },
		{ href: '#mehr', label: tr('Noch mehr Zahlen', 'More numbers') },
		{ href: '#lieblinge', label: tr('Lieblinge', 'Favourites') },
		{ href: '#passiert', label: tr('Zuletzt passiert', 'Recently') },
		{ href: '#details', label: tr('Alle Statistiken', 'All statistics') }
	]);

	useFooter(() => ({
		links: player ? footerLinks : [],
		slug: project.slug,
		players: summary?.players,
		updatedAt: summary?.updatedAt
	}));
</script>

<svelte:head>
	<title>{player?.name ?? tr('Spieler', 'Player')} · {project.name} · mrxmrq</title>
	<meta name="description" content={tr(
			`Stats, Lieblinge und Events von ${player?.name ?? 'einem Spieler'} auf ${project.name}`,
			`Stats, favourites and events of ${player?.name ?? 'a player'} on ${project.name}`
		)} />
</svelte:head>

{#snippet statCard(group: { title: string; tone: string; icon: string; rows: StatRow[] })}
	<section class="box stat-card" aria-label={group.title}>
		<header>
			<span class="card-icon" data-tone={group.tone}><PixelIcon name={group.icon} size={24} /></span>
			<h3>{group.title}</h3>
			<span class="card-count">{group.rows.length}</span>
		</header>
		<ul>
			{#each group.rows as row (row.key)}
				<li><span class="row-label">{row.label}</span><span class="num">{row.display}</span></li>
			{/each}
		</ul>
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
						<p class="eyebrow">{tr('Spieler', 'Player')} · {project.name}</p>
						<h1 class="h-hero">{tr('Nicht gefunden', 'Not found')}</h1>
						<p class="lead">
							{#if !summary}
								{tr(`Für ${project.name} gibt es gerade keine Daten.`, `There’s no data for ${project.name} right now.`)}
							{:else if wantedName || wantedUuid}
								{tr(`„${wantedName ?? wantedUuid}“ hat auf ${project.name} noch keine Stats.`, `“${wantedName ?? wantedUuid}” has no stats on ${project.name} yet.`)}
							{:else}
								{tr('Kein Spieler angegeben.', 'No player given.')}
							{/if}
						</p>
						<a class="btn" data-tone="gold" href={projectHref(project.slug)}>{tr('Zur Übersicht', 'To the overview')}</a>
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
					<p class="eyebrow">{tr('Spieler', 'Player')} · {project.name}</p>
					<h1 class="h-hero name">{player.name}</h1>
					<ul class="facts">
						<li class="status" class:on={isOnline}>
							<span class="dot"></span>
							{#if project.archived}
								{tr('Projekt archiviert', 'Project archived')}
							{:else if isOnline}
								Online{player.lastJoin ? tr(` seit ${fmtClock(player.lastJoin)} Uhr`, ` since ${fmtClock(player.lastJoin)}`) : ''}
							{:else}
								Offline · {tr('zuletzt aktiv', 'last active')} {timeAgo(player.lastSeen)}
							{/if}
						</li>
						{#if player.firstSeen}<li>{tr('Dabei seit', 'Playing since')} {fmtDay(player.firstSeen)}</li>{/if}
						<li>{fmtNumber(player.values.playtime ?? 0, 1)} {tr('Std gespielt', 'h played')}</li>
					</ul>
				</div>
			</div>
			{#if crowns.length}
				<ul class="crowns" aria-label={tr('Bestenlisten auf Platz 1', 'Leaderboards at number 1')}>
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
					<p class="soft">{tr(`Mit Platz unter allen ${players.length} Spielern`, `With rank among all ${players.length} players`)}</p>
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
						hint={(player.values[metric.id] ?? 0) > 0
							? tr(`Platz ${rank(metric.id)} von ${players.length}`, `#${rank(metric.id)} of ${players.length}`)
							: tr('noch nichts', 'nothing yet')}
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
						<h2 id="mehr-h" class="h-band">{tr('Noch mehr Zahlen', 'More numbers')}</h2>
						<p class="soft">{tr('Alles, was sonst so zusammenkommt', 'Everything else that adds up')}</p>
					</div>
				</div>
				<!-- same tiles as the stats and the play behaviour -->
				<div class="grid tiles">
					{#each summary.extras as extra, i (extra.id)}
						{@const value = player.extra[extra.id] ?? 0}
						<StatTile
							size="medium"
							label={extra.label}
							icon={extraIcon(extra)}
							tone={extra.tone}
							{value}
							format={(n) => fmtExtra(n, extra)}
							hint={value > 0 ? tr(`Platz ${extraRank(extra.id)} von ${players.length}`, `#${extraRank(extra.id)} of ${players.length}`) : tr('noch nichts', 'nothing yet')}
							{i}
						/>
					{/each}
				</div>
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
						<h2 id="verhalten-h" class="h-band">{tr('Spielverhalten', 'How they play')}</h2>
						<p class="soft">{tr(`Wann und wie ${player.name} spielt`, `When and how ${player.name} plays`)}</p>
					</div>
				</div>
				<div class="behaviour">
					{#if play && playedMinutes > 0}
						<div class="box chart-box" data-tone="diamond" use:reveal>
							<h3>{tr(`Wann spielt ${player.name}?`, `When does ${player.name} play?`)}</h3>
							<p class="soft">{tr('Spielzeit nach Uhrzeit, aus den Server-Logs', 'Play time by hour of day, from the server logs')}</p>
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
					<h2 id="lieblinge-h" class="h-band">{tr('Lieblinge', 'Favourites')}</h2>
					<p class="soft">{tr(`Was ${player.name} am meisten abbaut, hinstellt und erledigt`, `What ${player.name} mines, places and takes out the most`)}</p>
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
				<p class="soft">{tr('Die Lieblinge konnten nicht geladen werden.', 'The favourites couldn’t be loaded.')}</p>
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
					<h2 id="passiert-h" class="h-band">{tr('Zuletzt passiert', 'Recently')}</h2>
					<p class="soft">{tr(`Tode, Kills und Erfolge von ${player.name}`, `Deaths, kills and achievements of ${player.name}`)}</p>
				</div>
			</div>
			{#if detail}
				<EventFeed slug={project.slug} events={detail.events ?? []} empty={tr(`Bei ${player.name} ist noch nichts passiert.`, `Nothing has happened for ${player.name} yet.`)} />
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
					<h2 id="details-h" class="h-band">{tr('Alle Statistiken', 'All statistics')}</h2>
					<p class="soft">{tr(`Jede einzelne Zahl und alle Erfolge von ${player.name}`, `Every single number and all advancements of ${player.name}`)}</p>
				</div>
				<button class="btn" data-tone="grass" aria-expanded={open} aria-controls="details-body" onclick={() => (open = !open)}>
					{open ? tr('Zuklappen', 'Collapse') : tr('Aufklappen', 'Expand')}
					<span class="toggle" class:open aria-hidden="true"></span>
				</button>
			</div>

			{#if open}
				<div id="details-body" class="details-body">
					{#if !detail}
						<p class="soft">{detailLive?.error ? tr('Details konnten nicht geladen werden.', 'The details couldn’t be loaded.') : tr('Wird geladen …', 'Loading …')}</p>
					{:else}
						<!-- svelte-ignore a11y_interactive_supports_focus -->
						<div class="tabs" role="tablist" aria-label={tr('Kategorien', 'Categories')} tabindex="-1" onkeydown={onTabKey}>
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
									<PixelIcon name={tab.icon} size={16} />
									{#if tab.short}
										<span class="tab-full">{tab.label}</span><span class="tab-short" aria-hidden="true">{tab.short}</span>
									{:else}
										{tab.label}
									{/if}
									<span class="tab-count">{fmtNumber(tab.count)}</span>
								</button>
							{/each}
						</div>

						<div id="stat-panel" class="panel" role="tabpanel" aria-labelledby="tab-{tabs.findIndex((t) => t.id === currentTab?.id)}">
							{#key currentTab?.id}
								{#if currentTab?.id === 'general'}
									<div class="general">
										{#each generalColumns as column, c (c)}
											<div class="general-col">
												{#each column as group (group.kind)}{@render statCard(group)}{/each}
											</div>
										{/each}
									</div>
								{:else if currentTab?.id === 'items'}
									<StatTable columns={items.columns} rows={items.rows} name={tr('Block / Item', 'Block / item')} noun={tr('Blöcke & Items', 'blocks & items')} />
								{:else if currentTab?.id === 'mobs'}
									<StatTable columns={mobs.columns} rows={mobs.rows} name={tr('Kreatur', 'Creature')} noun={tr('Kreaturen', 'creatures')} />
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
										<div class="filters" role="group" aria-label={tr('Erfolge filtern', 'Filter advancements')}>
											{#each [
												['all', tr('Alle', 'All')],
												['done', tr(`Erledigt (${doneAdvancements.length})`, `Done (${doneAdvancements.length})`)],
												['open', tr(`In Arbeit (${openAdvancements.length})`, `In progress (${openAdvancements.length})`)]
											] as [id, label] (id)}
												<button class="filter" aria-pressed={advFilter === id} onclick={() => (advFilter = id as typeof advFilter)}>{label}</button>
											{/each}
										</div>
									</div>
									<ul class="adv-grid">
										{#each shownAdvancements as adv, i (adv.id)}
											{@const frame = FRAME[adv.frame ?? 'task']}
											<li class="adv" class:open={!adv.done} data-tone={frame.tone} style:--i={Math.min(i, 16)}>
												<span class="adv-icon"><PixelIcon name={frame.icon} size={24} /></span>
												<div class="adv-text">
													<span class="adv-meta">{advGroup(adv.id)} · {adv.done ? frame.label : tr('in Arbeit', 'in progress')}</span>
													<strong>{advName(adv)}</strong>
													{#if adv.description}<span class="adv-desc">{adv.description}</span>{/if}
													{#if adv.done && adv.date}<span class="adv-date">{fmtDate(adv.date)}</span>{/if}
												</div>
											</li>
										{:else}
											<li class="adv-none">{tr('Hier ist noch nichts.', 'Nothing here yet.')}</li>
										{/each}
									</ul>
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
		/* steps of whole pixels per face pixel (8 × 11, 8 × 14), never in between */
		width: 88px;
		height: auto;
		margin: 0;
		image-rendering: pixelated;
		box-shadow: none;
	}

	@media (min-width: 700px) {
		.head-box :global(.head),
		.head-box img {
			width: 112px;
		}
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
	/* group label with a line that runs to the edge */
	.fav-group-title {
		display: flex;
		align-items: center;
		gap: 14px;
		margin-bottom: 16px;
	}

	.fav-group-title::after {
		content: '';
		flex: 1;
		height: 4px;
		background: color-mix(in srgb, var(--band-fg) 22%, transparent);
	}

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

	/* phones: the four tabs as a 2 × 2 grid */
	@media (max-width: 720px) {
		.tabs {
			display: grid;
			grid-template-columns: repeat(2, minmax(0, 1fr));
			width: auto;
		}

		.tab {
			flex: auto;
			padding-inline: 10px;
		}

		.tab-full {
			position: absolute;
			width: 1px;
			height: 1px;
			overflow: hidden;
			clip: rect(0 0 0 0);
			white-space: nowrap;
		}

		.tab .tab-short {
			display: inline;
		}
	}

	.tab-short {
		display: none;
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

	/* Allgemein: cards like the favourites, never split across columns */
	.general {
		display: grid;
		grid-template-columns: repeat(2, minmax(0, 1fr));
		gap: 0 24px;
		align-items: start;
	}

	@media (max-width: 860px) {
		.general {
			grid-template-columns: minmax(0, 1fr);
		}
	}

	.general-col {
		display: grid;
		gap: 20px;
		margin-bottom: 20px;
	}

	.stat-card {
		padding: 16px;
	}

	.stat-card header {
		display: flex;
		align-items: center;
		gap: 12px;
		margin-bottom: 8px;
	}

	.card-icon {
		display: grid;
		place-items: center;
		flex: none;
		width: 40px;
		height: 40px;
		background: var(--night);
		color: var(--tone);
	}

	.stat-card h3 {
		margin: 0;
		text-transform: uppercase;
	}

	.card-count {
		margin-left: auto;
		padding: 2px 8px;
		background: var(--paper-2);
		color: var(--ink-soft);
		font-size: 0.78rem;
		font-weight: 800;
	}

	.stat-card ul {
		margin: 0;
		padding: 0;
		list-style: none;
	}

	.stat-card li {
		display: flex;
		align-items: center;
		justify-content: space-between;
		gap: 16px;
		min-height: 40px;
		padding: 6px 4px;
		border-top: 2px solid color-mix(in srgb, var(--ink) 10%, transparent);
		transition: background var(--fast) var(--ease);
	}

	.stat-card li:first-child {
		border-top: 0;
	}

	.stat-card li:hover {
		background: color-mix(in srgb, var(--tone, var(--gold)) 12%, transparent);
	}

	.row-label {
		min-width: 0;
		font-weight: 650;
		line-height: 1.25;
	}

	.stat-card .num {
		white-space: nowrap;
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
