/** Small helpers for drawing pixel art on a canvas. */

export const BAYER = [0, 8, 2, 10, 12, 4, 14, 6, 3, 11, 1, 9, 15, 7, 13, 5].map((v) => (v + 0.5) / 16);

export const HEART = ['.pp.pp.', 'ppppppp', 'ppppppp', '.ppppp.', '..ppp..', '...p...'];

/** A small repeatable random source: the world looks the same after a resize. */
export function random(seed: number) {
	return () => {
		seed = (seed + 0x6d2b79f5) | 0;
		let t = Math.imul(seed ^ (seed >>> 15), 1 | seed);
		t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
		return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
	};
}

export function layer(w: number, h: number) {
	const canvas = document.createElement('canvas');
	canvas.width = w;
	canvas.height = h;
	const ctx = canvas.getContext('2d')!;
	ctx.imageSmoothingEnabled = false;
	return { canvas, ctx };
}

export function sprite(rows: string[], colors: Record<string, string>) {
	const { canvas, ctx } = layer(rows[0].length, rows.length);
	rows.forEach((row, y) => {
		[...row].forEach((c, x) => {
			if (colors[c]) {
				ctx.fillStyle = colors[c];
				ctx.fillRect(x, y, 1, 1);
			}
		});
	});
	return canvas;
}

/** A soft light made of hard pixel rings: `rings` from the middle out, as [end of ring, opacity]. */
export function glow(radius: number, rgb: string, rings: [number, number][]) {
	const size = radius * 2 + 1;
	const { canvas, ctx } = layer(size, size);
	const image = ctx.createImageData(size, size);
	const [r, g, b] = [1, 3, 5].map((i) => parseInt(rgb.slice(i, i + 2), 16));
	for (let y = 0; y < size; y++) {
		for (let x = 0; x < size; x++) {
			const d = Math.hypot(x - radius, y - radius) / radius + (BAYER[(y % 4) * 4 + (x % 4)] - 0.5) * 0.06;
			const ring = rings.find(([end]) => d <= end);
			if (!ring) continue;
			const i = (y * size + x) * 4;
			image.data.set([r, g, b, ring[1] * 255], i);
		}
	}
	ctx.putImageData(image, 0, 0);
	return canvas;
}

/** `#rrggbb` as a pixel of a little-endian Uint32Array over ImageData. */
export function abgr(hex: string) {
	const [r, g, b] = [1, 3, 5].map((i) => parseInt(hex.slice(i, i + 2), 16));
	return (0xff000000 | (b << 16) | (g << 8) | r) >>> 0;
}

/** The colors between the given ones, `steps` of them. */
export function ramp(colors: string[], steps: number) {
	const parts = colors.map((hex) => [1, 3, 5].map((i) => parseInt(hex.slice(i, i + 2), 16)));
	const out = new Uint32Array(steps);
	for (let i = 0; i < steps; i++) {
		const at = (i / (steps - 1)) * (parts.length - 1);
		const from = Math.min(parts.length - 2, Math.floor(at));
		const f = at - from;
		const [r, g, b] = [0, 1, 2].map((c) => Math.round(parts[from][c] + (parts[from + 1][c] - parts[from][c]) * f));
		out[i] = (0xff000000 | (b << 16) | (g << 8) | r) >>> 0;
	}
	return out;
}

/** A hue from 0 to 1 at some brightness, as a pixel like `abgr`. */
export function hue(h: number, value: number) {
	const f = (n: number) => {
		const k = (n + h * 6) % 6;
		return Math.round(255 * value * (1 - Math.max(0, Math.min(k, 4 - k, 1)) * 0.75));
	};
	return (0xff000000 | (f(1) << 16) | (f(3) << 8) | f(5)) >>> 0;
}
