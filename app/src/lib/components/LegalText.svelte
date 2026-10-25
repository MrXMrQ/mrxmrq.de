<script lang="ts">
	import type { Snippet } from 'svelte';

	/** Readable frame for long legal texts (Impressum, Datenschutz). */
	let { children }: { children: Snippet } = $props();
</script>

<div class="wrap section">
	<article class="box legal">{@render children()}</article>
</div>

<style>
	.legal {
		max-width: 820px;
		padding: clamp(20px, 4vw, 40px);
		line-height: 1.65;
	}

	.legal :global(h2) {
		margin: 36px 0 12px;
		font-size: var(--pix-3);
		line-height: 28px;
		text-transform: uppercase;
	}

	.legal :global(h2:first-child) {
		margin-top: 0;
	}

	.legal :global(h3) {
		margin: 24px 0 8px;
		font-size: var(--pix-2);
		line-height: 24px;
		text-transform: uppercase;
	}

	.legal :global(p),
	.legal :global(ul),
	.legal :global(address) {
		margin: 0 0 14px;
		max-width: 70ch;
	}

	.legal :global(address) {
		font-style: normal;
		font-weight: 650;
	}

	.legal :global(ul) {
		padding-left: 22px;
	}

	.legal :global(li) {
		margin-bottom: 6px;
	}

	.legal :global(.table) {
		overflow-x: auto;
		margin: 0 0 16px;
	}

	.legal :global(table) {
		width: 100%;
		border-collapse: collapse;
		font-size: 0.92rem;
	}

	.legal :global(th),
	.legal :global(td) {
		padding: 8px 10px;
		border-top: 2px solid color-mix(in srgb, var(--ink) 10%, transparent);
		text-align: left;
		vertical-align: top;
	}

	.legal :global(th) {
		font-weight: 800;
	}

	.legal :global(code) {
		font-size: 0.88em;
		padding: 1px 4px;
		background: var(--paper-2);
	}

	.legal :global(.updated) {
		margin-top: 32px;
		color: var(--ink-soft);
		font-size: 0.9rem;
	}
</style>
