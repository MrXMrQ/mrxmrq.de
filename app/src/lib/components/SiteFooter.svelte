<script lang="ts">
	import { resolve } from '$app/paths';
	import logo from '$lib/assets/logo.svg';
	import { footer } from '$lib/footer.svelte';
	import { playerHref, projectHref } from '$lib/minecraft/api';
	import PlayerHead from '$lib/minecraft/PlayerHead.svelte';
	import { registry } from '$lib/minecraft/registry';

	/** Compact footer of every page; pages can add jump links and players (see $lib/footer.svelte). */

	const PROJECT_LIMIT = 5;
	const HEAD_LIMIT = 10;
	const MATCH_LIMIT = 6;

	// running projects first, then archived ones, in registry order
	const projects = [...registry.filter((p) => !p.archived), ...registry.filter((p) => p.archived)];

	const ctx = $derived(footer.context);
	const players = $derived(
		[...(ctx?.players ?? [])].sort((a, b) => (b.values.playtime ?? 0) - (a.values.playtime ?? 0))
	);

	let query = $state('');
	const matches = $derived.by(() => {
		const q = query.trim().toLowerCase();
		return q ? players.filter((p) => p.name.toLowerCase().includes(q)).slice(0, MATCH_LIMIT) : [];
	});

	const year = new Date().getFullYear();
</script>

<footer class="band teeth site-foot" data-tone="ender">
	<div class="wrap">
		{#if ctx && (ctx.links?.length || (ctx.slug && players.length))}
			<!-- page context: one slim strip -->
			<div class="context">
				{#if ctx.links?.length}
					<nav class="jump" aria-label="Auf dieser Seite">
						<span class="label">Auf dieser Seite</span>
						{#each ctx.links as link (link.href)}
							<a href={link.href}>{link.label}</a>
						{/each}
					</nav>
				{/if}

				{#if ctx.slug && players.length}
					<div class="players">
						<ul class="heads" aria-label="Spieler">
							{#each players.slice(0, HEAD_LIMIT) as p (p.uuid)}
								<li>
									<a href={playerHref(ctx.slug, p.name)} title={p.name} aria-label="Spielerseite von {p.name}">
										<PlayerHead uuid={p.uuid} name="" size={28} />
									</a>
								</li>
							{/each}
							{#if players.length > HEAD_LIMIT}
								<li class="more num" title="Weitere Spieler über die Suche">+{players.length - HEAD_LIMIT}</li>
							{/if}
						</ul>
						{#if players.length > 6}
							<div class="search">
								<label>
									<span class="visually-hidden">Spieler suchen</span>
									<input class="input" type="search" placeholder="Spieler suchen …" bind:value={query} />
								</label>
								{#if query.trim()}
									<ul class="matches">
										{#each matches as p (p.uuid)}
											<li>
												<a href={playerHref(ctx.slug, p.name)}>
													<PlayerHead uuid={p.uuid} name="" size={20} />
													<span>{p.name}</span>
												</a>
											</li>
										{:else}
											<li class="soft">Niemand gefunden.</li>
										{/each}
									</ul>
								{/if}
							</div>
						{/if}
					</div>
				{/if}
			</div>
		{/if}

		<div class="cols">
			<div class="brand">
				<a class="logo" href={resolve('/')}>
					<img src={logo} alt="" width="28" height="28" />
					<span>mrxmrq</span>
				</a>
				<p class="soft">Portfolio, Spiele und Minecraft-Server von MrXMrQ.</p>
				{#if ctx?.updatedAt}
					<p class="soft small">
						Stats-Stand {new Date(ctx.updatedAt).toLocaleString('de-DE', { dateStyle: 'medium', timeStyle: 'short' })}
					</p>
				{/if}
			</div>

			<nav aria-label="Seiten">
				<h2>Seiten</h2>
				<ul>
					<li><a href={resolve('/')}>Portfolio</a></li>
					<li><a href={resolve('/games/')}>Game Download</a></li>
					<li><a href={resolve('/minecraft/')}>Minecraft</a></li>
				</ul>
			</nav>

			<nav class="projects" aria-label="Minecraft-Projekte">
				<h2>Minecraft</h2>
				<ul>
					{#each projects.slice(0, PROJECT_LIMIT) as project (project.slug)}
						<li>
							<a href={projectHref(project.slug)} aria-current={ctx?.slug === project.slug ? 'page' : undefined}>
								<span class="swatch" data-tone={project.tone}></span>
								<span>{project.name}</span>
								{#if !project.archived}<span class="live">live</span>{/if}
							</a>
						</li>
					{/each}
					<li>
						<a class="all" href={resolve('/minecraft/')}>
							{projects.length > PROJECT_LIMIT ? `Alle ${projects.length} Projekte` : 'Alle Projekte'} →
						</a>
					</li>
				</ul>
			</nav>

			<nav aria-label="Rechtliches">
				<h2>Rechtliches</h2>
				<ul>
					<li><a href={resolve('/impressum/')}>Impressum</a></li>
					<li><a href={resolve('/datenschutz/')}>Datenschutz</a></li>
				</ul>
			</nav>
		</div>

		<div class="legal">
			<p>© {year} MrXMrQ · Gebaut mit <span class="heart" aria-label="Liebe">♥</span> und viel zu vielen Pixeln</p>
			<p class="soft">Kein offizielles Minecraft-Produkt. Nicht von Mojang oder Microsoft genehmigt und nicht mit Mojang oder Microsoft verbunden.</p>
			<a class="top" href="#top">Nach oben ↑</a>
		</div>
	</div>
</footer>

<style>
	.site-foot {
		--teeth: 12px;
		margin-top: auto;
		padding-block: 36px 18px;
		font-size: 0.92rem;
	}

	/* grass on top of the teeth */
	.site-foot::after {
		content: '';
		position: absolute;
		inset: calc(var(--teeth) * -1 - 6px) 0 auto;
		height: 6px;
		background: linear-gradient(90deg, var(--grass) 50%, transparent 0) 0 0 / calc(var(--teeth) * 2) 100%;
		pointer-events: none;
	}

	ul {
		margin: 0;
		padding: 0;
		list-style: none;
	}

	a {
		text-decoration: none;
	}

	/* ----- page context strip ----- */
	.context {
		display: flex;
		flex-wrap: wrap;
		align-items: center;
		justify-content: space-between;
		gap: 12px 28px;
		margin-bottom: 28px;
		padding: 10px 14px;
		background: color-mix(in srgb, var(--band-fg) 7%, transparent);
		box-shadow: 0 0 0 2px color-mix(in srgb, var(--band-fg) 16%, transparent);
	}

	.jump {
		display: flex;
		flex-wrap: wrap;
		align-items: center;
		gap: 4px 16px;
	}

	.label {
		font-family: var(--font-display);
		font-size: var(--pix-2);
		line-height: 24px;
		text-transform: uppercase;
		color: var(--grass);
	}

	.jump a {
		font-weight: 700;
	}

	.jump a:hover,
	.matches a:hover span {
		text-decoration: underline 2px;
		text-underline-offset: 4px;
	}

	.players {
		position: relative;
		display: flex;
		flex-wrap: wrap;
		align-items: center;
		gap: 8px 14px;
	}

	.heads {
		display: flex;
		flex-wrap: wrap;
		gap: 6px;
	}

	.heads a {
		display: block;
		padding: 2px;
		transition: transform var(--fast) var(--ease);
	}

	/* heads keep their full outline: nothing around them clips */
	.heads :global(.head) {
		margin: 0;
		box-shadow: 0 0 0 2px var(--night-fg);
	}

	@media (hover: hover) {
		.heads a:hover {
			transform: translateY(-3px);
		}

		.heads a:hover :global(.head) {
			box-shadow:
				0 0 0 2px var(--night-fg),
				0 0 0 4px var(--gold);
		}
	}

	.more {
		display: grid;
		place-items: center;
		min-width: 32px;
		height: 32px;
		padding-inline: 4px;
		box-shadow: inset 0 0 0 2px color-mix(in srgb, var(--band-fg) 40%, transparent);
	}

	.search .input {
		width: 180px;
		margin: 0;
		padding: 6px 10px;
		background: color-mix(in srgb, var(--band-fg) 10%, transparent);
		color: inherit;
		box-shadow: 0 0 0 2px color-mix(in srgb, var(--band-fg) 40%, transparent);
	}

	.search .input::placeholder {
		color: inherit;
		opacity: 0.6;
	}

	/* results drop down over the footer instead of pushing it apart */
	.matches {
		position: absolute;
		z-index: 2;
		right: 0;
		top: calc(100% + 8px);
		display: grid;
		gap: 2px;
		min-width: 200px;
		padding: 8px 12px;
		background: var(--night);
		box-shadow: var(--outline-thin);
	}

	.matches a {
		display: inline-flex;
		align-items: center;
		gap: 10px;
		padding: 3px 0;
		font-weight: 700;
	}

	.matches :global(.head) {
		margin: 0;
	}

	/* ----- columns ----- */
	.cols {
		display: grid;
		grid-template-columns: minmax(220px, 1.3fr) minmax(130px, 0.8fr) minmax(280px, 1.6fr) minmax(130px, 0.8fr);
		gap: 20px 32px;
	}

	@media (max-width: 960px) {
		.cols {
			grid-template-columns: repeat(2, minmax(0, 1fr));
			/* 'Rechtliches' moves up next to 'Seiten' */
			grid-auto-flow: row dense;
		}

		.brand,
		.projects {
			grid-column: 1 / -1;
		}
	}

	.brand p {
		margin: 8px 0 0;
	}

	.logo {
		display: inline-flex;
		align-items: center;
		gap: 10px;
		font-family: var(--font-display);
		font-size: var(--pix-3);
		line-height: 28px;
		text-transform: uppercase;
	}

	.logo img {
		image-rendering: pixelated;
		transition: transform var(--fast) var(--ease);
	}

	.logo:hover img {
		transform: translateY(-2px);
	}

	h2 {
		margin: 0 0 8px;
		font-size: var(--pix-2);
		line-height: 24px;
		text-transform: uppercase;
		color: var(--grass);
	}

	.cols ul {
		display: grid;
		gap: 1px;
	}

	/* projects in two columns keep the footer low */
	.projects ul {
		grid-template-columns: repeat(2, max-content);
		column-gap: 28px;
	}

	.cols nav a {
		display: inline-flex;
		align-items: center;
		gap: 8px;
		padding-block: 2px;
		font-weight: 600;
	}

	.cols nav a:hover span,
	.cols nav a:hover:not(:has(span)),
	.cols nav a[aria-current='page'] span {
		text-decoration: underline 2px;
		text-underline-offset: 4px;
	}

	.swatch {
		width: 8px;
		height: 8px;
	}

	.live {
		padding: 0 5px;
		background: var(--grass);
		color: var(--on-tone);
		font-size: 0.7rem;
		font-weight: 800;
		text-transform: uppercase;
	}

	.all {
		color: var(--grass);
	}

	.small {
		font-size: 0.82rem;
	}

	/* ----- bottom line ----- */
	.legal {
		display: flex;
		flex-wrap: wrap;
		align-items: baseline;
		gap: 4px 20px;
		margin-top: 24px;
		padding-top: 14px;
		border-top: 2px solid color-mix(in srgb, var(--band-fg) 18%, transparent);
		font-size: 0.82rem;
	}

	.legal p {
		margin: 0;
	}

	.legal .soft {
		flex: 1;
	}

	.heart {
		color: var(--redstone);
	}

	.top {
		font-family: var(--font-display);
		font-size: var(--pix-2);
		line-height: 24px;
		white-space: nowrap;
	}

	.top:hover {
		color: var(--gold);
	}
</style>
