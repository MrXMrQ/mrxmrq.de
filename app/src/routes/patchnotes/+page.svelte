<script lang="ts">
	import { useFooter } from '$lib/footer.svelte';
	import { locale, tr } from '$lib/i18n';
	import BandDeco from '$lib/minecraft/BandDeco.svelte';
	import McHero from '$lib/minecraft/McHero.svelte';
	import PixelIcon from '$lib/minecraft/PixelIcon.svelte';
	import { reveal } from '$lib/minecraft/reveal';
	import { AREAS, KINDS, LATEST, UPDATES, type Area, type Pair, type Update } from '$lib/patchnotes';

	/**
	 * The patch notes: the newest update big on top, every update before it as a timeline below,
	 * filterable by area. The texts live in $lib/patchnotes.ts.
	 */
	const t = (pair: Pair) => tr(pair[0], pair[1]);
	const day = (date: string, month: 'long' | 'short' = 'long') =>
		new Date(`${date}T12:00:00`).toLocaleDateString(locale(), { day: 'numeric', month, year: 'numeric' });
	/** Update N: counted from the first one */
	const number = (u: Update) => UPDATES.length - UPDATES.indexOf(u);
	const AREA = Object.fromEntries(AREAS.map((a) => [a.id, a]));

	const total = UPDATES.reduce((sum, u) => sum + u.changes.length, 0);
	const first = UPDATES[UPDATES.length - 1];

	let area = $state<Area | 'all'>('all');
	const count = (id: Area) => UPDATES.slice(1).filter((u) => u.changes.some((c) => c.area === id)).length;
	const older = $derived(
		UPDATES.slice(1)
			.map((u) => ({ update: u, changes: area === 'all' ? u.changes : u.changes.filter((c) => c.area === area) }))
			.filter((x) => x.changes.length)
	);

	useFooter(() => ({
		links: [
			{ href: '#neu', label: tr('Neuestes Update', 'Latest update') },
			{ href: '#alle', label: tr('Alle Updates', 'All updates') }
		]
	}));
</script>

<svelte:head>
	<title>Patchnotes · mrxmrq</title>
	<meta
		name="description"
		content={tr(
			'Alle Updates von mrxmrq.de: neue Spiele, das Gamecenter, Minecraft-Statistiken und Werkzeuge, das Neueste oben.',
			'Every update of mrxmrq.de: new games, the Gamecenter, Minecraft stats and tools, the newest on top.'
		)}
	/>
</svelte:head>

<McHero
	tone="sky"
	eyebrow="Patchnotes"
	title={tr('Was ist neu?', 'What’s new?')}
	lead={tr('Alles, was sich hier mit der Zeit verändert hat. Das Neueste steht oben.', 'Everything that changed here over time. The newest is on top.')}
>
	<div class="hero-links">
		<a class="btn small" href="#update-{LATEST.date}">{tr('Zum neuesten Update ↓', 'To the latest update ↓')}</a>
	</div>
	{#snippet aside()}
		<div class="box facts" data-tone="gold">
			<p class="eyebrow">{tr('Bisher', 'So far')}</p>
			<ul>
				<li><span class="big num">{UPDATES.length}</span>{tr('Updates', 'updates')}</li>
				<li><span class="big num">{total}</span>{tr('Änderungen', 'changes')}</li>
			</ul>
			<p class="since">{tr(`seit dem ${day(first.date)}`, `since ${day(first.date)}`)}</p>
		</div>
	{/snippet}
</McHero>

{#snippet changeList(changes: Update['changes'])}
	<ul class="changes">
		{#each changes as change, i (i)}
			{@const a = AREA[change.area]}
			<li>
				<span class="kind" data-tone={KINDS[change.kind].tone}>{t(KINDS[change.kind].name)}</span>
				<span class="text">
					<span class="area" data-tone={a.tone}><PixelIcon name={a.icon} size={16} />{t(a.name)}</span>
					{t(change.text)}
				</span>
			</li>
		{/each}
	</ul>
{/snippet}

<section id="neu" class="band teeth" data-band="night" aria-labelledby="latest-h">
	<BandDeco stars seed={61} count={6} />
	<div class="wrap">
		<div class="band-head" use:reveal>
			<div>
				<h2 id="latest-h" class="h-band">{tr('Neuestes Update', 'Latest update')}</h2>
				<p class="soft">{day(LATEST.date)}</p>
			</div>
		</div>
		<article id="update-{LATEST.date}" class="box latest" data-tone={LATEST.tone} use:reveal>
			<header class="latest-head">
				<span class="badge"><PixelIcon name={LATEST.icon} size={32} /></span>
				<span>
					<span class="eyebrow">{tr(`Update ${number(LATEST)}`, `Update ${number(LATEST)}`)} · {day(LATEST.date)}</span>
					<h3 class="latest-title">{t(LATEST.title)}</h3>
				</span>
			</header>
			<p class="summary">{t(LATEST.summary)}</p>
			<div class="paper">{@render changeList(LATEST.changes)}</div>
		</article>
	</div>
</section>

<section id="alle" class="band teeth" aria-labelledby="all-h">
	<BandDeco seed={62} count={4} />
	<div class="wrap">
		<div class="band-head" use:reveal>
			<div>
				<h2 id="all-h" class="h-band">{tr('Alle Updates', 'All updates')}</h2>
				<p class="soft">{tr('Davor, vom Neuesten zum Ältesten', 'Before that, from the newest to the oldest')}</p>
			</div>
		</div>

		<div class="filters" role="radiogroup" aria-label={tr('Nach Bereich filtern', 'Filter by area')}>
			<button class="filter" role="radio" aria-checked={area === 'all'} onclick={() => (area = 'all')}>{tr('Alle', 'All')}</button>
			{#each AREAS as a (a.id)}
				<button class="filter" role="radio" aria-checked={area === a.id} data-tone={a.tone} onclick={() => (area = a.id)}>
					<PixelIcon name={a.icon} size={16} />{t(a.name)} <span class="n">{count(a.id)}</span>
				</button>
			{/each}
		</div>

		<ol class="timeline">
			{#each older as { update, changes } (update.date)}
				<li id="update-{update.date}" class="entry">
					<span class="dot" data-tone={update.tone} aria-hidden="true"><PixelIcon name={update.icon} size={16} /></span>
					<article class="box flat item">
						<header>
							<span class="eyebrow">{tr(`Update ${number(update)}`, `Update ${number(update)}`)} · <time datetime={update.date}>{day(update.date)}</time></span>
							<h3 class="item-title">{t(update.title)}</h3>
							<p class="summary soft-text">{t(update.summary)}</p>
						</header>
						{@render changeList(changes)}
					</article>
				</li>
			{:else}
				<li class="box flat empty">{tr('In diesem Bereich gab es davor nichts.', 'Nothing in this area before that.')}</li>
			{/each}
		</ol>
	</div>
</section>

<style>
	.hero-links {
		display: flex;
		flex-wrap: wrap;
		gap: 4px;
		margin-top: 18px;
	}

	.facts {
		display: grid;
		gap: 10px;
		width: min(320px, 100%);
	}

	.facts p,
	.facts ul {
		margin: 0;
	}

	.facts ul {
		display: grid;
		gap: 6px;
		padding: 0;
		list-style: none;
		font-weight: 800;
	}

	.facts li {
		display: flex;
		align-items: baseline;
		gap: 10px;
	}

	.big {
		min-width: 3ch;
		font-size: var(--pix-4);
		line-height: 36px;
	}

	.since {
		font-weight: 700;
	}

	/* ----- the newest update ----- */
	.latest {
		display: grid;
		gap: 14px;
	}

	.latest-head {
		display: flex;
		align-items: center;
		gap: 16px;
	}

	.badge {
		display: grid;
		place-items: center;
		flex: none;
		width: 64px;
		height: 64px;
		background: var(--night);
		color: var(--tone);
		box-shadow: var(--outline-thin);
	}

	.latest-title {
		margin: 4px 0 0;
		font-family: var(--font-display);
		font-size: var(--pix-4);
		font-weight: 400;
		line-height: 36px;
		text-transform: uppercase;
	}

	@media (max-width: 600px) {
		.latest-title {
			font-size: var(--pix-3);
			line-height: 28px;
		}
	}

	.summary {
		margin: 0;
		font-weight: 700;
	}

	/* the list sits on paper inside the tone box, so it reads like the rest */
	.paper {
		padding: 6px 16px;
		background: var(--white);
		color: var(--ink);
		box-shadow: var(--outline-thin);
	}

	/* ----- one change: kind, area, text ----- */
	.changes {
		display: grid;
		margin: 0;
		padding: 0;
		list-style: none;
	}

	.changes li {
		display: flex;
		align-items: flex-start;
		gap: 12px;
		padding: 10px 0;
	}

	.changes li + li {
		border-top: 2px solid var(--line);
	}

	.kind {
		flex: none;
		min-width: 64px;
		padding: 2px 6px;
		background: var(--tone);
		color: var(--on-tone);
		font-size: 0.72rem;
		font-weight: 900;
		text-align: center;
		text-transform: uppercase;
		box-shadow: var(--bevel), var(--outline-thin);
	}

	.text {
		font-weight: 600;
	}

	.area {
		display: inline-flex;
		align-items: center;
		gap: 4px;
		margin-right: 6px;
		color: color-mix(in srgb, var(--tone) 38%, var(--ink));
		font-size: 0.78rem;
		font-weight: 900;
		text-transform: uppercase;
		vertical-align: 1px;
	}

	.area :global(svg) {
		color: var(--tone);
	}

	/* ----- filters ----- */
	.filters {
		display: flex;
		flex-wrap: wrap;
		gap: 6px;
		margin-bottom: 28px;
	}

	.filter {
		display: inline-flex;
		align-items: center;
		gap: 6px;
		min-height: 36px;
		padding: 4px 12px;
		border: 0;
		background: var(--white);
		color: var(--ink);
		font: inherit;
		font-weight: 800;
		box-shadow: var(--outline-thin);
		cursor: pointer;
	}

	.filter :global(svg) {
		color: var(--tone);
	}

	.filter[aria-checked='true'] {
		background: var(--tone, var(--gold));
		color: var(--on-tone);
		box-shadow: var(--bevel), var(--outline-thin);
	}

	.filter[aria-checked='true'] :global(svg) {
		color: inherit;
	}

	.n {
		font-size: 0.75rem;
		opacity: 0.7;
	}

	/* ----- the timeline ----- */
	.timeline {
		position: relative;
		display: grid;
		gap: 24px;
		margin: 0;
		padding: 0 0 0 52px;
		list-style: none;
	}

	/* the line down the left, from dot to dot */
	.timeline::before {
		content: '';
		position: absolute;
		top: 18px;
		bottom: 18px;
		left: 17px;
		width: 4px;
		background: var(--line);
	}

	.entry {
		position: relative;
		scroll-margin-top: calc(var(--header-h, 72px) + 16px);
	}

	.dot {
		position: absolute;
		top: 14px;
		left: -52px;
		display: grid;
		place-items: center;
		width: 38px;
		height: 38px;
		background: var(--tone);
		color: var(--on-tone);
		box-shadow: var(--bevel), var(--outline-thin);
	}

	.item header {
		display: grid;
		gap: 4px;
		margin-bottom: 6px;
	}

	.item-title {
		margin: 0;
		font-family: var(--font-display);
		font-size: var(--pix-3);
		font-weight: 400;
		line-height: 28px;
		text-transform: uppercase;
	}

	@media (max-width: 600px) {
		.item-title {
			font-size: var(--pix-2);
			line-height: 20px;
		}

		.timeline {
			padding-left: 40px;
		}

		.timeline::before {
			left: 13px;
		}

		.dot {
			left: -40px;
			width: 30px;
			height: 30px;
		}

		.changes li {
			flex-direction: column;
			gap: 6px;
		}
	}

	.soft-text {
		color: var(--ink-soft);
	}

	.latest {
		scroll-margin-top: calc(var(--header-h, 72px) + 16px);
	}

	.empty {
		font-weight: 700;
	}
</style>
