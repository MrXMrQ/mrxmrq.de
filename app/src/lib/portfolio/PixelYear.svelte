<script lang="ts">
	/**
	 * A year as big pixel digits (3 × 5 cells each), drawn as SVG squares: decoration behind the
	 * path, so it may move in a parallax layer (no font, every cell on whole pixels).
	 */
	let { value, cell = 22 }: { value: string; cell?: number } = $props();

	const DIGITS: Record<string, string[]> = {
		'0': ['###', '#.#', '#.#', '#.#', '###'],
		'1': ['.#.', '##.', '.#.', '.#.', '###'],
		'2': ['###', '..#', '###', '#..', '###'],
		'3': ['###', '..#', '.##', '..#', '###'],
		'4': ['#.#', '#.#', '###', '..#', '..#'],
		'5': ['###', '#..', '###', '..#', '###'],
		'6': ['###', '#..', '###', '#.#', '###'],
		'7': ['###', '..#', '.#.', '.#.', '.#.'],
		'8': ['###', '#.#', '###', '#.#', '###'],
		'9': ['###', '#.#', '###', '..#', '###']
	};

	const chars = $derived([...value].filter((c) => c in DIGITS));
	// 3 cells per digit, one cell between digits
	const cols = $derived(Math.max(0, chars.length * 4 - 1));
	const d = $derived(
		chars
			.flatMap((ch, k) =>
				DIGITS[ch].flatMap((row, y) => [...row].flatMap((p, x) => (p === '#' ? [`M${k * 4 + x} ${y}h1v1h-1z`] : [])))
			)
			.join('')
	);
</script>

<svg class="pixel-year" width={cols * cell} height={5 * cell} viewBox="0 0 {cols} 5" shape-rendering="crispEdges" aria-hidden="true">
	<path {d} />
</svg>

<style>
	.pixel-year {
		display: block;
	}

	path {
		fill: currentColor;
	}
</style>
