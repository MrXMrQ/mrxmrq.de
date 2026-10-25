<script lang="ts" module>
	/** 8×8 pixel icons as rects [x, y, w, h]; overlapping rects cut holes (even-odd). */
	const ICONS: Record<string, number[][]> = {
		clock: [[2, 0, 4, 1], [1, 1, 1, 1], [6, 1, 1, 1], [0, 2, 1, 4], [7, 2, 1, 4], [1, 6, 1, 1], [6, 6, 1, 1], [2, 7, 4, 1], [3, 2, 1, 3], [4, 4, 2, 1]],
		diamond: [[2, 1, 4, 1], [1, 2, 6, 1], [0, 3, 8, 1], [1, 4, 6, 1], [2, 5, 4, 1], [3, 6, 2, 1]],
		skull: [[1, 0, 6, 1], [0, 1, 8, 4], [1, 5, 6, 1], [2, 6, 4, 2], [1, 2, 2, 2], [5, 2, 2, 2]],
		pickaxe: [[1, 0, 6, 1], [0, 1, 2, 1], [6, 1, 2, 1], [3, 1, 2, 7]],
		sword: [[3, 0, 2, 5], [1, 5, 6, 1], [3, 6, 2, 1], [2, 7, 4, 1]],
		boot: [[1, 0, 3, 5], [1, 5, 6, 2], [0, 7, 8, 1]],
		totem: [[1, 0, 6, 3], [2, 1, 1, 1], [5, 1, 1, 1], [2, 3, 4, 4], [0, 3, 2, 1], [6, 3, 2, 1], [3, 7, 2, 1]],
		heart: [[1, 1, 2, 1], [5, 1, 2, 1], [0, 2, 8, 2], [1, 4, 6, 1], [2, 5, 4, 1], [3, 6, 2, 1]],
		food: [[3, 0, 4, 1], [2, 1, 6, 3], [3, 4, 4, 1], [2, 4, 1, 1], [1, 5, 1, 1], [0, 6, 2, 1], [1, 7, 1, 1]],
		arrow: [[3, 0, 2, 1], [2, 1, 4, 1], [1, 2, 6, 1], [3, 3, 2, 5]],
		star: [[3, 0, 2, 2], [0, 2, 8, 2], [1, 4, 6, 1], [1, 5, 2, 2], [5, 5, 2, 2]]
	};

	/** Icon per metric id; everything else gets a star. */
	export const METRIC_ICONS: Record<string, string> = {
		playtime: 'clock',
		diamonds: 'diamond',
		deaths: 'skull',
		blocks: 'pickaxe',
		mobkills: 'sword',
		playerkills: 'sword',
		distance: 'boot',
		totems: 'totem',
		damage: 'heart',
		food: 'food',
		jumps: 'arrow'
	};
</script>

<script lang="ts">
	let { name, size = 24 }: { name: string; size?: number } = $props();

	const d = $derived(
		(ICONS[name] ?? ICONS[METRIC_ICONS[name]] ?? ICONS.star)
			.map(([x, y, w, h]) => `M${x} ${y}h${w}v${h}h${-w}z`)
			.join('')
	);
</script>

<svg viewBox="0 0 8 8" width={size} height={size} shape-rendering="crispEdges" aria-hidden="true">
	<path fill="currentColor" fill-rule="evenodd" {d} />
</svg>
