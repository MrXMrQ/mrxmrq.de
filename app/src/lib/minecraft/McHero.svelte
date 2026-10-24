<script lang="ts">
	import type { Snippet } from 'svelte';
	import { parallax } from './parallax';

	/** Coloured page header of the Minecraft pages with a few floating pixel blocks. */
	let {
		tone = 'diamond',
		eyebrow,
		title,
		lead,
		children,
		aside
	}: {
		tone?: string;
		eyebrow?: string;
		title: string;
		lead?: string;
		children?: Snippet;
		aside?: Snippet;
	} = $props();
</script>

<section class="band hero" data-tone={tone}>
	<div class="deco" aria-hidden="true">
		<!-- each block on its own depth: big ones rush by, small ones lag behind -->
		<span class="layer" style:--x="8%" style:--y="18%" use:parallax={-0.9}><span class="blk grass" style:--d="0s"></span></span>
		<span class="layer" style:--x="26%" style:--y="62%" use:parallax={-0.45}><span class="blk diamond" style:--d="-1.2s" style:--s="0.7"></span></span>
		<span class="layer" style:--x="2%" style:--y="74%" use:parallax={0.55}><span class="blk gold" style:--d="-2.1s" style:--s="0.55"></span></span>
		<span class="layer" style:--x="34%" style:--y="10%" use:parallax={0.8}><span class="blk redstone" style:--d="-0.6s" style:--s="0.45"></span></span>
	</div>

	<div class="wrap inner">
		<div class="text">
			{#if eyebrow}<p class="eyebrow">{eyebrow}</p>{/if}
			<h1 class="h-hero">{title}</h1>
			{#if lead}<p class="lead">{lead}</p>{/if}
			{@render children?.()}
		</div>
		{#if aside}<div class="aside">{@render aside()}</div>{/if}
	</div>
</section>

<style>
	.hero {
		overflow: hidden;
		padding-block: clamp(40px, 7vw, 88px) clamp(48px, 7vw, 88px);
	}

	/* dot grid like the rest of the site */
	.hero::after {
		content: '';
		position: absolute;
		inset: 0;
		background-image: radial-gradient(color-mix(in srgb, var(--band-fg) 16%, transparent) 1.5px, transparent 1.6px);
		background-size: 16px 16px;
		mask-image: linear-gradient(100deg, transparent 30%, #000 100%);
		-webkit-mask-image: linear-gradient(100deg, transparent 30%, #000 100%);
		pointer-events: none;
	}

	.inner {
		position: relative;
		z-index: 1;
		display: flex;
		flex-wrap: wrap;
		align-items: flex-end;
		justify-content: space-between;
		gap: 24px 40px;
	}

	.text {
		max-width: 820px;
		min-width: 0;
		animation: rise var(--slow) var(--ease) both;
	}

	.lead {
		max-width: 56ch;
		margin: 18px 0 0;
		font-size: clamp(1.1rem, 2.2vw, 1.3rem);
		font-weight: 550;
	}

	.aside {
		animation: rise var(--slow) var(--ease) 120ms both;
	}

	/* ----- floating blocks ----- */
	.deco {
		position: absolute;
		inset: 0 0 0 auto;
		width: min(44%, 520px);
		pointer-events: none;
	}

	.layer {
		position: absolute;
		left: var(--x);
		top: var(--y);
	}

	.blk {
		--size: calc(76px * var(--s, 1));
		--stone: #8b8b8b;
		position: relative;
		display: block;
		width: var(--size);
		height: var(--size);
		box-shadow: var(--outline), var(--drop);
		background-color: var(--stone);
		background-size: 100% 100%;
		image-rendering: pixelated;
		animation: bob 5s ease-in-out var(--d) infinite;
		opacity: 0.95;
	}

	.blk::after {
		content: '';
		position: absolute;
		inset: 0;
		background: linear-gradient(135deg, rgb(255 255 255 / 0.18), transparent 45%, rgb(0 0 0 / 0.16));
	}

	/* ore: stone with coloured specks */
	.diamond,
	.gold,
	.redstone {
		background-image:
			linear-gradient(var(--ore) 0 0), linear-gradient(var(--ore) 0 0), linear-gradient(var(--ore) 0 0),
			linear-gradient(var(--ore) 0 0), linear-gradient(var(--ore) 0 0),
			linear-gradient(#777 0 0), linear-gradient(#9c9c9c 0 0);
		background-size: 18% 18%, 12% 12%, 18% 12%, 12% 18%, 12% 12%, 25% 12%, 12% 25%;
		background-position: 18% 22%, 70% 18%, 60% 62%, 22% 75%, 85% 85%, 40% 45%, 85% 40%;
		background-repeat: no-repeat;
	}

	.diamond {
		--ore: var(--diamond);
	}

	.gold {
		--ore: var(--gold);
	}

	.redstone {
		--ore: var(--redstone);
	}

	/* grass block: green top, dirt below */
	.grass {
		background-image:
			linear-gradient(var(--grass) 0 0), linear-gradient(var(--grass) 0 0), linear-gradient(var(--grass) 0 0),
			linear-gradient(#6b4329 0 0), linear-gradient(#a3714c 0 0), linear-gradient(#6b4329 0 0);
		background-size: 100% 28%, 14% 14%, 14% 22%, 12% 12%, 12% 12%, 14% 12%;
		background-position: 0 0, 14% 38%, 72% 40%, 30% 68%, 76% 80%, 52% 56%;
		background-repeat: no-repeat;
		background-color: #8a5a3b;
	}

	@media (max-width: 760px) {
		.deco {
			width: 50%;
			opacity: 0.5;
		}

		.blk {
			--size: calc(48px * var(--s, 1));
		}
	}

	/* phones: the headline needs the whole width */
	@media (max-width: 560px) {
		.deco {
			display: none;
		}
	}

	/* while the header scrolls away, its text fades a little behind the blocks */
	@supports (animation-timeline: view()) {
		.text {
			animation:
				rise var(--slow) var(--ease) both,
				hero-out linear both;
			animation-timeline: auto, view();
			animation-range: normal, exit 0% exit 100%;
		}

		@keyframes hero-out {
			to {
				opacity: 0.25;
			}
		}
	}
</style>
