<script lang="ts">
	import { parallax } from './parallax';

	/**
	 * Faint pixel squares behind a band's content that drift at different depths while
	 * scrolling. Deterministic per `seed`, so every band gets its own pattern.
	 */
	let { seed = 1, count = 7 }: { seed?: number; count?: number } = $props();

	const TONES = ['grass', 'diamond', 'gold', 'redstone', 'lava', 'sky', 'amethyst', 'pink'];
	const SIZES = [16, 24, 32, 48];

	// small deterministic PRNG (mulberry32)
	function random(s: number) {
		return () => {
			s = (s + 0x6d2b79f5) | 0;
			let t = Math.imul(s ^ (s >>> 15), 1 | s);
			t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
			return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
		};
	}

	const squares = $derived.by(() => {
		const rnd = random(seed * 7919);
		return Array.from({ length: count }, (_, i) => ({
			// keep the middle free for the content: squares sit near the left or right edge
			x: i % 2 ? 78 + rnd() * 20 : rnd() * 18,
			y: 8 + rnd() * 80,
			size: SIZES[Math.floor(rnd() * SIZES.length)],
			tone: TONES[Math.floor(rnd() * TONES.length)],
			filled: rnd() > 0.45,
			depth: Math.round((-0.18 + rnd() * 0.5) * 100) / 100
		}));
	});
</script>

<div class="deco" aria-hidden="true">
	{#each squares as sq, i (i)}
		<span class="layer" style:left="{sq.x}%" style:top="{sq.y}%" use:parallax={sq.depth}>
			<span class="sq" class:filled={sq.filled} data-tone={sq.tone} style:--size="{sq.size}px" style:--d="{-i * 0.7}s"></span>
		</span>
	{/each}
</div>

<style>
	.deco {
		position: absolute;
		inset: 0;
		z-index: 0;
		overflow: hidden;
		pointer-events: none;
	}

	.layer {
		position: absolute;
		display: block;
	}

	.sq {
		display: block;
		width: var(--size);
		height: var(--size);
		box-shadow: inset 0 0 0 3px color-mix(in srgb, var(--band-fg) 16%, transparent);
		animation: bob 6s ease-in-out var(--d) infinite;
	}

	.sq.filled {
		background: color-mix(in srgb, var(--tone) 55%, transparent);
		box-shadow:
			inset 0 0 0 3px color-mix(in srgb, var(--band-fg) 22%, transparent),
			6px 6px 0 0 color-mix(in srgb, var(--band-fg) 10%, transparent);
		opacity: 0.55;
	}

	@media (max-width: 560px) {
		.deco {
			opacity: 0.6;
		}
	}
</style>
