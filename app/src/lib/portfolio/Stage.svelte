<script lang="ts">
	import { parallax } from '$lib/minecraft/parallax';
	import LedScene from './LedScene.svelte';
	import RemoteScene from './RemoteScene.svelte';
	import SiteScene from './SiteScene.svelte';
	import type { Project } from './projects';
	import { progress } from './scroll';

	/**
	 * The picture of a station: a window with the project's screenshot (or a drawn scene), a second
	 * smaller window and a few blocks in the project's tone. It is put together while it scrolls
	 * into view: `progress` writes --a (0 → 1) and every `.piece` flies from its offset (--dx, --dy)
	 * into place, starting at --d. Complete at --a: 1, where every piece rests exactly in place;
	 * without JS or with reduced motion it is complete from the start.
	 */
	let { project, flip = false }: { project: Project; flip?: boolean } = $props();

	// the screenshot falls apart into COLS × ROWS tiles that fly in from around it
	const COLS = 4;
	const ROWS = 3;

	// small deterministic PRNG (mulberry32), so server and browser draw the same tiles
	function random(s: number) {
		return () => {
			s = (s + 0x6d2b79f5) | 0;
			let t = Math.imul(s ^ (s >>> 15), 1 | s);
			t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
			return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
		};
	}

	const seed = $derived([...project.id].reduce((n, c) => n * 31 + c.charCodeAt(0), 7));

	const tiles = $derived.by(() => {
		const rnd = random(seed);
		const out = [];
		for (let r = 0; r < ROWS; r++) {
			for (let c = 0; c < COLS; c++) {
				out.push({
					// clip-path inset: top right bottom left, in % of the picture
					clip: `inset(${(r * 100) / ROWS}% ${((COLS - c - 1) * 100) / COLS}% ${((ROWS - r - 1) * 100) / ROWS}% ${(c * 100) / COLS}%)`,
					// outwards from the middle and a little from below: the picture rises into place
					dx: Math.round((c - (COLS - 1) / 2) * 120 + (rnd() - 0.5) * 90),
					dy: Math.round((r - (ROWS - 1) / 2) * 100 + 130 + rnd() * 110),
					d: (0.08 + rnd() * 0.34).toFixed(2)
				});
			}
		}
		return out;
	});

	// blocks around the window: corner, size, offset and depth (parallax) per block
	const blocks = $derived.by(() => {
		const rnd = random(seed * 13);
		// above the window's top corners and below its bottom left corner, never over the picture
		const spots = [
			{ x: -3, y: -9 },
			{ x: 84, y: -12 },
			{ x: 6, y: 90 }
		];
		return spots.map((spot, i) => ({
			...spot,
			size: [24, 16, 16][i],
			filled: true,
			depth: [-0.18, 0.12, -0.3][i],
			dx: Math.round((rnd() - 0.5) * 160),
			dy: Math.round(100 + rnd() * 80),
			d: (0.1 + i * 0.12).toFixed(2)
		}));
	});
</script>

<div class="stage" class:flip class:has-detail={!!project.detail} data-tone={project.tone} use:progress={{ prop: '--a', from: 1.05, to: 0.36 }}>
	<div class="blocks" aria-hidden="true">
		{#each blocks as b, i (i)}
			<span class="spot" style:left="{b.x}%" style:top="{b.y}%" use:parallax={b.depth}>
				<span class="block piece" class:filled={b.filled} style:--size="{b.size}px" style:--dx="{b.dx}px" style:--dy="{b.dy}px" style:--d={b.d}></span>
			</span>
		{/each}
	</div>

	<figure class="win piece main" class:light={project.visual === 'site'} style:--dy="70px" style:--d="0" style:--len="0.3">
		<div class="bar" aria-hidden="true">
			<i></i><i></i><i></i>
			<span class="file">{project.file}</span>
		</div>
		{#if project.visual === 'shots' && project.main}
			<div class="shot" style:aspect-ratio={project.main.ratio}>
				<img class="base piece" src={project.main.src} alt={project.main.alt} loading="lazy" decoding="async" style:--d="0.8" style:--len="0.16" />
				{#each tiles as t, i (i)}
					<span
						class="tile piece"
						aria-hidden="true"
						style:background-image="url({project.main.src})"
						style:clip-path={t.clip}
						style:--dx="{t.dx}px"
						style:--dy="{t.dy}px"
						style:--d={t.d}
					></span>
				{/each}
			</div>
		{:else if project.visual === 'leds'}
			<LedScene />
		{:else if project.visual === 'site'}
			<SiteScene />
		{:else if project.visual === 'remote'}
			<RemoteScene />
		{/if}
	</figure>

	{#if project.detail}
		<div class="detail-spot" use:parallax={-0.08}>
			<figure class="win piece detail" style:--dx={flip ? '-140px' : '140px'} style:--dy="50px" style:--d="0.42" style:--len="0.45">
				<div class="bar" aria-hidden="true"><i></i><i></i><i></i></div>
				<img src={project.detail.src} alt={project.detail.alt} loading="lazy" decoding="async" style:aspect-ratio={project.detail.ratio} />
			</figure>
		</div>
	{/if}
</div>

<style>
	.stage {
		--spread: 1;
		position: relative;
		/* room for the second window hanging off the bottom corner */
		padding-bottom: 0;
	}

	.stage.has-detail {
		padding-bottom: clamp(48px, 9vw, 96px);
	}

	/*
	 * A piece of the picture: flies from (--dx, --dy) into place while --a passes from --d to
	 * --d + --len, easing out (cubic), and fades in on the first part of the way. At --a: 1 the
	 * offset is exactly 0, so screenshots and pixel scenes rest on whole pixels.
	 */
	.stage :global(.piece) {
		--t: clamp(0, (var(--a, 1) - var(--d, 0)) / var(--len, 0.5), 1);
		--r: calc((1 - var(--t)) * (1 - var(--t)) * (1 - var(--t)));
		translate: calc(var(--dx, 0px) * var(--r) * var(--spread)) calc(var(--dy, 0px) * var(--r) * var(--spread));
		opacity: clamp(0, var(--t) * 2.5, 1);
	}

	@media (max-width: 700px) {
		.stage {
			--spread: 0.5;
		}
	}

	/* the background is the one of the pictures: at fractional widths a hairline of it shows
	   between the picture and the outline */
	.win {
		position: relative;
		z-index: 1;
		margin: 0 calc(var(--px) * 3) calc(var(--px) * 3) var(--px);
		background: var(--night);
		box-shadow: var(--outline), var(--drop);
	}

	.win.light {
		background: var(--paper);
	}

	/* title bar: three tone squares and the file name */
	.bar {
		display: flex;
		align-items: center;
		gap: 6px;
		height: 30px;
		padding-inline: 10px;
		background: var(--tone);
		color: var(--on-tone);
		box-shadow:
			var(--bevel),
			inset 0 -3px 0 0 var(--line);
	}

	.bar i {
		width: 10px;
		height: 10px;
		background: var(--white);
		box-shadow: var(--outline-thin);
		margin-right: 2px;
	}

	.bar i:nth-child(2) {
		background: color-mix(in oklab, var(--white) 55%, var(--tone));
	}

	.bar i:nth-child(3) {
		background: color-mix(in oklab, var(--white) 20%, var(--tone));
	}

	.file {
		margin-left: 8px;
		overflow: hidden;
		font-size: 0.78rem;
		font-weight: 800;
		letter-spacing: 0.04em;
		text-overflow: ellipsis;
		text-transform: uppercase;
		white-space: nowrap;
	}

	.shot {
		position: relative;
		overflow: visible;
		background: var(--night);
	}

	.shot img,
	.tile {
		position: absolute;
		inset: 0;
		display: block;
		width: 100%;
		height: 100%;
	}

	/* the whole picture under the tiles: it fades in at the end and hides the seams between them */
	.base {
		object-fit: cover;
	}

	.tile {
		background-size: 100% 100%;
	}

	.detail-spot {
		position: absolute;
		right: -2%;
		bottom: 0;
		z-index: 2;
		width: 46%;
	}

	.flip .detail-spot {
		right: auto;
		left: -2%;
	}

	.detail img {
		display: block;
		width: 100%;
		height: auto;
	}

	.detail .bar {
		height: 22px;
		gap: 4px;
	}

	.detail .bar i {
		width: 8px;
		height: 8px;
	}

	.blocks {
		position: absolute;
		inset: 0;
		pointer-events: none;
	}

	.spot {
		position: absolute;
		display: block;
	}

	.block {
		display: block;
		width: var(--size);
		height: var(--size);
		box-shadow: inset 0 0 0 3px var(--line);
		animation: bob 6s ease-in-out infinite;
	}

	.block.filled {
		background: var(--tone);
		box-shadow:
			var(--bevel),
			inset 0 0 0 3px var(--line),
			4px 4px 0 0 var(--hard);
	}

	.spot:nth-child(2) .block {
		animation-delay: -2s;
	}

	.spot:nth-child(3) .block {
		animation-delay: -4s;
	}

	/* stacked under the heading: the upper blocks would sit on its text */
	@media (max-width: 900px) {
		.spot:not(:last-child) {
			display: none;
		}
	}

	@media (max-width: 560px) {
		.detail-spot {
			width: 52%;
			right: -1%;
		}

		.flip .detail-spot {
			left: -1%;
		}
	}
</style>
