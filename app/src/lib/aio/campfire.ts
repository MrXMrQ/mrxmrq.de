import { BAYER, glow, hue, layer, random, sprite } from './pixels';
import { drawFirefly } from './ships';
import { pumpkinDay, santaTime, Stage, wishTime, type Hooks, type Message, type SceneEvent, type SceneState, type Spot } from './world';

/**
 * The hidden world of /aio/, behind the little rock in space: a campfire at night with a cabin, a
 * cat, lanterns and snow, and more to find in it (docs/aio.md lists it all). It fills any window
 * around the same middle. What stays still is drawn once into layers; each frame only adds what
 * moves.
 */

const FIRE_STEP = 1 / 14;
const HEAT_MAX = 26;
const LANTERNS_MAX = 24;
const SPARKS_MAX = 60;
const ZOOM_SECONDS = 4;
const OWL_SECONDS = 11;
const DOOR_SECONDS = 7;
const WINDOW_SECONDS = 8;
const ROCKETS = ['#ff6f7f', '#ffd35a', '#7fe3ff', '#a6ff7a', '#ff8fd0', '#c6a1ff'];

const SKY = ['#090c22', '#0e1130', '#14153c', '#1c1949', '#291f57', '#3b2665', '#552e6e', '#763870'];
const FAR = '#2a2159';
const NEAR = '#1b1742';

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

const CAT_RUN = [
	[
		'...........d.d',
		'oo........oooo',
		'.oo..ooooooook',
		'..oooooooooooo',
		'...ooooooooww.',
		'...ooo....oo..',
		'..oo.......oo.',
		'.oo.........oo'
	],
	[
		'...........d.d',
		'oo........oooo',
		'.oo..ooooooook',
		'..oooooooooooo',
		'...ooooooooww.',
		'....oo...oo...',
		'....ooo.ooo...',
		'..............'
	]
];

const WINDOW_CAT = ['k.....k..', 'kk...kk..', 'kkkkkkk..', 'kykkkyk..', 'kkkkkkk..', '.kkkkk...', 'kkkkkkk.k', 'kkkkkkkkk'];

const OWL = ['.b...b.', '.bbbbb.', 'byybyyb', 'bykbkyb', 'bbbtbbb', 'bllllbb', 'bllllbb', '.bbbbb.', '..t.t..'];
const OWL_ASLEEP = ['.b...b.', '.bbbbb.', 'bbbbbbb', 'bkkbkkb', 'bbbtbbb', 'bllllbb', 'bllllbb', '.bbbbb.', '..t.t..'];
const OWL_COLORS = { b: '#6b4a32', y: '#ffd34d', k: '#1a1210', t: '#e09a3c', l: '#a98a62' };

const FROG = ['.ee.ee.', 'ggggggg', 'gwwwwwg', 'gg.g.gg', 'g..g..g'];
const FROG_COLORS = { e: '#c9f07a', g: '#4f9a3a', w: '#bfe08a' };

const HAT = ['...rrrr..', '..rrrrrr.', '.rrrrrrrw', 'wwwwwwwww'];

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

export class Campfire extends Stage {
	private gy = 0;
	private fx = 0;
	private fy = 0;
	private catX = 0;
	private catY = 0;
	private moon = { x: 0, y: 0 };
	private win = { x: 0, y: 0 };
	private chimney = { x: 0, y: 0 };
	private door = { x: 0, y: 0 };
	private pine = { x: 0, y: 0 };
	private frog = { x: 0, y: 0 };
	private portal = { x: 0, y: 0 };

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
		z: sprite(Z, { p: '#b9b4d8' }),
		smokeHeart: sprite(HEART, { p: '#8d86ac' }),
		run: CAT_RUN.map((rows) => sprite(rows, CAT)),
		windowCat: sprite(WINDOW_CAT, { k: '#1c1216', y: '#ffe35a' }),
		owl: sprite(OWL, OWL_COLORS),
		owlAsleep: sprite(OWL_ASLEEP, OWL_COLORS),
		frog: sprite(FROG, FROG_COLORS),
		hat: sprite(HAT, { r: '#d8303a', w: '#ffffff' })
	};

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
	private puffs: Particle[] = [];
	private rockets: (Particle & { color: string })[] = [];
	private rocketsLeft = 0;
	private rocketClock = 0;
	private rainbow = 0;
	private zoom = 0;
	private owl = 0;
	private doorOpen = 0;
	private windowCat = 0;
	private frogHop = 0;
	private clock = 0;
	private today = new Date();
	private readonly rand = Math.random;

	constructor(canvas: HTMLCanvasElement, hooks: Hooks) {
		super(canvas, hooks);
		this.fireHeat = new Float32Array(40 * 46);
		this.fireImage = this.fireArt.ctx.createImageData(40, 46);
		for (let i = 0; i < 90; i++) this.stepFire();
	}

	protected spots(): Spot[] {
		return [
			{ key: 'moon', rect: this.percent({ x: this.moon.x - 15, y: this.moon.y - 15, w: 30, h: 30 }), message: { type: 'snow' }, label: ['Schnee an oder aus', 'Snow on or off'] },
			{ key: 'fire', rect: this.percent({ x: this.fx - 20, y: this.fy - 36, w: 40, h: 44 }), message: { type: 'log' }, label: ['Holz nachlegen', 'Add wood to the fire'] },
			{ key: 'cat', rect: this.percent({ x: this.catX - 4, y: this.catY - 8, w: 28, h: 20 }), message: { type: 'pet' }, label: ['Katze streicheln', 'Pet the cat'] }
		];
	}

	pick(x: number, y: number): Message {
		const px = x * this.W;
		const py = y * this.H;
		const inside = (left: number, top: number, w: number, h: number) => px >= left && px < left + w && py >= top && py < top + h;
		if (Math.hypot(px - this.portal.x, py - this.portal.y) < 7) return { type: 'world' };
		if (inside(this.win.x - 2, this.win.y - 2, 20, 15)) return { type: 'window' };
		if (inside(this.door.x, this.door.y, 13, 20)) return { type: 'door' };
		if (inside(this.chimney.x - 6, this.chimney.y - 2, 12, 24)) return { type: 'smoke' };
		if (inside(this.frog.x - 3, this.frog.y - 3, 13, 11)) return { type: 'frog' };
		if (inside(this.pine.x - 22, this.pine.y - 30, 44, 64)) return { type: 'owl' };
		return { type: 'lantern', x: Math.round(x * 1000) / 1000 };
	}

	protected build() {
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
		this.door = { x: cabinX + 10, y: gy + 3 - 24 + 6 };
		this.pine = { x: this.fx + 56, y: gy - 44 };
		this.frog = { x: Math.max(8, this.fx - 74), y: this.H - 9 };
		this.portal = { x: cx - Math.min(Math.round(W * 0.3), 96), y: Math.max(16, Math.round(gy * 0.16)) };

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
		if (pumpkinDay(this.today)) {
			for (let dy = -r; dy <= r; dy++) {
				for (let dx = -r; dx <= r; dx++) {
					if (dx * dx + dy * dy > r * r + 2) continue;
					ctx.fillStyle = Math.abs(dx) % 6 === 2 ? '#c8651a' : dx > 5 ? '#d8751e' : '#f08a24';
					ctx.fillRect(x + dx, y + dy, 1, 1);
				}
			}
			ctx.fillStyle = '#ffe35a';
			for (const [dx, dy, w, h] of [[-6, -4, 4, 1], [-5, -5, 2, 1], [2, -4, 4, 1], [3, -5, 2, 1], [-7, 3, 14, 2], [-5, 5, 10, 1]]) ctx.fillRect(x + dx, y + dy, w, h);
			ctx.fillStyle = '#3f7a2a';
			ctx.fillRect(x - 1, y - r - 2, 3, 3);
			return canvas;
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

	setState(state: SceneState) {
		this.level = state.fire;
		this.burn = state.burn;
		this.snow = state.snow;
	}

	event({ kind, x = 0.5 }: SceneEvent) {
		if (kind === 'log') {
			for (let i = 0; i < 18; i++) this.spark(1.8);
		} else if (kind === 'pet') {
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
		} else if (kind === 'lantern' && this.lanterns.length < LANTERNS_MAX) {
			this.lanterns.push({ x: x * this.W, y: this.gy + 8, phase: this.rand() * 6.28 });
		} else if (kind === 'zoom') {
			this.zoom = ZOOM_SECONDS;
		} else if (kind === 'window') {
			this.windowCat = WINDOW_SECONDS;
		} else if (kind === 'door') {
			this.doorOpen = DOOR_SECONDS;
		} else if (kind === 'owl') {
			this.owl = OWL_SECONDS;
		} else if (kind === 'frog') {
			this.frogHop = 1;
		} else if (kind === 'smoke') {
			for (let i = 0; i < 6; i++) {
				this.puffs.push({ x: this.chimney.x - 2 + (i % 2) * 3, y: this.chimney.y, vx: 1.4, vy: -8, life: -i * 0.7, max: 6 });
			}
		} else if (kind === 'full') {
			this.rocketsLeft = 7;
		} else if (kind === 'rainbow') {
			this.rainbow = 20;
		}
	}

	private burst() {
		const color = ROCKETS[Math.floor(this.rand() * ROCKETS.length)];
		const x = this.W * (0.15 + this.rand() * 0.7);
		const y = this.gy * (0.15 + this.rand() * 0.4);
		for (let i = 0; i < 34; i++) {
			const a = this.rand() * 6.283;
			const speed = 12 + this.rand() * 26;
			this.rockets.push({ x, y, vx: Math.cos(a) * speed, vy: Math.sin(a) * speed, life: 0, max: 1 + this.rand() * 0.8, color });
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
			if (this.rainbow > 0) {
				const paint = hue((v / 12 + this.t * 0.4) % 1, 1);
				data[i * 4] = paint & 255;
				data[i * 4 + 1] = (paint >> 8) & 255;
				data[i * 4 + 2] = (paint >> 16) & 255;
				data[i * 4 + 3] = 255;
				continue;
			}
			data[i * 4] = rgb[0];
			data[i * 4 + 1] = rgb[1];
			data[i * 4 + 2] = rgb[2];
			data[i * 4 + 3] = 255;
		}
		this.fireArt.ctx.putImageData(this.fireImage, 0, 0);
	}

	protected update(dt: number) {
		this.level = Math.max(0, this.level - this.burn * dt);
		this.shown += (this.level - this.shown) * Math.min(1, dt * 1.6);
		this.snowAmount += ((this.snow ? 1 : 0) - this.snowAmount) * Math.min(1, dt / 5);
		this.awake = Math.max(0, this.awake - dt);
		this.rainbow = Math.max(0, this.rainbow - dt);
		this.zoom = Math.max(0, this.zoom - dt);
		this.owl = Math.max(0, this.owl - dt);
		this.doorOpen = Math.max(0, this.doorOpen - dt);
		this.windowCat = Math.max(0, this.windowCat - dt);
		this.frogHop = Math.max(0, this.frogHop - dt * 0.55);

		this.clock += dt;
		if (this.clock >= 1) {
			this.clock = 0;
			this.today = new Date();
			if (wishTime(this.today)) this.shootIn = Math.min(this.shootIn, 0.6);
		}
		if (this.rocketsLeft > 0 && (this.rocketClock -= dt) <= 0) {
			this.rocketClock = 0.55;
			this.rocketsLeft--;
			this.burst();
		}
		for (const p of this.rockets) {
			p.life += dt;
			p.x += p.vx * dt;
			p.y += p.vy * dt;
			p.vy += 16 * dt;
		}
		this.rockets = this.rockets.filter((p) => p.life < p.max);
		for (const p of this.puffs) {
			p.life += dt;
			if (p.life > 0) {
				p.x += p.vx * dt;
				p.y += p.vy * dt;
			}
		}
		this.puffs = this.puffs.filter((p) => p.life < p.max);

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

	private drawCabinSecrets() {
		const { ctx, door, win } = this;
		if (this.doorOpen > 0) {
			const wave = Math.sin(this.t * 9) > 0;
			ctx.fillStyle = '#ffcf7a';
			ctx.fillRect(door.x, door.y, 11, 18);
			ctx.fillStyle = '#6a4630';
			ctx.fillRect(door.x - 1, door.y, 2, 18);
			ctx.fillStyle = '#2a1a18';
			ctx.fillRect(door.x + 5, door.y + 6, 3, 3);
			ctx.fillRect(door.x + 4, door.y + 9, 5, 6);
			ctx.fillRect(door.x + 4, door.y + 15, 2, 3);
			ctx.fillRect(door.x + 7, door.y + 15, 2, 3);
			ctx.fillRect(door.x + 9, door.y + (wave ? 7 : 9), 1, 3);
		}
		if (this.windowCat > 0) {
			ctx.drawImage(this.art.windowCat, win.x + 9, win.y + 3);
		}
	}

	private drawOwl() {
		const { ctx, pine, owl } = this;
		if (owl <= 0) return;
		if (owl < 2) {
			const away = 2 - owl;
			const wing = Math.sin(this.t * 22) > 0 ? -1 : 1;
			const x = pine.x - away * 120;
			const y = pine.y - away * away * 26;
			ctx.fillStyle = '#6b4a32';
			ctx.fillRect(Math.round(x), Math.round(y), 5, 3);
			ctx.fillRect(Math.round(x) - 3, Math.round(y) + wing, 3, 1);
			ctx.fillRect(Math.round(x) + 5, Math.round(y) + wing, 3, 1);
			return;
		}
		const blink = Math.sin(this.t * 1.7) > 0.93;
		ctx.drawImage(blink ? this.art.owlAsleep : this.art.owl, pine.x - 3, pine.y);
	}

	private drawCat() {
		const { ctx, catX, catY } = this;
		if (this.zoom > 0) {
			const s = 1 - this.zoom / ZOOM_SECONDS;
			const across = this.W + 40;
			const run = catX + s * across;
			const x = run > this.W + 16 ? run - across : run;
			ctx.drawImage(this.art.run[Math.floor(this.t * 12) % 2], Math.round(x), catY + 1);
			return;
		}
		if (this.awake > 0) {
			ctx.drawImage(this.art.awake, catX - 2, catY - 4);
			if (santaTime(this.today)) ctx.drawImage(this.art.hat, catX + 5, catY - 8);
		} else {
			ctx.drawImage(Math.sin(this.t * 1.5) > 0 ? this.art.breath : this.art.asleep, catX, catY);
			if (santaTime(this.today)) ctx.drawImage(this.art.hat, catX + 11, catY - 3);
		}
	}

	private blit(art: HTMLCanvasElement, x: number, y: number) {
		this.ctx.drawImage(art, Math.round(x), Math.round(y));
	}

	protected draw() {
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
		this.drawCabinSecrets();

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

		this.drawCat();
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

		this.drawOwl();
		ctx.globalAlpha = 1;
		const hop = Math.sin(this.frogHop * Math.PI * 6);
		ctx.drawImage(this.art.frog, this.frog.x, this.frog.y - Math.round(Math.max(0, hop) * 9));
		for (const p of this.puffs) {
			if (p.life < 0) continue;
			ctx.globalAlpha = (1 - p.life / p.max) * 0.8;
			this.blit(this.art.smokeHeart, p.x, p.y);
		}
		ctx.globalAlpha = 1;
		for (const p of this.rockets) {
			ctx.fillStyle = p.color;
			ctx.globalAlpha = 1 - p.life / p.max;
			ctx.fillRect(Math.round(p.x), Math.round(p.y), 1, 1);
		}
		ctx.globalAlpha = 1;

		// a star that doesn't belong: the way back to space
		const beat = Math.sin(t * 2.6);
		ctx.fillStyle = beat > 0 ? '#7fe8ff' : '#3f7fb8';
		ctx.fillRect(this.portal.x - 1, this.portal.y, 3, 1);
		ctx.fillRect(this.portal.x, this.portal.y - 1, 1, 3);
		if (beat > 0.6) {
			ctx.fillRect(this.portal.x - 3, this.portal.y, 1, 1);
			ctx.fillRect(this.portal.x + 3, this.portal.y, 1, 1);
			ctx.fillRect(this.portal.x, this.portal.y - 3, 1, 1);
			ctx.fillRect(this.portal.x, this.portal.y + 3, 1, 1);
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

		const { ships } = this.hooks;
		for (const ship of ships.fleet.values()) drawFirefly(ctx, ships, ship, W, this.H, t);
	}
}
