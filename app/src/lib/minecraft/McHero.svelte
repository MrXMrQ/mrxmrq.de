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

	// on phones a word of 10 Monocraft characters doesn't fit at the hero size: one step smaller
	const longWord = $derived(Math.max(...title.split(/[\s,-]+/).map((w) => w.length)) > 9);
</script>

<section class="band hero" data-tone={tone}>
	<Sky />
	<HeroBlocks />

	<div class="wrap inner">
		<div class="text">
			{#if eyebrow}<p class="eyebrow">{eyebrow}</p>{/if}
			<!-- Monocraft draws a comma at the left of a full cell: pulled in, so ", " reads like one space -->
			<h1 class="h-hero" class:long-word={longWord}>{#each title.split(', ') as part, i (i)}{#if i}<span class="comma">,</span>{' '}{/if}{part}{/each}</h1>
			{#if lead}<p class="lead">{lead}</p>{/if}
			{@render children?.()}
		</div>
		{#if aside}<div class="aside">{@render aside()}</div>{/if}
	</div>
</section>

<style>
	/* 4 of the 9 font pixels, so the letters stay on whole pixels */
	.comma {
		margin-right: calc(-4em / 9);
	}

	@media (max-width: 559px) {
		.long-word {
			font-size: var(--pix-5);
			line-height: 46px;
		}
	}

	.hero {
		overflow: hidden;
		padding-block: clamp(40px, 7vw, 88px) clamp(48px, 7vw, 88px);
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

	/* wide screens with a box beside the text: two columns, the title wraps in its own one. With
	   flex-wrap alone a long title (German "Was ist neu?", "Spielautomat") pushed the box below. */
	@media (min-width: 1280px) {
		.inner:has(> .aside) {
			display: grid;
			grid-template-columns: minmax(0, 1fr) auto;
		}
	}

	/* the text never runs behind the blocks */
	@media (min-width: 761px) {
		.text {
			max-width: min(820px, var(--hero-text-max));
		}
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
