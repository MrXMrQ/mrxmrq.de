// 16×16 pixel block textures in the spirit of Minecraft, generated from a seed (no image
// files, no Mojang assets). Each texture is a few SVG paths, one per colour, cached per
// block type and seed.

export type BlockType =
	| 'grass'
	| 'dirt'
	| 'stone'
	| 'sand'
	| 'log'
	| 'planks'
	| 'leaves'
	| 'tnt'
	| 'obsidian'
	| 'amethyst'
	| 'end_stone'
	| 'purpur'
	| 'gold_block'
	| 'diamond_block'
	| 'coal_ore'
	| 'iron_ore'
	| 'gold_ore'
	| 'diamond_ore'
	| 'emerald_ore'
	| 'lapis_ore'
	| 'redstone_ore';

export interface Texture {
	paths: { color: string; d: string }[];
	/** the most used colours, e.g. for break particles */
	colors: string[];
}

type Grid = string[][];
type Weighted = [string, number][];

const N = 16;

function random(seed: number) {
	let s = seed | 0;
	return () => {
		s = (s + 0x6d2b79f5) | 0;
		let t = Math.imul(s ^ (s >>> 15), 1 | s);
		t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
		return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
	};
}

function pick(rnd: () => number, list: Weighted): string {
	const total = list.reduce((s, [, w]) => s + w, 0);
	let r = rnd() * total;
	for (const [color, w] of list) {
		r -= w;
		if (r <= 0) return color;
	}
	return list[0][0];
}

const fill = (fn: (x: number, y: number) => string): Grid =>
	Array.from({ length: N }, (_, y) => Array.from({ length: N }, (_, x) => fn(x, y)));

const noise = (rnd: () => number, list: Weighted) => fill(() => pick(rnd, list));

const STONE: Weighted = [['#8e8e8e', 6], ['#7b7b7b', 3], ['#a2a2a2', 2], ['#6c6c6c', 1]];
const DIRT: Weighted = [['#8e5b36', 6], ['#71462a', 3], ['#a6714a', 2], ['#5c3a22', 1]];
const GRASS: Weighted = [['#5fbf3f', 5], ['#4ca832', 3], ['#72d14e', 2]];

/** Stone with a few clusters of ore in [main, light, dark]. */
function ore(rnd: () => number, [main, light, dark]: string[]): Grid {
	const grid = noise(rnd, STONE);
	const clusters = 4 + Math.floor(rnd() * 2);
	for (let c = 0; c < clusters; c++) {
		const cx = 1 + Math.floor(rnd() * 12);
		const cy = 1 + Math.floor(rnd() * 12);
		const cells = [
			[0, 0, light],
			[1, 0, main],
			[0, 1, main],
			[1, 1, dark],
			...(rnd() > 0.4 ? [[2, 1, main]] : []),
			...(rnd() > 0.5 ? [[1, 2, dark]] : [])
		] as [number, number, string][];
		for (const [dx, dy, color] of cells) grid[cy + dy][cx + dx] = color;
	}
	return grid;
}

/** Solid metal/gem block: light top-left rim, dark bottom-right rim, speckled face. */
function metal(rnd: () => number, [main, light, dark, speck]: string[]): Grid {
	return fill((x, y) => {
		if (x === 0 || y === 0) return light;
		if (x === N - 1 || y === N - 1) return dark;
		if (x === 1 || y === 1) return rnd() > 0.5 ? light : main;
		return rnd() > 0.86 ? speck : main;
	});
}

// 3×5 pixel letters for the TNT label
const LETTERS: Record<string, string[]> = {
	T: ['###', '.#.', '.#.', '.#.', '.#.'],
	N: ['#.#', '###', '###', '#.#', '#.#']
};

const GENERATORS: Record<BlockType, (rnd: () => number) => Grid> = {
	stone: (rnd) => noise(rnd, STONE),
	dirt: (rnd) => noise(rnd, DIRT),
	sand: (rnd) => noise(rnd, [['#e6d59c', 6], ['#d8c585', 3], ['#f1e4b3', 2], ['#c9b673', 1]]),
	grass: (rnd) => {
		const drips = Array.from({ length: N }, () => (rnd() < 0.45 ? 1 + Math.floor(rnd() * 3) : 0));
		return fill((x, y) => (y < 3 + drips[x] ? pick(rnd, GRASS) : pick(rnd, DIRT)));
	},
	log: (rnd) => {
		const columns = Array.from({ length: N }, () => pick(rnd, [['#6b5133', 4], ['#57412a', 3], ['#7f6342', 2]]));
		return fill((x) => (rnd() > 0.82 ? '#45331f' : columns[x]));
	},
	planks: (rnd) => {
		const seams = [0, 1, 2, 3].map(() => 2 + Math.floor(rnd() * 12));
		return fill((x, y) => {
			if (y % 4 === 3) return '#7c5c33';
			if (x === seams[Math.floor(y / 4)]) return '#8a6739';
			return pick(rnd, [['#b8925a', 6], ['#a8834e', 3], ['#c8a46a', 2]]);
		});
	},
	leaves: (rnd) => noise(rnd, [['#3f9a2c', 5], ['#2f7a20', 4], ['#58b23d', 2], ['#1d4f14', 2]]),
	tnt: (rnd) => {
		const label = 'TNT'
			.split('')
			.map((ch) => LETTERS[ch])
			.reduce((rows, letter, i) => rows.map((r, y) => r + (i ? '.' : '') + letter[y]), ['', '', '', '', '']);
		// red top and bottom, white band with the label in rows 5–9
		return fill((x, y) => {
			if (y >= 4 && y <= 11) {
				if (y === 4 || y === 11) return '#cfcfcf';
				const lx = x - 2;
				return y <= 9 && lx >= 0 && lx < label[0].length && label[y - 5][lx] === '#' ? '#2b2b2b' : '#efefef';
			}
			return x % 4 === 0 ? '#a81e12' : rnd() > 0.85 ? '#f04a38' : '#db2f1f';
		});
	},
	obsidian: (rnd) => noise(rnd, [['#1b1027', 6], ['#2a1a3e', 4], ['#3b275a', 2], ['#5a3d86', 1]]),
	amethyst: (rnd) => noise(rnd, [['#9a5cd0', 5], ['#7b41b0', 3], ['#c18ffc', 3], ['#e4c2ff', 1]]),
	end_stone: (rnd) => noise(rnd, [['#dcdca2', 6], ['#cbcb8c', 3], ['#ececbd', 2], ['#b5b574', 1]]),
	purpur: (rnd) =>
		fill((x, y) =>
			x % 8 === 7 || y % 8 === 7 ? '#82578a' : pick(rnd, [['#a87aaf', 5], ['#9b6ca2', 3], ['#b98cbf', 2]])
		),
	gold_block: (rnd) => metal(rnd, ['#f9d43b', '#fff3a3', '#c9951b', '#ffe76a']),
	diamond_block: (rnd) => metal(rnd, ['#55e3dc', '#c4fffb', '#2a9e97', '#8ff6f0']),
	coal_ore: (rnd) => ore(rnd, ['#2e2e2e', '#4a4a4a', '#161616']),
	iron_ore: (rnd) => ore(rnd, ['#d7ad8f', '#f2d6c2', '#a5775b']),
	gold_ore: (rnd) => ore(rnd, ['#fcdc3c', '#fff6a5', '#c99a1c']),
	diamond_ore: (rnd) => ore(rnd, ['#45e8e8', '#b8fffb', '#1fa7a1']),
	emerald_ore: (rnd) => ore(rnd, ['#2fd66d', '#8dffb6', '#0a8a39']),
	lapis_ore: (rnd) => ore(rnd, ['#2e62c9', '#7aa2ff', '#183c8c']),
	redstone_ore: (rnd) => ore(rnd, ['#ff2b2b', '#ff8a8a', '#a50000'])
};

/** Merges cells of the same colour into one path per colour (runs per row). */
function toPaths(grid: Grid): Texture {
	const byColor = new Map<string, string[]>();
	const counts = new Map<string, number>();
	grid.forEach((row, y) => {
		let x = 0;
		while (x < N) {
			const color = row[x];
			let end = x + 1;
			while (end < N && row[end] === color) end++;
			if (!byColor.has(color)) byColor.set(color, []);
			byColor.get(color)!.push(`M${x} ${y}h${end - x}v1h${x - end}z`);
			counts.set(color, (counts.get(color) ?? 0) + end - x);
			x = end;
		}
	});
	return {
		paths: [...byColor].map(([color, parts]) => ({ color, d: parts.join('') })),
		colors: [...counts].sort((a, b) => b[1] - a[1]).map(([c]) => c).slice(0, 4)
	};
}

const cache = new Map<string, Texture>();

export function blockTexture(type: BlockType, seed = 1): Texture {
	const key = `${type}:${seed}`;
	let texture = cache.get(key);
	if (!texture) {
		texture = toPaths(GENERATORS[type](random(seed * 2654435761)));
		cache.set(key, texture);
	}
	return texture;
}

/** Blocks that fit a band colour. */
export const BLOCK_THEMES: Record<string, BlockType[]> = {
	grass: ['grass', 'leaves', 'log', 'dirt', 'emerald_ore'],
	emerald: ['emerald_ore', 'grass', 'leaves', 'log'],
	diamond: ['diamond_ore', 'diamond_block', 'stone', 'lapis_ore'],
	sky: ['diamond_block', 'lapis_ore', 'stone', 'iron_ore'],
	gold: ['gold_block', 'gold_ore', 'sand', 'planks'],
	lava: ['tnt', 'gold_ore', 'planks', 'redstone_ore'],
	redstone: ['redstone_ore', 'tnt', 'stone', 'iron_ore'],
	amethyst: ['amethyst', 'obsidian', 'purpur', 'diamond_ore'],
	pink: ['amethyst', 'purpur', 'tnt', 'sand'],
	ender: ['obsidian', 'end_stone', 'purpur', 'amethyst'],
	dirt: ['dirt', 'log', 'planks', 'stone'],
	lapis: ['lapis_ore', 'diamond_block', 'stone'],
	night: ['coal_ore', 'iron_ore', 'stone', 'obsidian', 'diamond_ore'],
	paper: ['grass', 'diamond_ore', 'tnt', 'gold_block', 'planks', 'redstone_ore']
};
