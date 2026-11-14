/**
 * The spots of the Pixel-Roulette board (the same as roulette.py `SPOTS`), their labels and where
 * they sit on the board: wide (0 on the left, three rows of numbers, the columns on the right, the
 * dozens and even chances below) and tall for phones (0 on top, twelve rows of three, the columns
 * at the bottom, dozens and even chances on the left).
 */
import { tr } from '$lib/i18n';

export const RED = new Set([1, 3, 5, 7, 9, 12, 14, 16, 18, 19, 21, 23, 25, 27, 30, 32, 34, 36]);

export const colorOf = (n: number): 'green' | 'red' | 'black' => (n === 0 ? 'green' : RED.has(n) ? 'red' : 'black');

const range = (from: number, to: number, step = 1) => Array.from({ length: Math.floor((to - from) / step) + 1 }, (_, i) => from + i * step);

/** which numbers each spot covers */
export const SPOTS: Record<string, number[]> = {
	...Object.fromEntries(range(0, 36).map((n) => [`n${n}`, [n]])),
	red: [...RED],
	black: range(1, 36).filter((n) => !RED.has(n)),
	odd: range(1, 35, 2),
	even: range(2, 36, 2),
	low: range(1, 18),
	high: range(19, 36),
	d1: range(1, 12),
	d2: range(13, 24),
	d3: range(25, 36),
	c1: range(1, 34, 3),
	c2: range(2, 35, 3),
	c3: range(3, 36, 3)
};

/** what a spot pays to one */
export const paysOf = (spot: string) => 36 / SPOTS[spot].length - 1;

export function spotName(spot: string): string {
	if (spot.startsWith('n')) return spot.slice(1);
	const names: Record<string, [string, string]> = {
		red: ['Rot', 'Red'],
		black: ['Schwarz', 'Black'],
		odd: ['Ungerade', 'Odd'],
		even: ['Gerade', 'Even'],
		low: ['1–18', '1–18'],
		high: ['19–36', '19–36'],
		d1: ['1–12', '1–12'],
		d2: ['13–24', '13–24'],
		d3: ['25–36', '25–36'],
		c1: ['2:1', '2:1'],
		c2: ['2:1', '2:1'],
		c3: ['2:1', '2:1']
	};
	return tr(names[spot][0], names[spot][1]);
}

/** a spot in words, for screen readers and the list of wins */
export function spotLabel(spot: string): string {
	if (spot.startsWith('n')) return tr(`Zahl ${spot.slice(1)}`, `Number ${spot.slice(1)}`);
	if (spot.startsWith('c')) return tr(`${spot.slice(1)}. Kolonne`, `column ${spot.slice(1)}`);
	if (spot.startsWith('d')) return tr(`${spot.slice(1)}. Dutzend (${spotName(spot)})`, `dozen ${spot.slice(1)} (${spotName(spot)})`);
	return spotName(spot);
}

/** [row, column, rows spanned, columns spanned] on the wide and the tall board */
export interface Place {
	wide: [number, number, number, number];
	tall: [number, number, number, number];
}

export function placeOf(spot: string): Place {
	if (spot === 'n0') return { wide: [1, 1, 3, 1], tall: [1, 3, 1, 3] };
	if (spot.startsWith('n')) {
		const n = Number(spot.slice(1));
		const third = (n - 1) % 3; // 0: the 1, 4, 7 … row
		return { wide: [3 - third, Math.ceil(n / 3) + 1, 1, 1], tall: [Math.ceil(n / 3) + 1, 3 + third, 1, 1] };
	}
	if (spot.startsWith('c')) {
		const c = Number(spot.slice(1));
		return { wide: [4 - c, 14, 1, 1], tall: [14, 2 + c, 1, 1] };
	}
	if (spot.startsWith('d')) {
		const d = Number(spot.slice(1));
		return { wide: [4, 2 + (d - 1) * 4, 1, 4], tall: [2 + (d - 1) * 4, 2, 4, 1] };
	}
	const order = ['low', 'even', 'red', 'black', 'odd', 'high'];
	const i = order.indexOf(spot);
	return { wide: [5, 2 + i * 2, 1, 2], tall: [2 + i * 2, 1, 2, 1] };
}

export const ALL_SPOTS = [...range(0, 36).map((n) => `n${n}`), 'c3', 'c2', 'c1', 'd1', 'd2', 'd3', 'low', 'even', 'red', 'black', 'odd', 'high'];

/** the seats' colours at the table (markers of the others' chips, the standing) */
export const SEAT_TONES = ['gold', 'sky', 'lava', 'amethyst', 'pink', 'grass'];
