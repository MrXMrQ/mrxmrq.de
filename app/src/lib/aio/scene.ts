/**
 * The cozy pixel scene of /aio/: a campfire at night with a cabin, a cat, lanterns and snow. It is
 * drawn at a low resolution and scaled by a whole number, so every pixel stays crisp; made for the
 * cooler's LCD (1280×720 is 320×180 scene pixels) and it fills any other window around the same
 * middle. What stays still is drawn once into layers; each frame only adds what moves.
 *
 * The scene knows nothing about the server: `setState` and `event` come from the WebSocket, and
 * `spots` tells the page where the fire, the cat and the moon are, for its buttons.
 */

const SCENE_MIN = 180;
const FPS = 30;
const FPS_CALM = 6;
const FIRE_STEP = 1 / 14;
const HEAT_MAX = 26;
const LANTERNS_MAX = 24;
const SPARKS_MAX = 60;

export type Rect = { x: number; y: number; w: number; h: number };
/** in percent of the window */
export type Spots = { fire: Rect; cat: Rect; moon: Rect };
export type SceneEvent = { kind: 'log' | 'pet' } | { kind: 'lantern'; x: number };

const SKY = ['#090c22', '#0e1130', '#14153c', '#1c1949', '#291f57', '#3b2665', '#552e6e', '#763870'];
const FAR = '#2a2159';
const NEAR = '#1b1742';
const BAYER = [0, 8, 2, 10, 12, 4, 14, 6, 3, 11, 1, 9, 15, 7, 13, 5].map((v) => (v + 0.5) / 16);

const GROUND = {
	clear: { dark: '#0f1f24', mid: '#14292a', light: '#1b3531', tuft: '#2a4a3c', path: '#2c2a2b', pathEdge: '#232a2a' },
	snowy: { dark: '#5f6f9f', mid: '#7a8ab8', light: '#93a3cf', tuft: '#b6c3e4', path: '#6a78a6', pathEdge: '#7482b0' }
};
type Ground = typeof GROUND.clear;

const FLAME = ['#5a1a14', '#8a2a14', '#b93e12', '#e0641a', '#f08a1e', '#f8b02c', '#fcd24e', '#fff0a0'].map((hex) => [
	parseInt(hex.slice(1, 3), 16),
	parseInt(hex.slice(3, 5), 16),
	parseInt(hex.slice(5, 7), 16)
]);

const CAT = {
	o: '#d9843a',
	d: '#a85a26',
	l: '#eeb06a',
	w: '#f6e2bf',
	k: '#2a1a18',
	p: '#e58a8a',
	g: '#8fd16b'
};

const CAT_ASLEEP = [
	'..............d...d.',
	'.....oooo.....oo.oo.',
	'...ooddoooo...ooooo.',
	'..ooooddooooo.oooooo',
	'.oooddooooooooookkoo',
	'.oooooddooooooooooop',
	'oooooooooooooooowwww',
	'ooddooooooooooooowww',
	'lloooooooooooooooll.',
	'.llllllooolllllll...'
];

const CAT_ASLEEP_BREATH = [
	'..............d...d.',
	'....ooooo.....oo.oo.',
	'...ooddoooo...ooooo.',
	'..ooooddooooo.oooooo',
	'.oooddooooooooookkoo',
	'.oooooddooooooooooop',
	'oooooooooooooooowwww',
	'ooddooooooooooooowww',
	'lloooooooooooooooll.',
	'.llllllooolllllll...'
];

const CAT_AWAKE = [
	'.........o....o.',
	'.........oo..oo.',
	'.........opoopo.',
	'.........oooooo.',
	'.........gkoogk.',
	'....o....ooppoo.',
	'...oo....owwwwo.',
	'..oo....ooooooo.',
	'..o...ooodooooo.',
	'..oo.ooooodooooo',
	'...oooooooooooow',
	'....ooooooooooww',
	'...lloooolooolww',
	'...llllllllllll.'
];

const HEART = ['.pp.pp.', 'ppppppp', 'ppppppp', '.ppppp.', '..ppp..', '...p...'];

const LANTERN = ['..ddd..', '.fffff.', 'ffyyyff', 'fyyyyyf', 'fyywyyf', 'fyyyyyf', '.fyyyf.', '..fff..', '...d...'];
const LANTERN_COLORS = { d: '#8a4a24', f: '#e8772a', y: '#ffc65c', w: '#fff3c0' };

const Z = ['ppp', '..p', '.p.', 'p..', 'ppp'];

/** A small repeatable random source: the world looks the same after a resize. */
function random(seed: number) {
	return () => {
		seed = (seed + 0x6d2b79f5) | 0;
		let t = Math.imul(seed ^ (seed >>> 15), 1 | seed);
		t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
		return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
	};
}

function layer(w: number, h: number) {
	const canvas = document.createElement('canvas');
	canvas.width = w;
	canvas.height = h;
	const ctx = canvas.getContext('2d', { willReadFrequently: false })!;
	ctx.imageSmoothingEnabled = false;
	return { canvas, ctx };
}

function sprite(rows: string[], colors: Record<string, string>) {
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
function glow(radius: number, rgb: string, rings: [number, number][]) {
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

/** Snow on everything that has open air above it. */
function snowCaps(canvas: HTMLCanvasElement, ctx: CanvasRenderingContext2D, depth: number, top = '#dfe6f7', under = '#b4c0e0') {
	const { width: w, height: h } = canvas;
	const image = ctx.getImageData(0, 0, w, h);
	const opaque = (x: number, y: number) => image.data[(y * w + x) * 4 + 3] > 128;
	const open: [number, number][] = [];
	for (let x = 0; x < w; x++) {
		for (let y = 1; y < h; y++) {
			if (opaque(x, y) && !opaque(x, y - 1)) open.push([x, y]);
		}
	}
	for (const [x, y] of open) {
		ctx.fillStyle = top;
		ctx.fillRect(x, y, 1, 1);
		ctx.fillStyle = under;
		ctx.fillRect(x, y + 1, 1, depth - 1);
	}
}

/** A fir of stacked, frayed tiers; `tones` are shadow, body and the moonlit side. */
function pine(ctx: CanvasRenderingContext2D, x: number, base: number, height: number, tones: string[], rand: () => number) {
	const trunk = Math.min(4, Math.max(2, Math.round(height / 12)));
	ctx.fillStyle = '#1d1519';
	ctx.fillRect(x - (trunk >> 1), base - 6, trunk, 6);
	const tiers = Math.max(3, Math.round(height / 9));
	const tier = (height - 3) / tiers;
	for (let t = 0; t < tiers; t++) {
		const top = Math.round(base - height + t * tier * 0.92);
		const rows = Math.round(tier * 1.5);
		const reach = 2 + ((t + 1) / tiers) * (height * 0.26);
		for (let r = 0; r < rows; r++) {
			const half = Math.max(0, Math.round((reach * (r + 1)) / rows + (r === rows - 1 ? rand() * 2 - 1 : 0)));
			ctx.fillStyle = tones[1];
			ctx.fillRect(x - half, top + r, half * 2 + 1, 1);
			ctx.fillStyle = tones[0];
			ctx.fillRect(x - half, top + r, Math.ceil(half * 0.6), 1);
			ctx.fillStyle = tones[2];
			if (r % 2 === 0) ctx.fillRect(x + Math.floor(half * 0.45), top + r, Math.ceil(half * 0.55), 1);
		}
	}
}

function cabin(ctx: CanvasRenderingContext2D, x: number, base: number) {
	const w = 58;
	const wallH = 24;
	const top = base - wallH;
	// chimney behind the roof
	ctx.fillStyle = '#39303f';
	ctx.fillRect(x + 42, top - 26, 8, 22);
	ctx.fillStyle = '#4c4152';
	ctx.fillRect(x + 42, top - 26, 2, 22);
	ctx.fillStyle = '#2b2531';
	ctx.fillRect(x + 41, top - 28, 10, 2);
	// log walls
	for (let y = 0; y < wallH; y++) {
		ctx.fillStyle = y % 4 === 3 ? '#2c1c1d' : y % 4 === 0 ? '#5c3a2c' : '#4a2f26';
		ctx.fillRect(x, top + y, w, 1);
	}
	// log ends at the corners
	for (let y = 0; y < wallH; y += 4) {
		for (const cx of [x - 1, x + w - 2]) {
			ctx.fillStyle = '#6c4632';
			ctx.fillRect(cx, top + y, 3, 3);
			ctx.fillStyle = '#8a5c40';
			ctx.fillRect(cx + 1, top + y + 1, 1, 1);
		}
	}
	// gable and roof
	const peak = x + w / 2;
	const rise = 27;
	for (let y = 0; y < rise; y++) {
		const half = Math.round(((y + 1) / rise) * (w / 2 + 5));
		ctx.fillStyle = y % 3 === 0 ? '#2c1c1d' : '#47291f';
		ctx.fillRect(peak - half + 3, top - rise + y, half * 2 - 6, 1);
		ctx.fillStyle = '#6b3030';
		ctx.fillRect(peak - half - 1, top - rise + y, 4, 1);
		ctx.fillRect(peak + half - 3, top - rise + y, 4, 1);
		ctx.fillStyle = '#8c4238';
		ctx.fillRect(peak + half - 1, top - rise + y, 2, 1);
		ctx.fillStyle = '#4c2028';
		ctx.fillRect(peak - half - 1, top - rise + y, 1, 1);
	}
	// door
	ctx.fillStyle = '#26181a';
	ctx.fillRect(x + 9, top + 5, 13, wallH - 5);
	ctx.fillStyle = '#6a4630';
	ctx.fillRect(x + 10, top + 6, 11, wallH - 6);
	ctx.fillStyle = '#54351f';
	ctx.fillRect(x + 13, top + 6, 1, wallH - 6);
	ctx.fillRect(x + 17, top + 6, 1, wallH - 6);
	ctx.fillStyle = '#e8c070';
	ctx.fillRect(x + 19, top + 15, 1, 2);
	// window frame (its light is drawn every frame)
	ctx.fillStyle = '#26181a';
	ctx.fillRect(x + 31, top + 5, 18, 13);
	ctx.fillStyle = '#6a4630';
	ctx.fillRect(x + 30, top + 18, 20, 2);
	// round window in the gable
	ctx.fillStyle = '#26181a';
	ctx.fillRect(peak - 3, top - 13, 6, 6);
	ctx.fillRect(peak - 4, top - 12, 8, 4);
}

function ground(ctx: CanvasRenderingContext2D, W: number, H: number, gy: number, door: number, fx: number, fy: number, tones: Ground) {
	const rand = random(11);
	for (let y = gy; y < H; y++) {
		const t = (y - gy) / (H - gy);
		for (let x = 0; x < W; x++) {
			const d = t * 2.2 + BAYER[(y % 4) * 4 + (x % 4)] * 0.9;
			ctx.fillStyle = d < 0.9 ? tones.light : d < 2 ? tones.mid : tones.dark;
			ctx.fillRect(x, y, 1, 1);
		}
	}
	// the path from the door to the fire
	for (let i = 0; i <= 60; i++) {
		const t = i / 60;
		const x = Math.round(door + (fx - 8 - door) * t + Math.sin(t * 3) * 3);
		const y = Math.round(gy + 1 + (fy - gy) * t);
		ctx.fillStyle = tones.pathEdge;
		ctx.fillRect(x - 5, y, 11, 2);
		ctx.fillStyle = tones.path;
		ctx.fillRect(x - 4, y, 9, 2);
	}
	// tufts
	const tufts = Math.round((W * (H - gy)) / 90);
	ctx.fillStyle = tones.tuft;
	for (let i = 0; i < tufts; i++) {
		const x = Math.floor(rand() * W);
		const y = gy + 2 + Math.floor(rand() * (H - gy - 3));
		ctx.fillRect(x, y, 1, 2);
		ctx.fillRect(x + 2, y + 1, 1, 1);
		ctx.fillRect(x - 2, y + 1, 1, 1);
	}
}

/** Stones around the fire, the wood in it and a log to sit on. */
function hearth(ctx: CanvasRenderingContext2D, fx: number, fy: number, snowy: boolean) {
	ctx.fillStyle = snowy ? '#5a6690' : '#10181c';
	ctx.fillRect(fx - 16, fy + 1, 33, 4);
	const stones: [number, number][] = [[-15, 0], [-11, 3], [-5, 4], [2, 4], [8, 3], [13, 0]];
	for (const [dx, dy] of stones) {
		ctx.fillStyle = '#5f5a6c';
		ctx.fillRect(fx + dx, fy + dy, 5, 3);
		ctx.fillStyle = snowy ? '#dfe6f7' : '#7c7688';
		ctx.fillRect(fx + dx + 1, fy + dy, 3, 1);
	}
	for (const [x, y, w] of [[-9, -1, 19], [-7, 1, 15]] as const) {
		ctx.fillStyle = '#3d261c';
		ctx.fillRect(fx + x, fy + y, w, 2);
		ctx.fillStyle = '#5c3a26';
		ctx.fillRect(fx + x, fy + y, w, 1);
	}
	// the sitting log, left of the fire
	const lx = fx - 45;
	const ly = fy + 6;
	ctx.fillStyle = '#3d261c';
	ctx.fillRect(lx, ly, 24, 5);
	ctx.fillStyle = '#5c3a26';
	ctx.fillRect(lx, ly, 24, 2);
	ctx.fillStyle = '#a97a50';
	ctx.fillRect(lx + 22, ly, 3, 5);
	ctx.fillStyle = '#7d5636';
	ctx.fillRect(lx + 23, ly + 1, 1, 3);
	if (snowy) {
		ctx.fillStyle = '#dfe6f7';
		ctx.fillRect(lx, ly - 1, 25, 2);
	}
}

type Particle = { x: number; y: number; vx: number; vy: number; life: number; max: number };
type Lantern = { x: number; y: number; phase: number };

export class AioScene {
	private readonly ctx: CanvasRenderingContext2D;
	private scale = 1;
	private W = 0;
	private H = 0;
	private gy = 0;
	private fx = 0;
	private fy = 0;
	private catX = 0;
	private catY = 0;
	private moon = { x: 0, y: 0 };
	private win = { x: 0, y: 0 };
	private chimney = { x: 0, y: 0 };

	private sky!: HTMLCanvasElement;
	private land!: HTMLCanvasElement;
	private landSnow!: HTMLCanvasElement;
	private stars: { x: number; y: number; speed: number; phase: number }[] = [];
	private clouds: { x: number; y: number; speed: number; art: HTMLCanvasElement }[] = [];
	private flakes: { x: number; y: number; speed: number; sway: number; size: number }[] = [];
	private flies: { x: number; y: number; phase: number }[] = [];

	private readonly fireHeat: Float32Array;
	private readonly fireArt = layer(40, 46);
	private readonly fireImage: ImageData;
	private readonly glowFire = glow(84, '#f4682a', [[0.28, 0.27], [0.5, 0.17], [0.74, 0.09], [1, 0.035]]);
	private readonly glowLantern = glow(13, '#ffb050', [[0.4, 0.34], [0.7, 0.18], [1, 0.08]]);
	private readonly glowWindow = glow(26, '#ffc060', [[0.35, 0.2], [0.65, 0.11], [1, 0.05]]);
	private readonly art = {
		asleep: sprite(CAT_ASLEEP, CAT),
		breath: sprite(CAT_ASLEEP_BREATH, CAT),
		awake: sprite(CAT_AWAKE, CAT),
		heart: sprite(HEART, { p: '#ff7a8e' }),
		lantern: sprite(LANTERN, LANTERN_COLORS),
		z: sprite(Z, { p: '#b9b4d8' })
	};

	private t = 0;
	private last = 0;
	private raf = 0;
	private fireClock = 0;
	private smokeClock = 0;
	private sparkClock = 0;
	private shootIn = 12;
	private shoot: { x: number; y: number; age: number } | null = null;
	private level = 45;
	private shown = 45;
	private burn = 0;
	private snow = false;
	private snowAmount = 0;
	private awake = 0;
	private sparks: Particle[] = [];
	private smoke: Particle[] = [];
	private hearts: Particle[] = [];
	private zs: Particle[] = [];
	private zClock = 3;
	private lanterns: Lantern[] = [];
	private readonly rand = Math.random;
	private readonly fps: number;

	constructor(
		private readonly canvas: HTMLCanvasElement,
		private readonly onSpots: (spots: Spots) => void,
		calm: boolean
	) {
		this.ctx = canvas.getContext('2d', { alpha: false })!;
		this.fps = calm ? FPS_CALM : FPS;
		this.fireHeat = new Float32Array(40 * 46);
		this.fireImage = this.fireArt.ctx.createImageData(40, 46);
		for (let i = 0; i < 90; i++) this.stepFire();
	}

	start() {
		this.resize();
		this.last = performance.now();
		this.raf = requestAnimationFrame(this.frame);
	}

	stop() {
		cancelAnimationFrame(this.raf);
	}

	/** The fire comes first: anything it spreads out of the window is only sky and ground. */
	resize() {
		const dpr = window.devicePixelRatio || 1;
		const pw = Math.round(innerWidth * dpr);
		const ph = Math.round(innerHeight * dpr);
		this.scale = Math.max(1, Math.floor(Math.min(pw, ph) / SCENE_MIN));
		this.W = Math.ceil(pw / this.scale);
		this.H = Math.ceil(ph / this.scale);
		this.canvas.width = this.W;
		this.canvas.height = this.H;
		this.canvas.style.width = `${(this.W * this.scale) / dpr}px`;
		this.canvas.style.height = `${(this.H * this.scale) / dpr}px`;
		this.ctx.imageSmoothingEnabled = false;
		this.build();
		this.onSpots({
			fire: this.percent({ x: this.fx - 20, y: this.fy - 36, w: 40, h: 44 }),
			cat: this.percent({ x: this.catX - 4, y: this.catY - 8, w: 28, h: 20 }),
			moon: this.percent({ x: this.moon.x - 15, y: this.moon.y - 15, w: 30, h: 30 })
		});
	}

	private percent(rect: Rect): Rect {
		return { x: (rect.x / this.W) * 100, y: (rect.y / this.H) * 100, w: (rect.w / this.W) * 100, h: (rect.h / this.H) * 100 };
	}

	private build() {
		const { W, H } = this;
		const groundH = Math.max(46, Math.min(72, Math.round(H * 0.3)));
		const gy = (this.gy = H - groundH);
		const cx = W >> 1;
		this.fx = cx + 14;
		this.fy = gy + Math.round(groundH * 0.5);
		this.catX = this.fx + 22;
		this.catY = this.fy + 3;
		this.moon = { x: cx + Math.min(Math.round(W * 0.28), 96), y: Math.max(28, Math.round(gy * 0.3)) };
		const cabinX = cx - 100;
		this.win = { x: cabinX + 32, y: gy + 3 - 24 + 6 };
		this.chimney = { x: cabinX + 46, y: gy + 3 - 24 - 29 };

		this.sky = this.paintSky();
		this.land = this.paintLand(false, cabinX);
		this.landSnow = this.paintLand(true, cabinX);

		const rand = random(5);
		this.stars = Array.from({ length: Math.round((W * gy) / 1400) }, () => ({
			x: Math.floor(rand() * W),
			y: Math.floor(rand() * gy * 0.72),
			speed: 0.5 + rand() * 1.4,
			phase: rand() * 6.28
		}));
		this.clouds = Array.from({ length: Math.max(3, Math.round(W / 90)) }, (_, i) => ({
			x: rand() * W,
			y: 8 + rand() * gy * 0.42,
			speed: 0.8 + rand() * 1.2,
			art: this.cloud(50 + Math.floor(rand() * 40), 7 + i)
		}));
		this.flakes = Array.from({ length: Math.round((W * H) / 420) }, () => ({
			x: rand() * W,
			y: rand() * H,
			speed: 9 + rand() * 13,
			sway: rand() * 6.28,
			size: rand() < 0.25 ? 2 : 1
		}));
		this.flies = Array.from({ length: Math.round(W / 26) }, () => ({
			x: rand() * W,
			y: gy - 8 + rand() * (groundH - 4),
			phase: rand() * 6.28
		}));
	}

	private paintSky() {
		const { W, gy } = this;
		const { canvas, ctx } = layer(W, gy + 2);
		const rand = random(3);
		for (let y = 0; y < gy + 2; y++) {
			const band = Math.pow(y / gy, 1.5) * (SKY.length - 1);
			for (let x = 0; x < W; x++) {
				const i = Math.floor(band + BAYER[(y % 4) * 4 + (x % 4)]);
				ctx.fillStyle = SKY[Math.min(i, SKY.length - 1)];
				ctx.fillRect(x, y, 1, 1);
			}
		}
		for (let i = 0, n = (W * gy) / 240; i < n; i++) {
			const y = Math.floor(rand() * gy * 0.8);
			ctx.fillStyle = rand() < 0.2 ? '#8e8fc4' : '#4d4f8c';
			ctx.fillRect(Math.floor(rand() * W), y, 1, 1);
		}
		// the moon with its halo
		const { x, y } = this.moon;
		const halo = glow(34, '#b8b4e8', [[0.5, 0.14], [0.75, 0.08], [1, 0.04]]);
		ctx.drawImage(halo, x - 34, y - 34);
		const r = 11;
		for (let dy = -r; dy <= r; dy++) {
			for (let dx = -r; dx <= r; dx++) {
				if (dx * dx + dy * dy > r * r + 2) continue;
				const shade = dx + dy * 0.4 < -7 ? '#fff6dc' : dx - dy * 0.3 > 7 ? '#d8c8a4' : '#f2e6c4';
				ctx.fillStyle = shade;
				ctx.fillRect(x + dx, y + dy, 1, 1);
			}
		}
		ctx.fillStyle = '#d8c8a4';
		for (const [dx, dy, s] of [[-4, -3, 4], [3, 2, 3], [-2, 5, 2], [5, -5, 2]]) ctx.fillRect(x + dx, y + dy, s, s);
		ctx.fillStyle = '#c7b692';
		for (const [dx, dy, s] of [[-3, -2, 2], [4, 3, 1]]) ctx.fillRect(x + dx, y + dy, s, s);
		return canvas;
	}

	private cloud(w: number, seed: number) {
		const rand = random(seed);
		const { canvas, ctx } = layer(w, 14);
		const paint = (color: string, shrink: number, drop: number) => {
			ctx.fillStyle = color;
			for (let x = 3; x < w - 3; x++) {
				const edge = Math.sin(((x - 3) / (w - 6)) * Math.PI);
				const bump = 1 + Math.sin(x * 0.45 + seed) * 0.35 + Math.sin(x * 0.17 + seed * 2) * 0.3;
				const h = Math.round(edge * bump * 8 - shrink);
				if (h > 0) ctx.fillRect(x, 13 - h - drop, 1, h);
			}
		};
		paint('#2a2660', 0, 0);
		paint('#37306f', 2, 2);
		rand();
		return canvas;
	}

	private paintLand(snowy: boolean, cabinX: number) {
		const { W, H, gy, fx, fy } = this;
		const { canvas, ctx } = layer(W, H);
		const rand = random(21);

		// far mountains and the forest in front of them
		const far = layer(W, gy + 2);
		far.ctx.fillStyle = FAR;
		for (let x = 0; x < W; x++) {
			const h = 30 + Math.sin(x * 0.021 + 1) * 16 + Math.sin(x * 0.053 + 2.2) * 9 + Math.sin(x * 0.13) * 3;
			far.ctx.fillRect(x, Math.round(gy - h), 1, Math.round(h) + 2);
		}
		if (snowy) snowCaps(far.canvas, far.ctx, 4, '#5f5f9f', '#48437f');
		ctx.drawImage(far.canvas, 0, 0);

		const near = layer(W, gy + 2);
		near.ctx.fillStyle = NEAR;
		for (let x = 0; x < W; x += 1) {
			const h = 14 + Math.sin(x * 0.03) * 4;
			near.ctx.fillRect(x, Math.round(gy - h), 1, Math.round(h) + 2);
		}
		for (let x = -4; x < W + 8; x += 4 + Math.floor(rand() * 5)) {
			const top = Math.round(gy - 15 - Math.sin(x * 0.03) * 4 - rand() * 8);
			const half = 5 + Math.floor(rand() * 4);
			for (let y = 0; y < gy - top; y++) {
				near.ctx.fillRect(x - Math.round((y / (gy - top)) * half), top + y, Math.round((y / (gy - top)) * half) * 2 + 1, 1);
			}
		}
		if (snowy) snowCaps(near.canvas, near.ctx, 1, '#6d6fae');
		ctx.drawImage(near.canvas, 0, 0);

		ground(ctx, W, H, gy, cabinX + 16, fx, fy, snowy ? GROUND.snowy : GROUND.clear);

		// firs and the cabin stand behind the fire
		const tones = ['#0f2228', '#16302f', '#1f4238'];
		const objects = layer(W, H);
		const treeRand = random(33);
		const clear = (x: number) => x < cabinX - 16 || x > cabinX + 74;
		for (let x = 12; x < W; x += 22 + Math.floor(treeRand() * 26)) {
			if (clear(x) && Math.abs(x - fx) > 36) pine(objects.ctx, x, gy + 3 + Math.floor(treeRand() * 3), 34 + Math.floor(treeRand() * 26), tones, treeRand);
		}
		pine(objects.ctx, fx + 56, gy + 8, 92, tones, treeRand);
		cabin(objects.ctx, cabinX, gy + 3);
		if (snowy) snowCaps(objects.canvas, objects.ctx, 3);
		ctx.drawImage(objects.canvas, 0, 0);

		hearth(ctx, fx, fy, snowy);
		return canvas;
	}

	setState(fire: number, burn: number, snow: boolean) {
		this.level = fire;
		this.burn = burn;
		this.snow = snow;
	}

	event(event: SceneEvent) {
		if (event.kind === 'log') {
			for (let i = 0; i < 18; i++) this.spark(1.8);
		} else if (event.kind === 'pet') {
			this.awake = 6;
			for (let i = 0; i < 3; i++) {
				this.hearts.push({
					x: this.catX + 10 + (i - 1) * 7,
					y: this.catY - 8 - i * 4,
					vx: (i - 1) * 1.5,
					vy: -9 - i * 2,
					life: 0,
					max: 2 + i * 0.3
				});
			}
		} else if (event.kind === 'lantern' && this.lanterns.length < LANTERNS_MAX) {
			this.lanterns.push({ x: event.x * this.W, y: this.gy + 8, phase: this.rand() * 6.28 });
		}
	}

	private spark(power: number) {
		if (this.sparks.length >= SPARKS_MAX) return;
		this.sparks.push({
			x: this.fx + (this.rand() - 0.5) * 12,
			y: this.fy - 6 - this.rand() * 6,
			vx: (this.rand() - 0.5) * 12 * power,
			vy: (-16 - this.rand() * 18) * power,
			life: 0,
			max: 0.9 + this.rand() * 1.4
		});
	}

	private frame = (now: number) => {
		this.raf = requestAnimationFrame(this.frame);
		const elapsed = now - this.last;
		if (elapsed < 1000 / this.fps - 2) return;
		this.last = now;
		const dt = Math.min(elapsed, 250) / 1000;
		this.update(dt);
		this.draw();
	};

	/** The classic fire effect: each cell is the blurred heat below it, a little cooler. */
	private stepFire() {
		const w = 40;
		const h = 46;
		const heat = this.fireHeat;
		const level = this.shown / 100;
		const peak = 9 + level * (HEAT_MAX - 9);
		const half = 5 + level * 8;
		for (let x = 0; x < w; x++) {
			const d = (x - w / 2 + 0.5) / half;
			const bell = Math.max(0, 1 - d * d);
			const tongue = 0.72 + Math.sin(x * 0.9 + this.t * 5) * 0.2 + this.rand() * 0.42;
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
				const gust = 1 + Math.sin(x * 1.25 + y * 0.32 + this.t * 8) * 0.8;
				heat[row + x] = Math.max(0, blur - (0.3 + this.rand() * 0.75) * gust);
			}
		}
		const data = this.fireImage.data;
		for (let i = 0; i < heat.length; i++) {
			const v = heat[i];
			if (v < 2.4) {
				data[i * 4 + 3] = 0;
				continue;
			}
			const rgb = FLAME[Math.min(FLAME.length - 1, Math.floor(Math.pow(v / HEAT_MAX, 0.62) * FLAME.length))];
			data[i * 4] = rgb[0];
			data[i * 4 + 1] = rgb[1];
			data[i * 4 + 2] = rgb[2];
			data[i * 4 + 3] = 255;
		}
		this.fireArt.ctx.putImageData(this.fireImage, 0, 0);
	}

	private update(dt: number) {
		this.t += dt;
		this.level = Math.max(0, this.level - this.burn * dt);
		this.shown += (this.level - this.shown) * Math.min(1, dt * 1.6);
		this.snowAmount += ((this.snow ? 1 : 0) - this.snowAmount) * Math.min(1, dt / 5);
		this.awake = Math.max(0, this.awake - dt);

		this.fireClock += dt;
		while (this.fireClock >= FIRE_STEP) {
			this.fireClock -= FIRE_STEP;
			this.stepFire();
		}

		this.sparkClock -= dt;
		if (this.sparkClock <= 0) {
			this.sparkClock = 0.15 + (1 - this.shown / 100) * 1.1 + this.rand() * 0.3;
			this.spark(0.6 + this.shown / 160);
		}
		this.smokeClock -= dt;
		if (this.smokeClock <= 0) {
			this.smokeClock = 0.5 + this.rand() * 0.4;
			this.smoke.push({ x: this.chimney.x + this.rand() * 3, y: this.chimney.y, vx: 1.4, vy: -4.5, life: 0, max: 10 + this.rand() * 5 });
		}
		this.zClock -= dt;
		if (this.zClock <= 0) {
			this.zClock = 5 + this.rand() * 4;
			if (this.awake === 0) this.zs.push({ x: this.catX + 18, y: this.catY - 4, vx: 1.4, vy: -3.5, life: 0, max: 3 });
		}

		for (const list of [this.sparks, this.smoke, this.hearts, this.zs]) {
			for (const p of list) {
				p.life += dt;
				p.x += p.vx * dt;
				p.y += p.vy * dt;
			}
		}
		this.sparks = this.sparks.filter((p) => p.life < p.max);
		this.smoke = this.smoke.filter((p) => p.life < p.max);
		this.hearts = this.hearts.filter((p) => p.life < p.max);
		this.zs = this.zs.filter((p) => p.life < p.max);

		for (const l of this.lanterns) {
			l.y -= 6.5 * dt;
			l.x += Math.sin(this.t * 0.6 + l.phase) * 2.2 * dt;
		}
		this.lanterns = this.lanterns.filter((l) => l.y > -14);

		for (const c of this.clouds) {
			c.x += c.speed * dt;
			if (c.x > this.W) c.x = -c.art.width;
		}
		for (const f of this.flakes) {
			f.y += f.speed * dt;
			f.x += Math.sin(this.t * 0.9 + f.sway) * 5 * dt;
			if (f.y > this.H) {
				f.y = -2;
				f.x = this.rand() * this.W;
			}
		}

		this.shootIn -= dt;
		if (this.shootIn <= 0 && !this.shoot) {
			this.shoot = { x: this.rand() * this.W * 0.8, y: 8 + this.rand() * this.gy * 0.3, age: 0 };
			this.shootIn = 25 + this.rand() * 50;
		}
		if (this.shoot && (this.shoot.age += dt) > 0.7) this.shoot = null;
	}

	private blit(art: HTMLCanvasElement, x: number, y: number) {
		this.ctx.drawImage(art, Math.round(x), Math.round(y));
	}

	private draw() {
		const { ctx, W, t, fx, fy } = this;
		ctx.globalAlpha = 1;
		ctx.globalCompositeOperation = 'source-over';
		ctx.drawImage(this.sky, 0, 0);

		ctx.fillStyle = '#e8e6ff';
		for (const s of this.stars) {
			if (Math.sin(t * s.speed + s.phase) > 0.55) ctx.fillRect(s.x, s.y, 1, 1);
		}
		if (this.shoot) {
			const { x, y, age } = this.shoot;
			for (let i = 0; i < 12; i++) {
				ctx.globalAlpha = 1 - i / 12;
				ctx.fillRect(Math.round(x + age * 150 - i * 2), Math.round(y + age * 50 - i * 0.66), 2, 1);
			}
			ctx.globalAlpha = 1;
		}

		ctx.globalAlpha = 0.75;
		for (const c of this.clouds) this.blit(c.art, c.x, c.y);
		ctx.globalAlpha = 1;

		ctx.drawImage(this.land, 0, 0);
		if (this.snowAmount > 0.01) {
			ctx.globalAlpha = this.snowAmount;
			ctx.drawImage(this.landSnow, 0, 0);
			ctx.globalAlpha = 1;
		}

		// window light, breathing a little like a lamp
		const lamp = 0.86 + Math.sin(t * 1.7) * 0.05 + Math.sin(t * 4.3) * 0.03;
		ctx.fillStyle = '#ffc65c';
		ctx.globalAlpha = lamp;
		ctx.fillRect(this.win.x, this.win.y, 16, 11);
		ctx.fillStyle = '#fff0b0';
		ctx.fillRect(this.win.x + 2, this.win.y + 1, 5, 3);
		ctx.fillStyle = '#ffc65c';
		ctx.fillRect(this.win.x - 5, this.win.y - 18, 4, 4);
		ctx.globalAlpha = 1;
		ctx.fillStyle = '#26181a';
		ctx.fillRect(this.win.x + 7, this.win.y, 2, 11);
		ctx.fillRect(this.win.x, this.win.y + 5, 16, 1);

		for (const p of this.smoke) {
			const age = p.life / p.max;
			ctx.fillStyle = '#7a7498';
			ctx.globalAlpha = (1 - age) * 0.45;
			const size = age < 0.4 ? 2 : 3;
			ctx.fillRect(Math.round(p.x + Math.sin(p.life * 0.9) * 1.5), Math.round(p.y), size, size);
		}
		ctx.globalAlpha = 1;

		// light of the fire and the lamp on everything behind them
		ctx.globalCompositeOperation = 'lighter';
		const flick = 1 + Math.sin(t * 7) * 0.025 + Math.sin(t * 13.3) * 0.02;
		const size = (0.42 + (this.shown / 100) * 0.9) * flick;
		const gw = Math.round(this.glowFire.width * size * 1.5);
		const gh = Math.round(this.glowFire.height * size * 0.72);
		ctx.globalAlpha = 0.5 + (this.shown / 100) * 0.5;
		ctx.drawImage(this.glowFire, fx - (gw >> 1), fy - 6 - (gh >> 1), gw, gh);
		ctx.globalAlpha = lamp * 0.8;
		ctx.drawImage(this.glowWindow, this.win.x + 8 - 26, this.win.y + 5 - 26);
		ctx.globalAlpha = 1;
		ctx.globalCompositeOperation = 'source-over';

		ctx.drawImage(this.fireArt.canvas, fx - 20, fy - 44);

		// sparks and the cat in the warm light
		for (const p of this.sparks) {
			const age = p.life / p.max;
			ctx.fillStyle = age < 0.35 ? '#fff0a0' : age < 0.7 ? '#f8b02c' : '#b93e12';
			ctx.fillRect(Math.round(p.x + Math.sin(p.life * 6) * 1.2), Math.round(p.y), 1, 1);
		}

		if (this.awake > 0) {
			this.blit(this.art.awake, this.catX - 2, this.catY - 4);
		} else {
			this.blit(Math.sin(t * 1.5) > 0 ? this.art.breath : this.art.asleep, this.catX, this.catY);
		}
		for (const p of this.zs) {
			ctx.globalAlpha = 1 - p.life / p.max;
			this.blit(this.art.z, p.x, p.y);
		}
		for (const p of this.hearts) {
			ctx.globalAlpha = Math.min(1, (p.max - p.life) * 2);
			this.blit(this.art.heart, p.x, p.y);
		}
		ctx.globalAlpha = 1;

		for (const l of this.lanterns) {
			ctx.globalCompositeOperation = 'lighter';
			this.blit(this.glowLantern, l.x - 10, l.y - 9);
			ctx.globalCompositeOperation = 'source-over';
			this.blit(this.art.lantern, l.x - 3, l.y);
		}

		// fireflies leave when the snow comes
		ctx.fillStyle = '#d9f27a';
		ctx.globalAlpha = 1 - this.snowAmount;
		for (const f of this.flies) {
			if (Math.sin(t * 0.8 + f.phase) < 0.35) continue;
			ctx.fillRect(Math.round(f.x + Math.sin(t * 0.5 + f.phase) * 9), Math.round(f.y + Math.cos(t * 0.37 + f.phase) * 5), 1, 1);
		}

		ctx.fillStyle = '#eef2ff';
		ctx.globalAlpha = Math.min(1, this.snowAmount * 2);
		if (this.snowAmount > 0.01) {
			for (const f of this.flakes) ctx.fillRect(Math.round(f.x) % W, Math.round(f.y), f.size, f.size);
		}
		ctx.globalAlpha = 1;
	}
}
