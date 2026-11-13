<script lang="ts">
	import { tr } from '$lib/i18n';
	import PixelIcon from '$lib/minecraft/PixelIcon.svelte';

	/**
	 * Sudoku's hearts in the header: full ones red, lost ones grey. A heart that is lost just now
	 * jolts and fades (the server counts them, sudoku.HEARTS; this only shows them).
	 */
	let { max, left }: { max: number; left: number } = $props();

	// hearts lost since the last change: they get the animation once
	let breaking = $state(new Set<number>());
	let before: number | null = null;
	$effect(() => {
		const now = left;
		if (before !== null && now < before) {
			breaking = new Set(Array.from({ length: before - now }, (_, k) => now + k));
			const timer = setTimeout(() => (breaking = new Set()), 900);
			before = now;
			return () => clearTimeout(timer);
		}
		before = now;
	});
</script>

<div class="stat hearts" class:last={left === 1} role="img" aria-label={tr(`${left} von ${max} Herzen`, `${left} of ${max} hearts`)}>
	<span class="label">{tr('Herzen', 'Hearts')}</span>
	<span class="row">
		{#each Array.from({ length: max }, (_, i) => i) as i (i)}
			<span class="heart" class:full={i < left} class:breaking={breaking.has(i)}><PixelIcon name="heart" size={16} /></span>
		{/each}
	</span>
</div>

<style>
	/* the same box as Stat.svelte */
	.stat {
		display: grid;
		gap: 4px;
		min-width: 76px;
		padding: 8px 12px;
		background: var(--white);
		color: var(--ink);
		box-shadow: var(--outline-thin);
		margin: 2px;
	}

	.label {
		font-size: 0.72rem;
		font-weight: 800;
		line-height: 1;
		letter-spacing: 0.04em;
		text-transform: uppercase;
		opacity: 0.75;
	}

	.row {
		display: flex;
		gap: 4px;
		min-height: 18px;
		align-items: center;
	}

	.heart {
		display: grid;
		color: color-mix(in srgb, var(--ink) 22%, transparent);
	}

	.heart.full {
		color: var(--redstone);
		filter: drop-shadow(1px 1px 0 color-mix(in srgb, var(--redstone) 40%, #000));
	}

	/* the last heart beats */
	.last .heart.full {
		animation: beat 1s steps(2) infinite;
	}

	@keyframes beat {
		50% {
			transform: scale(1.2);
		}
	}

	/* a heart lost just now: it jolts sideways, flashes and fades to grey (never turns) */
	.heart.breaking {
		animation: lose 0.9s ease-out both;
	}

	@keyframes lose {
		0% {
			color: var(--redstone);
			transform: scale(1.5);
		}
		20% {
			translate: -3px 0;
		}
		40% {
			translate: 3px 0;
			color: #fff;
		}
		60% {
			translate: -2px 0;
			color: var(--redstone);
		}
		100% {
			transform: none;
			translate: 0 0;
		}
	}

	@media (prefers-reduced-motion: reduce) {
		.heart.breaking,
		.last .heart.full {
			animation: none;
		}
	}
</style>
