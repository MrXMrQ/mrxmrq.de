<script lang="ts">
	import { fly } from 'svelte/transition';
	import { tr } from '$lib/i18n';
	import Chip from './Chip.svelte';
	import { coins } from './texts';

	/**
	 * The chips of a bet seen from above: one stack per value (the biggest on the left), the
	 * chips of a stack pushed together so a few pixels of each one below still show and the
	 * stack's height can be read. A click on a stack takes its top chip back (`onremove`).
	 */
	let {
		chips,
		size = 48,
		step = 4,
		max = 12,
		onremove
	}: { chips: number[]; size?: number; step?: number; max?: number; onremove?: (value: number) => void } = $props();

	const reduced = typeof matchMedia === 'function' && matchMedia('(prefers-reduced-motion: reduce)').matches;

	const stacks = $derived.by(() => {
		const counts = new Map<number, number>();
		for (const c of chips) counts.set(c, (counts.get(c) ?? 0) + 1);
		return [...counts].sort((a, b) => b[0] - a[0]).map(([value, n]) => ({ value, n }));
	});
</script>

<span class="stacks" style:--size="{size}px" style:--step="{step}px" style:column-gap="{size >= 48 ? 6 : 16}px">
	{#each stacks as s (s.value)}
		{@const shown = Math.min(s.n, max)}
		<button
			type="button"
			class="stack"
			style:height="{size + (shown - 1) * step}px"
			aria-label={tr(`${s.n} × ${coins(s.value)}, einen zurücknehmen`, `${s.n} × ${coins(s.value)}, take one back`)}
			disabled={!onremove}
			onclick={() => onremove?.(s.value)}
		>
			<span class="count">{s.n > 1 ? `${s.n}× ` : ''}{coins(s.value)}</span>
			{#each Array.from({ length: shown }, (_, k) => k) as k (k)}
				<!-- a chip that goes down drops onto its stack -->
				<span class="in-stack" style:bottom="{k * step}px" in:fly={{ y: -18, duration: reduced ? 0 : 180 }}><Chip value={s.value} {size} /></span>
			{/each}
		</button>
	{/each}
</span>

<style>
	.stacks {
		display: inline-flex;
		flex-wrap: wrap;
		align-items: flex-end;
		justify-content: center;
		gap: 8px 6px;
	}

	.stack {
		position: relative;
		width: var(--size);
		/* room for the count below it */
		margin-bottom: 18px;
		padding: 0;
		border: 0;
		background: none;
		color: inherit;
		font: inherit;
		cursor: pointer;
	}

	.stack:disabled {
		cursor: default;
	}

	.stack:focus-visible {
		outline: 3px solid var(--gold);
		outline-offset: 3px;
	}

	.in-stack {
		position: absolute;
		left: 0;
		display: block;
		/* each chip's lower rim shows below the one above it */
		filter: drop-shadow(0 2px 0 rgb(0 0 0 / 0.5));
	}

	.count {
		position: absolute;
		top: calc(100% + 4px);
		left: 50%;
		translate: -50% 0;
		white-space: nowrap;
		font-size: 0.72rem;
		font-weight: 800;
		opacity: 0.85;
	}

	@media (hover: hover) {
		.stack:not(:disabled):hover .in-stack:last-of-type {
			translate: 0 -3px;
		}
	}
</style>
