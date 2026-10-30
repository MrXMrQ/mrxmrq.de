import { CRITICAL, lensMap, NO_RING, RINGS, ringSpeed, TURN, type Lens } from './blackhole';
import { BAYER, hue, layer, random, ramp, sprite } from './pixels';
import { drawShip } from './ships';
import { skyTile, TILE } from './sky';
import { pumpkinDay, santaTime, Stage, wishTime, type Hooks, type Message, type SceneEvent, type SceneState, type Spot } from './world';

/**
 * The main world of /aio/: a black hole with a turning disk, computed in blackhole.ts. A click
 * sends a comet into it, and a lot more is hidden around it (docs/aio.md lists it all).
 *
 * Every frame looks up each pixel in the lens, so stars and planets really bend around the hole;
 * everything that moves on its own is drawn over that with the canvas.
 */

const MASS_MIN = 2.6;
const TILT = (83 * Math.PI) / 180;
const ROLL = -0.2;
const LENS_DEPTH = 25;
const INNER_TURN_SECONDS = 2.6;
const DRIFT_X = 1.3;
const DRIFT_Y = 0.4;

const DISK_STEPS = 16;
const DISK = ramp(['#1c050e', '#4a0d16', '#86191a', '#bf3a17', '#e86a1a', '#f89d33', '#fccb6d', '#ffeab0', '#fff8e8', '#ffffff'], DISK_STEPS);
const RAINBOW_HUES = 64;
const RAINBOW = Uint32Array.from({ length: RAINBOW_HUES * 4 }, (_, i) => hue((i >> 2) / RAINBOW_HUES, 0.45 + (i & 3) * 0.18));
const BLACK = 0xff000000;

const COMET_SECONDS = 6.5;
const COMETS_MAX = 16;
const COMET_TRAIL = ['#ffffff', '#d4f6ff', '#9fe4ff', '#6ab8ff', '#4a7fe8', '#3a55b8', '#2c3a88'];
const JET = ['#ffffff', '#cfe9ff', '#8fc4ff', '#5a8cf0', '#3c5cc0'];
const WAVE_SPEED = 120;
const WAVE_WIDTH = 16;
const ZOOM_SECONDS = 4;
const SWALLOW_SECONDS = 4;
const STRIPES = ['#ff5a6a', '#ffa64a', '#ffe35a', '#6fe36f', '#5ab4ff', '#b47aff'];

const CAT = {
	h: '#cfd6e6',
	g: '#1a2348',
	y: '#9fc4ff',
	o: '#e0883a',
	d: '#a85a26',
	k: '#20140f',
	w: '#f4f4f8',
	p: '#ef8f8f',
	s: '#a7b1c8',
	r: '#e0503a'
};

const ASTRONAUT = [
	'....hhhhhhhhh....',
	'...hgyyggggggh...',
	'..hgygoggggoggh..',
	'..hggoodgdooggh..',
	'..hggoooooooggh..',
	'..hggokoookoggh..',
	'..hggoowpwooggh..',
	'..hgggowwwogggh..',
	'...hgggggggggh...',
	'....hhhhhhhhh....',
	'...sswwwwwwwss...',
	'..sswwrwwwrwwss..',
	'.ss.wwwwwwwww.ss.',
	'.ww.wwrrrrrww.ww.',
	'....wwwwwwwww.oo.',
	'....wwss.ssww..o.',
	'....www...www....',
	'....sss...sss....'
];

const UFO = [
	'......ccccc......',
	'.....cyyyyyc.....',
	'....ccyyyyycc....',
	'..sssssssssssss..',
	'.slslslslslslsls.',
	'..dddddddddddd...',
	'....ddddddddd....'
];
const UFO_COLORS = { c: '#7fe8d0', y: '#c8fff0', s: '#9aa3b8', l: '#ffe35a', d: '#5a6278' };

const HEART = ['.pp.pp.', 'ppppppp', 'ppppppp', '.ppppp.', '..ppp..', '...p...'];
const HAT = ['...rrrr..', '..rrrrrr.', '.rrrrrrrw', 'wwwwwwwww'];

// a cat's head in the stars, outline first, then its eyes
const CONSTELLATION: [number, number][] = [[6, 15], [2, 2], [15, 9], [30, 9], [43, 2], [39, 15], [36, 27], [22, 33], [9, 27]];
const CONSTELLATION_EYES: [number, number][] = [[16, 17], [29, 17]];

const WARP_RAYS = Array.from({ length: 150 }, (_, i) => {
	const rand = random(i + 3);
	return { angle: rand() * 6.283, start: 10 + rand() * 90, speed: 0.6 + rand() * 1.2, color: rand() < 0.3 ? '#9fd0ff' : '#ffffff' };
});

type Particle = { x: number; y: number; vx: number; vy: number; life: number; max: number };
type Comet = { r0: number; phi: number; age: number; trail: number[] };
type Streak = { x: number; y: number; age: number };

let textures: Float32Array | undefined;

/** Every ring of the disk gets its own clumps and lanes; rings turn on their own, like a real disk. */
function diskTexture() {
	if (textures) return textures;
	const rand = random(9);
	const tex = new Float32Array(RINGS * TURN);
	for (let ring = 0; ring < RINGS; ring++) {
		const base = 0.62 + rand() * 0.62;
		const waves = [1, 2, 3].map((k) => ({ count: Math.floor(k * k * 3 + rand() * k * 5), phase: rand() * 6.283, size: 0.42 / k }));
		for (let turn = 0; turn < TURN; turn++) {
			const a = (turn / TURN) * 6.283;
			let v = 1;
			for (const wave of waves) v += Math.sin(a * wave.count + wave.phase) * wave.size;
			tex[ring * TURN + turn] = base * Math.max(0.12, v);
		}
	}
	textures = tex;
	return tex;
}

function moonArt(pumpkin: boolean) {
	const r = 12;
	const { canvas, ctx } = layer(r * 2 + 1, r * 2 + 4);
	const [light, mid, dark] = pumpkin ? ['#ffb04a', '#f08a24', '#b85a14'] : ['#fff6dc', '#ece0c0', '#c9b995'];
	for (let y = -r; y <= r; y++) {
		for (let x = -r; x <= r; x++) {
			if (x * x + y * y > r * r + 2) continue;
			const side = x + y * 0.4;
			ctx.fillStyle = side < -6 ? light : side > 6 ? dark : mid;
			if (pumpkin && Math.abs(x) % 6 === 2) ctx.fillStyle = dark;
			ctx.fillRect(x + r, y + r + 3, 1, 1);
		}
	}
	if (pumpkin) {
		ctx.fillStyle = '#3f7a2a';
		ctx.fillRect(r - 1, 0, 3, 5);
		ctx.fillStyle = '#ffe35a';
		for (const [x, y, w, h] of [[-7, -4, 5, 1], [-6, -5, 3, 1], [-5, -6, 1, 1], [2, -4, 5, 1], [3, -5, 3, 1], [4, -6, 1, 1], [-8, 3, 16, 2], [-6, 5, 12, 1], [-1, -1, 2, 2]]) {
			ctx.fillRect(x + r, y + r + 3, w, h);
		}
		ctx.fillStyle = '#b85a14';
		ctx.fillRect(r - 4, r + 6, 2, 1);
		ctx.fillRect(r + 2, r + 6, 2, 1);
	} else {
		ctx.fillStyle = '#d8c8a4';
		for (const [x, y, s] of [[-6, -6, 4], [3, 4, 3], [-5, 5, 2], [6, -4, 2], [1, -8, 2]]) ctx.fillRect(x + r, y + r + 3, s, s);
	}
	return canvas;
}

/** A rock with a tiny tent and a very small fire on it. Nobody would ever click that. */
function asteroidArt() {
	const rand = random(14);
	const w = 42;
	const h = 22;
	const { canvas, ctx } = layer(w, h);
	const ground = 9;
	for (let x = 2; x < w - 2; x++) {
		const edge = Math.sin(((x - 2) / (w - 4)) * Math.PI);
		const bottom = ground + Math.round(edge * 11 + Math.sin(x * 0.9) * 1.4);
		for (let y = ground + Math.round((1 - edge) * 2); y < bottom; y++) {
			const shade = rand() + (y - ground) * 0.05 + (x / w) * 0.25;
			ctx.fillStyle = shade < 0.5 ? '#6b6580' : shade < 0.95 ? '#4d485e' : '#332f42';
			ctx.fillRect(x, y, 1, 1);
		}
		ctx.fillStyle = '#7f7a96';
		ctx.fillRect(x, ground + Math.round((1 - edge) * 2), 1, 1);
	}
	for (let i = 0; i < 6; i++) {
		ctx.fillStyle = i % 2 ? '#332f42' : '#2a2736';
		ctx.fillRect(9 + Math.floor(rand() * 24), 13 + Math.floor(rand() * 5), 2, 1);
	}
	// the tent
	for (let y = 0; y < 7; y++) {
		ctx.fillStyle = '#c8423a';
		ctx.fillRect(14 - y, 3 + y, y + 1, 1);
		ctx.fillStyle = '#e8705a';
		ctx.fillRect(15, 3 + y, y, 1);
	}
	ctx.fillStyle = '#2a1416';
	ctx.fillRect(14, 6, 2, 4);
	// wood for the fire
	ctx.fillStyle = '#6a4630';
	ctx.fillRect(26, 9, 5, 1);
	return canvas;
}

export class Space extends Stage {
	private readonly tile = skyTile();
	private readonly tex = diskTexture();
	private readonly speeds = Float32Array.from({ length: RINGS }, (_, ring) => ringSpeed(ring, INNER_TURN_SECONDS));
	private readonly turned = new Float32Array(RINGS);
	private readonly art = {
		cat: sprite(ASTRONAUT, CAT),
		ufo: sprite(UFO, UFO_COLORS),
		heart: sprite(HEART, { p: '#ff7a8e' }),
		hat: sprite(HAT, { r: '#d8303a', w: '#ffffff' }),
		moon: moonArt(false),
		pumpkin: moonArt(true),
		rock: asteroidArt()
	};

	private lens!: Lens;
	private image!: ImageData;
	private pixels!: Uint32Array;
	private dither!: Float32Array;
	private dust: { x: number; y: number; speed: number; color: number }[] = [];
	private cx = 0;
	private cy = 0;
	private M = 5;
	private cat = { x: 0, y: 0 };
	private moon = { x: 0, y: 0 };
	private rock = { x: 0, y: 0 };
	private stars = { x: 0, y: 0 };

	private level = 0.45;
	private shown = 0.45;
	private burn = 0;
	private flare = 0;
	private jet = 0;
	private shake = 0;
	private rainbow = 0;
	private moonFace = 0;
	private constellation = 0;
	private flip = 0;
	private zoom = 0;
	private zoomTrail: { x: number; y: number }[] = [];
	private abduct = -1;
	private warp = -1;
	private swallowed = 0;
	private clock = 0;
	private shootIn = 9;
	private ufoIn = 70 + Math.random() * 120;
	private ufo: { x: number; y: number; dir: number } | null = null;
	private waves: { age: number; power: number }[] = [];
	private comets: Comet[] = [];
	private jets: Particle[] = [];
	private sparks: Particle[] = [];
	private hearts: Particle[] = [];
	private streaks: Streak[] = [];
	private today = new Date();

	constructor(canvas: HTMLCanvasElement, hooks: Hooks) {
		super(canvas, hooks);
	}

	protected build() {
		const { W, H } = this;
		this.M = Math.max(MASS_MIN, Math.min(W / 64, H / 36));
		this.cx = W / 2;
		this.cy = H / 2;
		this.lens = lensMap({ W, H, cx: this.cx, cy: this.cy, M: this.M, tilt: TILT, roll: ROLL, depth: LENS_DEPTH });
		this.image = this.ctx.createImageData(W, H);
		this.pixels = new Uint32Array(this.image.data.buffer);
		this.dither = Float32Array.from({ length: W * H }, (_, i) => BAYER[(((Math.floor(i / W) & 3) << 2) | (i % W & 3))] - 0.5);

		const { cx, cy } = this;
		this.cat = { x: Math.round(cx - Math.min(W * 0.36, 118)), y: Math.round(cy + Math.min(H * 0.24, 46)) };
		this.moon = { x: Math.round(cx + Math.min(W * 0.38, 126)), y: Math.round(cy - Math.min(H * 0.29, 54)) };
		this.rock = { x: Math.round(cx + Math.min(W * 0.34, 112)), y: Math.round(cy + Math.min(H * 0.36, 66)) };
		this.stars = { x: Math.round(cx - Math.min(W * 0.46, 148)), y: Math.round(cy - Math.min(H * 0.44, 78)) };

		const rand = random(31);
		this.dust = Array.from({ length: Math.round((W * H) / 900) }, () => {
			const near = rand();
			return { x: rand() * W, y: rand() * H, speed: 3 + near * 7, color: near > 0.7 ? 0xffffffff : 0xffc8bcb0 };
		});
	}

	protected spots(): Spot[] {
		const hole = (CRITICAL + 1) * this.M;
		return [
			{ key: 'hole', rect: this.percent({ x: this.cx - hole, y: this.cy - hole, w: hole * 2, h: hole * 2 }), message: { type: 'pulse' }, label: ['Schwarzes Loch anstoßen', 'Nudge the black hole'] },
			{ key: 'cat', rect: this.percent({ x: this.cat.x - 13, y: this.cat.y - 13, w: 26, h: 26 }), message: { type: 'pet' }, label: ['Katze streicheln', 'Pet the cat'] },
			{ key: 'moon', rect: this.percent({ x: this.moon.x - 14, y: this.moon.y - 14, w: 28, h: 28 }), message: { type: 'moon' }, label: ['Mond antippen', 'Tap the moon'] }
		];
	}

	setState(state: SceneState) {
		this.level = state.fire / 100;
		this.burn = state.burn / 100;
	}

	pick(x: number, y: number): Message {
		const px = x * this.W;
		const py = y * this.H;
		if (this.ufo && Math.abs(px - this.ufo.x) < 14 && Math.abs(py - this.ufo.y) < 10) {
			this.ufo = null;
			return { type: 'abduct' };
		}
		if (Math.abs(px - this.rock.x) < 23 && Math.abs(py - this.rock.y) < 13) return { type: 'world' };
		for (const [sx, sy] of [...CONSTELLATION, ...CONSTELLATION_EYES]) {
			if (Math.hypot(px - this.stars.x - sx, py - this.stars.y - sy) < 5) return { type: 'constellation' };
		}
		return { type: 'comet', x: Math.round(x * 1000) / 1000, y: Math.round(y * 1000) / 1000 };
	}

	leave() {
		this.warp = 0;
		return 1000;
	}

	event({ kind, x = 0.5, y = 0.5 }: SceneEvent) {
		if (kind === 'comet') {
			if (this.comets.length >= COMETS_MAX) return;
			const dx = x * this.W - this.cx;
			const dy = this.cy - y * this.H;
			const r0 = Math.max(this.M * 9, Math.hypot(dx, dy));
			this.comets.push({ r0, phi: Math.atan2(dy * Math.cos(ROLL) - dx * Math.sin(ROLL), dx * Math.cos(ROLL) + dy * Math.sin(ROLL)), age: 0, trail: [] });
		} else if (kind === 'pulse') {
			this.waves.push({ age: 0, power: 7 });
			this.flare = Math.max(this.flare, 0.35);
			this.shake = 0.3;
		} else if (kind === 'full') {
			for (let i = 0; i < 3; i++) this.waves.push({ age: -i * 0.45, power: 10 });
			this.flare = 1.6;
			this.shake = 0.8;
			this.jet = 2.2;
			this.fireJets(90);
		} else if (kind === 'swallow') {
			this.flare = Math.max(this.flare, 0.5);
			this.waves.push({ age: 0, power: 3 });
		} else if (kind === 'pet') {
			this.flip = 1;
			for (let i = 0; i < 3; i++) {
				this.hearts.push({ x: this.cat.x - 3 + (i - 1) * 7, y: this.cat.y - 16 - i * 4, vx: (i - 1) * 1.5, vy: -9 - i * 2, life: 0, max: 2 + i * 0.3 });
			}
		} else if (kind === 'zoom') {
			this.zoom = ZOOM_SECONDS;
			this.zoomTrail = [];
		} else if (kind === 'moon') {
			this.moonFace = 4;
		} else if (kind === 'constellation') {
			this.constellation = 9;
		} else if (kind === 'rainbow') {
			this.rainbow = 20;
		} else if (kind === 'abduct' && this.abduct < 0) {
			this.abduct = 0;
			this.ufo = null;
		}
	}

	private fireJets(count: number) {
		const ax = -Math.sin(ROLL);
		const ay = -Math.cos(ROLL);
		const start = CRITICAL * this.M * 1.1;
		for (let i = 0; i < count; i++) {
			const side = i % 2 ? 1 : -1;
			const speed = 110 + Math.random() * 130;
			const spread = (Math.random() - 0.5) * 9;
			this.jets.push({
				x: this.cx + ax * side * start,
				y: this.cy + ay * side * start,
				vx: ax * side * speed - ay * spread,
				vy: ay * side * speed + ax * spread,
				life: -Math.random() * 0.7,
				max: 0.7 + Math.random() * 0.7
			});
		}
	}

	private cometHit() {
		this.flare = Math.max(this.flare, 1);
		this.waves.push({ age: 0, power: 3.5 });
		this.shake = Math.max(this.shake, 0.35);
		this.jet = 1.3;
		this.fireJets(60);
	}

	protected update(dt: number) {
		this.level = Math.max(0, this.level - this.burn * dt);
		this.shown += (this.level - this.shown) * Math.min(1, dt * 0.5);
		this.flare = Math.max(0, this.flare - dt * 0.55);
		this.jet = Math.max(this.shown > 0.85 ? 0.12 : 0, this.jet - dt * 0.8);
		this.shake = Math.max(0, this.shake - dt);
		this.rainbow = Math.max(0, this.rainbow - dt);
		this.moonFace = Math.max(0, this.moonFace - dt);
		this.constellation = Math.max(0, this.constellation - dt);
		this.flip = Math.max(0, this.flip - dt);
		this.swallowed = Math.max(0, this.swallowed - dt);
		for (let ring = 0; ring < RINGS; ring++) this.turned[ring] = (this.turned[ring] + this.speeds[ring] * TURN * dt) % TURN;

		for (const wave of this.waves) wave.age += dt;
		this.waves = this.waves.filter((wave) => wave.age * WAVE_SPEED < this.W);

		for (const comet of this.comets) {
			comet.age += dt;
			const s = Math.min(1, comet.age / COMET_SECONDS);
			const { x, y, r } = this.cometAt(comet, s);
			comet.phi += dt * 7.5 * Math.pow(4 / (r / this.M), 1.1);
			comet.trail.push(x, y);
			if (comet.trail.length > 2 * (34 + s * 70)) comet.trail.splice(0, 2);
			if (s === 1) this.cometHit();
		}
		this.comets = this.comets.filter((comet) => comet.age < COMET_SECONDS);

		for (const list of [this.jets, this.sparks, this.hearts]) {
			for (const p of list) {
				p.life += dt;
				if (p.life > 0) {
					p.x += p.vx * dt;
					p.y += p.vy * dt;
				}
			}
		}
		this.jets = this.jets.filter((p) => p.life < p.max);
		this.hearts = this.hearts.filter((p) => p.life < p.max);

		for (const star of this.dust) {
			star.x -= star.speed * dt;
			if (star.x < 0) star.x += this.W;
		}

		if (this.zoom > 0) {
			this.zoom = Math.max(0, this.zoom - dt);
			const { x, y } = this.catPlace();
			this.zoomTrail.push({ x, y });
			if (this.zoomTrail.length > 46) this.zoomTrail.shift();
		} else if (this.zoomTrail.length) {
			this.zoomTrail.shift();
		}
		if (this.abduct >= 0 && (this.abduct += dt) > 11.4) this.abduct = -1;
		if (this.warp >= 0) this.warp += dt;

		const mine = this.hooks.ships.mine;
		if (mine && this.swallowed === 0) {
			const at = Math.floor(mine.y * this.H) * this.W + Math.floor(mine.x * this.W);
			if (this.lens.shadow[at]) {
				this.swallowed = SWALLOW_SECONDS;
				this.hooks.ships.loseMine();
				this.hooks.send({ type: 'swallow' });
			}
		}

		this.clock += dt;
		if (this.clock >= 1) {
			this.clock = 0;
			this.today = new Date();
			if (wishTime(this.today)) this.shootIn = Math.min(this.shootIn, 0.6);
		}
		this.shootIn -= dt;
		if (this.shootIn <= 0) {
			this.streaks.push({ x: Math.random() * this.W * 0.8, y: Math.random() * this.H * 0.45, age: 0 });
			this.shootIn = 30 + Math.random() * 50;
		}
		for (const streak of this.streaks) streak.age += dt;
		this.streaks = this.streaks.filter((streak) => streak.age < 0.8);

		this.ufoIn -= dt;
		if (this.ufoIn <= 0 && !this.ufo && this.abduct < 0) {
			const dir = Math.random() < 0.5 ? 1 : -1;
			this.ufo = { x: dir > 0 ? -20 : this.W + 20, y: 14 + Math.random() * this.H * 0.2, dir };
			this.ufoIn = 110 + Math.random() * 160;
		}
		if (this.ufo) {
			this.ufo.x += this.ufo.dir * 34 * dt;
			this.ufo.y += Math.sin(this.t * 2.2) * 6 * dt;
			if (this.ufo.x < -24 || this.ufo.x > this.W + 24) this.ufo = null;
		}
	}

	/** Where a comet is: it falls in along a spiral that flattens into the disk. */
	private cometAt(comet: Comet, s: number) {
		const end = CRITICAL * this.M * 1.15;
		const r = end + (comet.r0 - end) * Math.pow(1 - s, 0.62);
		const flat = 1 + (Math.cos(TILT) * 1.6 - 1) * s * s * (3 - 2 * s);
		const ix = r * Math.cos(comet.phi);
		const iy = r * Math.sin(comet.phi) * flat;
		return {
			x: this.cx + ix * Math.cos(ROLL) - iy * Math.sin(ROLL),
			y: this.cy - ix * Math.sin(ROLL) - iy * Math.cos(ROLL),
			r,
			behind: Math.sin(comet.phi) > 0 && s > 0.3
		};
	}

	private catPlace() {
		const { x, y } = this.cat;
		const bob = { x: Math.round(Math.sin(this.t * 0.4) * 3), y: Math.round(Math.sin(this.t * 0.9) * 2) };
		if (this.zoom > 0) {
			const s = 1 - this.zoom / ZOOM_SECONDS;
			const across = this.W + 60;
			const run = x + s * s * (3 - 2 * s) * across;
			return { x: run > this.W + 20 ? run - across : run, y: y + Math.sin(s * 14) * 14, gone: false, lift: 0 };
		}
		const a = this.abduct;
		let lift = 0;
		if (a >= 1.4 && a < 3) lift = (a - 1.4) / 1.6;
		else if (a >= 3 && a < 8.4) lift = 1;
		else if (a >= 8.4 && a < 10) lift = 1 - (a - 8.4) / 1.6;
		const top = 30;
		return { x: x + bob.x, y: y + bob.y - lift * (y - top), gone: a >= 3 && a < 8.4, lift };
	}

	private render() {
		const { W, H, lens, tile, tex, pixels, dither, waves } = this;
		const { skyX, skyY, shadow, ringA, turnA, lightA, ringB, turnB, lightB, dist, outX, outY } = lens;
		const drawn = Int32Array.from(this.turned);
		const sx = Math.floor(this.t * DRIFT_X);
		const sy = Math.floor(this.t * DRIFT_Y);
		const gain = (0.95 + this.shown * 1.15) * (1 + this.flare * 1.3) * (DISK_STEPS - 1);
		const n = W * H;
		const size = TILE - 1;
		const rainbow = this.rainbow > 0;
		const spin = Math.floor(this.t * 34);
		const live = waves.filter((wave) => wave.age >= 0).map((wave) => ({ r: wave.age * WAVE_SPEED, power: wave.power * Math.max(0, 1 - wave.age / 2.2) }));

		for (let i = 0; i < n; i++) {
			let color = BLACK;
			if (!shadow[i]) {
				let x = skyX[i] + sx;
				let y = skyY[i] + sy;
				for (let w = 0; w < live.length; w++) {
					const off = dist[i] - live[w].r;
					if (off > -WAVE_WIDTH && off < WAVE_WIDTH) {
						const push = (1 - Math.abs(off) / WAVE_WIDTH) * live[w].power * (off > 0 ? 1 : -1);
						x += Math.round(outX[i] * push);
						y += Math.round(outY[i] * push);
					}
				}
				color = tile[((y & size) << 9) | (x & size)];
			}
			const a = ringA[i];
			const b = ringB[i];
			if (a !== NO_RING || b !== NO_RING) {
				let light = 0;
				if (a !== NO_RING) light += lightA[i] * tex[(a << 8) | ((turnA[i] - drawn[a]) & 255)];
				if (b !== NO_RING) light += lightB[i] * tex[(b << 8) | ((turnB[i] - drawn[b]) & 255)];
				const step = light * gain + dither[i];
				if (step >= 1) {
					if (rainbow) color = RAINBOW[(((a === NO_RING ? b : a) * 3 + spin) & 63) * 4 + Math.min(3, step >> 2)];
					else color = DISK[step >= DISK_STEPS ? DISK_STEPS - 1 : step | 0];
				}
			}
			pixels[i] = color;
		}
		for (const star of this.dust) {
			const at = Math.floor(star.y) * W + Math.floor(star.x);
			if (!lens.solid[at]) pixels[at] = star.color;
		}
		const shaking = this.shake > 0 && !this.hooks.calm;
		this.ctx.putImageData(this.image, shaking ? Math.round((Math.random() - 0.5) * 2) : 0, shaking ? Math.round((Math.random() - 0.5) * 2) : 0);
	}

	private drawConstellation() {
		const { ctx, stars } = this;
		const points = [...CONSTELLATION, ...CONSTELLATION_EYES];
		const lit = this.constellation;
		ctx.fillStyle = lit > 0 ? '#ffffff' : '#c9cff5';
		for (const [x, y] of points) {
			if (lit > 0 || Math.sin(this.t * 1.3 + x) > -0.5) ctx.fillRect(stars.x + x, stars.y + y, 1, 1);
		}
		if (lit <= 0) return;
		const shown = Math.min(1, (9 - lit) / 2.2) * CONSTELLATION.length;
		ctx.fillStyle = '#9fc4ff';
		ctx.globalAlpha = Math.min(0.75, lit);
		for (let i = 0; i < CONSTELLATION.length; i++) {
			const part = Math.min(1, Math.max(0, shown - i));
			const [ax, ay] = CONSTELLATION[i];
			const [bx, by] = CONSTELLATION[(i + 1) % CONSTELLATION.length];
			const steps = Math.ceil(Math.hypot(bx - ax, by - ay));
			for (let s = 0; s < steps * part; s++) {
				ctx.fillRect(Math.round(stars.x + ax + ((bx - ax) * s) / steps), Math.round(stars.y + ay + ((by - ay) * s) / steps), 1, 1);
			}
		}
		ctx.globalAlpha = 1;
	}

	private drawMoon() {
		const { ctx, moon, t } = this;
		const pumpkin = pumpkinDay(this.today);
		const art = pumpkin ? this.art.pumpkin : this.art.moon;
		const x = moon.x - 12;
		const y = moon.y - 15;
		ctx.drawImage(art, x, y);
		if (this.moonFace > 0 && !pumpkin) {
			const r = 12;
			const top = y + 3;
			ctx.fillStyle = '#4a3f33';
			ctx.fillRect(x + r - 5, top + r - 3, 2, 2);
			if (this.moonFace < 2.2 && this.moonFace > 1.2) ctx.fillRect(x + r + 2, top + r - 2, 3, 1);
			else ctx.fillRect(x + r + 3, top + r - 3, 2, 2);
			ctx.fillRect(x + r - 3, top + r + 3, 7, 1);
			ctx.fillRect(x + r - 4, top + r + 2, 1, 1);
			ctx.fillRect(x + r + 4, top + r + 2, 1, 1);
			ctx.fillStyle = '#f0a0a0';
			ctx.fillRect(x + r - 8, top + r, 2, 1);
			ctx.fillRect(x + r + 7, top + r, 2, 1);
		} else if (pumpkin && Math.sin(t * 9) > 0.92) {
			ctx.fillStyle = '#fff3a0';
			ctx.fillRect(x + 11, y + 13, 3, 2);
		}
	}

	private drawRock() {
		const { ctx, rock, t } = this;
		const y = Math.round(rock.y + Math.sin(t * 0.5) * 1.5);
		const x = rock.x - 21;
		ctx.drawImage(this.art.rock, x, y - 11);
		const big = Math.sin(t * 11) + Math.sin(t * 17) > 0;
		ctx.fillStyle = '#f07a1e';
		ctx.fillRect(x + 27, y - 4, 3, big ? 3 : 2);
		ctx.fillStyle = '#ffd35a';
		ctx.fillRect(x + 28, y - (big ? 3 : 2), 1, 1);
	}

	private drawCat() {
		const { ctx } = this;
		const { x, y, gone, lift } = this.catPlace();
		STRIPES.forEach((color, row) => {
			ctx.fillStyle = color;
			for (const p of this.zoomTrail) ctx.fillRect(Math.round(p.x) - 5, Math.round(p.y) - 3 + row * 2, 3, 2);
		});
		if (gone) return;
		ctx.save();
		ctx.translate(Math.round(x), Math.round(y));
		// a somersault in clean quarter turns, or in a beam of light while it goes up
		const quarter = this.flip > 0 ? Math.floor((1 - this.flip) * 4) : lift > 0 ? Math.floor(lift * 6) : 0;
		ctx.rotate((quarter * Math.PI) / 2);
		ctx.drawImage(this.art.cat, -9, -9);
		if (santaTime(this.today)) ctx.drawImage(this.art.hat, -5, -12);
		ctx.restore();
	}

	private drawAbduction() {
		const { ctx, cat, W } = this;
		const a = this.abduct;
		if (a < 0) return;
		const parked = { x: cat.x, y: 20 };
		let ufo = parked;
		let beam = false;
		if (a < 1.4) ufo = { x: parked.x, y: -14 + (a / 1.4) * 34 };
		else if (a < 3) beam = true;
		else if (a < 4.2) ufo = { x: parked.x + ((a - 3) / 1.2) * W, y: 20 - (a - 3) * 12 };
		else if (a < 7) return;
		else if (a < 8.4) ufo = { x: parked.x + (1 - (a - 7) / 1.4) * W, y: 20 };
		else if (a < 10) beam = true;
		else ufo = { x: parked.x, y: 20 - ((a - 10) / 1.2) * 40 };
		if (beam) {
			ctx.fillStyle = '#c8fff0';
			for (let y = ufo.y + 6, i = 0; y < cat.y + 12; y++, i++) {
				const half = 3 + i * 0.09;
				ctx.globalAlpha = 0.18 + (Math.sin(y * 0.5 - this.t * 12) > 0 ? 0.14 : 0);
				ctx.fillRect(Math.round(ufo.x - half), y, Math.round(half * 2), 1);
			}
			ctx.globalAlpha = 1;
		}
		ctx.drawImage(this.art.ufo, Math.round(ufo.x - 8), Math.round(ufo.y - 3));
	}

	private drawComets() {
		const { ctx, lens, W, H } = this;
		const hidden = (x: number, y: number, behind: boolean) => x < 0 || y < 0 || x >= W || y >= H || (behind && lens.solid[y * W + x] === 1);
		for (const comet of this.comets) {
			const s = Math.min(1, comet.age / COMET_SECONDS);
			const head = this.cometAt(comet, s);
			const count = comet.trail.length / 2;
			for (let i = 1; i < count; i++) {
				const fromX = comet.trail[i * 2 - 2];
				const fromY = comet.trail[i * 2 - 1];
				const toX = comet.trail[i * 2];
				const toY = comet.trail[i * 2 + 1];
				const steps = Math.ceil(Math.max(Math.abs(toX - fromX), Math.abs(toY - fromY)));
				const near = (count - i) / count;
				const color = COMET_TRAIL[Math.min(COMET_TRAIL.length - 1, Math.floor(near * COMET_TRAIL.length))];
				const wide = near < 0.45;
				for (let k = 0; k < steps; k++) {
					const x = Math.round(fromX + ((toX - fromX) * k) / steps);
					const y = Math.round(fromY + ((toY - fromY) * k) / steps);
					if (hidden(x, y, head.behind)) continue;
					ctx.fillStyle = color;
					ctx.fillRect(x, y, wide ? 2 : 1, wide ? 2 : 1);
				}
			}
			const x = Math.round(head.x);
			const y = Math.round(head.y);
			if (hidden(x, y, head.behind)) continue;
			ctx.fillStyle = '#9fe4ff';
			ctx.fillRect(x - 2, y - 1, 5, 3);
			ctx.fillRect(x - 1, y - 2, 3, 5);
			ctx.fillStyle = '#ffffff';
			ctx.fillRect(x - 1, y - 1, 3, 3);
		}
	}

	/** Two beams along the hole's axis: thick and white when it swallowed something. */
	private drawJets() {
		const { ctx, W, H, cx, cy } = this;
		const power = Math.min(1, this.jet);
		if (power <= 0) return;
		const ax = -Math.sin(ROLL);
		const ay = -Math.cos(ROLL);
		const start = CRITICAL * this.M * 1.08;
		const reach = Math.hypot(W, H) / 2;
		const halfWidth = 0.6 + power * 2.2;
		for (const side of [1, -1]) {
			for (let d = start; d < reach; d += 1) {
				const x = cx + ax * side * d;
				const y = cy + ay * side * d;
				const fade = 1 - (d - start) / (reach - start);
				const ripple = Math.sin(d * 0.35 - this.t * 26) * 0.5 + 0.5;
				const width = halfWidth * (0.45 + fade * 0.55) * (1 + (d - start) * 0.012);
				const across = Math.round(width);
				for (let w = -across; w <= across; w++) {
					const edge = Math.abs(w) / (across + 0.5);
					ctx.fillStyle = JET[Math.min(JET.length - 1, Math.floor(edge * 2.4 + (1 - fade) * 2.2 + ripple * 0.6))];
					ctx.globalAlpha = Math.min(1, power * 1.6) * (0.35 + fade * 0.65);
					ctx.fillRect(Math.round(x - ay * side * w), Math.round(y + ax * side * w), 1, 1);
				}
			}
		}
		ctx.globalAlpha = 1;
	}

	private drawWarp() {
		const { ctx, cx, cy, W } = this;
		if (this.warp < 0) return;
		const pace = this.warp * this.warp * W * 1.6;
		for (const ray of WARP_RAYS) {
			const cos = Math.cos(ray.angle);
			const sin = Math.sin(ray.angle);
			const from = ray.start + pace * ray.speed * 0.4;
			const length = 2 + pace * ray.speed;
			ctx.fillStyle = ray.color;
			for (let d = 0; d < length; d += 1.5) {
				ctx.fillRect(Math.round(cx + cos * (from + d)), Math.round(cy + sin * (from + d) * 0.7), 1, 1);
			}
		}
	}

	protected draw() {
		const { ctx, W, H } = this;
		this.render();
		this.drawConstellation();
		this.drawMoon();
		this.drawRock();

		for (const streak of this.streaks) {
			ctx.fillStyle = '#ffffff';
			for (let i = 0; i < 14; i++) {
				ctx.globalAlpha = (1 - i / 14) * (1 - streak.age / 0.8);
				ctx.fillRect(Math.round(streak.x + streak.age * 170 - i * 2), Math.round(streak.y + streak.age * 60 - i * 0.7), 2, 1);
			}
		}
		ctx.globalAlpha = 1;

		if (this.ufo) ctx.drawImage(this.art.ufo, Math.round(this.ufo.x - 8), Math.round(this.ufo.y - 3));
		this.drawAbduction();
		this.drawCat();
		for (const p of this.hearts) {
			ctx.globalAlpha = Math.min(1, (p.max - p.life) * 2);
			ctx.drawImage(this.art.heart, Math.round(p.x), Math.round(p.y));
		}
		ctx.globalAlpha = 1;

		this.drawJets();
		this.drawComets();
		for (const p of this.jets) {
			if (p.life < 0) continue;
			ctx.fillStyle = JET[Math.min(JET.length - 1, Math.floor((p.life / p.max) * JET.length))];
			ctx.fillRect(Math.round(p.x), Math.round(p.y), 1, 1);
		}

		const { ships } = this.hooks;
		for (const ship of ships.fleet.values()) {
			if (ship === ships.mine && this.swallowed > 0) continue;
			const at = Math.floor(ship.y * H) * W + Math.floor(ship.x * W);
			if (!this.lens.shadow[at]) drawShip(ctx, ships, ship, W, H, this.t);
		}
		this.drawWarp();
	}
}
