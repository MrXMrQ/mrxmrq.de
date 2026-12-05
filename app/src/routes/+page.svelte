<script lang="ts">
	import { tr } from '$lib/i18n';
	import BandDeco from '$lib/minecraft/BandDeco.svelte';
	import McHero from '$lib/minecraft/McHero.svelte';
	import { parallax } from '$lib/minecraft/parallax';
	import { reveal } from '$lib/minecraft/reveal';
	import { LATEST } from '$lib/patchnotes';
	import PixelYear from '$lib/portfolio/PixelYear.svelte';
	import { PROJECTS } from '$lib/portfolio/projects';
	import Snake from '$lib/portfolio/Snake.svelte';
	import Station from '$lib/portfolio/Station.svelte';

	const GITHUB = 'https://github.com/MrXMrQ';
	const LINKEDIN = 'https://www.linkedin.com/in/marvin-b%C3%A4umer-023b41359/';
	const BITFROST = 'https://bitfrost-studio.mrxmrq.de';
	const BITFROST_GITHUB = 'https://github.com/bitfrost-studio';

	/*
	 * The walk: the last stop the snake's head has passed. -1 is the start (2023),
	 * PROJECTS.length the end ("today"). It colours the backdrop and names the year on the walker.
	 */
	let active = $state(-1);
	const END = PROJECTS.length;
	let path: HTMLElement | undefined = $state();

	const year = $derived(active < 0 ? '2023' : active >= END ? tr('Heute', 'Today') : String(PROJECTS[active].year));
	const tone = $derived(active >= 0 && active < END ? PROJECTS[active].tone : undefined);
	// tone of each stop in the order of the page: start, projects, end
	const tones = ['gold', ...PROJECTS.map((p) => p.tone), 'gold'];
	// a big year in the gap before the first project of each year
	const newYear = (i: number) => i === 0 || PROJECTS[i].year !== PROJECTS[i - 1].year;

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
	<div class="wrap path" bind:this={path}>
		<Snake container={path} {tones} {year} onactive={(i) => (active = i)} />

		<header class="intro" data-stop="-1">
			<div class="era intro-era" data-tone="gold" use:parallax={0.12}><PixelYear value="2023" /></div>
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
			<div class="stop" data-stop={i}>
				{#if newYear(i)}
					<div class="era" data-tone={project.tone} use:parallax={0.12}><PixelYear value={String(project.year)} /></div>
				{/if}
				<Station {project} flip={i % 2 === 1}>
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

		<footer class="end" data-stop={END}>
			<div use:reveal>
				<p class="end-title">{tr('Fortsetzung folgt …', 'To be continued …')}</p>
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
						'Spiele mache ich inzwischen zusammen mit einem Freund unter BitFrost Studio, einem kleinen Indie-Studio. Unsere Spiele erscheinen auf bitfrost-studio.mrxmrq.de.',
						'These days I make games together with a friend as BitFrost Studio, a small indie studio. Our games are released on bitfrost-studio.mrxmrq.de.'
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

	@property --walk-tone {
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
		--walk-tone: var(--gold);
		/* the page is wider here, so pictures and text get room */
		--wrap: 1400px;
		/* the lanes the snake runs in, beside the content */
		--lane: 110px;
		position: relative;
		padding-block: var(--space-band) calc(var(--space-band) * 1.4);
		background: var(--walk-bg);
		transition:
			--walk-bg 900ms var(--ease),
			--walk-tone 900ms var(--ease);
		/* pieces rise from below the pictures */
		overflow-x: clip;
		/* layers inside: the big years (-1), the snake (0), the content */
		isolation: isolate;
	}

	.journey[data-tone] {
		--walk-bg: color-mix(in oklab, var(--tone) 17%, var(--paper));
		--walk-tone: var(--tone);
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

	.path {
		position: relative;
		padding-inline: calc(var(--gutter) + var(--lane));
	}

	/* narrower: one lane on the left, the snake runs straight down */
	@media (max-width: 1000px) {
		.journey {
			--lane: 48px;
		}

		.path {
			padding-right: var(--gutter);
		}
	}

	@media (max-width: 560px) {
		.journey {
			--lane: 36px;
		}
	}

	/* ---------- stops ---------- */

	.intro,
	.end {
		position: relative;
	}

	.intro > div,
	.end > div {
		max-width: 760px;
	}

	.intro-text {
		margin: 20px 0 0;
		font-size: clamp(1.15rem, 1.8vw, 1.4rem);
		font-weight: 600;
		line-height: 1.55;
	}

	.stop {
		position: relative;
		margin-top: clamp(190px, 22vw, 320px);
	}

	.end {
		margin-top: clamp(150px, 18vw, 240px);
	}

	/* a big year in the gap before a new year, behind the snake */
	.era {
		position: absolute;
		left: 0;
		right: 0;
		bottom: calc(100% + clamp(40px, 5vw, 80px));
		z-index: -1;
		display: flex;
		justify-content: center;
		color: color-mix(in srgb, var(--tone) 50%, transparent);
		pointer-events: none;
	}

	.intro-era {
		inset: 24px 0 auto auto;
		bottom: auto;
		max-width: none;
		justify-content: flex-end;
	}

	@media (max-width: 1240px) {
		.intro-era {
			display: none;
		}
	}

	@media (max-width: 700px) {
		.era :global(svg) {
			width: 165px;
			height: 75px;
		}
	}

	.end-title {
		margin: 0;
		font-family: var(--font-display);
		font-size: var(--pix-4);
		line-height: 1;
		text-transform: uppercase;
	}

	@media (max-width: 560px) {
		.end-title {
			font-size: var(--pix-3);
			line-height: 28px;
		}
	}

	.end-text {
		margin: 14px 0 0;
		font-size: 1.15rem;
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
		margin-top: 24px;
		padding: 8px 12px 8px 8px;
		background: var(--white);
		color: var(--ink);
		font-size: 1.05rem;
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
		font-size: 0.8rem;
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
		margin: 0 0 12px;
		font-size: 0.92rem;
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
		padding: 8px 13px;
		background: rgb(255 255 255 / 0.08);
		box-shadow: 0 0 0 2px rgb(255 255 255 / 0.3);
		margin: 2px;
		font-size: 1.08rem;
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
		font-size: 1.12rem;
		font-weight: 600;
		line-height: 1.55;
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
