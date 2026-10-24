<script lang="ts">
	import { BLOCK_THEMES, type BlockType } from './blocks';
	import FloatingBlock from './FloatingBlock.svelte';
	import { parallax } from './parallax';

	/**
	 * Decoration behind a band's content: blocks that fit the band colour float along the
	 * edges at different depths (some close and big, peeking in from outside, some far and
	 * faded); `stars` adds a twinkling pixel sky (night bands). Deterministic per `seed`.
	 */
	let {
		theme = 'paper',
		seed = 1,
		count = 4,
		stars = false
	}: { theme?: string; seed?: number; count?: number; stars?: boolean } = $props();

	// small deterministic PRNG (mulberry32)
	function random(s: number) {
		return () => {
			s = (s + 0x6d2b79f5) | 0;
			let t = Math.imul(s ^ (s >>> 15), 1 | s);
			t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
			return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
		};
	}

	const types = $derived<BlockType[]>(BLOCK_THEMES[theme] ?? BLOCK_THEMES.paper);

	const blocks = $derived.by(() => {
		const rnd = random(seed * 7919);
		return Array.from({ length: count }, (_, i) => {
			const near = i % 3 === 0;
			const far = i % 3 === 2;
			const size = near ? 96 : far ? 32 : 48 + (rnd() > 0.5 ? 16 : 0);
			const left = i % 2 === 0;
			// near blocks peek in from outside the edge, the others sit in the gutter
			const x = left ? (near ? -4 : 1 + rnd() * 4) : near ? 97 : 93 + rnd() * 4;
			return {
				type: types[Math.floor(rnd() * types.length)],
				size,
				x: `calc(${x.toFixed(1)}% - ${size / 2}px)`,
				y: `${(10 + ((i + 0.5) / count) * 70 + rnd() * 10).toFixed(1)}%`,
				depth: near ? -0.5 - rnd() * 0.2 : far ? 0.45 + rnd() * 0.2 : 0.1 + rnd() * 0.25,
				far,
				small: !near,
				seed: seed * 31 + i
			};
		});
	});

	const sky = $derived.by(() => {
		if (!stars) return [];
		const rnd = random(seed * 104729);
		return Array.from({ length: 46 }, () => ({
			x: (rnd() * 100).toFixed(2),
			y: (rnd() * 100).toFixed(2),
			size: rnd() > 0.8 ? 4 : 2,
			color: rnd() > 0.85 ? 'var(--gold)' : rnd() > 0.8 ? 'var(--sky)' : 'var(--night-fg)',
			dur: (2 + rnd() * 4).toFixed(1),
			delay: (-rnd() * 6).toFixed(1)
		}));
	});
</script>

<div class="deco" aria-hidden="true">
	{#if stars}
		<!-- the whole sky moves as one far layer -->
		<div class="sky" use:parallax={0.35}>
			{#each sky as star, i (i)}
				<span
					class="star"
					style:left="{star.x}%"
					style:top="{star.y}%"
					style:--s="{star.size}px"
					style:background={star.color}
					style:--dur="{star.dur}s"
					style:--delay="{star.delay}s"
				></span>
			{/each}
		</div>
	{/if}
	{#each blocks as b, i (i)}
		<FloatingBlock type={b.type} size={b.size} x={b.x} y={b.y} depth={b.depth} far={b.far} small={b.small} seed={b.seed} delay={-i * 1.1} />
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

	.sky {
		position: absolute;
		inset: -20% 0;
	}

	.star {
		position: absolute;
		width: var(--s);
		height: var(--s);
		opacity: 0.8;
		animation: twinkle var(--dur) steps(2, jump-none) var(--delay) infinite;
	}

	@keyframes twinkle {
		50% {
			opacity: 0.15;
		}
	}
</style>
