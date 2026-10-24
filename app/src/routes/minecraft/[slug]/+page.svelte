<script lang="ts">
	import { useFooter } from '$lib/footer.svelte';
	import BandDeco from '$lib/minecraft/BandDeco.svelte';
	import { resolve } from '$app/paths';
	import { loadEvents, loadProjects, loadSummary, playerHref } from '$lib/minecraft/api';
	import BoardCard from '$lib/minecraft/BoardCard.svelte';
	import DownloadButton from '$lib/minecraft/DownloadButton.svelte';
	import EventFeed from '$lib/minecraft/EventFeed.svelte';
	import { fmtDate, fmtMetric, fmtNumber, timeAgo } from '$lib/minecraft/format';
	import FunFact from '$lib/minecraft/FunFact.svelte';
	import { Live } from '$lib/minecraft/live.svelte';
	import McHero from '$lib/minecraft/McHero.svelte';
	import { METRIC_ICONS } from '$lib/minecraft/PixelIcon.svelte';
	import PlayerHead from '$lib/minecraft/PlayerHead.svelte';
	import { getGroup } from '$lib/minecraft/registry';
	import { reveal } from '$lib/minecraft/reveal';
	import StatTile from '$lib/minecraft/StatTile.svelte';
	import type { MetricDef } from '$lib/minecraft/types';

	let { data } = $props();
	const project = $derived(data.project);

	const live = $derived(new Live(() => loadSummary(project.slug)));
	$effect(() => live.start());
	const summary = $derived(live.data);

	const feed = $derived(new Live(() => loadEvents(project.slug)));
	$effect(() => feed.start());

	// Download info lives in the project index
	const index = new Live(loadProjects);
	$effect(() => index.start());
	const download = $derived(index.data?.find((p) => p.slug === project.slug)?.download);

	const metricById = $derived(new Map((summary?.metrics ?? []).map((m) => [m.id, m])));
	const pick = (ids: string[] = []) => ids.map((id) => metricById.get(id)).filter((m): m is MetricDef => !!m);
	const boards = $derived(pick(summary?.boards));
	const highlights = $derived(pick(summary?.highlights));

	// keeps "aktualisiert vor …" current between refreshes
	let now = $state(Date.now());
	$effect(() => {
		const id = setInterval(() => (now = Date.now()), 30_000);
		return () => clearInterval(id);
	});

	const status = $derived.by(() => {
		if (!summary) return live.loading ? { state: 'loading', text: 'Zahlen werden geladen …' } : { state: 'error', text: 'Keine Daten verfügbar' };
		if (project.archived) return { state: 'archived', text: `Archiviert · Stand ${fmtDate(summary.updatedAt)}` };
		const ago = timeAgo(summary.updatedAt, now);
		return summary.server.reachable
			? { state: 'online', text: `Server online · aktualisiert ${ago}` }
			: { state: 'offline', text: `Server offline · letzter Stand ${ago}` };
	});

	const online = $derived(summary?.server.online ?? []);
	const group = $derived(getGroup(project.group));

	const footerLinks = $derived([
		{ href: '#wusstest-du', label: 'Wusstest du?' },
		...(project.archived ? [] : [{ href: '#online', label: 'Gerade online' }]),
		{ href: '#events', label: 'Letzte Events' },
		{ href: '#bestenlisten', label: 'Bestenlisten' }
	]);

	/** Highlight label like on craftattack.one: "Stunden gespielt" instead of "Spielzeit (h)". */
	const highlightLabel = (m: MetricDef) => (m.id === 'playtime' ? 'Stunden gespielt' : m.label);
	const highlightFormat = (m: MetricDef) => (n: number) =>
		m.id === 'playtime' ? fmtNumber(n) : fmtMetric(n, { ...m, decimals: n < 100 ? m.decimals : 0 });

	// footer: page links only once the sections exist, and the project's players
	useFooter(() => ({
		links: summary ? footerLinks : [],
		slug: project.slug,
		players: summary?.players,
		updatedAt: summary?.updatedAt
	}));
</script>

<svelte:head>
	<title>{project.name} · Minecraft · mrxmrq</title>
	<meta name="description" content="Live-Stats, Bestenlisten und Events von {project.name}" />
</svelte:head>

<McHero
	tone={project.tone}
	eyebrow="{project.archived ? 'Aus dem Archiv' : 'Live vom Server'} · {group?.name ?? project.short}"
	title={project.name}
	lead="{project.description}. {project.archived
		? 'Wer hat am meisten gezockt, wer ist am häufigsten gestorben und wer saß auf den Diamanten?'
		: 'Wer ist drauf, wer zockt am meisten, wer stirbt am häufigsten und wer sitzt auf den Diamanten?'}"
>
	<p class="status" data-state={status.state}>
		<span class="dot"></span>
		{status.text}
	</p>
	<div class="actions">
		<a class="btn" href={resolve('/minecraft/')}>← Alle Projekte</a>
		{#if download}<DownloadButton {download} />{/if}
	</div>
	{#if download?.note}<p class="note soft">{download.note}</p>{/if}
</McHero>

{#if !summary}
	<section class="band teeth" data-band="night">
		<div class="wrap">
			{#if live.loading}
				<div class="figs" aria-busy="true">
					{#each { length: 4 }, i (i)}<span class="skeleton fig-sk"></span>{/each}
				</div>
			{:else}
				<div class="box flat empty-box">
					<h2>Keine Daten verfügbar.</h2>
					<p>Der Stats-Exporter hat für dieses Projekt noch nichts geliefert. Schau gleich nochmal rein.</p>
				</div>
			{/if}
		</div>
	</section>
{:else}
	<section class="band teeth" data-band="night" aria-labelledby="blick">
		<BandDeco theme="night" stars seed={1} count={4} />
		<div class="wrap">
			<h2 id="blick" class="visually-hidden">Auf einen Blick</h2>
			<div class="figs">
				{#if !project.archived}
					<StatTile
						label="Online"
						icon="arrow"
						tone={summary.server.reachable ? 'grass' : 'redstone'}
						value={summary.server.reachable ? summary.server.count : undefined}
						text={summary.server.reachable ? undefined : 'offline'}
						format={fmtNumber}
						hint={summary.server.reachable ? `von ${summary.server.max} Plätzen` : 'gerade nicht erreichbar'}
					/>
				{/if}
				<StatTile label="Spieler" icon="star" tone="amethyst" value={summary.totals.players} format={fmtNumber} hint="waren schon dabei" />
				{#each highlights as metric (metric.id)}
					<StatTile
						label={highlightLabel(metric)}
						icon={METRIC_ICONS[metric.id]}
						tone={metric.tone === 'ender' ? 'redstone' : metric.tone}
						value={summary.totals[metric.id] ?? 0}
						format={highlightFormat(metric)}
						hint="alle zusammen"
					/>
				{/each}
			</div>
		</div>
	</section>

	<section id="wusstest-du" class="band teeth tight" data-tone="gold" aria-label="Wusstest du?">
		<div class="wrap" use:reveal>
			<FunFact slug={project.slug} {summary} />
		</div>
	</section>

	{#if !project.archived}
		<section id="online" class="band teeth tight" data-tone="emerald" aria-labelledby="online-h">
		<BandDeco theme="emerald" seed={2} count={3} />
			<div class="wrap">
				<h2 id="online-h" class="h-band online-h">
					<span class="dot" class:off={!summary.server.reachable}></span>
					Gerade online
					{#if online.length}<span class="count">({online.length})</span>{/if}
				</h2>
				{#if online.length}
					<ul class="chips">
						{#each online as player, i (player.uuid)}
							<li style:--i={i}>
								<a class="chip-in" href={playerHref(project.slug, player.name)} title="Spielerseite von {player.name}">
									<PlayerHead uuid={player.uuid} name="" size={32} />
									<span>{player.name}</span>
								</a>
							</li>
						{/each}
					</ul>
					{#if summary.server.count > online.length}
						<p class="more-online">… und {summary.server.count - online.length} weitere</p>
					{/if}
				{:else}
					<p class="empty-online">
						{summary.server.reachable
							? 'Gerade ist keiner drauf. Alle am Schlafen?'
							: 'Der Server ist offline, also ist auch keiner drauf.'}
					</p>
				{/if}
			</div>
		</section>
	{/if}

	<section id="events" class="band teeth tight" data-tone="ender" aria-labelledby="events-h">
		<BandDeco theme="ender" stars seed={3} count={5} />
		<div class="wrap">
			<div class="band-head">
				<div>
					<h2 id="events-h" class="h-band">Letzte Events</h2>
					<p class="soft">Tode, Erfolge und neue Gesichter auf dem Server</p>
				</div>
			</div>
			{#if feed.data}
				<EventFeed slug={project.slug} events={feed.data.events} />
			{:else if feed.loading}
				<div class="feed-sk" aria-busy="true">
					{#each { length: 4 }, i (i)}<span class="skeleton"></span>{/each}
				</div>
			{:else}
				<p class="empty-online">Die Events konnten gerade nicht geladen werden.</p>
			{/if}
		</div>
	</section>

	{#if boards.length}
		<section id="bestenlisten" class="band teeth" aria-labelledby="boards-h">
		<BandDeco seed={4} count={6} />
			<div class="wrap">
				<div class="band-head">
					<div>
						<h2 id="boards-h" class="h-band">Bestenlisten</h2>
						<p class="soft">Top 10 · Name anklicken für die ganze Spielerseite</p>
					</div>
				</div>
				<div class="grid boards">
					{#each boards as metric, i (metric.id)}
						<BoardCard slug={project.slug} {metric} players={summary.players} {i} />
					{/each}
				</div>
			</div>
		</section>
	{/if}
{/if}


<style>
	.status {
		display: flex;
		align-items: center;
		gap: 10px;
		margin: 26px 0 0;
		font-family: var(--font-display);
		font-size: var(--pix-2);
		line-height: 24px;
	}

	.dot {
		flex: none;
		width: 12px;
		height: 12px;
		background: var(--dot, var(--grass));
		box-shadow: 0 0 0 3px var(--night);
	}

	.status[data-state='online'] .dot {
		--dot: #fff;
		animation: blink 1.4s steps(2, jump-none) infinite;
	}

	.status[data-state='offline'] .dot,
	.status[data-state='error'] .dot {
		--dot: var(--redstone);
	}

	.status[data-state='loading'] .dot {
		--dot: var(--gold);
		animation: blink 0.8s steps(2, jump-none) infinite;
	}

	.status[data-state='archived'] .dot {
		--dot: var(--paper-2);
	}

	.actions {
		display: flex;
		flex-wrap: wrap;
		align-items: center;
		gap: 4px 10px;
		margin-top: 18px;
	}

	.note {
		margin: 6px 0 0;
		font-size: 0.9rem;
	}

	.figs {
		display: grid;
		grid-template-columns: repeat(2, minmax(0, 1fr));
		gap: 12px 16px;
	}

	@media (min-width: 860px) {
		.figs {
			grid-template-columns: repeat(4, minmax(0, 1fr));
			gap: 16px 24px;
		}
	}

	.fig-sk {
		height: 150px;
		opacity: 0.2;
	}

	.empty-box h2 {
		margin-bottom: 8px;
	}

	.empty-box p {
		margin: 0;
	}

	/* ----- online ----- */
	.online-h {
		display: flex;
		align-items: center;
		gap: 16px;
		margin-bottom: 22px;
	}

	.online-h .dot {
		--dot: #fff;
		width: 16px;
		height: 16px;
		animation: blink 1.4s steps(2, jump-none) infinite;
	}

	.online-h .dot.off {
		--dot: var(--redstone);
		animation: none;
	}

	.count {
		opacity: 0.7;
	}

	.chips {
		display: flex;
		flex-wrap: wrap;
		gap: 10px 12px;
		margin: 0;
		padding: 0;
		list-style: none;
	}

	.chips li {
		animation: pop 420ms var(--ease) both;
		animation-delay: calc(var(--i) * 50ms);
	}

	.chip-in {
		display: flex;
		align-items: center;
		gap: 10px;
		min-height: 44px;
		padding: 6px 14px 6px 6px;
		background: var(--white);
		color: var(--ink);
		box-shadow: var(--outline);
		margin: var(--px);
		font-weight: 700;
		text-decoration: none;
		transition:
			background var(--fast) var(--ease),
			transform var(--fast) var(--ease);
	}

	.chip-in :global(.head) {
		margin: 0;
	}

	@media (hover: hover) {
		.chip-in:hover {
			background: var(--gold);
			color: var(--on-tone);
			transform: translateY(-3px);
		}
	}

	.empty-online,
	.more-online {
		margin: 0;
		font-size: 1.1rem;
		font-weight: 650;
	}

	.more-online {
		margin-top: 12px;
	}

	.feed-sk {
		display: grid;
		gap: 12px 20px;
	}

	@media (min-width: 760px) {
		.feed-sk {
			grid-template-columns: repeat(2, 1fr);
		}
	}

	.feed-sk .skeleton {
		height: 60px;
		opacity: 0.25;
	}

	.boards {
		--min: 300px;
		gap: 24px 20px;
	}

	@media (max-width: 400px) {
		.boards {
			--min: 240px;
		}
	}
</style>
