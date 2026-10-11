<script lang="ts">
	import type { Snippet } from 'svelte';

	let {
		eyebrow,
		title,
		lead,
		children
	}: { eyebrow?: string; title: string; lead?: string; children?: Snippet } = $props();
</script>

<section class="hero wrap">
	{#if eyebrow}
		<p class="eyebrow mono">{eyebrow}</p>
	{/if}
	<h1>{title}</h1>
	{#if lead}
		<p class="lead">{lead}</p>
	{/if}
	{@render children?.()}
</section>

<style>
	.hero {
		padding-top: clamp(32px, 6vw, 72px);
	}

	.eyebrow {
		margin: 0 0 12px;
		font-size: 0.85rem;
		color: var(--ink-soft);
	}

	.lead {
		max-width: 60ch;
		font-size: 1.15rem;
		color: var(--ink-soft);
	}
</style>
