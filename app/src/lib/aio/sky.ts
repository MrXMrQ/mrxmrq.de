import { abgr, BAYER, random, ramp } from './pixels';

/**
 * The sky behind the black hole: one square of nebula, planets and a galaxy that repeats seamlessly
 * and drifts past, and the stars in front of it, which are a list because they pass by much faster
 * than a scene pixel at a time. Both go through the lens, so what passes the hole gets bent.
 */

export const TILE = 512;
const MASK = TILE - 1;

const NEBULA_A = ramp(['#04050d', '#0a0a20', '#141238', '#231651', '#3a1b6e', '#5a2385'], 8);
const NEBULA_B = ramp(['#04050d', '#051220', '#08202f', '#0d3442', '#165053'], 6);

/** A star of the sky; the brighter, the closer, the faster. */
export type SkyStar = { x: number; y: number; color: string; speed: number; big: boolean };

const STAR_COLORS = ['#4a4f82', '#7f86bd', '#d8dcff', '#ffd9ae', '#a9cdff'];
const STAR_SPEEDS = [1.3, 2.2, 3.4, 3.4, 3.4];
const BIG_STAR_SPEED = 4.6;

let cached: Uint32Array | undefined;
let cachedStars: SkyStar[] = [];

function lattice(period: number, rand: () => number) {
	const cells = Float32Array.from({ length: period * period }, () => rand());
	const size = TILE / period;
	return (x: number, y: number) => {
		const fx = x / size;
		const fy = y / size;
		const ix = Math.floor(fx);
		const iy = Math.floor(fy);
		const sx = (fx - ix) * (fx - ix) * (3 - 2 * (fx - ix));
		const sy = (fy - iy) * (fy - iy) * (3 - 2 * (fy - iy));
		const at = (a: number, b: number) => cells[(b % period) * period + (a % period)];
		const top = at(ix, iy) + (at(ix + 1, iy) - at(ix, iy)) * sx;
		const bottom = at(ix, iy + 1) + (at(ix + 1, iy + 1) - at(ix, iy + 1)) * sx;
		return top + (bottom - top) * sy;
	};
}

function clouds(seed: number) {
	const rand = random(seed);
	const octaves = [4, 8, 16, 32, 64].map((period) => lattice(period, rand));
	return (x: number, y: number) => {
		let sum = 0;
		let weight = 0.5;
		for (const octave of octaves) {
			sum += octave(x, y) * weight;
			weight /= 2;
		}
		return sum / 0.97;
	};
}

function put(tile: Uint32Array, x: number, y: number, color: number) {
	tile[((y & MASK) << 9) | (x & MASK)] = color;
}

/** A shaded ball; `bands` paint it by latitude, light comes from the upper left. */
function planet(tile: Uint32Array, cx: number, cy: number, r: number, colors: Uint32Array, bands: number) {
	for (let y = -r; y <= r; y++) {
		for (let x = -r; x <= r; x++) {
			const d = x * x + y * y;
			if (d > r * r) continue;
			const z = Math.sqrt(r * r - d) / r;
			const light = Math.max(0, (-x * 0.6 - y * 0.5) / r + z * 0.62);
			const band = Math.sin((y / r) * bands + Math.sin((x / r) * 2) * 0.5) * 0.14;
			const level = (light + band) * (colors.length - 1) + BAYER[((y & 3) << 2) | (x & 3)] - 0.5;
			put(tile, cx + x, cy + y, colors[Math.max(0, Math.min(colors.length - 1, Math.round(level)))]);
		}
	}
}

function ring(tile: Uint32Array, cx: number, cy: number, r: number, color: number, gap: number, front: boolean) {
	const lean = 0.28;
	for (let a = 0; a < 6.283; a += 0.008) {
		if (Math.sin(a) > 0 !== front) continue;
		for (let k = 1.5; k < 2.25; k += 0.06) {
			if (Math.abs(k - 1.85) < 0.05) continue;
			const px = Math.cos(a) * r * k;
			const py = Math.sin(a) * r * k * 0.3;
			put(tile, Math.round(cx + px + py * lean), Math.round(cy + py - px * lean), k < 1.8 ? color : gap);
		}
	}
}

function galaxy(tile: Uint32Array, cx: number, cy: number, rand: () => number) {
	const colors = [abgr('#c9b6ff'), abgr('#8f7fd8'), abgr('#5b4fa8'), abgr('#fff0d0')];
	for (let i = 0; i < 2600; i++) {
		const arm = i % 2;
		const t = Math.pow(rand(), 0.7);
		const a = t * 6.2 + arm * Math.PI + (rand() - 0.5) * 0.9;
		const r = t * 34;
		const x = Math.cos(a) * r;
		const y = Math.sin(a) * r * 0.5;
		const color = t < 0.16 ? colors[3] : colors[Math.min(2, Math.floor(t * 3.4 + rand()))];
		put(tile, Math.round(cx + x + y * 0.4), Math.round(cy + y - x * 0.25), color);
	}
}

export function skyTile() {
	if (cached) return { tile: cached, stars: cachedStars };
	const tile = new Uint32Array(TILE * TILE);
	const violet = clouds(4);
	const teal = clouds(19);
	for (let y = 0; y < TILE; y++) {
		for (let x = 0; x < TILE; x++) {
			const dither = BAYER[((y & 3) << 2) | (x & 3)] - 0.5;
			const a = Math.pow(Math.max(0, violet(x, y) - 0.42) * 2.6, 1.5) * (NEBULA_A.length - 1) + dither;
			const b = Math.pow(Math.max(0, teal(x, y) - 0.47) * 3, 1.5) * (NEBULA_B.length - 1) + dither;
			const useA = a >= b;
			const colors = useA ? NEBULA_A : NEBULA_B;
			tile[y * TILE + x] = colors[Math.max(0, Math.min(colors.length - 1, Math.round(useA ? a : b)))];
		}
	}
	const rand = random(77);
	const stars: SkyStar[] = [];
	for (let i = 0; i < 2400; i++) {
		const star = rand();
		const kind = star < 0.62 ? 0 : star < 0.86 ? 1 : star < 0.95 ? 2 : star < 0.98 ? 3 : 4;
		stars.push({ x: rand() * TILE, y: rand() * TILE, color: STAR_COLORS[kind], speed: STAR_SPEEDS[kind], big: false });
	}
	for (let i = 0; i < 46; i++) {
		stars.push({ x: rand() * TILE, y: rand() * TILE, color: STAR_COLORS[2 + Math.floor(rand() * 3)], speed: BIG_STAR_SPEED, big: true });
	}
	// one color after the other: the canvas draws that faster
	cachedStars = stars.sort((a, b) => a.color.localeCompare(b.color));

	galaxy(tile, 86, 392, rand);
	const gas = ramp(['#1a1030', '#4a2a50', '#a8603f', '#e8b070', '#ffe8b8'], 9);
	ring(tile, 440, 70, 10, abgr('#8a7866'), abgr('#5e5250'), false);
	planet(tile, 440, 70, 10, gas, 6);
	ring(tile, 440, 70, 10, abgr('#a8947a'), abgr('#766660'), true);
	planet(tile, 300, 440, 7, ramp(['#06122a', '#10305a', '#1f6a96', '#59c0c8', '#d8fff0'], 8), 3);
	cached = tile;
	return { tile, stars: cachedStars };
}
