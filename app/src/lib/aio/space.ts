import { CRITICAL, lensMap, NO_RING, RINGS, ringSpeed, TURN, type Lens } from './blackhole';
import { BAYER, HEART, layer, random, ramp, sprite } from './pixels';
import { skyTile, TILE } from './sky';
import { Stage, type Hooks, type SceneEvent, type SceneState, type Spot } from './world';

/**
 * /aio2/: a black hole, computed in blackhole.ts and slow on purpose, watched by a cat in a space
 * suit from its rock. Everything has a reason: a star that falls in feeds the disk, which stays
 * brighter for hours, and close to the hole time itself can slow down.
 *
 * Every frame looks up each pixel in the lens, so the sky really bends around the hole; what
 * moves on its own is drawn over that.
 */

const MASS_MIN = 2.6;
const TILT = (83 * Math.PI) / 180;
const ROLL = -0.2;
const LENS_DEPTH = 25;
const INNER_TURN_SECONDS = 12;
const DRIFT_X = 0.22;
const DRIFT_Y = 0.07;

const DISK_STEPS = 12;
const DISK = ramp(['#1c050e', '#4a0d16', '#86191a', '#bf3a17', '#e86a1a', '#f89d33', '#fccb6d', '#ffeab0', '#fff8e8'], DISK_STEPS);
const BLACK = 0xff000000;

const STAR_SECONDS = 16;
const STARS_MAX = 6;
const STAR_TRAIL = ['#ffffff', '#ffe9c0', '#f4c98a', '#c08a70', '#7a5a70', '#4a3a60'];
const SLOW_SECONDS = 7;
const SLOW_PACE = 0.05;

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
	'...wwwss.sswww.o.',
	'..sss.......sss..'
];

const ASTRONAUT_WAVE = [
	'....hhhhhhhhh....',
	'...hgyyggggggh...',
	'..hgygoggggoggh..',
	'..hggoodgdooggh..',
	'..hggoooooooggh.w',
	'..hggokoookoggh.w',
	'..hggoowpwooggh.s',
	'..hgggowwwogggh.s',
	'...hgggggggggh..s',
	'....hhhhhhhhh..ss',
	'...sswwwwwwwssss.',
	'..sswwrwwwrwwss..',
	'.ss.wwwwwwwww....',
	'.ww.wwrrrrrww....',
	'....wwwwwwwww.oo.',
	'...wwwss.sswww.o.',
	'..sss.......sss..'
];

type Particle = { x: number; y: number; vx: number; vy: number; life: number; max: number };
type Star = { r0: number; phi: number; age: number; trail: number[] };

let textures: Float32Array | undefined;

/** Soft clumps that turn slowly; rings turn on their own, like in a real disk. */
function diskTexture() {
	if (textures) return textures;
	const rand = random(9);
	const tex = new Float32Array(RINGS * TURN);
	let base = 1;
	for (let ring = 0; ring < RINGS; ring++) {
		base += (1 - base) * 0.3 + (rand() - 0.5) * 0.22;
		const waves = [
			{ count: 1 + Math.floor(rand() * 3), phase: rand() * 6.283, size: 0.16 },
			{ count: 4 + Math.floor(rand() * 4), phase: rand() * 6.283, size: 0.07 }
		];
		for (let turn = 0; turn < TURN; turn++) {
			const a = (turn / TURN) * 6.283;
			let v = 1;
			for (const wave of waves) v += Math.sin(a * wave.count + wave.phase) * wave.size;
			tex[ring * TURN + turn] = base * v;
		}
	}
	textures = tex;
	return tex;
}

/** A rock with a tiny tent and a very small fire: the best seat in the universe. */
function rockArt() {
	const rand = random(14);
	const w = 62;
	const h = 30;
	const { canvas, ctx } = layer(w, h);
	const top = 11;
	for (let x = 2; x < w - 2; x++) {
		const edge = Math.sin(((x - 2) / (w - 4)) * Math.PI);
		const start = top + Math.round((1 - edge) * 3);
		const bottom = top + Math.round(edge * 17 + Math.sin(x * 0.7) * 1.6);
		for (let y = start; y < bottom; y++) {
			const shade = rand() * 0.6 + (y - top) * 0.05 + (x / w) * 0.25;
			ctx.fillStyle = shade < 0.5 ? '#6b6580' : shade < 0.85 ? '#4d485e' : '#332f42';
			ctx.fillRect(x, y, 1, 1);
		}
		ctx.fillStyle = '#7f7a96';
		ctx.fillRect(x, start, 1, 1);
	}
	for (let y = 0; y < 8; y++) {
		ctx.fillStyle = '#c8423a';
		ctx.fillRect(50 - y, 3 + y, y + 1, 1);
		ctx.fillStyle = '#e8705a';
		ctx.fillRect(51, 3 + y, y, 1);
	}
	ctx.fillStyle = '#2a1416';
	ctx.fillRect(50, 7, 2, 4);
	return canvas;
}

export class Space extends Stage {
	private readonly tile = skyTile();
	private readonly tex = diskTexture();
	private readonly speeds = Float32Array.from({ length: RINGS }, (_, ring) => ringSpeed(ring, INNER_TURN_SECONDS));
	private readonly turned = new Float32Array(RINGS);
	private readonly art = {
		cat: sprite(ASTRONAUT, CAT),
		wave: sprite(ASTRONAUT_WAVE, CAT),
		heart: sprite(HEART, { p: '#ff7a8e' }),
		rock: rockArt()
	};

	private lens!: Lens;
	private image!: ImageData;
	private pixels!: Uint32Array;
	private dither!: Float32Array;
	private cx = 0;
	private cy = 0;
	private M = 5;
	private rock = { x: 0, y: 0 };

	private level = 0.45;
	private shown = 0.45;
	private burn = 0;
	private glow = 0;
	/** how fast time runs here */
	private pace = 1;
	private slowLeft = 0;
	private drift = 0;
	private wave = 0;
	private stars: Star[] = [];
	private hearts: Particle[] = [];

	constructor(canvas: HTMLCanvasElement, hooks: Hooks) {
		super(canvas, hooks);
	}

	protected build() {
		const { W, H } = this;
		this.M = Math.max(MASS_MIN, Math.min(W / 64, H / 36));
		this.cx = W / 2;
		this.cy = H * 0.46;
		this.lens = lensMap({ W, H, cx: this.cx, cy: this.cy, M: this.M, tilt: TILT, roll: ROLL, depth: LENS_DEPTH });
		this.image = this.ctx.createImageData(W, H);
		this.pixels = new Uint32Array(this.image.data.buffer);
		this.dither = Float32Array.from({ length: W * H }, (_, i) => BAYER[((Math.floor(i / W) & 3) << 2) | (i % W & 3)] - 0.5);
		this.rock = { x: Math.round(this.cx - Math.min(W * 0.34, 112)), y: H - Math.min(Math.round(H * 0.17), 34) };
	}

	protected spots(): Spot[] {
		const hole = (CRITICAL + 1) * this.M;
		return [
			{ key: 'sky', rect: { x: 0, y: 0, w: 100, h: 100 }, message: { type: 'star' }, label: ['Einen Stern ins Schwarze Loch schicken', 'Send a star into the black hole'], at: true },
			{ key: 'hole', rect: this.percent({ x: this.cx - hole, y: this.cy - hole, w: hole * 2, h: hole * 2 }), message: { type: 'slow' }, label: ['Die Zeit verlangsamen', 'Slow down time'] },
			{ key: 'cat', rect: this.percent({ x: this.rock.x - 22, y: this.rock.y - 28, w: 32, h: 34 }), message: { type: 'pet' }, label: ['Katze streicheln', 'Pet the cat'] }
		];
	}

	setState(state: SceneState) {
		this.level = state.fire / 100;
		this.burn = state.burn / 100;
	}

	event({ kind, x = 0.5, y = 0.5 }: SceneEvent) {
		if (kind === 'star' && this.stars.length < STARS_MAX) {
			const dx = x * this.W - this.cx;
			const dy = this.cy - y * this.H;
			const r0 = Math.max(this.M * 10, Math.hypot(dx, dy));
			this.stars.push({ r0, phi: Math.atan2(dy * Math.cos(ROLL) - dx * Math.sin(ROLL), dx * Math.cos(ROLL) + dy * Math.sin(ROLL)), age: 0, trail: [] });
		} else if (kind === 'slow') {
			this.slowLeft = SLOW_SECONDS;
		} else if (kind === 'pet') {
			this.wave = 3;
			for (let i = 0; i < 3; i++) {
				this.hearts.push({ x: this.rock.x - 9 + (i - 1) * 7, y: this.rock.y - 32 - i * 4, vx: (i - 1) * 1.2, vy: -7 - i * 2, life: 0, max: 2.4 + i * 0.3 });
			}
		}
	}

	protected update(dt: number) {
		this.slowLeft = Math.max(0, this.slowLeft - dt);
		this.pace += ((this.slowLeft > 0 ? SLOW_PACE : 1) - this.pace) * Math.min(1, dt * 1.4);
		const step = dt * this.pace;

		this.level = Math.max(0, this.level - this.burn * dt);
		this.shown += (this.level - this.shown) * Math.min(1, dt * 0.12);
		this.glow = Math.max(0, this.glow - dt * 0.12);
		this.wave = Math.max(0, this.wave - dt);
		this.drift += step;
		for (let ring = 0; ring < RINGS; ring++) this.turned[ring] = (this.turned[ring] + this.speeds[ring] * TURN * step) % TURN;

		for (const star of this.stars) {
			star.age += step;
			const s = Math.min(1, star.age / STAR_SECONDS);
			const { x, y, r } = this.starAt(star, s);
			star.phi += step * 3.4 * Math.pow(4 / (r / this.M), 1.1);
			star.trail.push(x, y);
			if (star.trail.length > 2 * 60) star.trail.splice(0, 2);
			if (s === 1) this.glow = Math.min(1, this.glow + 0.7);
		}
		this.stars = this.stars.filter((star) => star.age < STAR_SECONDS);

		for (const p of this.hearts) {
			p.life += dt;
			p.x += p.vx * dt;
			p.y += p.vy * dt;
		}
		this.hearts = this.hearts.filter((p) => p.life < p.max);
	}

	/** Where a star is: it falls in along a spiral that flattens into the disk. */
	private starAt(star: Star, s: number) {
		const end = CRITICAL * this.M * 1.15;
		const r = end + (star.r0 - end) * Math.pow(1 - s, 0.62);
		const flat = 1 + (Math.cos(TILT) * 1.6 - 1) * s * s * (3 - 2 * s);
		const ix = r * Math.cos(star.phi);
		const iy = r * Math.sin(star.phi) * flat;
		return {
			x: this.cx + ix * Math.cos(ROLL) - iy * Math.sin(ROLL),
			y: this.cy - ix * Math.sin(ROLL) - iy * Math.cos(ROLL),
			r,
			behind: Math.sin(star.phi) > 0 && s > 0.3
		};
	}

	private render() {
		const { W, H, lens, tile, tex, pixels, dither } = this;
		const { skyX, skyY, shadow, ringA, turnA, lightA, ringB, turnB, lightB } = lens;
		const drawn = Int32Array.from(this.turned);
		const sx = Math.floor(this.drift * DRIFT_X);
		const sy = Math.floor(this.drift * DRIFT_Y);
		const gain = (0.72 + this.shown * 0.62) * (1 + this.glow * 0.5) * (DISK_STEPS - 1);
		const n = W * H;
		const size = TILE - 1;
		for (let i = 0; i < n; i++) {
			let color = shadow[i] ? BLACK : tile[(((skyY[i] + sy) & size) << 9) | ((skyX[i] + sx) & size)];
			const a = ringA[i];
			const b = ringB[i];
			if (a !== NO_RING || b !== NO_RING) {
				let light = 0;
				if (a !== NO_RING) light += lightA[i] * tex[(a << 8) | ((turnA[i] - drawn[a]) & 255)];
				if (b !== NO_RING) light += lightB[i] * tex[(b << 8) | ((turnB[i] - drawn[b]) & 255)];
				const step = light * gain + dither[i];
				if (step >= 1) color = DISK[step >= DISK_STEPS ? DISK_STEPS - 1 : step | 0];
			}
			pixels[i] = color;
		}
		this.ctx.putImageData(this.image, 0, 0);
	}

	private drawStars() {
		const { ctx, lens, W, H } = this;
		const hidden = (x: number, y: number, behind: boolean) => x < 0 || y < 0 || x >= W || y >= H || (behind && lens.solid[y * W + x] === 1);
		for (const star of this.stars) {
			const s = Math.min(1, star.age / STAR_SECONDS);
			const head = this.starAt(star, s);
			const count = star.trail.length / 2;
			for (let i = 1; i < count; i++) {
				const fromX = star.trail[i * 2 - 2];
				const fromY = star.trail[i * 2 - 1];
				const toX = star.trail[i * 2];
				const toY = star.trail[i * 2 + 1];
				const steps = Math.ceil(Math.max(Math.abs(toX - fromX), Math.abs(toY - fromY)));
				ctx.fillStyle = STAR_TRAIL[Math.min(STAR_TRAIL.length - 1, Math.floor(((count - i) / count) * STAR_TRAIL.length))];
				for (let k = 0; k < steps; k++) {
					const x = Math.round(fromX + ((toX - fromX) * k) / steps);
					const y = Math.round(fromY + ((toY - fromY) * k) / steps);
					if (!hidden(x, y, head.behind)) ctx.fillRect(x, y, 1, 1);
				}
			}
			const x = Math.round(head.x);
			const y = Math.round(head.y);
			if (hidden(x, y, head.behind)) continue;
			ctx.fillStyle = '#ffe9c0';
			ctx.fillRect(x - 1, y, 3, 1);
			ctx.fillRect(x, y - 1, 1, 3);
			ctx.fillStyle = '#ffffff';
			ctx.fillRect(x, y, 1, 1);
		}
	}

	private drawRock() {
		const { ctx, rock, t } = this;
		const y = Math.round(rock.y + Math.sin(t * 0.35));
		const x = rock.x - 31;
		ctx.drawImage(this.art.rock, x, y - 14);
		const big = Math.sin(t * 5) + Math.sin(t * 8) > 0;
		ctx.fillStyle = '#6a4630';
		ctx.fillRect(x + 35, y - 4, 6, 1);
		ctx.fillStyle = '#f07a1e';
		ctx.fillRect(x + 36, y - 7, 3, big ? 3 : 2);
		ctx.fillStyle = '#ffd35a';
		ctx.fillRect(x + 37, y - (big ? 6 : 5), 1, 1);
		const raised = this.wave > 0 && Math.sin(this.wave * 7) > -0.2;
		ctx.drawImage(raised ? this.art.wave : this.art.cat, x + 13, y - 20);
	}

	protected draw() {
		const { ctx } = this;
		this.render();
		this.drawStars();
		this.drawRock();
		for (const p of this.hearts) {
			ctx.globalAlpha = Math.min(1, (p.max - p.life) * 1.5);
			ctx.drawImage(this.art.heart, Math.round(p.x), Math.round(p.y));
		}
		// slowed time: the whole picture holds its breath, a little colder
		ctx.fillStyle = '#3a5a9a';
		ctx.globalAlpha = (1 - this.pace) * 0.14;
		ctx.fillRect(0, 0, this.W, this.H);
		ctx.globalAlpha = 1;
	}
}
