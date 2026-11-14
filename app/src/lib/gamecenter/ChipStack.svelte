<script lang="ts" module>
	const rects = (list: number[][]) => list.map(([x, y, w, h]) => `M${x} ${y}h${w}v${h}h${-w}z`).join('');

	// a chip from the side on a 14-wide grid, three rows: top, the edge with two inserts, the dark bottom
	const SIDE_BODY = rects([[1, 0, 12, 1], [0, 1, 3, 1], [5, 1, 4, 1], [11, 1, 3, 1]]);
	const SIDE_MARK = rects([[3, 1, 2, 1], [9, 1, 2, 1]]);
	const SIDE_LOW = rects([[1, 2, 12, 1]]);

	// the top chip's face, an ellipse 14 × 6 with its rim and four inserts
	const FACE = rects([[3, 0, 8, 1], [1, 1, 12, 1], [0, 2, 14, 2], [1, 4, 12, 1], [3, 5, 8, 1]]);
	const FACE_RIM = rects([[3, 0, 8, 1], [1, 1, 2, 1], [11, 1, 2, 1], [0, 2, 1, 2], [13, 2, 1, 2], [1, 4, 2, 1], [11, 4, 2, 1], [3, 5, 8, 1]]);
	const FACE_MARK = rects([[6, 1, 2, 1], [6, 4, 2, 1], [2, 2, 1, 2], [11, 2, 1, 2]]);
	const FACE_IN = rects([[5, 2, 4, 2]]);
</script>

<script lang="ts">
	import { CHIP_TONES } from './Chip.svelte';

	/**
	 * Chips lying on the table, seen from the side: one tower with the biggest chips at the bottom,
	 * at most `max` high (more start a second tower beside it). `unit` is the size of one pixel.
	 */
	let { chips, unit = 4, max = 8 }: { chips: number[]; unit?: number; max?: number } = $props();

	/** towers from left to right, each listed from its top chip down */
	const towers = $derived.by(() => {
		const sorted = [...chips].sort((a, b) => b - a);
		const out: number[][] = [];
		for (let i = 0; i < sorted.length; i += max) out.push(sorted.slice(i, i + max).reverse());
		return out;
	});
</script>

<span class="towers">
	{#each towers as tower, t (t)}
		<svg
			class="tower"
			viewBox="0 0 14 {3 * tower.length + 3}"
			width={14 * unit}
			height={(3 * tower.length + 3) * unit}
			shape-rendering="crispEdges"
			aria-hidden="true"
		>
			{#each tower as value, k (k)}
				<g data-chip={CHIP_TONES[value] ?? 'gold'} transform="translate(0 {3 + 3 * k})">
					<path class="body" d={SIDE_BODY} />
					<path class="mark" d={SIDE_MARK} />
					<path class="rim" d={SIDE_LOW} />
				</g>
			{/each}
			<g data-chip={CHIP_TONES[tower[0]] ?? 'gold'}>
				<path class="body" d={FACE} />
				<path class="in" d={FACE_IN} />
				<path class="mark" d={FACE_MARK} />
				<path class="rim" d={FACE_RIM} />
			</g>
		</svg>
	{/each}
</span>

<style>
	.towers {
		display: inline-flex;
		align-items: flex-end;
		gap: 6px;
	}

	.tower {
		flex: none;
		overflow: visible;
		filter: drop-shadow(4px 0 0 rgb(0 0 0 / 0.3));
	}

	g {
		--c: var(--gold);
		--mark: #fffaf0;
	}

	.body {
		fill: var(--c);
	}

	.in {
		fill: color-mix(in srgb, var(--c) 82%, #fff);
	}

	.mark {
		fill: var(--mark);
	}

	.rim {
		fill: color-mix(in srgb, var(--c) 45%, #000);
	}

	g[data-chip='white'] {
		--c: #ece4d4;
		--mark: #2e62c9;
	}
	g[data-chip='sky'] {
		--c: var(--sky);
	}
	g[data-chip='redstone'] {
		--c: var(--redstone);
	}
	g[data-chip='grass'] {
		--c: var(--grass);
	}
	g[data-chip='lava'] {
		--c: var(--lava);
	}
	g[data-chip='amethyst'] {
		--c: var(--amethyst);
	}
	g[data-chip='ender'] {
		--c: #6a2f80;
	}
	g[data-chip='gold'] {
		--c: var(--gold);
	}
	g[data-chip='diamond'] {
		--c: var(--diamond);
	}
</style>
