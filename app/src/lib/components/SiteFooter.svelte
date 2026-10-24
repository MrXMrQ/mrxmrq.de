<script lang="ts">
	import { resolve } from '$app/paths';
	import logo from '$lib/assets/logo.svg';
	import { footer } from '$lib/footer.svelte';
	import { playerHref, projectHref } from '$lib/minecraft/api';
	import PlayerHead from '$lib/minecraft/PlayerHead.svelte';
	import { registry } from '$lib/minecraft/registry';

	/** Footer of every page; pages can add jump links and players (see $lib/footer.svelte). */

	const PROJECT_LIMIT = 5;
	const HEAD_LIMIT = 12;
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
	{#if ctx && (ctx.links?.length || (ctx.slug && players.length))}
		<div class="wrap">
			<div class="context">
				{#if ctx.links?.length}
					<nav class="jump" aria-label="Auf dieser Seite">
						<h2>Auf dieser Seite</h2>
						<ul>
							{#each ctx.links as link (link.href)}
								<li><a class="jump-link" href={link.href}>{link.label}</a></li>
							{/each}
						</ul>
					</nav>
				{/if}

				{#if ctx.slug && players.length}
					<div class="players">
						<h2>Spieler <span class="soft">({players.length})</span></h2>
						<ul class="heads">
							{#each players.slice(0, HEAD_LIMIT) as p (p.uuid)}
								<li>
									<a href={playerHref(ctx.slug, p.name)} title={p.name} aria-label="Spielerseite von {p.name}">
										<PlayerHead uuid={p.uuid} name="" size={36} />
									</a>
								</li>
							{/each}
							{#if players.length > HEAD_LIMIT}
								<li class="more num" title="Weitere Spieler über die Suche">+{players.length - HEAD_LIMIT}</li>
							{/if}
						</ul>
						{#if players.length > 6}
							<label class="search">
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
						{/if}
					</div>
				{/if}
			</div>
		</div>
	{/if}

	<div class="wrap cols">
		<div class="brand">
			<a class="logo" href={resolve('/')}>
				<img src={logo} alt="" width="40" height="40" />
				<span>mrxmrq</span>
			</a>
			<p>Portfolio, Spiele und die Minecraft-Server von MrXMrQ.</p>
			{#if ctx?.updatedAt}
				<p class="soft small">
					Stats-Stand: {new Date(ctx.updatedAt).toLocaleString('de-DE', { dateStyle: 'medium', timeStyle: 'short' })}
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

		<nav aria-label="Minecraft-Projekte">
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

	<div class="wrap legal">
		<p>© {year} MrXMrQ · Gebaut mit <span class="heart" aria-label="Liebe">♥</span> und viel zu vielen Pixeln</p>
		<p class="soft">Kein offizielles Minecraft-Produkt. Nicht von Mojang oder Microsoft genehmigt und nicht mit Mojang oder Microsoft verbunden.</p>
		<a class="top" href="#top">Nach oben ↑</a>
	</div>
</footer>

<style>
	.site-foot {
		--teeth: 14px;
		margin-top: auto;
		padding-block: 56px 32px;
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

	h2 {
		margin: 0 0 14px;
		font-size: var(--pix-2);
		line-height: 1;
		text-transform: uppercase;
		color: var(--grass);
	}

	h2 .soft {
		color: var(--band-fg);
	}

	ul {
		margin: 0;
		padding: 0;
		list-style: none;
	}

	/* ----- page context ----- */
	.context {
		display: grid;
		grid-template-columns: repeat(auto-fit, minmax(min(320px, 100%), 1fr));
		gap: 28px 48px;
		margin-bottom: 44px;
		padding: 24px;
		background: color-mix(in srgb, var(--band-fg) 7%, transparent);
		box-shadow: 0 0 0 2px color-mix(in srgb, var(--band-fg) 18%, transparent);
	}

	.jump ul {
		display: flex;
		flex-wrap: wrap;
		gap: 8px;
	}

	.jump-link {
		display: inline-block;
		padding: 6px 12px;
		background: var(--white);
		color: var(--ink);
		box-shadow: var(--outline-thin);
		margin: 2px;
		font-weight: 700;
		text-decoration: none;
		transition:
			background var(--fast) var(--ease),
			transform var(--fast) var(--ease);
	}

	@media (hover: hover) {
		.jump-link:hover {
			background: var(--gold);
			color: var(--on-tone);
			transform: translateY(-2px);
		}
	}

	.heads {
		display: grid;
		grid-template-columns: repeat(auto-fill, 44px);
		gap: 10px;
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
				0 0 0 5px var(--gold);
		}
	}

	.more {
		display: grid;
		place-items: center;
		width: 40px;
		height: 40px;
		margin: 2px;
		box-shadow: 0 0 0 2px color-mix(in srgb, var(--band-fg) 40%, transparent);
	}

	.search .input {
		width: min(100%, 320px);
		margin: 16px 2px 0;
		background: color-mix(in srgb, var(--band-fg) 10%, transparent);
		color: inherit;
		box-shadow: 0 0 0 2px color-mix(in srgb, var(--band-fg) 40%, transparent);
	}

	.search .input::placeholder {
		color: inherit;
		opacity: 0.6;
	}

	.matches {
		display: grid;
		gap: 4px;
		margin-top: 10px;
	}

	.matches a {
		display: inline-flex;
		align-items: center;
		gap: 10px;
		padding: 3px 0;
		font-weight: 700;
		text-decoration: none;
	}

	.matches a:hover span {
		text-decoration: underline 2px;
		text-underline-offset: 4px;
	}

	.matches :global(.head) {
		margin: 0;
	}

	/* ----- columns ----- */
	.cols {
		display: grid;
		grid-template-columns: repeat(auto-fit, minmax(190px, 1fr));
		gap: 32px 40px;
	}

	.brand p {
		max-width: 34ch;
		margin: 14px 0 0;
	}

	.logo {
		display: inline-flex;
		align-items: center;
		gap: 12px;
		font-family: var(--font-display);
		font-size: var(--pix-4);
		line-height: 1;
		text-decoration: none;
		text-transform: uppercase;
	}

	.logo img {
		image-rendering: pixelated;
		transition: transform var(--fast) var(--ease);
	}

	.logo:hover img {
		transform: translateY(-3px);
	}

	.cols ul {
		display: grid;
		gap: 4px;
	}

	.cols nav a {
		display: inline-flex;
		align-items: center;
		gap: 8px;
		padding-block: 3px;
		font-weight: 600;
		text-decoration: none;
	}

	.cols nav a:hover span,
	.cols nav a:hover:not(:has(span)),
	.cols nav a[aria-current='page'] span {
		text-decoration: underline 2px;
		text-underline-offset: 4px;
	}

	.swatch {
		width: 10px;
		height: 10px;
	}

	.live {
		padding: 0 6px;
		background: var(--grass);
		color: var(--on-tone);
		font-size: 0.75rem;
		font-weight: 800;
		text-transform: uppercase;
	}

	.all {
		margin-top: 4px;
		color: var(--grass);
	}

	.small {
		font-size: 0.85rem;
	}

	/* ----- bottom line ----- */
	.legal {
		display: flex;
		flex-wrap: wrap;
		align-items: baseline;
		justify-content: space-between;
		gap: 8px 24px;
		margin-top: 40px;
		padding-top: 22px;
		/* line only as wide as the content, not the gutters */
		background: linear-gradient(color-mix(in srgb, var(--band-fg) 22%, transparent) 0 0) 50% 0 /
			calc(100% - var(--gutter) * 2) 2px no-repeat;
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
		font-size: var(--pix-2);
		line-height: 1;
		text-decoration: none;
	}

	.top:hover {
		color: var(--gold);
	}
</style>
