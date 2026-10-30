import { layer } from './pixels';

/** The fire of /aio1/ and /aio3/, the classic effect: each cell is the blurred heat below it, a little cooler. */

const WIDTH = 40;
const HEIGHT = 46;
const HEAT_MAX = 26;

const COLORS = ['#5a1a14', '#8a2a14', '#b93e12', '#e0641a', '#f08a1e', '#f8b02c', '#fcd24e', '#fff0a0'].map((hex) => [
	parseInt(hex.slice(1, 3), 16),
	parseInt(hex.slice(3, 5), 16),
	parseInt(hex.slice(5, 7), 16)
]);

export class Flame {
	private readonly art = layer(WIDTH, HEIGHT);
	private readonly image = this.art.ctx.createImageData(WIDTH, HEIGHT);
	private readonly heat = new Float32Array(WIDTH * HEIGHT);

	get canvas() {
		return this.art.canvas;
	}

	constructor() {
		for (let i = 0; i < 90; i++) this.step(0.45, i * 0.07);
	}

	/** `level` from 0 (embers) to 1. */
	step(level: number, t: number) {
		const { heat } = this;
		const w = WIDTH;
		const h = HEIGHT;
		const peak = 9 + level * (HEAT_MAX - 9);
		const half = 5 + level * 8;
		for (let x = 0; x < w; x++) {
			const d = (x - w / 2 + 0.5) / half;
			const bell = Math.max(0, 1 - d * d);
			const tongue = 0.72 + Math.sin(x * 0.9 + t * 5) * 0.2 + Math.random() * 0.42;
			heat[(h - 1) * w + x] = peak * bell * tongue;
		}
		for (let y = 0; y < h - 1; y++) {
			const row = y * w;
			const next = Math.min(h - 1, y + 2) * w;
			for (let x = 0; x < w; x++) {
				const left = heat[row + w + Math.max(0, x - 1)];
				const right = heat[row + w + Math.min(w - 1, x + 1)];
				const blur = (left + heat[row + w + x] * 2 + right + heat[next + x]) / 5;
				// gusts that run up the flame split it into tongues
				const gust = 1 + Math.sin(x * 1.25 + y * 0.32 + t * 8) * 0.8;
				heat[row + x] = Math.max(0, blur - (0.3 + Math.random() * 0.75) * gust);
			}
		}
		const data = this.image.data;
		for (let i = 0; i < heat.length; i++) {
			const v = heat[i];
			if (v < 2.4) {
				data[i * 4 + 3] = 0;
				continue;
			}
			const rgb = COLORS[Math.min(COLORS.length - 1, Math.floor(Math.pow(v / HEAT_MAX, 0.62) * COLORS.length))];
			data[i * 4] = rgb[0];
			data[i * 4 + 1] = rgb[1];
			data[i * 4 + 2] = rgb[2];
			data[i * 4 + 3] = 255;
		}
		this.art.ctx.putImageData(this.image, 0, 0);
	}
}
