<script lang="ts">
	import { tr } from '$lib/i18n';
	import { account, api } from '$lib/account.svelte';
	import GameCard, { type TodayGame } from '$lib/components/GameCard.svelte';
	import { DAILY_GAMES } from '$lib/games';
	import BandDeco from '$lib/minecraft/BandDeco.svelte';
	import { loadProjects, projectHref } from '$lib/minecraft/api';
	import { Live } from '$lib/minecraft/live.svelte';
	import McHero from '$lib/minecraft/McHero.svelte';
	import PixelIcon from '$lib/minecraft/PixelIcon.svelte';
	import { reveal } from '$lib/minecraft/reveal';
	import { LATEST } from '$lib/patchnotes';

	// the daily puzzles first: they are what changes here every day
	const DAILY = DAILY_GAMES;

	let today = $state<Record<string, TodayGame> | null>(null);
	$effect(() => {
		if (!account.user) {
			today = null;
			return;
		}
		api<{ games: Record<string, TodayGame> }>('games/today')
			.then((res) => (today = res.games))
			.catch(() => (today = null));
	});

	const live = new Live(loadProjects);
	$effect(() => live.start());
	const server = $derived(live.data?.find((p) => !p.archived && p.ok));
</script>

<svelte:head>
	<title>mrxmrq</title>
	<meta
		name="description"
		content={tr(
			'Browser-Games mit täglichen Rätseln und Bestenlisten, Minecraft-Projekte mit Live-Statistiken und kleine Werkzeuge von MrXMrQ.',
			'Browser games with daily puzzles and leaderboards, Minecraft projects with live stats and small tools by MrXMrQ.'
		)}
	/>
</svelte:head>

<McHero
	tone="gold"
	eyebrow="Portfolio"
	title={tr('Hi, ich bin MrXMrQ.', 'Hi, I’m MrXMrQ.')}
	lead={tr(
		'Hier baue ich Browser-Games, Minecraft-Projekte und kleine Werkzeuge. Das eigentliche Portfolio entsteht noch.',
		'This is where I build browser games, Minecraft projects and small tools. The actual portfolio is still in the works.'
	)}
>
	<div class="actions">
		<a class="btn" data-tone="amethyst" href="/games/">{tr('Zu den Games →', 'To the games →')}</a>
		<a class="btn" href="/minecraft/">{tr('Zu Minecraft →', 'To Minecraft →')}</a>
	</div>
	<!-- the newest update, linked to its patch notes -->
	<a class="news" href="/patchnotes/#update-{LATEST.date}">
		<span class="new" data-tone="grass">{tr('Neu', 'New')}</span>
		<span class="news-text">{tr(LATEST.title[0], LATEST.title[1])}</span>
		<span class="news-go">{tr('Patchnotes →', 'Patch notes →')}</span>
	</a>
</McHero>

<section class="band teeth" data-band="night" aria-labelledby="today-h">
	<BandDeco stars seed={11} count={6} />
	<div class="wrap">
		<div class="band-head" use:reveal>
			<div>
				<h2 id="today-h" class="h-band">{tr('Heute', 'Today')}</h2>
				<p class="soft">{tr('Jeden Tag neu, für alle dieselben Rätsel.', 'New every day, the same puzzles for everyone.')}</p>
			</div>
			<span class="head-links">
				<a class="btn small" href="/bestenliste/">{tr('Bestenliste →', 'Leaderboard →')}</a>
				<a class="btn small" href="/games/">{tr('Alle Games →', 'All games →')}</a>
			</span>
		</div>
		<div class="grid daily">
			{#each DAILY as game, i (game.id)}
				<GameCard {game} day={today?.[game.id]} index={i} />
			{/each}
		</div>
	</div>
</section>

<section class="band teeth" data-tone="grass" aria-labelledby="server-h">
	<BandDeco seed={12} count={5} />
	<div class="wrap">
		<div class="band-head" use:reveal>
			<div>
				<h2 id="server-h" class="h-band">Minecraft</h2>
				<p class="soft">{tr('Unsere Server mit Bestenlisten, Fun Facts und jedem Tod.', 'Our servers with leaderboards, fun facts and every death.')}</p>
			</div>
		</div>
		<div class="box flat server" use:reveal>
			{#if server}
				<div>
					<p class="name">{server.name}</p>
					<p class="state">
						{#if server.server?.reachable}
							<span class="dot" aria-hidden="true"></span>
							{server.server.online === 1
								? tr('1 Person online', '1 player online')
								: tr(`${server.server.online} online`, `${server.server.online} online`)}
							· {tr(`${server.players ?? 0} Spieler bisher`, `${server.players ?? 0} players so far`)}
						{:else}
							{tr('Server gerade offline', 'Server offline right now')}
						{/if}
					</p>
				</div>
				<a class="btn" data-tone="grass" href={projectHref(server.slug)}>{tr('Zum Server →', 'To the server →')}</a>
			{:else}
				<p class="name">{tr('Alle Projekte', 'All projects')}</p>
				<a class="btn" data-tone="grass" href="/minecraft/">{tr('Zu Minecraft →', 'To Minecraft →')}</a>
			{/if}
		</div>
	</div>
</section>

<section class="band teeth" aria-labelledby="tools-h">
	<BandDeco seed={13} count={4} />
	<div class="wrap">
		<div class="band-head" use:reveal>
			<h2 id="tools-h" class="h-band">{tr('Werkzeuge', 'Tools')}</h2>
		</div>
		<div class="grid tools">
			<a class="box tool" data-tone="diamond" href="/pixel-link/" use:reveal>
				<span class="ico"><PixelIcon name="link" size={24} /></span>
				<span class="text">
					<span class="h3">Pixel-Link</span>
					<span>{tr('Kurze Links mit QR-Code und Aufrufzahlen, ohne Tracking.', 'Short links with QR code and click counts, without tracking.')}</span>
				</span>
			</a>
			<a class="box tool" data-tone="lava" href="/pixel-kino/" style:--i={1} use:reveal>
				<span class="ico"><PixelIcon name="screen" size={24} /></span>
				<span class="text">
					<span class="h3">Pixel-Kino</span>
					<span>{tr('YouTube-Videos zusammen schauen, mit Chat und synchronem Play.', 'Watch YouTube together, with chat and synchronised play.')}</span>
				</span>
			</a>
		</div>
	</div>
</section>

<style>
	.head-links {
		display: flex;
		flex-wrap: wrap;
		gap: 6px 10px;
	}

	.news {
		display: inline-flex;
		flex-wrap: wrap;
		align-items: center;
		gap: 6px 10px;
		margin-top: 18px;
		padding: 6px 10px 6px 6px;
		background: var(--white);
		color: var(--ink);
		font-weight: 700;
		text-decoration: none;
		box-shadow: var(--outline-thin);
		transition: transform var(--fast) var(--ease);
	}

	.news:hover {
		transform: translateY(-2px);
	}

	.new {
		padding: 2px 8px;
		background: var(--tone);
		color: var(--on-tone);
		font-size: 0.72rem;
		font-weight: 900;
		text-transform: uppercase;
		box-shadow: var(--bevel);
	}

	.news-go {
		font-weight: 900;
		color: var(--ink-soft);
	}

	.actions {
		display: flex;
		flex-wrap: wrap;
		gap: 6px 10px;
		margin-top: 22px;
	}

	/* four cards: one row on wide screens, two by two below, one under the other on phones */
	.daily {
		grid-template-columns: repeat(2, minmax(0, 1fr));
		gap: 24px 20px;
	}

	@media (min-width: 1180px) {
		.daily {
			grid-template-columns: repeat(4, minmax(0, 1fr));
		}
	}

	@media (max-width: 640px) {
		.daily {
			grid-template-columns: minmax(0, 1fr);
		}
	}

	.server {
		display: flex;
		flex-wrap: wrap;
		align-items: center;
		justify-content: space-between;
		gap: 12px 24px;
		max-width: 720px;
	}

	.server p {
		margin: 0;
	}

	.server .btn {
		margin-block: 0 6px;
	}

	.name {
		font-family: var(--font-display);
		font-size: var(--pix-3);
		line-height: 28px;
		text-transform: uppercase;
	}

	.state {
		display: flex;
		flex-wrap: wrap;
		align-items: center;
		gap: 2px 8px;
		font-weight: 600;
	}

	.dot {
		width: 10px;
		height: 10px;
		background: var(--grass);
		box-shadow: var(--outline-thin);
	}

	.tools {
		--min: 300px;
		gap: 24px 20px;
	}

	.tool {
		display: flex;
		align-items: flex-start;
		gap: 14px;
		text-decoration: none;
	}

	.ico {
		display: grid;
		flex: none;
		place-items: center;
		width: 44px;
		height: 44px;
		background: var(--white);
		color: var(--ink);
		box-shadow: var(--outline-thin);
		margin: 2px;
	}

	.text {
		display: grid;
		gap: 4px;
		font-weight: 600;
	}

	.h3 {
		font-family: var(--font-display);
		font-size: var(--pix-3);
		line-height: 28px;
		text-transform: uppercase;
	}
</style>
