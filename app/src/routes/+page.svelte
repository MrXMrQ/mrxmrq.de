<script lang="ts">
	import type { Action } from 'svelte/action';
	import { tr } from '$lib/i18n';
	import BandDeco from '$lib/minecraft/BandDeco.svelte';
	import McHero from '$lib/minecraft/McHero.svelte';
	import { reveal } from '$lib/minecraft/reveal';
	import { LATEST } from '$lib/patchnotes';
	import { PROJECTS } from '$lib/portfolio/projects';
	import { progress } from '$lib/portfolio/scroll';
	import Station from '$lib/portfolio/Station.svelte';

	const GITHUB = 'https://github.com/MrXMrQ';
	const LINKEDIN = 'https://www.linkedin.com/in/marvin-b%C3%A4umer-023b41359/';
	const BITFROST = 'https://bitfrost.mrxmrq.de';
	const BITFROST_GITHUB = 'https://github.com/bitfrost-studio';

	/*
	 * The walk: which stop of the path is at the middle of the screen. -1 is the start (2023),
	 * PROJECTS.length the end ("today"). It colours the backdrop, names the year on the walker and
	 * lights the nodes that have been passed.
	 */
	let active = $state(-1);
	const END = PROJECTS.length;

	// the stops that have begun above the middle of the screen; the last of them is the active one
	const passed = new Set<number>();
	let observer: IntersectionObserver | undefined;
	const stops = new Map<Element, number>();

	const stop: Action<HTMLElement, number> = (node, index) => {
		// the root reaches far above the screen and ends at its middle: a stop intersects it
		// from the moment its top has passed the middle until long after it has left the screen
		observer ??= new IntersectionObserver(
			(entries) => {
				for (const entry of entries) {
					const i = stops.get(entry.target) ?? -1;
					if (entry.isIntersecting) passed.add(i);
					else passed.delete(i);
				}
				active = passed.size ? Math.max(...passed) : -1;
			},
			{ rootMargin: '100000px 0px -50% 0px' }
		);
		stops.set(node, index);
		observer.observe(node);
		return {
			destroy() {
				observer?.unobserve(node);
				stops.delete(node);
				passed.delete(index);
			}
		};
	};

	const year = $derived(active < 0 ? '2023' : active >= END ? tr('Heute', 'Today') : String(PROJECTS[active].year));
	const tone = $derived(active >= 0 && active < END ? PROJECTS[active].tone : undefined);

	const TOOLBOX = $derived([
		{ label: tr('Sprachen', 'Languages'), items: ['Java', 'Python', 'C#', 'TypeScript', 'C++'] },
		{ label: tr('Frameworks & Engines', 'Frameworks & engines'), items: ['Unity', 'SvelteKit', 'React', 'Flask', 'FastAPI'] },
		{ label: tr('Werkzeuge & Hardware', 'Tools & hardware'), items: ['Git', 'Docker', 'Linux', 'Arduino'] }
	]);
</script>

<svelte:head>
	<title>{tr('Marvin · MrXMrQ · Portfolio', 'Marvin · MrXMrQ · Portfolio')}</title>
	<meta
		name="description"
		content={tr(
			'Portfolio von Marvin (MrXMrQ): Spiele, Werkzeuge für das Homelab und Webprojekte, von Galaxy Wars bis Remote Control.',
			'Portfolio of Marvin (MrXMrQ): games, homelab tools and web projects, from Galaxy Wars to Remote Control.'
		)}
	/>
</svelte:head>

<McHero
	tone="gold"
	eyebrow="Portfolio · MrXMrQ"
	title={tr('Hi, ich bin Marvin.', 'Hi, I’m Marvin.')}
	lead={tr(
		'Ich baue Spiele, Werkzeuge für mein Homelab und ab und zu ein Webprojekt. Scroll mit durch meine Projekte, vom ersten Remake bis zu dem, woran ich gerade sitze.',
		'I build games, tools for my homelab and the occasional web project. Scroll along through my projects, from my first remake to what I am working on right now.'
	)}
>
	<div class="actions">
		<a class="btn" data-tone="ender" href="#projekte">{tr('Zu den Projekten ↓', 'To the projects ↓')}</a>
		<a class="btn" href={GITHUB} target="_blank" rel="noopener noreferrer">GitHub ↗</a>
	</div>
</McHero>

<section class="journey" id="projekte" data-tone={tone} aria-labelledby="projekte-h">
	<div class="wrap path" use:progress={{ prop: '--p', mode: 'through' }}>
		<!-- the path: dashed ahead, solid behind; the walker stays at the middle of the screen -->
		<div class="rail" aria-hidden="true">
			<span class="track"></span>
			<span class="fill"></span>
			<span class="walker">
				{#key year}<span class="walker-year">{year}</span>{/key}
			</span>
		</div>

		<header class="intro" use:stop={-1}>
			<span class="node start" class:reached={active >= -1} aria-hidden="true"></span>
			<div use:reveal>
				<h2 id="projekte-h" class="h-band">{tr('Projekte', 'Projects')}</h2>
				<p class="intro-text">
					{tr(
						'Angefangen hat alles 2023 mit kleinen Java-Spielen: erst ein Asteroiden-Ausweicher, dann mein erster Weltraum-Shooter. Seitdem lerne ich am liebsten, indem ich etwas Echtes baue, auch wenn es mal unfertig bleibt. Von hier an geht es Station für Station durch meine wichtigsten Projekte.',
						'It all started in 2023 with small Java games: first an asteroid dodger, then my first space shooter. Since then I learn best by building something real, even if it stays unfinished. From here it goes stop by stop through my main projects.'
					)}
				</p>
			</div>
		</header>

		{#each PROJECTS as project, i (project.id)}
			<div class="stop" use:stop={i}>
				<Station {project} flip={i % 2 === 1} reached={active >= i}>
					{#if project.id === 'mrxmrq'}
						<a class="news" href="/patchnotes/#update-{LATEST.date}">
							<span class="new">{tr('Neu', 'New')}</span>
							<span class="news-text">{tr(LATEST.title[0], LATEST.title[1])}</span>
							<span class="news-go">{tr('Patchnotes →', 'Patch notes →')}</span>
						</a>
					{/if}
				</Station>
			</div>
		{/each}

		<footer class="end" use:stop={END}>
			<span class="node finish" class:reached={active >= END} aria-hidden="true"></span>
			<div use:reveal>
				<p class="end-title">{tr('Fortsetzung folgt\u00a0…', 'To be continued\u00a0…')}</p>
				<p class="end-text">
					{tr('Neue Projekte landen zuerst auf GitHub.', 'New projects land on GitHub first.')}
					<a href={GITHUB} target="_blank" rel="noopener noreferrer">github.com/MrXMrQ ↗</a>
				</p>
			</div>
		</footer>
	</div>
</section>

<section class="band teeth" data-band="night" aria-labelledby="toolbox-h">
	<BandDeco stars seed={21} count={0} />
	<div class="wrap">
		<div class="band-head">
			<div>
				<h2 id="toolbox-h" class="h-band">{tr('Werkzeugkasten', 'Toolbox')}</h2>
				<p class="soft">{tr('Womit ich am meisten baue.', 'What I build with most.')}</p>
			</div>
		</div>

		<div class="toolbox">
			{#each TOOLBOX as group, i (i)}
				<div class="group" style:--i={i} use:reveal>
					<p class="group-label">{group.label}</p>
					<ul class="tags">
						{#each group.items as item (item)}<li>{item}</li>{/each}
					</ul>
				</div>
			{/each}
		</div>

		<div class="grid outro">
			<div class="box" data-tone="amethyst" use:reveal>
				<p class="box-title">BitFrost Studio</p>
				<p>
					{tr(
						'Spiele mache ich inzwischen zusammen mit einem Freund unter BitFrost Studio, einem kleinen Indie-Studio. Unsere Spiele erscheinen dort.',
						'These days I make games together with a friend as BitFrost Studio, a small indie studio. Our games are released there.'
					)}
				</p>
				<div class="box-links">
					<a class="btn" href={BITFROST} target="_blank" rel="noopener noreferrer">{tr('Zur Website ↗', 'To the website ↗')}</a>
					<a class="btn" href={BITFROST_GITHUB} target="_blank" rel="noopener noreferrer">GitHub ↗</a>
				</div>
			</div>
			<div class="box" style:--i={1} use:reveal>
				<p class="box-title">{tr('Kontakt', 'Contact')}</p>
				<p>{tr('Am besten erreichst du mich über GitHub oder LinkedIn.', 'The best way to reach me is GitHub or LinkedIn.')}</p>
				<div class="box-links">
					<a class="btn" data-tone="gold" href={GITHUB} target="_blank" rel="noopener noreferrer">GitHub ↗</a>
					<a class="btn" data-tone="sky" href={LINKEDIN} target="_blank" rel="noopener noreferrer">LinkedIn ↗</a>
				</div>
			</div>
		</div>

		<p class="motto">~Expect the unexpected</p>
	</div>
</section>

<style>
	/* the backdrop of the walk takes on the colour of the project in view */
	@property --walk-bg {
		syntax: '<color>';
		inherits: true;
		initial-value: transparent;
	}

	.actions {
		display: flex;
		flex-wrap: wrap;
		gap: 6px 10px;
		margin-top: 22px;
	}

	.journey {
		--walk-bg: var(--paper);
		/* geometry of the rail: its width and where the track runs in it */
		--rail-w: 120px;
		--rail-x: 52px;
		position: relative;
		padding-block: var(--space-band) calc(var(--space-band) * 1.4);
		background: var(--walk-bg);
		transition: --walk-bg 900ms var(--ease);
		/* pieces fly in from beside the pictures */
		overflow-x: clip;
	}

	.journey[data-tone] {
		--walk-bg: color-mix(in oklab, var(--tone) 17%, var(--paper));
	}

	/* pixel teeth that bite into the hero, in the colour of the walk */
	.journey::before {
		content: '';
		position: absolute;
		inset: calc(var(--teeth) * -1) 0 auto;
		height: var(--teeth);
		background: linear-gradient(90deg, var(--walk-bg) 50%, transparent 0) 0 0 / calc(var(--teeth) * 2) 100%;
		pointer-events: none;
	}

	@media (max-width: 760px) {
		.journey {
			--rail-w: 34px;
			--rail-x: 9px;
		}
	}

	.path {
		position: relative;
		padding-left: calc(var(--gutter) + var(--rail-w));
	}

	/* ---------- the rail ---------- */

	.rail {
		position: absolute;
		top: 18px;
		bottom: 18px;
		left: var(--gutter);
		width: var(--rail-w);
		pointer-events: none;
	}

	.track,
	.fill {
		position: absolute;
		top: 0;
		bottom: 0;
		left: calc(var(--rail-x) - 3px);
		width: 6px;
	}

	/* ahead: stepping stones */
	.track {
		background: repeating-linear-gradient(180deg, color-mix(in srgb, var(--line) 30%, transparent) 0 12px, transparent 0 24px);
	}

	/* behind: solid, up to the walker */
	.fill {
		background: var(--line);
		transform: scaleY(var(--p, 1));
		transform-origin: top;
	}

	/* the walker: the year of the stop in view, always at the middle of the screen */
	.walker {
		position: sticky;
		top: 50vh;
		z-index: 2;
		display: grid;
		place-items: center;
		width: calc(var(--rail-x) * 2);
		translate: 0 -50%;
	}

	.walker-year {
		display: block;
		padding: 6px 8px;
		background: var(--gold);
		color: var(--on-tone);
		font-family: var(--font-display);
		font-size: var(--pix-2);
		line-height: 1;
		text-transform: uppercase;
		box-shadow: var(--bevel), var(--outline), var(--drop);
		animation: step-in 260ms var(--ease) both;
	}

	.journey[data-tone] .walker-year {
		background: var(--tone);
	}

	@keyframes step-in {
		from {
			opacity: 0;
			translate: 0 -10px;
		}
	}

	@media (max-width: 760px) {
		.walker-year {
			width: 14px;
			height: 14px;
			padding: 0;
			overflow: hidden;
			font-size: 0;
			box-shadow: var(--bevel), var(--outline);
		}
	}

	/* the nodes of start and end (the stations draw their own) */
	.node {
		position: absolute;
		top: 10px;
		left: calc(var(--rail-x) - var(--rail-w) - 9px);
		width: 18px;
		height: 18px;
		background: var(--paper);
		box-shadow: var(--outline);
	}

	.node.reached {
		background: var(--gold);
		box-shadow: var(--bevel), var(--outline);
	}

	/* ---------- stops ---------- */

	.intro,
	.end {
		position: relative;
		max-width: 720px;
	}

	.intro {
		margin-bottom: clamp(80px, 12vw, 150px);
	}

	.intro-text {
		margin: 18px 0 0;
		font-size: 1.15rem;
		font-weight: 600;
		line-height: 1.55;
	}

	.stop + .stop {
		margin-top: clamp(110px, 16vw, 210px);
	}

	.end {
		margin-top: clamp(110px, 16vw, 200px);
	}

	.end-title {
		margin: 0;
		font-family: var(--font-display);
		font-size: var(--pix-3);
		line-height: 28px;
		text-transform: uppercase;
	}

	.end-text {
		margin: 12px 0 0;
		font-weight: 600;
	}

	.end-text a {
		font-weight: 800;
		color: var(--ink);
	}

	/* the newest update of the site, in its station */
	.news {
		display: inline-flex;
		flex-wrap: wrap;
		align-items: center;
		gap: 6px 10px;
		margin-top: 22px;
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
		background: var(--grass);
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

	/* ---------- toolbox, studio, contact ---------- */

	.toolbox {
		display: grid;
		grid-template-columns: repeat(3, minmax(0, 1fr));
		gap: 24px;
	}

	@media (max-width: 860px) {
		.toolbox {
			grid-template-columns: minmax(0, 1fr);
			gap: 18px;
		}
	}

	.group-label {
		margin: 0 0 10px;
		font-size: 0.8rem;
		font-weight: 800;
		letter-spacing: 0.06em;
		text-transform: uppercase;
		opacity: 0.78;
	}

	.tags {
		display: flex;
		flex-wrap: wrap;
		gap: 10px;
		margin: 0;
		padding: 0;
		list-style: none;
	}

	.tags li {
		padding: 6px 10px;
		background: rgb(255 255 255 / 0.08);
		box-shadow: 0 0 0 2px rgb(255 255 255 / 0.3);
		margin: 2px;
		font-weight: 800;
	}

	.outro {
		grid-template-columns: repeat(2, minmax(0, 1fr));
		gap: 24px 28px;
		margin-top: clamp(36px, 6vw, 56px);
	}

	@media (max-width: 760px) {
		.outro {
			grid-template-columns: minmax(0, 1fr);
		}
	}

	.box-title {
		margin: 0 0 10px;
		font-family: var(--font-display);
		font-size: var(--pix-3);
		line-height: 28px;
		text-transform: uppercase;
	}

	.box p {
		font-weight: 600;
		line-height: 1.5;
	}

	.box-links {
		display: flex;
		flex-wrap: wrap;
		gap: 6px 12px;
		margin-top: 18px;
	}

	.motto {
		margin: clamp(40px, 6vw, 64px) 0 0;
		font-family: var(--font-display);
		font-size: var(--pix-2);
		line-height: 1;
		text-align: center;
		opacity: 0.7;
	}
</style>
