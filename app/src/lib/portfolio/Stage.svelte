<script lang="ts">
	import { parallax } from '$lib/minecraft/parallax';
	import Build from './Build.svelte';
	import LedScene from './LedScene.svelte';
	import RemoteScene from './RemoteScene.svelte';
	import SiteScene from './SiteScene.svelte';
	import type { Project } from './projects';
	import { progress } from './scroll';

	/**
	 * The picture of a station: a window with the project's screenshot (or a drawn scene) on a
	 * slab in the project's tone, and a second smaller window in front. It is put together while
	 * it scrolls into view: `progress` writes --a (0 → 1), the window rises into place and the
	 * screenshots put themselves together from pieces flying in from all sides (`Build`); drawn scenes rise piece by piece (every
	 * `.piece` from --dy below, starting at --d). Complete at --a: 1, where everything rests exactly
	 * in place; when it scrolls out at the top it comes apart again the same way (--a back to 0).
	 * Without JS or with reduced motion it is complete from the start.
	 */
	let { project, flip = false }: { project: Project; flip?: boolean } = $props();

	const seed = $derived([...project.id].reduce((n, c) => n * 31 + c.charCodeAt(0), 7) % 100000);
</script>

<div class="stage" class:flip class:has-detail={!!project.detail} data-tone={project.tone} use:progress={{ prop: '--a', from: 0.95, to: 0.3, out: { from: 0.65, to: 0.05 } }}>
	<div class="slab-spot" use:parallax={0.06}>
		<span class="slab piece" style:--dy="160px" style:--d="0.1" style:--len="0.6"></span>
	</div>

	<figure class="win piece main" class:light={project.visual === 'site'} style:--dy="70px" style:--d="0" style:--len="0.22">
		<div class="bar" aria-hidden="true">
			<i></i><i></i><i></i>
			<span class="file">{project.file}</span>
		</div>
		{#if project.visual === 'shots' && project.main}
			<Build src={project.main.src} alt={project.main.alt} ratio={project.main.ratio} {seed} start={0.06} span={0.6} />
		{:else if project.visual === 'leds'}
			<LedScene />
		{:else if project.visual === 'site'}
			<SiteScene />
		{:else if project.visual === 'remote'}
			<RemoteScene />
		{/if}
	</figure>

	{#if project.detail}
		<div class="detail-spot" use:parallax={-0.1}>
			<figure class="win piece detail" style:--dy="160px" style:--d="0.36" style:--len="0.3">
				<div class="bar" aria-hidden="true"><i></i><i></i><i></i></div>
				<Build src={project.detail.src} alt={project.detail.alt} ratio={project.detail.ratio} cols={4} rows={3} seed={seed + 1} start={0.46} span={0.44} />
			</figure>
		</div>
	{/if}
</div>

<style>
	.stage {
		--spread: 1;
		position: relative;
	}

	.stage.has-detail {
		padding-bottom: clamp(56px, 10vw, 120px);
	}

	/*
	 * A piece of the picture: rises from (--dx, --dy) into place while --a passes from --d to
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

	/* the slab in the project's tone behind the window, a little deeper (slower) than it */
	.slab-spot {
		position: absolute;
		inset: 28px -22px 0 34px;
	}

	.stage.has-detail .slab-spot {
		bottom: clamp(56px, 10vw, 120px);
	}

	.flip .slab-spot {
		inset: 28px 34px 0 -22px;
	}

	.slab {
		display: block;
		width: 100%;
		height: 100%;
		background: var(--tone);
		box-shadow: var(--bevel), var(--outline);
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

	/* title bar: three squares and the file name */
	.bar {
		display: flex;
		align-items: center;
		gap: 7px;
		height: 36px;
		padding-inline: 12px;
		background: var(--tone);
		color: var(--on-tone);
		box-shadow:
			var(--bevel),
			inset 0 -3px 0 0 var(--line);
	}

	.bar i {
		width: 12px;
		height: 12px;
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
		font-size: 0.9rem;
		font-weight: 800;
		letter-spacing: 0.04em;
		text-overflow: ellipsis;
		text-transform: uppercase;
		white-space: nowrap;
	}

	.detail-spot {
		position: absolute;
		right: -4%;
		bottom: 0;
		z-index: 2;
		width: 44%;
	}

	.flip .detail-spot {
		right: auto;
		left: -4%;
	}

	.detail .bar {
		height: 24px;
		gap: 5px;
	}

	.detail .bar i {
		width: 9px;
		height: 9px;
	}

	@media (max-width: 560px) {
		.slab-spot {
			inset: 18px -10px 0 18px;
		}

		.flip .slab-spot {
			inset: 18px 18px 0 -10px;
		}

		.detail-spot {
			width: 52%;
			right: -2%;
		}

		.flip .detail-spot {
			left: -2%;
		}
	}
</style>
