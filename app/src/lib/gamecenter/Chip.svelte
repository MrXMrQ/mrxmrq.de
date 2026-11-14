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

	/**
	 * The chip seen from above, as pixels on a 16 × 16 grid: a dark rim, the edge with white
	 * inserts, a ring and the face in the middle. Worked out once from the distance to the centre,
	 * one path per part (rows of equal cells joined).
	 */
	const N = 16;
	type Part = 'rim' | 'body' | 'stripe' | 'ring' | 'face';

	function partAt(x: number, y: number): Part | null {
		const dx = x + 0.5 - N / 2;
		const dy = y + 0.5 - N / 2;
		const d = Math.hypot(dx, dy);
		if (d > N / 2) return null;
		if (d > N / 2 - 0.9) return 'rim';
		if (d > 5.6) {
			// eight inserts around the edge
			const a = ((Math.atan2(dy, dx) * 180) / Math.PI + 360 + 10) % 45;
			return a < 20 ? 'stripe' : 'body';
		}
		if (d > 4.7) return 'ring';
		return 'face';
	}

	function paths(): Record<Part, string> {
		const runs: Record<Part, string[]> = { rim: [], body: [], stripe: [], ring: [], face: [] };
		for (let y = 0; y < N; y++) {
			let current: Part | null = null;
			let start = 0;
			for (let x = 0; x <= N; x++) {
				const part = x < N ? partAt(x, y) : null;
				if (part === current) continue;
				if (current) runs[current].push(`M${start} ${y}h${x - start}v1h${start - x}z`);
				current = part;
				start = x;
			}
		}
		return {
			rim: runs.rim.join(''),
			body: runs.body.join(''),
			stripe: runs.stripe.join(''),
			ring: runs.ring.join(''),
			face: runs.face.join('')
		};
	}

	export const TOP = paths();
</script>

<script lang="ts">
	import { i18n } from '$lib/i18n';

	/**
	 * A round pixel poker chip seen from above. `size` is a multiple of 16 so every pixel stays
	 * whole (64: 4 px per pixel); from 64 px the value stands on it, smaller chips only show their
	 * colour.
	 */
	let { value, size = 64 }: { value: number; size?: number } = $props();
	const tone = $derived(CHIP_TONES[value] ?? 'gold');
	const text = $derived(size >= 64 ? chipText(value, i18n.lang === 'en' ? '.' : ',') : '');
</script>

<span class="poker-chip" data-chip={tone} style:--size="{size}px">
	<svg viewBox="0 0 16 16" shape-rendering="crispEdges" aria-hidden="true">
		<path class="body" d={TOP.body} />
		<path class="stripe" d={TOP.stripe} />
		<path class="ring" d={TOP.ring} />
		<path class="face" d={TOP.face} />
		<path class="rim" d={TOP.rim} />
	</svg>
	{#if text}<span class="text" class:long={text.length > 3}>{text}</span>{/if}
</span>

<style>
	.poker-chip {
		--c: var(--gold);
		--fg: #16120f;
		--mark: #fffaf0;
		position: relative;
		display: inline-grid;
		place-items: center;
		width: var(--size);
		height: var(--size);
		flex: none;
	}

	svg {
		position: absolute;
		inset: 0;
		width: 100%;
		height: 100%;
	}

	.body {
		fill: var(--c);
	}

	.stripe {
		fill: var(--mark);
	}

	.ring {
		fill: color-mix(in srgb, var(--c) 62%, #000);
	}

	.face {
		fill: color-mix(in srgb, var(--c) 82%, #fff);
	}

	.rim {
		fill: color-mix(in srgb, var(--c) 45%, #000);
	}

	.text {
		position: relative;
		color: var(--fg);
		font-family: var(--font-display);
		font-size: var(--pix-2);
		line-height: 18px;
	}

	/* "1,5k": Monocraft leaves room between letters; taking 2 px keeps it on the chip, on whole pixels */
	.text.long {
		letter-spacing: calc(var(--pix-2) / -9);
	}

	.poker-chip[data-chip='white'] {
		--c: #ece4d4;
		--mark: #2e62c9;
	}
	.poker-chip[data-chip='sky'] {
		--c: var(--sky);
	}
	.poker-chip[data-chip='redstone'] {
		--c: var(--redstone);
	}
	.poker-chip[data-chip='grass'] {
		--c: var(--grass);
	}
	.poker-chip[data-chip='lava'] {
		--c: var(--lava);
	}
	.poker-chip[data-chip='amethyst'] {
		--c: var(--amethyst);
	}
	.poker-chip[data-chip='ender'] {
		--c: #6a2f80;
		--fg: #fff6e0;
	}
	.poker-chip[data-chip='ender'] .face {
		fill: #7d3a96;
	}
	.poker-chip[data-chip='gold'] {
		--c: var(--gold);
	}
	.poker-chip[data-chip='diamond'] {
		--c: var(--diamond);
	}
</style>
