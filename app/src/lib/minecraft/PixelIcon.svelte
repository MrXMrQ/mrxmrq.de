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
		star: [[3, 0, 2, 2], [0, 2, 8, 2], [1, 4, 6, 1], [1, 5, 2, 2], [5, 5, 2, 2]],
		// navigation
		user: [[1, 0, 6, 5], [2, 2, 1, 1], [5, 2, 1, 1], [0, 6, 8, 2]],
		link: [[1, 1, 3, 1], [0, 2, 1, 2], [4, 2, 1, 2], [1, 4, 3, 1], [5, 3, 2, 1], [3, 5, 1, 1], [7, 4, 1, 2], [4, 6, 3, 1]],
		controller: [[1, 1, 6, 1], [0, 2, 8, 4], [0, 6, 2, 1], [6, 6, 2, 1], [1, 3, 3, 1], [2, 2, 1, 3], [5, 3, 1, 1], [6, 4, 1, 1]],
		chevron: [[0, 2, 2, 1], [6, 2, 2, 1], [1, 3, 2, 1], [5, 3, 2, 1], [2, 4, 2, 1], [4, 4, 2, 1], [3, 5, 2, 1]],
		// games
		snake: [[0, 1, 5, 2], [1, 1, 1, 1], [3, 3, 2, 2], [3, 5, 5, 2], [6, 0, 2, 2]],
		tiles: [[0, 2, 2, 4], [3, 2, 2, 4], [6, 2, 2, 4]],
		grid: [[0, 0, 2, 2], [3, 0, 2, 2], [6, 0, 2, 2], [0, 3, 2, 2], [3, 3, 2, 2], [6, 3, 2, 2], [0, 6, 2, 2], [3, 6, 2, 2], [6, 6, 2, 2]],
		puzzle: [[0, 2, 8, 6], [3, 0, 2, 2], [0, 4, 1, 2], [3, 7, 2, 1]],
		dice: [[0, 0, 8, 8], [1, 1, 2, 2], [5, 1, 2, 2], [3, 3, 2, 2], [1, 5, 2, 2], [5, 5, 2, 2]],
		screen: [[0, 1, 8, 6], [1, 2, 6, 4], [3, 2, 1, 4], [4, 3, 1, 2], [2, 7, 4, 1]],
		knight: [[3, 0, 2, 1], [2, 1, 4, 1], [1, 2, 6, 1], [2, 2, 1, 1], [0, 3, 7, 1], [0, 4, 2, 1], [3, 4, 4, 1], [3, 5, 4, 1], [1, 6, 6, 1], [1, 7, 6, 1]],
		// Pixel-Ships commanders: Möwe, Donner, Kompass
		gull: [[0, 1, 1, 1], [7, 1, 1, 1], [0, 2, 2, 1], [6, 2, 2, 1], [1, 3, 2, 1], [5, 3, 2, 1], [2, 4, 4, 1], [3, 5, 2, 1]],
		cannon: [[0, 2, 1, 1], [1, 1, 6, 3], [7, 1, 1, 1], [7, 3, 1, 1], [1, 4, 4, 4], [2, 5, 2, 2], [5, 6, 3, 1]],
		compass: [[2, 0, 4, 1], [1, 1, 1, 1], [6, 1, 1, 1], [0, 2, 1, 4], [7, 2, 1, 4], [1, 6, 1, 1], [6, 6, 1, 1], [2, 7, 4, 1], [5, 2, 1, 1], [4, 3, 1, 1], [3, 4, 1, 1], [2, 5, 1, 1]],
		// extra stats
		cube: [[1, 1, 6, 6], [1, 3, 6, 1]],
		chest: [[0, 1, 8, 6], [0, 3, 8, 1], [3, 3, 2, 1], [1, 7, 6, 1]],
		fish: [[1, 2, 4, 4], [0, 3, 1, 2], [5, 3, 1, 2], [6, 2, 2, 1], [6, 5, 2, 1], [2, 3, 1, 1]],
		wing: [[0, 1, 3, 1], [0, 2, 4, 2], [1, 4, 3, 2], [2, 6, 2, 1], [5, 1, 3, 1], [4, 2, 4, 2], [4, 4, 3, 2], [4, 6, 2, 1]],
		wave: [[0, 2, 2, 1], [2, 1, 2, 1], [4, 2, 2, 1], [6, 1, 2, 1], [0, 5, 2, 1], [2, 4, 2, 1], [4, 5, 2, 1], [6, 4, 2, 1]],
		bed: [[0, 2, 3, 2], [0, 4, 8, 2], [0, 6, 1, 2], [7, 6, 1, 2]],
		cake: [[3, 0, 2, 2], [1, 2, 6, 1], [0, 3, 8, 4], [0, 5, 8, 1]],
		note: [[4, 0, 1, 5], [5, 0, 2, 1], [7, 1, 1, 2], [1, 5, 4, 3]],
		pearl: [[2, 0, 4, 1], [1, 1, 6, 1], [0, 2, 8, 4], [1, 6, 6, 1], [2, 7, 4, 1], [3, 3, 2, 2]],
		rocket: [[3, 0, 2, 1], [2, 1, 4, 4], [1, 5, 6, 1], [3, 6, 2, 2]],
		bell: [[3, 0, 2, 1], [2, 1, 4, 1], [1, 2, 6, 4], [0, 6, 8, 1], [3, 7, 2, 1]],
		book: [[1, 0, 6, 8], [2, 2, 4, 1], [2, 4, 4, 1], [0, 1, 1, 6]],
		emerald: [[2, 0, 4, 1], [1, 1, 6, 6], [2, 7, 4, 1], [3, 2, 2, 4]],
		ladder: [[1, 0, 1, 8], [6, 0, 1, 8], [2, 1, 4, 1], [2, 4, 4, 1], [2, 7, 4, 1]],
		fall: [[3, 0, 2, 5], [1, 5, 6, 1], [2, 6, 4, 1], [3, 7, 2, 1]],
		eye: [[2, 2, 4, 1], [0, 3, 8, 2], [2, 5, 4, 1], [3, 3, 2, 2]],
		shield: [[0, 0, 8, 5], [1, 5, 6, 1], [2, 6, 4, 1], [3, 7, 2, 1], [3, 1, 2, 4]],
		boat: [[3, 0, 1, 4], [4, 1, 2, 2], [0, 4, 8, 2], [1, 6, 6, 1]],
		pencil: [[6, 0, 2, 1], [5, 1, 3, 1], [4, 2, 3, 1], [3, 3, 3, 1], [2, 4, 3, 1], [1, 5, 3, 1], [1, 6, 2, 1], [0, 7, 1, 1]]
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

	/** Icon per extra stat id ("Noch mehr Zahlen"); unknown ones get one for their kind. */
	export const EXTRA_ICONS: Record<string, string> = {
		placed: 'cube',
		animals: 'sword',
		crafted: 'grid',
		pickedUp: 'arrow',
		dropped: 'fall',
		broken: 'pickaxe',
		fish: 'fish',
		damageTaken: 'heart',
		bred: 'heart',
		trades: 'emerald',
		raids: 'shield',
		chests: 'chest',
		enchanted: 'book',
		sleep: 'bed',
		bells: 'bell',
		cake: 'cake',
		noteblocks: 'note',
		pearls: 'pearl',
		fireworks: 'rocket',
		debris: 'cube',
		emeralds: 'emerald',
		walked: 'boot',
		swum: 'wave',
		flown: 'wing',
		ridden: 'boat',
		fallen: 'fall',
		climbed: 'ladder',
		sneak: 'eye',
		alive: 'clock',
		// by kind
		count: 'star',
		distance: 'boot',
		time: 'clock',
		damage: 'heart'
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

<svg viewBox="0 0 8 8" width={size} height={size} shape-rendering="crispEdges" aria-hidden="true" style:flex="none">
	<path fill="currentColor" fill-rule="evenodd" {d} />
</svg>
