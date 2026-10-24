<script lang="ts">
	import type { Snippet } from 'svelte';

	let {
		eyebrow,
		title,
		lead,
		aside,
		children
	}: {
		eyebrow?: string;
		title: string;
		lead?: string;
		aside?: Snippet;
		children?: Snippet;
	} = $props();
</script>

<section class="hero">
	<div class="wrap inner">
		<div class="text reveal">
			{#if eyebrow}
				<p class="eyebrow mono">{eyebrow}</p>
			{/if}
			<h1>{title}</h1>
			{#if lead}
				<p class="lead">{lead}</p>
			{/if}
			{@render children?.()}
		</div>
		{#if aside}
			<div class="aside reveal" style:--i="2">{@render aside()}</div>
		{/if}
	</div>
</section>

<style>
	.hero {
		position: relative;
		padding-top: clamp(28px, 5vw, 64px);
	}

	/* Subtle pixel dot grid that fades out downwards */
	.hero::before {
		content: '';
		position: absolute;
		inset: 0 0 -40px;
		z-index: -1;
		background-image: radial-gradient(var(--dots) 1.5px, transparent 1.6px);
		background-size: 14px 14px;
		mask-image: linear-gradient(to bottom, #000 0%, transparent 85%);
		-webkit-mask-image: linear-gradient(to bottom, #000 0%, transparent 85%);
		opacity: 0.8;
	}

	.inner {
		display: flex;
		align-items: flex-end;
		justify-content: space-between;
		gap: 16px 32px;
		flex-wrap: wrap;
	}

	.text {
		max-width: 720px;
	}

	.eyebrow {
		display: inline-block;
		margin: 0 0 14px;
		padding: 2px 8px;
		font-size: var(--pix-2);
		line-height: 1;
		background: var(--ink);
		color: var(--paper);
	}

	h1 {
		margin-bottom: 0.35em;
	}

	.lead {
		max-width: 58ch;
		font-size: 1.1rem;
		color: var(--ink-soft);
	}
</style>
