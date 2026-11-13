<script lang="ts">
	import { untrack } from 'svelte';

	/**
	 * The Pixel-Pasch party over the dice table: a burst of pixel confetti in the site's tones and a
	 * big banner that rises in. Every new `key` starts it again; the key it is mounted with is the
	 * past (a table built again, the next round) and starts nothing. Decoration only (aria-hidden;
	 * the page announces the text itself); nothing turns, the confetti only moves.
	 */
	let { key, text }: { key: number; text: string } = $props();
	let played = untrack(() => key);

	const TONES = ['gold', 'redstone', 'grass', 'diamond', 'amethyst', 'pink', 'sky', 'lava'];
	const COUNT = 44;

	interface Piece {
		tone: string;
		x: number;
		y: number;
		fall: number;
		size: number;
		delay: number;
	}

	let pieces = $state<Piece[]>([]);
	let shown = $state(0);

	$effect(() => {
		if (!key || key === played) return;
		played = key;
		const still = matchMedia('(prefers-reduced-motion: reduce)').matches;
		pieces = still
			? []
			: Array.from({ length: COUNT }, (_, i) => {
					// spread around the whole circle, a little more upwards
					const angle = (i / COUNT) * Math.PI * 2 + Math.random() * 0.4;
					const reach = 90 + Math.random() * 170;
					return {
						tone: TONES[i % TONES.length],
						x: Math.round(Math.cos(angle) * reach * 1.4),
						y: Math.round(Math.sin(angle) * reach - 60),
						fall: Math.round(120 + Math.random() * 160),
						size: [6, 8, 10, 12][i % 4],
						delay: Math.round(Math.random() * 120)
					};
				});
		shown = key;
		const done = setTimeout(() => {
			shown = 0;
			pieces = [];
		}, 2400);
		return () => clearTimeout(done);
	});
</script>

{#if shown}
	{#key shown}
		<div class="party" aria-hidden="true">
			<div class="flash"></div>
			{#each pieces as p, i (i)}
				<span
					class="bit"
					data-tone={p.tone}
					style:--x="{p.x}px"
					style:--y="{p.y}px"
					style:--fall="{p.fall}px"
					style:--s="{p.size}px"
					style:--d="{p.delay}ms"
				></span>
			{/each}
			<p class="banner">{text}</p>
		</div>
	{/key}
{/if}

<style>
	.party {
		position: absolute;
		inset: 0;
		z-index: 6;
		display: grid;
		/* the banner sits on the table's lower edge, so the five dice stay in sight */
		place-items: end center;
		pointer-events: none;
	}

	/* the table lights up gold twice */
	.flash {
		position: absolute;
		inset: 0;
		box-shadow: inset 0 0 0 6px var(--gold);
		background: color-mix(in srgb, var(--gold) 22%, transparent);
		opacity: 0;
		animation: flash 900ms steps(1) both;
	}

	@keyframes flash {
		0%,
		30%,
		60% {
			opacity: 1;
		}
		15%,
		45%,
		100% {
			opacity: 0;
		}
	}

	/* a square that shoots out from the dice, then falls: translate only, nothing turns */
	.bit {
		position: absolute;
		top: 35%;
		left: 50%;
		width: var(--s);
		height: var(--s);
		background: var(--tone);
		box-shadow: 0 0 0 2px #16120f;
		opacity: 0;
		animation: burst 1600ms cubic-bezier(0.15, 0.7, 0.3, 1) var(--d) both;
	}

	@keyframes burst {
		0% {
			opacity: 1;
			translate: 0 0;
		}
		45% {
			opacity: 1;
			translate: var(--x) var(--y);
		}
		100% {
			opacity: 0;
			translate: calc(var(--x) * 1.15) calc(var(--y) + var(--fall));
		}
	}

	/* Monocraft only at its pixel size and whole pixels: it rises in steps, it is never scaled */
	.banner {
		position: relative;
		margin: 0 0 -26px;
		padding: 12px 18px;
		background: var(--gold);
		color: var(--on-tone);
		box-shadow:
			var(--bevel),
			0 -4px 0 0 #16120f,
			0 4px 0 0 #16120f,
			-4px 0 0 0 #16120f,
			4px 0 0 0 #16120f,
			8px 8px 0 0 rgb(0 0 0 / 0.35);
		font-family: var(--font-display);
		font-size: var(--pix-4);
		line-height: 1;
		text-transform: uppercase;
		white-space: nowrap;
		animation: rise 2400ms steps(1) both;
	}

	@media (max-width: 480px) {
		.banner {
			font-size: var(--pix-3);
			line-height: 28px;
		}
	}

	@keyframes rise {
		0% {
			opacity: 0;
			translate: 0 24px;
		}
		6% {
			opacity: 1;
			translate: 0 12px;
		}
		12%,
		80% {
			opacity: 1;
			translate: 0 0;
		}
		86% {
			opacity: 0.6;
			translate: 0 -8px;
		}
		92%,
		100% {
			opacity: 0;
			translate: 0 -16px;
		}
	}

	@media (prefers-reduced-motion: reduce) {
		.flash {
			animation: none;
		}

		.banner {
			animation: none;
		}
	}
</style>
