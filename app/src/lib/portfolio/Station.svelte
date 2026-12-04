<script lang="ts">
	import type { Snippet } from 'svelte';
	import { tr } from '$lib/i18n';
	import { reveal } from '$lib/minecraft/reveal';
	import type { Project } from './projects';
	import Stage from './Stage.svelte';

	/**
	 * One project on the path: its node on the rail (lit once the walker has passed it), the
	 * picture that is put together while scrolling, and the text, which only fades (never moves
	 * in a parallax layer, so the pixel font stays sharp). Every other station is mirrored.
	 */
	let {
		project,
		flip = false,
		reached = false,
		children
	}: { project: Project; flip?: boolean; reached?: boolean; children?: Snippet } = $props();

	const STATE_TONES = { done: 'grass', stopped: 'gold', live: 'grass', wip: 'sky' } as const;
</script>

<article class="station" class:flip id={project.id} data-tone={project.tone} aria-labelledby="{project.id}-h">
	<span class="node" class:reached aria-hidden="true"></span>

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
		grid-template-columns: minmax(0, 7fr) minmax(0, 5fr);
		grid-template-areas:
			'visual head'
			'visual body';
		grid-template-rows: auto 1fr;
		gap: 18px clamp(32px, 5vw, 64px);
		align-items: start;
	}

	.station.flip {
		grid-template-columns: minmax(0, 5fr) minmax(0, 7fr);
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

	/* the node on the path, left of the station in the rail (see the page for the rail's geometry) */
	.node {
		position: absolute;
		top: 12px;
		left: calc(var(--rail-x) - var(--rail-w) - 9px);
		width: 18px;
		height: 18px;
		background: var(--paper);
		box-shadow: var(--outline);
		transition:
			background-color var(--slow) var(--ease),
			box-shadow var(--slow) var(--ease);
	}

	.node.reached {
		background: var(--tone);
		box-shadow:
			var(--bevel),
			var(--outline),
			0 0 0 9px color-mix(in srgb, var(--tone) 30%, transparent);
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
		font-size: 0.82rem;
		font-weight: 800;
		letter-spacing: 0.04em;
		text-transform: uppercase;
		color: var(--ink-soft);
		margin-bottom: 8px;
	}

	.name {
		margin: 0;
		font-family: var(--font-display);
		font-size: var(--pix-4);
		font-weight: 400;
		line-height: 1;
		text-transform: uppercase;
		overflow-wrap: anywhere;
	}

	@media (max-width: 560px) {
		.name {
			font-size: var(--pix-3);
			line-height: 28px;
		}
	}

	.lead {
		margin: 14px 0 0;
		font-size: 1.15rem;
		font-weight: 650;
		line-height: 1.45;
	}

	.text {
		margin: 0;
		line-height: 1.6;
	}

	.highlights {
		display: grid;
		gap: 8px;
		margin: 18px 0 0;
		padding: 0;
		list-style: none;
		font-weight: 600;
	}

	.highlights li {
		display: grid;
		grid-template-columns: 10px minmax(0, 1fr);
		gap: 12px;
		line-height: 1.45;
	}

	/* pixel bullet in the station's tone */
	.highlights li::before {
		content: '';
		width: 10px;
		height: 10px;
		margin-top: 0.45em;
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
		padding: 4px 9px;
		background: var(--white);
		box-shadow: var(--outline-thin);
		margin: 2px;
		font-size: 0.78rem;
		font-weight: 800;
		letter-spacing: 0.02em;
	}

	.status {
		display: flex;
		align-items: center;
		gap: 10px;
		margin: 20px 0 0;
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
