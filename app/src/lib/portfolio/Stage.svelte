<script lang="ts">
	import { parallax } from '$lib/minecraft/parallax';
	import LedScene from './LedScene.svelte';
	import RemoteScene from './RemoteScene.svelte';
	import SiteScene from './SiteScene.svelte';
	import type { Project } from './projects';
	import { progress } from './scroll';

	/**
	 * The picture of a station: a window with the project's screenshot (or a drawn scene) on a
	 * slab in the project's tone, and a second smaller window in front. It is put together while
	 * it scrolls into view: `progress` writes --a (0 → 1) and every `.piece` rises from --dy below
	 * into place, starting at --d. The screenshot is cut into vertical strips that lag behind by
	 * different depths, so they line up like layers of a parallax. Complete at --a: 1, where every
	 * piece rests exactly in place; without JS or with reduced motion it is complete from the start.
	 */
	let { project, flip = false }: { project: Project; flip?: boolean } = $props();

	const STRIPS = 6;
	// how far each strip lags (share of the deepest), a wave so neighbours stay close
	const DEPTHS = [0.45, 0.8, 1, 0.75, 0.5, 0.3];

	const strips = $derived(
		Array.from({ length: STRIPS }, (_, k) => {
			const depth = DEPTHS[flip ? STRIPS - 1 - k : k];
			return {
				clip: `inset(0 ${((STRIPS - k - 1) * 100) / STRIPS}% 0 ${(k * 100) / STRIPS}%)`,
				dy: Math.round(60 + depth * 260),
				d: (0.04 + depth * 0.12).toFixed(2)
			};
		})
	);
</script>

<div class="stage" class:flip class:has-detail={!!project.detail} data-tone={project.tone} use:progress={{ prop: '--a', from: 1.05, to: 0.4 }}>
	<div class="slab-spot" use:parallax={0.06}>
		<span class="slab piece" style:--dy="160px" style:--d="0.1" style:--len="0.6"></span>
	</div>

	<figure class="win piece main" class:light={project.visual === 'site'} style:--dy="90px" style:--d="0" style:--len="0.4">
		<div class="bar" aria-hidden="true">
			<i></i><i></i><i></i>
			<span class="file">{project.file}</span>
		</div>
		{#if project.visual === 'shots' && project.main}
			<div class="shot" style:aspect-ratio={project.main.ratio}>
				<img class="base piece" src={project.main.src} alt={project.main.alt} loading="lazy" decoding="async" style:--d="0.82" style:--len="0.14" />
				{#each strips as s, i (i)}
					<span class="strip piece" aria-hidden="true" style:background-image="url({project.main.src})" style:clip-path={s.clip} style:--dy="{s.dy}px" style:--d={s.d} style:--len="0.6"></span>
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
		<div class="detail-spot" use:parallax={-0.1}>
			<figure class="win piece detail" style:--dy="260px" style:--d="0.3" style:--len="0.6">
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

	.shot {
		position: relative;
		background: var(--night);
	}

	.shot img,
	.strip {
		position: absolute;
		inset: 0;
		display: block;
		width: 100%;
		height: 100%;
	}

	/* the whole picture under the strips: it fades in at the end and hides the seams between them */
	.base {
		object-fit: cover;
	}

	.strip {
		background-size: 100% 100%;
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

	.detail img {
		display: block;
		width: 100%;
		height: auto;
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
