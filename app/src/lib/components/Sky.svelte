<script lang="ts">
	import { parallax } from '$lib/minecraft/parallax';

	/**
	 * Day/night sky behind a page header: the square Minecraft sun and a few clouds by day, the
	 * moon and stars by night. Everything follows `--nightfall` (0 day, 1 night; layout.css),
	 * which the theme sets and which transitions, so switching the theme lets the sun set on an
	 * arc while the moon rises and the stars come out, and the other way round. Pure CSS: it is
	 * right before hydration and always matches the theme. One per page (view transition name).
	 */

	// [x %, y %, size px, nightfall at which the star appears]
	const STARS = [
		[4, 18, 2, 0.45], [11, 64, 2, 0.6], [17, 30, 4, 0.5], [24, 80, 2, 0.75], [31, 12, 2, 0.55],
		[38, 52, 2, 0.7], [46, 24, 2, 0.5], [53, 70, 4, 0.8], [58, 14, 2, 0.6], [63, 42, 2, 0.45],
		[69, 86, 2, 0.7], [74, 22, 4, 0.55], [79, 58, 2, 0.65], [86, 36, 2, 0.5], [92, 72, 2, 0.75],
		[96, 16, 2, 0.6]
	];
</script>

<div class="sky" aria-hidden="true">
	<span class="layer stars" use:parallax={0.7}>
		{#each STARS as [x, y, size, at], i (i)}
			<span class="star" style:left="{x}%" style:top="{y}%" style:--s="{size}px" style:--at={at} style:--tw="{2 + (i % 4)}s"></span>
		{/each}
	</span>
	<span class="layer" use:parallax={0.55}>
		<span class="cloud one"></span>
		<span class="cloud two"></span>
	</span>
	<span class="orbit" use:parallax={0.75}>
		<span class="sun"></span>
		<span class="moon"></span>
	</span>
</div>

<style>
	.sky {
		--size: 56px;
		/* how far the sun sinks and the moon rises */
		--arc-x: 44px;
		--arc-y: 170px;
		position: absolute;
		inset: 0;
		z-index: 0;
		overflow: hidden;
		pointer-events: none;
		transition: --nightfall var(--dusk);
	}

	/* the toggle in the header: sky and switch are taken out of the page cross-fade */
	:global(.theme-switch) .sky {
		view-transition-name: sky;
	}

	.layer {
		position: absolute;
		inset: 0;
	}

	/* ----- stars: each one comes out at its own point of the dusk ----- */
	.star {
		position: absolute;
		width: var(--s);
		height: var(--s);
		opacity: clamp(0, (var(--nightfall) - var(--at)) * 4, 0.85);
	}

	.star::after {
		content: '';
		position: absolute;
		inset: 0;
		background: var(--star);
		animation: twinkle var(--tw) steps(2, jump-none) infinite;
	}

	/* ----- Minecraft clouds: flat white slabs that drift and fade at night ----- */
	.cloud {
		position: absolute;
		height: 16px;
		background: var(--cloud);
		opacity: calc(1 - var(--nightfall) * 0.94);
		animation: drift 46s ease-in-out infinite alternate;
	}

	.cloud::before {
		content: '';
		position: absolute;
		bottom: 100%;
		height: 16px;
		background: inherit;
	}

	.cloud.one {
		top: 104px;
		right: calc(9vw + 96px);
		width: 128px;
	}

	.cloud.one::before {
		left: 24px;
		width: 64px;
	}

	.cloud.two {
		top: 52px;
		right: 34%;
		width: 96px;
		animation-duration: 60s;
		animation-delay: -20s;
	}

	.cloud.two::before {
		left: 40px;
		width: 40px;
	}

	/* ----- sun and moon on an arc ----- */
	.orbit {
		position: absolute;
		top: 36px;
		right: clamp(28px, 9vw, 150px);
		width: var(--size);
		height: var(--size);
	}

	.sun,
	.moon {
		position: absolute;
		inset: 0;
	}

	/* the sun goes first at dusk and comes last at dawn, the moon the other way round */
	.sun {
		--t: clamp(0, var(--nightfall) * 1.6, 1);
		background: var(--sun);
		box-shadow:
			inset 0 0 0 7px var(--sun-rim),
			0 0 0 8px var(--sun-glow),
			0 0 0 22px color-mix(in srgb, var(--sun-glow) 45%, transparent);
		translate: calc(var(--t) * var(--arc-x)) calc(var(--t) * var(--t) * var(--arc-y));
		opacity: calc(1 - var(--t) * var(--t));
	}

	.moon {
		--m: clamp(0, var(--nightfall) * 1.6 - 0.6, 1);
		--u: calc(1 - var(--m));
		inset: 4px;
		/* craters */
		background:
			linear-gradient(var(--moon-shade) 0 0) 8px 8px / 12px 12px no-repeat,
			linear-gradient(var(--moon-shade) 0 0) 28px 24px / 8px 8px no-repeat,
			linear-gradient(var(--moon-shade) 0 0) 12px 32px / 6px 6px no-repeat,
			var(--moon);
		box-shadow:
			0 0 0 8px var(--moon-glow),
			0 0 0 22px color-mix(in srgb, var(--moon-glow) 50%, transparent);
		translate: calc(var(--u) * var(--arc-x) * -1) calc(var(--u) * var(--u) * var(--arc-y));
		opacity: var(--m);
	}

	@keyframes drift {
		to {
			transform: translateX(56px);
		}
	}

	@keyframes twinkle {
		50% {
			opacity: 0.2;
		}
	}

	@media (max-width: 760px) {
		.cloud.two {
			display: none;
		}
	}

	@media (max-width: 560px) {
		.sky {
			--size: 40px;
			--arc-x: 28px;
			--arc-y: 120px;
		}

		.orbit {
			top: 18px;
			right: 18px;
		}

		.moon {
			inset: 4px;
			background:
				linear-gradient(var(--moon-shade) 0 0) 6px 6px / 8px 8px no-repeat,
				linear-gradient(var(--moon-shade) 0 0) 20px 16px / 6px 6px no-repeat,
				var(--moon);
		}

		.sun {
			box-shadow:
				inset 0 0 0 5px var(--sun-rim),
				0 0 0 6px var(--sun-glow);
		}

		/* beside the sun, above the header text */
		.cloud.one {
			top: 22px;
			right: 76px;
			width: 80px;
		}

		.cloud.one::before {
			left: 16px;
			width: 40px;
		}
	}
</style>
