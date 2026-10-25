<script lang="ts">
	import type { Snippet } from 'svelte';
	import HeroBlocks from '$lib/components/HeroBlocks.svelte';
	import Sky from '$lib/components/Sky.svelte';

	/** Coloured page header (Minecraft, Games, Konto) with the day/night sky and floating blocks. */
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
	<Sky />
	<HeroBlocks />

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
