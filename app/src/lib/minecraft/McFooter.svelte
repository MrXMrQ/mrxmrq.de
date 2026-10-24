<script lang="ts">
	import { resolve } from '$app/paths';
	import logo from '$lib/assets/logo.svg';
	import { playerHref, projectHref } from './api';
	import PlayerHead from './PlayerHead.svelte';
	import { groupedProjects } from './registry';
	import type { PlayerSummary } from './types';

	/** Footer of the Minecraft pages: page links, all projects and (optionally) the players. */
	let {
		slug,
		links = [],
		players = [],
		updatedAt
	}: {
		slug?: string;
		links?: { href: string; label: string }[];
		players?: PlayerSummary[];
		updatedAt?: string;
	} = $props();

	const sections = groupedProjects();

	let query = $state('');
	const PLAYER_LIMIT = 30;
	const byPlaytime = $derived([...players].sort((a, b) => (b.values.playtime ?? 0) - (a.values.playtime ?? 0)));
	const matches = $derived(
		query.trim()
			? byPlaytime.filter((p) => p.name.toLowerCase().includes(query.trim().toLowerCase()))
			: byPlaytime
	);
</script>

<footer class="band teeth mc-foot" data-tone="ender">
	<div class="wrap cols">
		<div class="brand">
			<a class="logo" href={resolve('/minecraft/')}>
				<img src={logo} alt="" width="40" height="40" />
				<span>mrxmrq<small>Minecraft</small></span>
			</a>
			<p>
				Die Minecraft-Server von MrXMrQ. Alle Zahlen kommen direkt aus den Welten und Server-Logs und
				werden alle paar Minuten neu eingelesen.
			</p>
			{#if updatedAt}
				<p class="soft small">Letzter Stand: {new Date(updatedAt).toLocaleString('de-DE', { dateStyle: 'medium', timeStyle: 'short' })}</p>
			{/if}
		</div>

		{#if links.length}
			<nav aria-label="Auf dieser Seite">
				<h2>Auf dieser Seite</h2>
				<ul>
					{#each links as link (link.href)}
						<li><a href={link.href}>{link.label}</a></li>
					{/each}
				</ul>
			</nav>
		{/if}

		<nav aria-label="Projekte">
			<h2>Projekte</h2>
			<ul>
				<li><a href={resolve('/minecraft/')}>Alle Projekte</a></li>
				{#each sections as { group, projects } (group.id)}
					{#each projects as project (project.slug)}
						<li>
							<a href={projectHref(project.slug)} aria-current={project.slug === slug ? 'page' : undefined}>
								<span class="swatch" data-tone={project.tone}></span>
								{project.name}
								{#if project.archived}<span class="soft small">· archiviert</span>{/if}
							</a>
						</li>
					{/each}
				{/each}
			</ul>
		</nav>

		{#if slug && players.length}
			<div class="players">
				<h2>Spieler</h2>
				{#if players.length > 8}
					<label>
						<span class="visually-hidden">Spieler suchen</span>
						<input class="input" type="search" placeholder="Spieler suchen …" bind:value={query} />
					</label>
				{/if}
				<ul>
					{#each matches.slice(0, PLAYER_LIMIT) as p (p.uuid)}
						<li>
							<a href={playerHref(slug, p.name)} title="Spielerseite von {p.name}">
								<PlayerHead uuid={p.uuid} name="" size={20} />
								{p.name}
							</a>
						</li>
					{:else}
						<li class="soft">Niemand gefunden.</li>
					{/each}
				</ul>
				{#if matches.length > PLAYER_LIMIT}
					<p class="soft small">… und {matches.length - PLAYER_LIMIT} weitere. Such einfach oben.</p>
				{/if}
			</div>
		{/if}
	</div>

	<div class="wrap legal">
		<p>
			Gebaut mit <span class="heart" aria-label="Liebe">♥</span> und viel zu vielen Pixeln von MrXMrQ ·
			<a href={resolve('/')}>mrxmrq.de</a>
		</p>
		<p class="soft">Kein offizielles Minecraft-Produkt. Nicht von Mojang oder Microsoft genehmigt und nicht mit Mojang oder Microsoft verbunden.</p>
		<a class="top" href="#top">Nach oben ↑</a>
	</div>
</footer>

<style>
	.mc-foot {
		--teeth: 14px;
		margin-top: auto;
		padding-block: 56px 32px;
	}

	/* grass strip on top of the teeth */
	.mc-foot::after {
		content: '';
		position: absolute;
		inset: calc(var(--teeth) * -1 - 6px) 0 auto;
		height: 6px;
		background: linear-gradient(90deg, var(--grass) 50%, transparent 0) 0 0 / calc(var(--teeth) * 2) 100%;
		pointer-events: none;
	}

	.cols {
		display: grid;
		grid-template-columns: repeat(auto-fit, minmax(210px, 1fr));
		gap: 32px 40px;
	}

	.brand p {
		max-width: 38ch;
		margin: 14px 0 0;
	}

	.logo {
		display: inline-flex;
		align-items: center;
		gap: 12px;
		font-family: var(--font-display);
		font-size: 1.8rem;
		line-height: 1;
		text-decoration: none;
		text-transform: uppercase;
	}

	.logo img {
		image-rendering: pixelated;
		transition: transform var(--fast) var(--ease);
	}

	.logo:hover img {
		transform: rotate(-10deg) scale(1.1);
	}

	.logo small {
		display: block;
		margin-top: 4px;
		font-size: 0.8rem;
		letter-spacing: 0.1em;
		color: var(--grass);
	}

	h2 {
		margin: 0 0 12px;
		font-size: 1rem;
		text-transform: uppercase;
		letter-spacing: 0.06em;
		color: var(--grass);
	}

	ul {
		display: grid;
		gap: 2px;
		margin: 0;
		padding: 0;
		list-style: none;
	}

	nav a,
	.players a {
		display: inline-flex;
		align-items: center;
		gap: 8px;
		padding-block: 3px;
		font-weight: 600;
		text-decoration: none;
	}

	nav a:hover,
	.players a:hover,
	nav a[aria-current='page'] {
		text-decoration: underline 2px;
		text-underline-offset: 4px;
	}

	nav .swatch {
		width: 10px;
		height: 10px;
	}

	.players ul {
		grid-template-columns: repeat(auto-fill, minmax(130px, 1fr));
	}

	.players a {
		min-width: 0;
		overflow: hidden;
		text-overflow: ellipsis;
		white-space: nowrap;
	}

	.players :global(.head) {
		margin: 0;
	}

	.players .input {
		width: 100%;
		margin: 0 0 12px;
		background: color-mix(in srgb, var(--band-fg) 10%, transparent);
		color: inherit;
		box-shadow: 0 0 0 2px color-mix(in srgb, var(--band-fg) 40%, transparent);
	}

	.players .input::placeholder {
		color: inherit;
		opacity: 0.6;
	}

	.small {
		font-size: 0.85rem;
	}

	.legal {
		display: flex;
		flex-wrap: wrap;
		align-items: baseline;
		justify-content: space-between;
		gap: 8px 24px;
		margin-top: 40px;
		padding-top: 20px;
		border-top: 2px solid color-mix(in srgb, var(--band-fg) 22%, transparent);
		font-size: 0.9rem;
	}

	.legal p {
		margin: 0;
	}

	.heart {
		color: var(--redstone);
	}

	.top {
		font-family: var(--font-display);
		text-decoration: none;
	}

	.top:hover {
		color: var(--gold);
	}
</style>
