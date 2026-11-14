<script lang="ts">
	import { tr } from '$lib/i18n';
	import { useFooter } from '$lib/footer.svelte';
	import BandDeco from '$lib/minecraft/BandDeco.svelte';
	import { loadProjects, loadSummary, playerHref, projectHref } from '$lib/minecraft/api';
	import CountUp from '$lib/minecraft/CountUp.svelte';
	import DownloadButton from '$lib/minecraft/DownloadButton.svelte';
	import { fmtDate, fmtNumber, timeAgo } from '$lib/minecraft/format';
	import { Live } from '$lib/minecraft/live.svelte';
	import McHero from '$lib/minecraft/McHero.svelte';
	import PlayerHead from '$lib/minecraft/PlayerHead.svelte';
	import { groupedProjects, localized, registry } from '$lib/minecraft/registry';
	import { reveal } from '$lib/minecraft/reveal';
	import type { ProjectConfig, Summary } from '$lib/minecraft/types';

	const live = new Live(loadProjects);
	$effect(() => live.start());
	const status = $derived(new Map((live.data ?? []).map((p) => [p.slug, p])));

	// Grouped by category; running projects first, archived ones after (with a badge)
	const sections = groupedProjects();
	const running = registry.filter((p) => !p.archived);

	// Running projects get a big card with the players online, so load their summaries
	const summaries = running.map((p) => ({ project: p, live: new Live<Summary>(() => loadSummary(p.slug)) }));
	$effect(() => {
		const stops = summaries.map((s) => s.live.start());
		return () => stops.forEach((stop) => stop());
	});

	const totals = $derived.by(() => {
		const list = live.data ?? [];
		return {
			projects: registry.length,
			players: list.reduce((s, p) => s + (p.players ?? 0), 0),
			online: list.reduce((s, p) => s + (p.server?.reachable ? p.server.online : 0), 0)
		};
	});

	useFooter(() => ({ updatedAt: live.data?.find((p) => !p.archived)?.updatedAt ?? undefined }));
</script>

<svelte:head>
	<title>Minecraft · mrxmrq</title>
	<meta name="description" content={tr('Minecraft-Projekte mit Live-Stats, Bestenlisten, Events und Spieler-Statistiken', 'Minecraft projects with live stats, leaderboards, events and player statistics')} />
</svelte:head>

<McHero
	tone="diamond"
	eyebrow="Minecraft"
	title={tr('Projekte', 'Projects')}
	lead={tr(
		'Alle Minecraft-Server, die hier laufen und liefen. Mit Live-Stats, Bestenlisten, Fun Facts und einer eigenen Seite für jeden Spieler.',
		'All the Minecraft servers that run and ran here. With live stats, leaderboards, fun facts and a page of their own for every player.'
	)}
>
	<dl class="totals">
		<div>
			<dt>{tr('Projekte', 'Projects')}</dt>
			<dd class="num"><CountUp value={totals.projects} format={fmtNumber} /></dd>
		</div>
		<div>
			<dt>{tr('Spieler', 'Players')}</dt>
			<dd class="num">{#if live.data}<CountUp value={totals.players} format={fmtNumber} />{:else}–{/if}</dd>
		</div>
		<div>
			<dt>Online</dt>
			<dd class="num">{#if live.data}<CountUp value={totals.online} format={fmtNumber} />{:else}–{/if}</dd>
		</div>
	</dl>
</McHero>

{#if summaries.length}
	<section class="band teeth" data-band="night" aria-labelledby="live-h">
		<BandDeco stars seed={11} count={7} />
		<div class="wrap">
			<div class="band-head" use:reveal>
				<div>
					<h2 id="live-h" class="h-band">{tr('Läuft gerade', 'Running now')}</h2>
					<p class="soft">{tr('Server, auf denen gerade gespielt wird', 'Servers being played on right now')}</p>
				</div>
			</div>
			<div class="featured">
				{#each summaries as { project, live: sl } (project.slug)}
					{@const s = status.get(project.slug)}
					{@const summary = sl.data}
					{@const online = summary?.server.online ?? []}
					<article class="box feature" data-tone={project.tone} use:reveal>
						<div class="feature-main">
							<span class="sticker short" data-tone="gold">{project.short}</span>
							<h3 class="h-band"><a class="stretched" href={projectHref(project.slug)}>{project.name}</a></h3>
							<p class="desc">{localized(project, 'description', project.description)}</p>
							<p class="state">
								<span class="dot" class:on={s?.server?.reachable}></span>
								{#if !s}
									{tr('Status wird geladen …', 'Loading status …')}
								{:else if s.server?.reachable}
									Online · {s.server.online}/{s.server.max} {tr('Spieler', 'players')}
								{:else}
									{tr('Server offline', 'Server offline')}
								{/if}
								{#if s?.updatedAt}<span class="soft"> · {tr('aktualisiert', 'updated')} {timeAgo(s.updatedAt)}</span>{/if}
							</p>
							<div class="actions">
								<span class="btn" data-tone="gold" aria-hidden="true">{tr('Zu den Stats', 'To the stats')} <span class="arrow">→</span></span>
								{#if s?.download}
									<span class="above"><DownloadButton download={s.download} label={tr(`${project.name}-Welt herunterladen`, `Download the ${project.name} world`)} /></span>
								{/if}
							</div>
						</div>

						<div class="feature-side">
							{#if summary}
								<dl class="mini">
									<div><dt>{tr('Spieler', 'Players')}</dt><dd class="num">{fmtNumber(summary.totals.players)}</dd></div>
									<div><dt>{tr('Stunden', 'Hours')}</dt><dd class="num">{fmtNumber(summary.totals.playtime ?? 0)}</dd></div>
									<div><dt>{tr('Tode', 'Deaths')}</dt><dd class="num">{fmtNumber(summary.totals.deaths ?? 0)}</dd></div>
								</dl>
								<p class="side-h">{tr('Gerade online', 'Online now')}</p>
								{#if online.length}
									<ul class="heads">
										{#each online.slice(0, 12) as p, i (p.uuid)}
											<li style:--i={i}>
												<a class="above" href={playerHref(project.slug, p.name)} title={p.name}>
													<PlayerHead uuid={p.uuid} name={p.name} size={32} />
												</a>
											</li>
										{/each}
									</ul>
								{:else}
									<p class="nobody">{tr('Keiner drauf. Noch.', 'Nobody on. Yet.')}</p>
								{/if}
							{:else}
								<span class="skeleton side-sk"></span>
							{/if}
						</div>
					</article>
				{/each}
			</div>
		</div>
	</section>
{/if}

{#snippet card(project: ProjectConfig, i: number)}
	{@const s = status.get(project.slug)}
	<article class="box project" class:archived={project.archived} data-tone={project.tone} style:--i={i % 3} use:reveal>
		<div class="banner">
			<span class="sticker short" data-tone="gold">{project.short}</span>
			{#if project.archived}
				<span class="tag">{tr('Archiviert', 'Archived')}</span>
			{:else if s?.ok}
				<span class="tag" class:live={s.server?.reachable}>
					<span class="dot" class:on={s.server?.reachable}></span>
					{s.server?.reachable ? `${s.server.online}/${s.server.max} online` : 'offline'}
				</span>
			{/if}
		</div>

		<div class="body">
			<!-- the link covers the whole card; the download button sits above it -->
			<h3><a class="stretched" href={projectHref(project.slug)}>{project.name}</a></h3>
			<p class="desc">{localized(project, 'description', project.description)}</p>

			<dl>
				<div>
					<dt>{tr('Spieler', 'Players')}</dt>
					<dd class="num">
						{#if s?.ok}{fmtNumber(s.players ?? 0)}{:else if live.loading}<span class="skeleton bar"></span>{:else}–{/if}
					</dd>
				</div>
				<div>
					<dt>{project.archived ? tr('Stand', 'As of') : tr('Aktualisiert', 'Updated')}</dt>
					<dd>
						{#if s?.ok && s.updatedAt}
							{project.archived ? fmtDate(s.updatedAt) : timeAgo(s.updatedAt)}
						{:else if live.loading}<span class="skeleton bar"></span>{:else}{tr('noch nie', 'never')}{/if}
					</dd>
				</div>
			</dl>

			<div class="actions">
				<span class="go mono" aria-hidden="true">{tr('Stats ansehen', 'View stats')} <span class="arrow">→</span></span>
				{#if s?.download}
					<span class="above"><DownloadButton download={s.download} compact label={tr(`${project.name}-Welt herunterladen`, `Download the ${project.name} world`)} /></span>
				{/if}
			</div>
		</div>
	</article>
{/snippet}

{#each sections as { group, projects } (group.id)}
	<section class="band teeth group" data-tone={group.tone ?? 'grass'} aria-labelledby="group-{group.id}">
		<BandDeco seed={12 + group.id.length} count={6} />
		<div class="wrap">
			<div class="band-head" use:reveal>
				<div class="group-title">
					<span class="block" aria-hidden="true"></span>
					<div>
						<h2 id="group-{group.id}" class="h-band">{group.name}</h2>
						{#if group.description}<p class="soft">{localized(group, 'description', group.description)}</p>{/if}
					</div>
				</div>
				<span class="count num">{projects.length} {projects.length === 1 ? tr('Projekt', 'project') : tr('Projekte', 'projects')}</span>
			</div>
			<div class="grid cards">
				{#each projects as project, i (project.slug)}
					{@render card(project, i)}
				{/each}
			</div>
		</div>
	</section>
{/each}


<style>
	/* ----- hero totals ----- */
	.totals {
		display: flex;
		flex-wrap: wrap;
		gap: 12px 16px;
		margin: 28px 0 0;
	}

	.totals div {
		min-width: 130px;
		padding: 12px 16px;
		background: var(--white);
		color: var(--ink);
		box-shadow: var(--outline), var(--drop);
		margin: var(--px) calc(var(--px) * 3) calc(var(--px) * 3) var(--px);
	}

	.totals dt {
		font-family: var(--font-display);
		font-size: var(--pix-2);
		line-height: 1;
		text-transform: uppercase;
	}

	.totals dd {
		margin: 8px 0 0;
		font-size: var(--pix-4);
		line-height: 1;
	}

	/* phones: one row of three */
	@media (max-width: 560px) {
		.totals {
			display: grid;
			grid-template-columns: repeat(3, minmax(0, 1fr));
			gap: 4px;
		}

		.totals div {
			min-width: 0;
			padding: 10px;
		}

		.totals dd {
			font-size: var(--pix-3);
			line-height: 28px;
		}
	}

	/* ----- shared card bits ----- */
	.stretched {
		text-decoration: none;
	}

	.stretched::after {
		content: '';
		position: absolute;
		inset: 0;
		z-index: 1;
	}

	.stretched:focus-visible {
		outline: none;
	}

	.box:has(.stretched:focus-visible) {
		outline: 3px solid var(--ink);
		outline-offset: 6px;
	}

	.above {
		position: relative;
		z-index: 2;
	}

	.above :global(.btn) {
		margin-block: 0;
	}

	.dot {
		display: inline-block;
		flex: none;
		width: 10px;
		height: 10px;
		background: var(--redstone);
		box-shadow: 0 0 0 2px var(--line);
	}

	.dot.on {
		background: var(--grass);
		animation: blink 1.4s steps(2, jump-none) infinite;
	}

	.arrow {
		display: inline-block;
		transition: transform var(--fast) var(--ease);
	}

	.box:hover .arrow {
		transform: translateX(5px);
	}


	/* ----- featured (running) ----- */
	.featured {
		display: grid;
		gap: 24px;
	}

	.feature {
		display: grid;
		grid-template-columns: minmax(0, 1.4fr) minmax(0, 1fr);
		gap: 24px 32px;
		padding: clamp(20px, 4vw, 36px);
		transition: transform var(--fast) var(--ease);
	}

	@media (hover: hover) {
		.feature:hover {
			transform: translate(-2px, -3px);
		}
	}

	@media (max-width: 760px) {
		.feature {
			grid-template-columns: 1fr;
		}
	}

	.feature h3 {
		margin: 14px 0 6px;
	}

	.desc {
		margin: 0;
		font-weight: 600;
	}

	.state {
		display: flex;
		flex-wrap: wrap;
		align-items: center;
		gap: 4px 10px;
		margin: 18px 0 0;
		font-family: var(--font-display);
		font-size: var(--pix-2);
		line-height: 24px;
	}

	.feature .actions {
		display: flex;
		flex-wrap: wrap;
		align-items: center;
		gap: 4px 12px;
		margin-top: 20px;
	}

	.feature-side {
		padding: 18px;
		background: var(--white);
		color: var(--ink);
		box-shadow: var(--outline);
		margin: var(--px);
	}

	.mini {
		display: grid;
		grid-template-columns: repeat(3, minmax(0, 1fr));
		gap: 8px;
		margin: 0;
	}

	.mini dt,
	.side-h {
		font-family: var(--font-display);
		font-size: var(--pix-2);
		line-height: 1;
		text-transform: uppercase;
		opacity: 0.75;
	}

	.mini dd {
		margin: 6px 0 0;
		font-size: var(--pix-4);
		line-height: 1;
	}

	.side-h {
		margin: 18px 0 10px;
	}

	.heads {
		display: flex;
		flex-wrap: wrap;
		gap: 8px;
		margin: 0;
		padding: 0;
		list-style: none;
	}

	.heads li {
		animation: pop 420ms var(--ease) both;
		animation-delay: calc(var(--i) * 60ms);
	}

	.heads a {
		display: block;
		transition: transform var(--fast) var(--ease);
	}

	.heads a:hover {
		transform: translateY(-3px);
	}

	.nobody {
		margin: 0;
		font-weight: 600;
	}

	.side-sk {
		height: 140px;
		opacity: 0.4;
	}

	/* ----- group bands ----- */
	.group-title {
		display: flex;
		align-items: center;
		gap: 16px;
	}

	.count {
		opacity: 0.8;
	}

	/* grass block icon; the grass layer takes the band colour */
	.block {
		--dirt-1: #8a5a3b;
		--dirt-2: #6b4329;
		--dirt-3: #a3714c;
		width: 44px;
		height: 44px;
		flex: none;
		background:
			linear-gradient(var(--grass) 0 0) 0 0 / 100% 12px no-repeat,
			repeating-linear-gradient(90deg, var(--grass) 0 6px, transparent 6px 14px, var(--grass) 14px 18px, transparent 18px 26px) 0 12px / 100% 6px no-repeat,
			repeating-linear-gradient(90deg, transparent 0 8px, var(--dirt-2) 8px 13px, transparent 13px 22px) 0 32px / 100% 5px no-repeat,
			repeating-linear-gradient(90deg, var(--dirt-3) 0 5px, transparent 5px 16px, var(--dirt-2) 16px 21px, transparent 21px 30px) 0 24px / 100% 5px no-repeat,
			var(--dirt-1);
		box-shadow: var(--outline), var(--drop);
		margin: var(--px) calc(var(--px) * 3) calc(var(--px) * 3) var(--px);
		animation: bob 5s ease-in-out infinite;
	}

	.cards {
		--min: 300px;
		gap: 24px 20px;
	}

	.project {
		display: flex;
		flex-direction: column;
		padding: 0;
		background: var(--white);
		color: var(--ink);
		transition: transform var(--fast) var(--ease);
	}

	@media (hover: hover) {
		.project:hover {
			transform: translate(-2px, -3px);
		}
	}

	.banner {
		display: flex;
		align-items: flex-start;
		justify-content: space-between;
		gap: 8px;
		min-height: 104px;
		padding: 16px;
		background-color: var(--tone);
		background-image:
			linear-gradient(45deg, rgb(0 0 0 / 0.08) 25%, transparent 25%),
			linear-gradient(-45deg, rgb(0 0 0 / 0.08) 25%, transparent 25%),
			linear-gradient(45deg, transparent 75%, rgb(0 0 0 / 0.08) 75%),
			linear-gradient(-45deg, transparent 75%, rgb(0 0 0 / 0.08) 75%);
		background-size: 16px 16px;
		background-position: 0 0, 0 8px, 8px -8px, -8px 0;
		box-shadow: 0 var(--px) 0 0 var(--line);
		margin-bottom: var(--px);
		transition: background-position var(--slow) var(--ease);
	}

	.project:hover .banner {
		background-position: 8px 8px, 8px 16px, 16px 0, 0 8px;
	}

	.archived .banner {
		filter: saturate(0.55);
	}

	.tag {
		display: inline-flex;
		align-items: center;
		gap: 8px;
		padding: 3px 10px;
		background: var(--white);
		color: var(--ink);
		box-shadow: var(--outline-thin);
		margin: 2px;
		font-family: var(--font-display);
		font-size: var(--pix-2);
		line-height: 1;
		text-transform: uppercase;
	}

	.body {
		display: flex;
		flex: 1;
		flex-direction: column;
		gap: 4px;
		padding: 18px 20px 20px;
	}

	.body h3 {
		margin: 0;
		font-size: var(--pix-3);
		line-height: 28px;
		text-transform: uppercase;
	}

	dl {
		display: flex;
		gap: 28px;
		margin: 12px 0 16px;
	}

	.body dt {
		font-size: 0.78rem;
		color: var(--ink-soft);
	}

	.body dd {
		margin: 0;
		font-weight: 650;
	}

	.bar {
		width: 60px;
		height: 1em;
	}

	.project .actions {
		display: flex;
		align-items: center;
		justify-content: space-between;
		gap: 8px;
		margin-top: auto;
	}

	.go {
		text-transform: uppercase;
	}
</style>
