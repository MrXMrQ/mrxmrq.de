<script lang="ts">
	import { tr } from '$lib/i18n';
	import type { Snippet } from 'svelte';
	import CoinReward from '$lib/gamecenter/CoinReward.svelte';
	import type { RunReward } from '$lib/gamecenter/types';
	import { fmtCountdown } from './format';

	/** The end of a game: solved or not, the figures, the coins, and when the next puzzle comes. */
	let {
		solved,
		label,
		title,
		figures,
		untilNext,
		reward,
		children
	}: {
		solved: boolean;
		/** the line above the title; "Gelöst" / "Nicht gelöst" by default */
		label?: string;
		title: string;
		figures: { label: string; value: string }[];
		/** milliseconds until the next daily puzzle */
		untilNext?: number;
		/** the coins the game brought (an account's run), see gamecenter/CoinReward */
		reward?: RunReward | null;
		children?: Snippet;
	} = $props();

</script>

<section class="box result" data-tone={solved ? 'grass' : 'redstone'} aria-live="polite">
	<p class="eyebrow">{label ?? (solved ? tr('Gelöst', 'Solved') : tr('Nicht gelöst', 'Not solved'))}</p>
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
	<CoinReward {reward} />
	{@render children?.()}
	{#if untilNext !== undefined}
		<p class="next">{tr('Neues Rätsel in', 'New puzzle in')} <span class="num">{fmtCountdown(untilNext)}</span></p>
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


	.next {
		margin: 4px 0 0;
		font-weight: 700;
	}
</style>
