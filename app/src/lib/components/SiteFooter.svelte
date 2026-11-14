<script lang="ts">
	import Both from '$lib/components/Both.svelte';
	import { locale, tr } from '$lib/i18n';
	import { page } from '$app/state';
	import logo from '$lib/assets/logo.svg';
	import { footer } from '$lib/footer.svelte';
	import { OPERATOR } from '$lib/legal';
	import { playerHref } from '$lib/minecraft/api';
	import PlayerHead from '$lib/minecraft/PlayerHead.svelte';
	import { FOOTER_GROUPS } from '$lib/nav';

	/**
	 * Compact footer of every page: the link columns come from $lib/nav; pages can add jump links
	 * and players (see $lib/footer.svelte).
	 */

	const HEAD_LIMIT = 10;
	const MATCH_LIMIT = 6;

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

{#snippet mail()}<a href="mailto:{OPERATOR.email}?subject=Bug%20auf%20mrxmrq.de">{OPERATOR.email}</a>{/snippet}

<footer class="band teeth site-foot" data-tone="ender">
	<div class="wrap">
		{#if ctx && (ctx.links?.length || (ctx.slug && players.length))}
			<!-- page context: one slim strip -->
			<div class="context">
				{#if ctx.links?.length}
					<nav class="jump" aria-label={tr('Auf dieser Seite', 'On this page')}>
						<span class="label">{tr('Auf dieser Seite', 'On this page')}</span>
						{#each ctx.links as link (link.href)}
							<a href={link.href}>{link.label}</a>
						{/each}
					</nav>
				{/if}

				{#if ctx.slug && players.length}
					<div class="players">
						<ul class="heads" aria-label={tr('Spieler', 'Players')}>
							{#each players.slice(0, HEAD_LIMIT) as p (p.uuid)}
								<li>
									<a href={playerHref(ctx.slug, p.name)} title={p.name} aria-label={tr(`Spielerseite von ${p.name}`, `Player page of ${p.name}`)}>
										<PlayerHead uuid={p.uuid} name="" size={28} />
									</a>
								</li>
							{/each}
							{#if players.length > HEAD_LIMIT}
								<li class="more num" title={tr('Weitere Spieler über die Suche', 'More players via the search')}>+{players.length - HEAD_LIMIT}</li>
							{/if}
						</ul>
						{#if players.length > 6}
							<div class="search">
								<label>
									<span class="visually-hidden">{tr('Spieler suchen', 'Search players')}</span>
									<input class="input" type="search" placeholder={tr('Spieler suchen …', 'Search players …')} bind:value={query} />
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
											<li class="soft">{tr('Niemand gefunden.', 'Nobody found.')}</li>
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
				<a class="logo" href="/">
					<img src={logo} alt="" width="28" height="28" />
					<span>mrxmrq</span>
				</a>
				<p class="soft">
					<Both>
						{#snippet de()}Portfolio, Spiele und Minecraft-Server von MrXMrQ.{/snippet}
						{#snippet en()}Portfolio, games and Minecraft servers by MrXMrQ.{/snippet}
					</Both>
				</p>
				{#if OPERATOR.email}
					<!-- the address of the Impressum (app/.env), never in the repository -->
					<p class="soft small bugs">
						<Both>
							{#snippet de()}Ist dir ein Bug aufgefallen? Schreib mir an {@render mail()}.{/snippet}
							{#snippet en()}Found a bug? Write to me at {@render mail()}.{/snippet}
						</Both>
					</p>
				{/if}
				{#if ctx?.updatedAt}
					<p class="soft small">
						{tr('Stats-Stand', 'Stats as of')} {new Date(ctx.updatedAt).toLocaleString(locale(), { dateStyle: 'medium', timeStyle: 'short' })}
					</p>
				{/if}
			</div>

			{#each FOOTER_GROUPS as group (group.id)}
				<!-- "Mehr" stays one list: its column is the narrowest -->
				<nav class:two={group.id !== 'more' && group.items.length + (group.all ? 1 : 0) > 4} aria-label={group.label}>
					<h2>
						{#if group.href}<a href={group.href}>{group.label}</a>{:else}{group.label}{/if}
					</h2>
					<ul>
						{#each group.items as item (item.href)}
							<li>
								<a href={item.href} aria-current={page.url.pathname === item.href ? 'page' : undefined}>
									{#if item.tone && group.href}<span class="swatch" data-tone={item.tone}></span>{/if}
									<span>{item.label}</span>
									{#if item.live}
										<span class="tag live">live</span>
									{:else if item.planned}
										<span class="tag">{tr('bald', 'soon')}</span>
									{/if}
								</a>
							</li>
						{/each}
						{#if group.all}
							<li><a class="all" href={group.all.href}>{group.all.label} →</a></li>
						{/if}
					</ul>
				</nav>
			{/each}
		</div>

		<div class="legal">
			<p>
				<Both>
					{#snippet de()}© {year} MrXMrQ · Gebaut mit <span class="heart" aria-label="Liebe">♥</span> und viel zu vielen Pixeln{/snippet}
					{#snippet en()}© {year} MrXMrQ · Built with <span class="heart" aria-label="love">♥</span> and far too many pixels{/snippet}
				</Both>
			</p>
			<p class="soft">
				<Both>
					{#snippet de()}Kein offizielles Minecraft-Produkt. Nicht von Mojang oder Microsoft genehmigt und nicht mit Mojang oder Microsoft verbunden.{/snippet}
					{#snippet en()}Not an official Minecraft product. Not approved by or associated with Mojang or Microsoft.{/snippet}
				</Both>
			</p>
			<a class="top" href="#top">
				<Both>
					{#snippet de()}Nach oben ↑{/snippet}
					{#snippet en()}Back to top ↑{/snippet}
				</Both>
			</a>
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
		grid-template-columns: minmax(200px, 1.1fr) repeat(2, minmax(250px, 1.5fr)) minmax(120px, 0.7fr);
		gap: 20px 32px;
	}

	@media (max-width: 1060px) {
		.cols {
			grid-template-columns: repeat(2, minmax(0, 1fr));
		}

		.brand {
			grid-column: 1 / -1;
		}

		/* "Mehr" as one row of links under the others */
		.cols nav:last-child {
			grid-column: 1 / -1;
		}

		.cols nav:last-child ul {
			display: flex;
			flex-wrap: wrap;
			gap: 2px 24px;
		}

		/* half the width is too narrow for two fixed columns: two per row where they fit
		   (.cols: stronger than the grid rules further down) */
		.cols .two ul {
			display: flex;
			flex-wrap: wrap;
			gap: 1px 28px;
		}

		.cols .two li {
			flex: 1 0 calc(50% - 14px);
			/* a name moves to the next row as a whole */
			white-space: nowrap;
		}
	}

	@media (max-width: 560px) {
		.cols {
			grid-template-columns: minmax(0, 1fr);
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
		width: fit-content;
		font-size: var(--pix-2);
		line-height: 24px;
		text-transform: uppercase;
		color: var(--grass);
	}

	.cols ul {
		display: grid;
		gap: 1px;
	}

	/* longer lists in two columns keep the footer low */
	.two ul {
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

	h2 a:hover,
	.cols nav a:hover span:not(.tag),
	.cols nav a:hover:not(:has(span)),
	.cols nav a[aria-current='page'] span:not(.tag) {
		text-decoration: underline 2px;
		text-underline-offset: 4px;
	}

	.swatch {
		width: 8px;
		height: 8px;
	}

	.tag {
		padding: 0 5px;
		box-shadow: inset 0 0 0 2px color-mix(in srgb, var(--band-fg) 35%, transparent);
		font-size: 0.7rem;
		font-weight: 800;
		text-transform: uppercase;
		opacity: 0.8;
	}

	.tag.live {
		background: var(--grass);
		color: var(--on-tone);
		box-shadow: none;
		opacity: 1;
	}

	.all {
		color: var(--primary);
	}

	.bugs a {
		font-weight: 700;
		overflow-wrap: anywhere;
	}

	.small:not(.btn) {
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
