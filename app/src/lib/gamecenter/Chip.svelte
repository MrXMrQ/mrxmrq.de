<script lang="ts" module>
	/** The colour of each chip value (the table's chips: 10 … 1500). */
	export const CHIP_TONES: Record<number, string> = {
		10: 'white',
		20: 'sky',
		50: 'redstone',
		100: 'grass',
		150: 'lava',
		200: 'amethyst',
		500: 'ender',
		1000: 'gold',
		1500: 'diamond'
	};

	/** "1k", "1,5k" on the chip itself; the full value is its label */
	export function chipText(value: number, decimal = ','): string {
		if (value >= 1000) return `${String(value / 1000).replace('.', decimal)}k`;
		return String(value);
	}

	const rects = (list: number[][]) => list.map(([x, y, w, h]) => `M${x} ${y}h${w}v${h}h${-w}z`).join('');
	// 14 × 14 pixels: a round chip, white edge marks, a darker inner ring
	export const BODY = rects([[4, 0, 6, 1], [2, 1, 10, 1], [1, 2, 12, 2], [0, 4, 14, 6], [1, 10, 12, 2], [2, 12, 10, 1], [4, 13, 6, 1]]);
	export const MARKS = rects([[6, 0, 2, 2], [6, 12, 2, 2], [0, 6, 2, 2], [12, 6, 2, 2], [2, 2, 2, 1], [2, 3, 1, 1], [10, 2, 2, 1], [11, 3, 1, 1], [2, 11, 2, 1], [2, 10, 1, 1], [10, 11, 2, 1], [11, 10, 1, 1]]);
	export const RING = rects([[5, 3, 4, 1], [5, 10, 4, 1], [3, 5, 1, 4], [10, 5, 1, 4], [4, 4, 1, 1], [9, 4, 1, 1], [4, 9, 1, 1], [9, 9, 1, 1]]);
</script>

<script lang="ts">
	import { i18n } from '$lib/i18n';

	/**
	 * A pixel casino chip; `size` (or `--size` from outside) is a multiple of 14 so every pixel
	 * stays whole. Below 56 px the value doesn't fit and only the colour tells it (the stack on the
	 * table shows the sum).
	 */
	let { value, size = 56 }: { value: number; size?: number } = $props();
	const tone = $derived(CHIP_TONES[value] ?? 'gold');
	const text = $derived(size >= 56 ? chipText(value, i18n.lang === 'en' ? '.' : ',') : '');
</script>

<span class="chip" data-chip={tone} style:--size="{size}px">
	<svg viewBox="0 0 14 14" width={size} height={size} shape-rendering="crispEdges" aria-hidden="true">
		<path class="body" d={BODY} />
		<path class="marks" d={MARKS} />
		<path class="ring" d={RING} />
	</svg>
	{#if text}<span class="text">{text}</span>{/if}
</span>

<style>
	.chip {
		--c: var(--gold);
		--fg: #16120f;
		position: relative;
		display: inline-grid;
		place-items: center;
		width: var(--size);
		height: var(--size);
		flex: none;
	}

	.chip[data-chip='white'] {
		--c: #f2ece0;
	}
	.chip[data-chip='sky'] {
		--c: var(--sky);
	}
	.chip[data-chip='redstone'] {
		--c: var(--redstone);
	}
	.chip[data-chip='grass'] {
		--c: var(--grass);
	}
	.chip[data-chip='lava'] {
		--c: var(--lava);
	}
	.chip[data-chip='amethyst'] {
		--c: var(--amethyst);
	}
	.chip[data-chip='ender'] {
		--c: #6a2f80;
		--fg: #fff6e0;
	}
	.chip[data-chip='gold'] {
		--c: var(--gold);
	}
	.chip[data-chip='diamond'] {
		--c: var(--diamond);
	}

	svg {
		position: absolute;
		inset: 0;
		width: 100%;
		height: 100%;
		filter: drop-shadow(0 3px 0 rgb(0 0 0 / 0.45));
	}

	.body {
		fill: var(--c);
	}

	.marks {
		fill: #fffaf0;
	}

	.chip[data-chip='white'] .marks {
		fill: #2e62c9;
	}

	.ring {
		fill: color-mix(in srgb, var(--c) 60%, #000);
	}

	.text {
		position: relative;
		color: var(--fg);
		font-family: var(--font-display);
		font-size: var(--pix-2);
		line-height: 18px;
	}
</style>
