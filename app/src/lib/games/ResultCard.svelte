<script lang="ts">
	import type { Snippet } from 'svelte';
	import { fmtCountdown } from './format';

	/** The end of a game: solved or not, the figures, sharing, and when the next puzzle comes. */
	let {
		solved,
		label,
		title,
		figures,
		share,
		untilNext,
		children
	}: {
		solved: boolean;
		/** the line above the title; "Gelöst" / "Nicht gelöst" by default */
		label?: string;
		title: string;
		figures: { label: string; value: string }[];
		share?: string;
		/** milliseconds until the next daily puzzle */
		untilNext?: number;
		children?: Snippet;
	} = $props();

	let copied = $state(false);

	async function copy() {
		if (!share) return;
		try {
			await navigator.clipboard.writeText(share);
			copied = true;
			setTimeout(() => (copied = false), 2000);
		} catch {
			copied = false;
		}
	}
</script>

<section class="box result" data-tone={solved ? 'grass' : 'redstone'} aria-live="polite">
	<p class="eyebrow">{label ?? (solved ? 'Gelöst' : 'Nicht gelöst')}</p>
	<h2 class="title">{title}</h2>
	{#if figures.length}
		<dl>
			{#each figures as figure (figure.label)}
				<div>
					<dt>{figure.label}</dt>
					<dd class="num">{figure.value}</dd>
				</div>
			{/each}
		</dl>
	{/if}
	{@render children?.()}
	{#if share}
		<button class="btn small" onclick={copy}>{copied ? 'Kopiert ✓' : 'Ergebnis kopieren'}</button>
	{/if}
	{#if untilNext !== undefined}
		<p class="next">Neues Rätsel in <span class="num">{fmtCountdown(untilNext)}</span></p>
	{/if}
</section>

<style>
	.result {
		animation: rise var(--slow) var(--ease) both;
	}

	.eyebrow {
		margin-bottom: 8px;
	}

	.title {
		margin: 0 0 12px;
		font-size: var(--pix-3);
		line-height: 28px;
		text-transform: uppercase;
	}

	dl {
		display: grid;
		grid-template-columns: repeat(auto-fill, minmax(90px, 1fr));
		gap: 10px;
		margin: 0 0 12px;
	}

	dt {
		font-size: 0.72rem;
		font-weight: 800;
		text-transform: uppercase;
		opacity: 0.75;
	}

	dd {
		margin: 2px 0 0;
		line-height: 1;
	}

	.btn {
		margin-block: 4px 12px;
	}

	.next {
		margin: 4px 0 0;
		font-weight: 700;
	}
</style>
