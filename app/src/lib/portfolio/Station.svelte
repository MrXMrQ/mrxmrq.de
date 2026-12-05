<script lang="ts">
	import type { Snippet } from 'svelte';
	import { tr } from '$lib/i18n';
	import { reveal } from '$lib/minecraft/reveal';
	import type { Project } from './projects';
	import Stage from './Stage.svelte';

	/**
	 * One project on the path (the snake draws its node beside the heading): the picture that is
	 * put together while scrolling, and the text, which only fades (never moves in a parallax
	 * layer, so the pixel font stays sharp). Every other station is mirrored.
	 */
	let { project, flip = false, children }: { project: Project; flip?: boolean; children?: Snippet } = $props();

	const STATE_TONES = { done: 'grass', stopped: 'gold', live: 'grass', wip: 'sky' } as const;
</script>

<article class="station" class:flip id={project.id} data-tone={project.tone} aria-labelledby="{project.id}-h">
	<header class="head" use:reveal>
		<p class="meta">
			<span class="sticker year">{project.year}</span>
			<span class="when">{project.when} · {project.kind}</span>
		</p>
		<h3 id="{project.id}-h" class="name">{project.name}</h3>
		<p class="lead">{project.lead}</p>
	</header>

	<div class="visual">
		<Stage {project} {flip} />
	</div>

	<div class="body" use:reveal>
		<p class="text">{project.body}</p>
		<ul class="highlights">
			{#each project.highlights as item, i (i)}
				<li>{item}</li>
			{/each}
		</ul>
		<ul class="tech" aria-label={tr('Technik', 'Tech')}>
			{#each project.tech as tech (tech)}
				<li>{tech}</li>
			{/each}
		</ul>
		<p class="status">
			<span class="state" class:pulse={project.state === 'live' || project.state === 'wip'} data-tone={STATE_TONES[project.state]}></span>
			{project.status}
		</p>
		<div class="links">
			<a class="btn" data-tone={project.tone} href={project.repo} target="_blank" rel="noopener noreferrer">{tr('Code auf GitHub ↗', 'Code on GitHub ↗')}</a>
			{#each project.links ?? [] as link (link.href)}
				<a class="more" href={link.href}>{link.label}</a>
			{/each}
		</div>
		{@render children?.()}
	</div>
</article>

<style>
	.station {
		position: relative;
		display: grid;
		grid-template-columns: minmax(0, 13fr) minmax(0, 10fr);
		grid-template-areas:
			'visual head'
			'visual body';
		grid-template-rows: auto 1fr;
		gap: 22px clamp(40px, 5.5vw, 80px);
		align-items: start;
	}

	.station.flip {
		grid-template-columns: minmax(0, 10fr) minmax(0, 13fr);
		grid-template-areas:
			'head visual'
			'body visual';
	}

	.head {
		grid-area: head;
		padding-top: 8px;
	}

	.visual {
		grid-area: visual;
		/* the picture is the anchor of the station: centred a little below the heading */
		padding-top: 24px;
	}

	.body {
		grid-area: body;
	}

	@media (max-width: 900px) {
		.station,
		.station.flip {
			grid-template-columns: minmax(0, 1fr);
			grid-template-areas: 'head' 'visual' 'body';
			grid-template-rows: auto;
			gap: 20px;
		}

		.visual {
			padding-top: 6px;
		}
	}

	.meta {
		display: flex;
		flex-wrap: wrap;
		align-items: center;
		gap: 8px 14px;
		margin: 0 0 18px;
	}

	.year {
		margin: 0 8px 8px 0;
	}

	.when {
		font-size: 0.95rem;
		font-weight: 800;
		letter-spacing: 0.04em;
		text-transform: uppercase;
		color: var(--ink-soft);
		margin-bottom: 8px;
	}

	.name {
		margin: 0;
		font-family: var(--font-display);
		font-size: var(--pix-5);
		font-weight: 400;
		line-height: 46px;
		text-transform: uppercase;
		overflow-wrap: anywhere;
	}

	@media (max-width: 1100px) {
		.name {
			font-size: var(--pix-4);
			line-height: 1;
		}
	}

	@media (max-width: 560px) {
		.name {
			font-size: var(--pix-3);
			line-height: 28px;
		}
	}

	.lead {
		margin: 18px 0 0;
		font-size: clamp(1.2rem, 1.9vw, 1.5rem);
		font-weight: 650;
		line-height: 1.4;
	}

	.text {
		margin: 0;
		font-size: clamp(1.05rem, 1.35vw, 1.17rem);
		line-height: 1.65;
	}

	.highlights {
		display: grid;
		gap: 8px;
		margin: 22px 0 0;
		padding: 0;
		list-style: none;
		font-size: clamp(1.02rem, 1.3vw, 1.12rem);
		font-weight: 600;
	}

	.highlights li {
		display: grid;
		grid-template-columns: 12px minmax(0, 1fr);
		gap: 14px;
		line-height: 1.45;
	}

	/* pixel bullet in the station's tone */
	.highlights li::before {
		content: '';
		width: 12px;
		height: 12px;
		margin-top: 0.42em;
		background: var(--tone);
		box-shadow: var(--outline-thin);
	}

	.tech {
		display: flex;
		flex-wrap: wrap;
		gap: 8px;
		margin: 20px 0 0;
		padding: 0;
		list-style: none;
	}

	.tech li {
		padding: 6px 11px;
		background: var(--white);
		box-shadow: var(--outline-thin);
		margin: 2px;
		font-size: 0.92rem;
		font-weight: 800;
		letter-spacing: 0.02em;
	}

	.status {
		display: flex;
		align-items: center;
		gap: 10px;
		margin: 22px 0 0;
		font-size: 1.05rem;
		font-weight: 700;
		color: var(--ink-soft);
	}

	.state {
		flex: none;
		width: 12px;
		height: 12px;
		background: var(--tone);
		box-shadow: var(--outline-thin);
	}

	.state.pulse {
		animation: blink-soft 1.6s steps(2, jump-none) infinite;
	}

	@keyframes blink-soft {
		50% {
			opacity: 0.35;
		}
	}

	.links {
		display: flex;
		flex-wrap: wrap;
		align-items: center;
		gap: 10px 18px;
		margin-top: 22px;
	}

	.links .btn {
		margin: 0 6px 6px 0;
	}

	.more {
		font-size: 1.08rem;
		font-weight: 800;
		color: var(--ink);
		text-decoration: none;
		box-shadow: inset 0 -3px 0 0 var(--tone);
		transition: box-shadow var(--fast) var(--ease);
	}

	.more:hover {
		box-shadow: inset 0 -1.2em 0 0 color-mix(in srgb, var(--tone) 55%, transparent);
	}
</style>
