import { CRITICAL, imagesOf, lensMap, NO_RING, RINGS, ringSpeed, TURN, type Lens } from './blackhole';
import { BAYER, HEART, layer, random, ramp, sprite } from './pixels';
import { skyTile, TILE, type SkyStar } from './sky';
import { Stage, type Hooks, type SceneEvent, type SceneState, type Spot } from './world';

/**
 * /aio2/: a black hole, computed in blackhole.ts and slow on purpose, watched by a cat in a space
 * suit from its rock. Everything has a reason: a star that falls in feeds the disk, which stays
 * brighter for hours, and close to the hole time itself can slow down.
 *
 * Every frame looks up each pixel of the disk in the lens, so it really bends around the hole; the
 * stars run the same bend backwards. They move in real pixels, on a canvas of real pixels: a scene
 * pixel is four of them on the LCD, and a step that big reads as stutter. The rest stays pixel art.
 */

const MASS_MIN = 2.6;
const TILT = (83 * Math.PI) / 180;
const ROLL = -0.2;
const LENS_DEPTH = 25;
const INNER_TURN_SECONDS = 12;
const DRIFT_X = 0.6;
const DRIFT_Y = 0.19;
const DRIFT = Math.hypot(DRIFT_X, DRIFT_Y);
/** close to the shadow the image bent around the hole shrinks away, over this many pixels of the screen */
const BENT_FADE = 12;

const DISK_STEPS = 12;
const DISK = ramp(['#1c050e', '#4a0d16', '#86191a', '#bf3a17', '#e86a1a', '#f89d33', '#fccb6d', '#ffeab0', '#fff8e8'], DISK_STEPS);
const BLACK = 0xff000000;

const STAR_SECONDS = 9;
const STARS_MAX = 6;
const STAR_SPIN = 6;
const TRAIL_EVERY = 1 / 30;
const TRAIL_POINTS = 60;
/** how long before the end a falling star is down to its last pixel, as a part of its way */
const STAR_FADE = 0.12;
const RAYS = [[-1, 0], [1, 0], [0, -1], [0, 1]];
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
type Layer = ReturnType<typeof layer>;
/** A falling star; once `age` reaches STAR_SECONDS it has fallen in and only its trail runs out. */
type Star = { r0: number; phi: number; age: number; trail: number[]; sinceTrail: number };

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
	private readonly sky = skyTile();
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
	/** the sky at the whole pixel it is on and the next: between them it fades, so it never jumps */
	private skyNow!: Layer;
	private skyNext!: Layer;
	private skyStep = -1;
	private skyImage!: ImageData;
	private skyPixels!: Uint32Array;
	/** the disk, over the stars of the sky; what falls in and the rock go on top of it */
	private front!: Layer;
	private image!: ImageData;
	private pixels!: Uint32Array;
	/** the pixels of the screen that can show the disk */
	private disk!: Int32Array;
	private dither!: Float32Array;
	private cx = 0;
	private cy = 0;
	private M = 5;
	private rock = { x: 0, y: 0 };

	private level = 0.45;
	private shown = 0.45;
	private burn = 0;
	/** what stars have fed the disk, and how bright that shows: it brightens over a moment */
	private fed = 0;
	private glow = 0;
	/** how fast time runs here */
	private pace = 1;
	private slowLeft = 0;
	private drift = 0;
	private wave = 0;
	private stars: Star[] = [];
	private hearts: Particle[] = [];

	constructor(canvas: HTMLCanvasElement, hooks: Hooks) {
		super(canvas, hooks, true);
	}

	protected build() {
		const { W, H } = this;
		this.M = Math.max(MASS_MIN, Math.min(W / 64, H / 36));
		this.cx = W / 2;
		this.cy = H * 0.46;
		this.lens = lensMap({ W, H, cx: this.cx, cy: this.cy, M: this.M, tilt: TILT, roll: ROLL, depth: LENS_DEPTH });
		this.skyNow = layer(W, H);
		this.skyNext = layer(W, H);
		this.skyStep = -1;
		this.skyImage = this.ctx.createImageData(W, H);
		this.skyPixels = new Uint32Array(this.skyImage.data.buffer);
		this.front = layer(W, H);
		this.image = this.ctx.createImageData(W, H);
		this.pixels = new Uint32Array(this.image.data.buffer);
		const { ringA, ringB } = this.lens;
		this.disk = Int32Array.from({ length: W * H }, (_, i) => i).filter((i) => ringA[i] !== NO_RING || ringB[i] !== NO_RING);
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
		if (kind === 'star' && this.stars.filter((star) => star.age < STAR_SECONDS).length < STARS_MAX) {
			const dx = x * this.W - this.cx;
			const dy = this.cy - y * this.H;
			const r0 = Math.max(this.M * 10, Math.hypot(dx, dy));
			this.stars.push({ r0, phi: Math.atan2(dy * Math.cos(ROLL) - dx * Math.sin(ROLL), dx * Math.cos(ROLL) + dy * Math.sin(ROLL)), age: 0, trail: [], sinceTrail: 0 });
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
		this.fed = Math.max(0, this.fed - dt * 0.12);
		this.glow += (this.fed - this.glow) * Math.min(1, dt * 1.5);
		this.wave = Math.max(0, this.wave - dt);
		this.drift += step;
		for (let ring = 0; ring < RINGS; ring++) this.turned[ring] = (this.turned[ring] + this.speeds[ring] * TURN * step) % TURN;

		for (const star of this.stars) {
			star.sinceTrail += dt;
			const sample = star.sinceTrail >= TRAIL_EVERY;
			if (sample) star.sinceTrail = 0;
			if (star.age >= STAR_SECONDS) {
				if (sample) star.trail.splice(0, 3);
				continue;
			}
			star.age += step;
			const s = Math.min(1, star.age / STAR_SECONDS);
			const { x, y, r, behind } = this.starAt(star, s);
			star.phi += step * STAR_SPIN * Math.pow(4 / (r / this.M), 1.1);
			if (sample) {
				star.trail.push(x, y, behind ? 1 : 0);
				if (star.trail.length > 3 * TRAIL_POINTS) star.trail.splice(0, 3);
			}
			if (s === 1) this.fed = Math.min(1, this.fed + 0.7);
		}
		this.stars = this.stars.filter((star) => star.age < STAR_SECONDS || star.trail.length);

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

	/** The sky of one whole pixel of its way; it changes every other second, not every frame. */
	private paintSky(target: Layer, step: number) {
		const { lens, skyPixels } = this;
		const { tile } = this.sky;
		const { skyX, skyY, shadow } = lens;
		const sx = step;
		const sy = Math.floor((step * DRIFT_Y) / DRIFT_X);
		const size = TILE - 1;
		for (let i = 0; i < skyPixels.length; i++) {
			skyPixels[i] = shadow[i] ? BLACK : tile[(((skyY[i] + sy) & size) << 9) | ((skyX[i] + sx) & size)];
		}
		target.ctx.putImageData(this.skyImage, 0, 0);
	}

	private drawSky() {
		const { ctx, W, H, scale } = this;
		const at = this.drift * DRIFT_X;
		const step = Math.floor(at);
		if (step !== this.skyStep) {
			if (step === this.skyStep + 1) [this.skyNow, this.skyNext] = [this.skyNext, this.skyNow];
			else this.paintSky(this.skyNow, step);
			this.paintSky(this.skyNext, step + 1);
			this.skyStep = step;
		}
		ctx.drawImage(this.skyNow.canvas, 0, 0, W * scale, H * scale);
		ctx.globalAlpha = at - step;
		ctx.drawImage(this.skyNext.canvas, 0, 0, W * scale, H * scale);
		ctx.globalAlpha = 1;
	}

	/** Every star has two images, one on its own side of the hole and one bent around it, which is small. */
	private drawSkyStars() {
		const { ctx, cx, cy, W, H, scale } = this;
		const { images } = this.lens;
		const way = this.drift / DRIFT;
		const wayX = way * DRIFT_X;
		const wayY = way * DRIFT_Y;
		const edge = (CRITICAL + 0.6) * this.M;
		const plot = (star: SkyStar, x: number, y: number) => {
			if (x < -2 || y < -2 || x > W + 2 || y > H + 2) return;
			const px = x * scale;
			const py = y * scale;
			if (!star.big) {
				ctx.fillRect(px, py, scale, scale);
				return;
			}
			ctx.fillRect(px - scale, py, scale * 3, scale);
			ctx.fillRect(px, py - scale, scale, scale * 3);
			ctx.fillStyle = '#ffffff';
			ctx.fillRect(px, py, scale, scale);
			ctx.fillStyle = star.color;
		};
		let color = '';
		for (const star of this.sky.stars) {
			const dx = star.x - star.speed * wayX - cx;
			const dy = star.y - star.speed * wayY - cy;
			const vx = dx - TILE * Math.round(dx / TILE);
			const vy = dy - TILE * Math.round(dy / TILE);
			const d = Math.max(0.01, Math.hypot(vx, vy));
			const { near, bent } = imagesOf(images, d);
			if (star.color !== color) ctx.fillStyle = color = star.color;
			plot(star, cx + (vx / d) * near, cy + (vy / d) * near);
			const small = scale * Math.min(1, (bent - edge) / BENT_FADE);
			if (small > 0.5) ctx.fillRect((cx - (vx / d) * bent) * scale, (cy - (vy / d) * bent) * scale, small, small);
		}
	}

	private renderDisk() {
		const { lens, tex, pixels, dither, disk } = this;
		const { ringA, turnA, lightA, ringB, turnB, lightB } = lens;
		const drawn = Int32Array.from(this.turned);
		const gain = (0.72 + this.shown * 0.62) * (1 + this.glow * 0.5) * (DISK_STEPS - 1);
		pixels.fill(0);
		for (let k = 0; k < disk.length; k++) {
			const i = disk[k];
			const a = ringA[i];
			const b = ringB[i];
			let light = 0;
			if (a !== NO_RING) light += lightA[i] * tex[(a << 8) | ((turnA[i] - drawn[a]) & 255)];
			if (b !== NO_RING) light += lightB[i] * tex[(b << 8) | ((turnB[i] - drawn[b]) & 255)];
			const step = light * gain + dither[i];
			if (step >= 1) pixels[i] = DISK[step >= DISK_STEPS ? DISK_STEPS - 1 : step | 0];
		}
		this.front.ctx.putImageData(this.image, 0, 0);
	}

	/** A pixel of what falls in. On the far side it passes behind the shadow, and only that: what hides it can be seen. */
	private plot(x: number, y: number, behind: number | boolean) {
		const { ctx, lens, W, H } = this;
		if (behind && x >= 0 && y >= 0 && x < W && y < H && lens.shadow[y * W + x]) return;
		ctx.fillRect(x, y, 1, 1);
	}

	/**
	 * Whole scene pixels, oldest first, so the newer ones lie on top. The end of the trail burns out:
	 * its pixels thin out in a pattern fixed to the scene, so they don't flicker as it moves on. A
	 * trail losing its end grows darker as it goes.
	 */
	private drawTrail(star: Star, points: number[]) {
		const { ctx } = this;
		const count = points.length / 3;
		const lost = star.age < STAR_SECONDS ? 0 : TRAIL_POINTS - count;
		for (let i = 1; i < count; i++) {
			const fromX = points[i * 3 - 3];
			const fromY = points[i * 3 - 2];
			const toX = points[i * 3];
			const toY = points[i * 3 + 1];
			const band = Math.min(STAR_TRAIL.length - 1, Math.floor(((count - i + lost) / TRAIL_POINTS) * STAR_TRAIL.length));
			const gaps = band < 4 ? 0 : band === 4 ? 1 : 3;
			const steps = Math.max(1, Math.ceil(Math.max(Math.abs(toX - fromX), Math.abs(toY - fromY))));
			ctx.fillStyle = STAR_TRAIL[band];
			for (let k = 0; k < steps; k++) {
				const x = Math.round(fromX + ((toX - fromX) * k) / steps);
				const y = Math.round(fromY + ((toY - fromY) * k) / steps);
				if (!((x + y) & gaps)) this.plot(x, y, points[i * 3 + 2]);
			}
		}
	}

	/** What falls in, over the disk and in whole scene pixels. */
	private drawFalling() {
		const { ctx } = this;
		for (const star of this.stars) {
			if (star.age >= STAR_SECONDS) {
				this.drawTrail(star, star.trail);
				continue;
			}
			const s = star.age / STAR_SECONDS;
			const head = this.starAt(star, s);
			this.drawTrail(star, [...star.trail, head.x, head.y, head.behind ? 1 : 0]);
			const x = Math.round(head.x);
			const y = Math.round(head.y);
			if (s < 1 - STAR_FADE) {
				ctx.fillStyle = '#ffe9c0';
				for (const [dx, dy] of RAYS) this.plot(x + dx, y + dy, head.behind);
			}
			ctx.fillStyle = s < 1 - STAR_FADE / 3 ? '#ffffff' : '#f4c98a';
			this.plot(x, y, head.behind);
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
		const { ctx, W, H, scale } = this;
		this.drawSky();
		this.drawSkyStars();
		this.renderDisk();
		ctx.drawImage(this.front.canvas, 0, 0, W * scale, H * scale);
		ctx.save();
		ctx.scale(scale, scale);
		this.drawFalling();
		this.drawRock();
		for (const p of this.hearts) {
			ctx.globalAlpha = Math.min(1, (p.max - p.life) * 1.5);
			ctx.drawImage(this.art.heart, Math.round(p.x), Math.round(p.y));
		}
		ctx.restore();
		// slowed time: the whole picture holds its breath, a little colder
		ctx.fillStyle = '#3a5a9a';
		ctx.globalAlpha = (1 - this.pace) * 0.14;
		ctx.fillRect(0, 0, W * scale, H * scale);
		ctx.globalAlpha = 1;
	}
}
