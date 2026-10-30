import { CAT, CAT_ASLEEP, CAT_ASLEEP_BREATH, CAT_AWAKE } from './campfire';
import { Flame } from './flame';
import { BAYER, glow, HEART, layer, random, sprite } from './pixels';
import { Stage, type Hooks, type SceneEvent, type SceneState, type Spot } from './world';

/**
 * /aio3/: a dark fantasy evening made cozy. A knight and a cat rest at a fire with a sword in it,
 * far behind them a golden tree as tall as the sky lets its leaves fall. Everything here is drawn
 * for this page and only inspired by the games it loves: no names, no logos, nothing taken from
 * them (the same reason Kniffel is called Pixel-Pasch).
 */

const FIRE_STEP = 1 / 14;
const SPARKS_MAX = 60;
const PRAISE_SECONDS = 4.5;
const SHOWER_SECONDS = 6;
const LEAVES_MAX = 150;

const SKY = ['#10152a', '#1a2038', '#2a2c4a', '#453a58', '#6c4c5c', '#9a6858', '#c79055', '#e8bb6a', '#f6d88c'];
const GOLD = ['#fff6cc', '#ffe08a', '#f8c455', '#e0a03a', '#b87a2a'];

const KNIGHT = {
	a: '#878a98',
	l: '#b9bcc9',
	d: '#565a68',
	k: '#23232c',
	c: '#4a2c2c',
	C: '#6e3e38',
	g: '#d9b24c'
};

const KNIGHT_SITTING = [
	'.......ddddd......',
	'......dlllaad.....',
	'......dlaaaad.....',
	'......daakkkd.....',
	'......daaaaad.....',
	'.......dgggd......',
	'.....ddlaaad......',
	'....dllaaaaad.....',
	'...cdlaaaaaad.ddd.',
	'..cCdaaaaaaaddaaad',
	'..cCdaaadaaaaaaaad',
	'.cCCdaad.ddddaaad.',
	'.cCCdaaadd..daaad.',
	'.cCCCdaaaaaadaaad.',
	'cCCCCdgaaaaaaaaad.',
	'cCCCCCdddddddaaad.',
	'cCCCCCCCc...daaad.',
	'ccccccccccc.daaaad'
];

const KNIGHT_PRAISE = [
	'a................a',
	'aa..............aa',
	'.aa....dddd....aa.',
	'..aa..dllaad..aa..',
	'...aa.daaaad.aa...',
	'....aadakkadaa....',
	'.....aadaadaa.....',
	'......adddda......',
	'.....cdlaaadc.....',
	'....cCdaaaadCc....',
	'....cCdaaaadCc....',
	'....cCdggggdCc....',
	'....cCdaaaadCc....',
	'....cCddaaddCc....',
	'....cCda..adCc....',
	'....cCda..adCc....',
	'....c.da..ad.c....',
	'.....dda..add.....'
];

type Particle = { x: number; y: number; vx: number; vy: number; life: number; max: number };
type Leaf = { x: number; y: number; speed: number; sway: number; color: string; shed: boolean };

function column(ctx: CanvasRenderingContext2D, x: number, base: number, height: number, width: number, rand: () => number) {
	const top = base - height;
	for (let y = top; y < base; y++) {
		ctx.fillStyle = '#6a665e';
		ctx.fillRect(x, y, width, 1);
		ctx.fillStyle = '#8f8a7c';
		ctx.fillRect(x + width - 2, y, 2, 1);
		ctx.fillStyle = '#4a4744';
		ctx.fillRect(x, y, 1, 1);
		ctx.fillStyle = '#5a5650';
		ctx.fillRect(x + 2, y, 1, 1);
	}
	// the broken top
	for (let i = 0; i < width; i++) {
		ctx.fillStyle = i % 2 ? '#8f8a7c' : '#6a665e';
		ctx.fillRect(x + i, top - Math.floor(rand() * 4), 1, 4);
	}
	ctx.fillStyle = '#4e5a34';
	ctx.fillRect(x - 1, base - 3, width + 2, 3);
}

function castle(ctx: CanvasRenderingContext2D, x: number, base: number) {
	const tower = (tx: number, height: number, w: number, roof: boolean) => {
		const top = base - height;
		ctx.fillStyle = '#34344e';
		ctx.fillRect(tx, top, w, height);
		ctx.fillStyle = '#6a5a60';
		ctx.fillRect(tx + w - 1, top, 1, height);
		if (roof) {
			for (let i = 0; i <= Math.ceil(w / 2) + 1; i++) {
				ctx.fillStyle = '#2a2a44';
				ctx.fillRect(tx - 1 + i, top - 1 - i * 2, w + 2 - i * 2, 2);
			}
		} else {
			ctx.fillStyle = '#34344e';
			for (let i = 0; i < w; i += 2) ctx.fillRect(tx + i, top - 2, 1, 2);
		}
		ctx.fillStyle = '#e8bb6a';
		ctx.fillRect(tx + (w >> 1), top + 5, 1, 2);
	};
	for (let i = -40; i <= 40; i++) {
		const h = Math.round(Math.cos((i / 40) * 1.5) * 16 + Math.sin(i * 0.7));
		ctx.fillStyle = '#2c2c46';
		ctx.fillRect(x + i, base - h, 1, h + 3);
	}
	const top = base - 12;
	ctx.fillStyle = '#34344e';
	ctx.fillRect(x - 22, top - 8, 44, 10);
	tower(x - 24, 34, 7, true);
	tower(x - 8, 50, 8, true);
	tower(x + 6, 40, 6, true);
	tower(x + 18, 28, 7, false);
}

/** The golden tree: a trunk of twisted strands and a crown that fills the sky, with `leaves` to glitter. */
function goldenTree(W: number, H: number, x: number, base: number) {
	const { canvas, ctx } = layer(W, H);
	const rand = random(61);
	const fork = base - 64;
	for (let y = base + 3; y > fork - 8; y--) {
		const t = (base - y) / (base - fork);
		const half = 6 + Math.pow(1 - Math.min(1, Math.max(0, t)), 3) * 15 + Math.max(0, t - 0.75) * 10;
		ctx.fillStyle = '#b87a2a';
		ctx.fillRect(Math.round(x - half), y, Math.round(half * 2), 1);
		for (let strand = 0; strand < 7; strand++) {
			const sx = x + Math.sin(y * 0.05 + strand * 0.9) * half * 0.88;
			ctx.fillStyle = strand % 3 === 0 ? '#fff6cc' : strand % 3 === 1 ? '#ffe08a' : '#f8c455';
			ctx.fillRect(Math.round(sx), y, strand % 3 === 0 ? 1 : 2, 1);
		}
	}
	const tips: [number, number][] = [];
	const limb = (px: number, py: number, angle: number, length: number, width: number, depth: number) => {
		const steps = Math.ceil(length);
		const bend = (rand() - 0.5) * 0.02;
		for (let i = 0; i < steps; i++) {
			angle += bend + (rand() - 0.5) * 0.09;
			px += Math.cos(angle);
			py += Math.sin(angle);
			const w = Math.max(1, Math.round(width * (1 - (i / steps) * 0.3)));
			ctx.fillStyle = w >= 3 ? '#fff0b8' : w === 2 ? '#ffd870' : '#e8b040';
			ctx.fillRect(Math.round(px - w / 2), Math.round(py), w, w);
		}
		if (depth === 0) {
			tips.push([px, py]);
			return;
		}
		const children = 2 + (rand() < 0.4 ? 1 : 0);
		for (let c = 0; c < children; c++) {
			limb(px, py, angle + (c - (children - 1) / 2) * (0.5 + rand() * 0.3), length * (0.66 + rand() * 0.14), width * 0.68, depth - 1);
		}
	};
	const main = 9;
	for (let i = 0; i < main; i++) {
		const angle = -Math.PI / 2 + ((i - (main - 1) / 2) / (main - 1)) * 2.35;
		limb(x + (i - (main - 1) / 2) * 1.6, fork - 4, angle, 19 + rand() * 7, 3.6, 4);
	}
	const leaves: [number, number][] = [];
	for (const [tx, ty] of tips) {
		for (let i = 0; i < 26; i++) {
			const a = rand() * 6.283;
			const d = Math.pow(rand(), 0.7) * 11;
			const lx = Math.round(tx + Math.cos(a) * d);
			const ly = Math.round(ty + Math.sin(a) * d * 0.8);
			ctx.fillStyle = GOLD[Math.floor(rand() * GOLD.length)];
			ctx.fillRect(lx, ly, 1, 1);
			if (i % 5 === 0 && ly >= 0) leaves.push([lx, ly]);
		}
	}
	return { canvas, leaves, crown: { x, y: fork - 26 } };
}

export class Gold extends Stage {
	private readonly flame = new Flame();
	private readonly glowTree = glow(120, '#ffc860', [[0.3, 0.2], [0.55, 0.12], [0.8, 0.06], [1, 0.025]]);
	private readonly glowFire = glow(60, '#f4682a', [[0.3, 0.26], [0.55, 0.15], [0.8, 0.08], [1, 0.03]]);
	private readonly art = {
		sitting: sprite(KNIGHT_SITTING, KNIGHT),
		praise: sprite(KNIGHT_PRAISE, KNIGHT),
		asleep: sprite(CAT_ASLEEP, CAT),
		breath: sprite(CAT_ASLEEP_BREATH, CAT),
		awake: sprite(CAT_AWAKE, CAT),
		heart: sprite(HEART, { p: '#ff7a8e' })
	};

	private sky!: HTMLCanvasElement;
	private land!: HTMLCanvasElement;
	private treeArt!: HTMLCanvasElement;
	private crown = { x: 0, y: 0 };
	private shine: { x: number; y: number; speed: number; phase: number }[] = [];
	private clouds: { x: number; y: number; speed: number; art: HTMLCanvasElement }[] = [];
	private leaves: Leaf[] = [];
	private gy = 0;
	private tree = { x: 0, y: 0 };
	private fire = { x: 0, y: 0 };
	private knight = { x: 0, y: 0 };
	private cat = { x: 0, y: 0 };

	private level = 45;
	private shown = 45;
	private burn = 0;
	private fireClock = 0;
	private sparkClock = 0;
	private flare = 0;
	private awake = 0;
	private praise = 0;
	private shower = 0;
	private treeGlow = 0;
	private sparks: Particle[] = [];
	private blessings: Particle[] = [];
	private hearts: Particle[] = [];

	constructor(canvas: HTMLCanvasElement, hooks: Hooks) {
		super(canvas, hooks);
	}

	protected build() {
		const { W, H } = this;
		const groundH = Math.max(46, Math.min(72, Math.round(H * 0.3)));
		const gy = (this.gy = H - groundH);
		const cx = W >> 1;
		this.tree = { x: cx + Math.min(Math.round(W * 0.2), 62), y: gy };
		this.fire = { x: cx - Math.min(Math.round(W * 0.13), 40), y: gy + Math.round(groundH * 0.6) };
		this.knight = { x: this.fire.x - 38, y: this.fire.y - 13 };
		this.cat = { x: this.fire.x + 15, y: this.fire.y - 3 };

		this.sky = this.paintSky();
		const tree = goldenTree(W, H, this.tree.x, this.tree.y);
		this.treeArt = tree.canvas;
		this.crown = tree.crown;
		this.land = this.paintLand();

		const rand = random(5);
		const picks = tree.leaves.filter(() => rand() < 0.4).slice(0, 260);
		this.shine = picks.map(([x, y]) => ({ x, y, speed: 0.4 + rand() * 1.2, phase: rand() * 6.28 }));
		this.clouds = Array.from({ length: Math.max(3, Math.round(W / 90)) }, (_, i) => ({
			x: rand() * W,
			y: 6 + rand() * gy * 0.5,
			speed: 0.6 + rand() * 0.8,
			art: this.cloud(60 + Math.floor(rand() * 50), 7 + i)
		}));
		this.leaves = Array.from({ length: Math.round((W * H) / 1100) }, () => this.leaf(rand() * W, rand() * H, false));
	}

	private leaf(x: number, y: number, shed: boolean): Leaf {
		return { x, y, speed: 5 + Math.random() * 7, sway: Math.random() * 6.28, color: GOLD[Math.floor(Math.random() * GOLD.length)], shed };
	}

	protected spots(): Spot[] {
		const { tree, fire, knight, cat } = this;
		return [
			{ key: 'tree', rect: this.percent({ x: tree.x - 62, y: 0, w: 124, h: this.gy }), message: { type: 'leaves' }, label: ['Der Baum lässt Blätter regnen', 'The tree lets its leaves rain'] },
			{ key: 'fire', rect: this.percent({ x: fire.x - 15, y: fire.y - 34, w: 30, h: 42 }), message: { type: 'log' }, label: ['Feuer entfachen', 'Kindle the fire'] },
			{ key: 'knight', rect: this.percent({ x: knight.x - 3, y: knight.y - 5, w: 24, h: 26 }), message: { type: 'praise' }, label: ['Der Ritter jubelt', 'The knight rejoices'] },
			{ key: 'cat', rect: this.percent({ x: cat.x - 3, y: cat.y - 6, w: 26, h: 18 }), message: { type: 'pet' }, label: ['Katze streicheln', 'Pet the cat'] }
		];
	}

	setState(state: SceneState) {
		this.level = state.fire;
		this.burn = state.burn;
	}

	event({ kind }: SceneEvent) {
		if (kind === 'log') {
			this.flare = 1;
			for (let i = 0; i < 16; i++) this.spark(1.6);
		} else if (kind === 'pet') {
			this.awake = 6;
			for (let i = 0; i < 3; i++) {
				this.hearts.push({ x: this.cat.x + 10 + (i - 1) * 7, y: this.cat.y - 8 - i * 4, vx: (i - 1) * 1.5, vy: -9 - i * 2, life: 0, max: 2 + i * 0.3 });
			}
		} else if (kind === 'praise') {
			this.praise = PRAISE_SECONDS;
		} else if (kind === 'leaves') {
			this.shower = SHOWER_SECONDS;
			this.treeGlow = 1;
		}
	}

	private spark(power: number) {
		if (this.sparks.length >= SPARKS_MAX) return;
		this.sparks.push({
			x: this.fire.x + (Math.random() - 0.5) * 10,
			y: this.fire.y - 6 - Math.random() * 6,
			vx: (Math.random() - 0.5) * 10 * power,
			vy: (-14 - Math.random() * 16) * power,
			life: 0,
			max: 0.9 + Math.random() * 1.4
		});
	}

	private paintSky() {
		const { W, gy } = this;
		const { canvas, ctx } = layer(W, gy + 2);
		const rand = random(3);
		for (let y = 0; y < gy + 2; y++) {
			const band = Math.pow(y / gy, 1.35) * (SKY.length - 1);
			for (let x = 0; x < W; x++) {
				const warm = Math.max(0, 1 - Math.abs(x - this.tree.x) / (W * 0.7)) * 0.9;
				const i = Math.floor(band + warm * (y / gy) + BAYER[(y % 4) * 4 + (x % 4)]);
				ctx.fillStyle = SKY[Math.min(i, SKY.length - 1)];
				ctx.fillRect(x, y, 1, 1);
			}
		}
		for (let i = 0, n = (W * gy) / 520; i < n; i++) {
			const y = Math.floor(rand() * gy * 0.42);
			ctx.fillStyle = rand() < 0.3 ? '#a8a4c8' : '#5a5a84';
			ctx.fillRect(Math.floor(rand() * W), y, 1, 1);
		}
		return canvas;
	}

	private cloud(w: number, seed: number) {
		const { canvas, ctx } = layer(w, 12);
		const paint = (color: string, shrink: number, drop: number) => {
			ctx.fillStyle = color;
			for (let x = 3; x < w - 3; x++) {
				const edge = Math.sin(((x - 3) / (w - 6)) * Math.PI);
				const bump = 1 + Math.sin(x * 0.3 + seed) * 0.3 + Math.sin(x * 0.11 + seed * 2) * 0.35;
				const h = Math.round(edge * bump * 6 - shrink);
				if (h > 0) ctx.fillRect(x, 11 - h - drop, 1, h);
			}
		};
		paint('#5a4660', 0, 0);
		paint('#8a6264', 2, 2);
		return canvas;
	}

	private paintLand() {
		const { W, H, gy, tree, fire } = this;
		const { canvas, ctx } = layer(W, H);
		const rand = random(21);

		// far ranges, lit from the tree
		for (let x = 0; x < W; x++) {
			const h = 24 + Math.sin(x * 0.019 + 1.4) * 12 + Math.sin(x * 0.051 + 2) * 7 + Math.sin(x * 0.13) * 2;
			const near = Math.max(0, 1 - Math.abs(x - tree.x) / 150);
			const top = Math.round(gy - h);
			for (let y = top; y < gy + 2; y++) {
				const lit = near + (BAYER[(y % 4) * 4 + (x % 4)] - 0.5) * 0.3;
				ctx.fillStyle = lit > 0.55 ? '#7a6470' : lit > 0.2 ? '#5c5068' : '#463f5c';
				ctx.fillRect(x, y, 1, 1);
			}
		}
		castle(ctx, Math.round(W / 2 - Math.min(W * 0.36, 116)), gy - 2);
		for (let x = 0; x < W; x++) {
			const h = 9 + Math.sin(x * 0.033) * 4 + Math.sin(x * 0.09 + 1) * 2;
			ctx.fillStyle = '#2e3a2c';
			ctx.fillRect(x, Math.round(gy - h), 1, Math.round(h) + 2);
		}

		// the ground, warm towards the tree
		for (let y = gy; y < H; y++) {
			const t = (y - gy) / (H - gy);
			for (let x = 0; x < W; x++) {
				const d = t * 2.3 + BAYER[(y % 4) * 4 + (x % 4)] * 0.9;
				ctx.fillStyle = d < 0.8 ? '#5a5c30' : d < 1.5 ? '#424e2c' : d < 2.3 ? '#323e26' : '#252e20';
				ctx.fillRect(x, y, 1, 1);
			}
		}

		// the road to the tree
		for (let y = gy; y < H; y++) {
			const t = (y - gy) / (H - gy);
			const mid = tree.x + (W * 0.62 - tree.x) * t + Math.sin(t * 5) * 6;
			const half = 2 + t * 20;
			for (let x = Math.round(mid - half); x < mid + half; x++) {
				ctx.fillStyle = (x + y * 3) % 7 === 0 ? '#5a5548' : (x * 2 + y) % 11 === 0 ? '#8a8270' : '#726b58';
				ctx.fillRect(x, y, 1, 1);
			}
		}

		const tufts = Math.round((W * (H - gy)) / 70);
		for (let i = 0; i < tufts; i++) {
			const x = Math.floor(rand() * W);
			const y = gy + 2 + Math.floor(rand() * (H - gy - 3));
			ctx.fillStyle = rand() < 0.1 ? '#e8c860' : '#6a7038';
			ctx.fillRect(x, y, 1, 2);
			ctx.fillRect(x + 2, y + 1, 1, 1);
			ctx.fillRect(x - 2, y + 1, 1, 1);
		}

		// ruins at both ends of the road
		const right = Math.min(W - 26, tree.x + 74);
		column(ctx, right, gy + 22, 34, 9, rand);
		column(ctx, right + 22, gy + 16, 20, 9, rand);
		column(ctx, Math.max(6, fire.x - 86), gy + 14, 26, 8, rand);

		// the fire's bed: ash, stones, and the sword that stands in it
		ctx.fillStyle = '#2a2a2c';
		ctx.fillRect(fire.x - 13, fire.y + 1, 27, 4);
		for (const [dx, dy] of [[-13, 0], [-8, 3], [-2, 4], [4, 4], [9, 2]]) {
			ctx.fillStyle = '#5f5a6c';
			ctx.fillRect(fire.x + dx, fire.y + dy, 5, 3);
			ctx.fillStyle = '#7c7688';
			ctx.fillRect(fire.x + dx + 1, fire.y + dy, 3, 1);
		}
		return canvas;
	}

	protected update(dt: number) {
		this.level = Math.max(0, this.level - this.burn * dt);
		this.shown += (this.level - this.shown) * Math.min(1, dt * 1.2);
		this.flare = Math.max(0, this.flare - dt * 0.8);
		this.awake = Math.max(0, this.awake - dt);
		this.praise = Math.max(0, this.praise - dt);
		this.shower = Math.max(0, this.shower - dt);
		this.treeGlow = Math.max(0, this.treeGlow - dt * 0.18);

		this.fireClock += dt;
		while (this.fireClock >= FIRE_STEP) {
			this.fireClock -= FIRE_STEP;
			this.flame.step(Math.min(1, this.shown / 100 + this.flare * 0.2), this.t);
		}
		this.sparkClock -= dt;
		if (this.sparkClock <= 0) {
			this.sparkClock = 0.3 + (1 - this.shown / 100) * 1.1 + Math.random() * 0.4;
			this.spark(0.6 + this.shown / 170);
		}

		if (this.shower > 0 && this.leaves.length < LEAVES_MAX && Math.random() < dt * 34) {
			const a = Math.random() * 6.283;
			const d = Math.random() * 62;
			this.leaves.push(this.leaf(this.crown.x + Math.cos(a) * d * 1.3, Math.max(0, this.crown.y + Math.sin(a) * d * 0.8), true));
		}
		const fall = 1 + (this.shower > 0 ? 0.5 : 0);
		for (const leaf of this.leaves) {
			leaf.y += leaf.speed * fall * dt;
			leaf.x += (Math.sin(this.t * 0.8 + leaf.sway) * 7 - 3) * dt;
			if (leaf.y > this.H || leaf.x < -2) {
				leaf.y = -2;
				leaf.x = Math.random() * this.W * 1.1;
			}
		}
		this.leaves = this.leaves.filter((leaf) => !(leaf.shed && leaf.y < 0));

		if (this.praise > 0 && this.praise < PRAISE_SECONDS - 0.4 && Math.random() < dt * 22) {
			const { x, y } = this.knight;
			this.blessings.push({ x: x + 9 + (Math.random() - 0.5) * 24, y: y + Math.random() * 16, vx: 0, vy: -7 - Math.random() * 9, life: 0, max: 1.2 + Math.random() });
		}
		for (const list of [this.sparks, this.hearts, this.blessings]) {
			for (const p of list) {
				p.life += dt;
				p.x += p.vx * dt;
				p.y += p.vy * dt;
			}
		}
		this.sparks = this.sparks.filter((p) => p.life < p.max);
		this.hearts = this.hearts.filter((p) => p.life < p.max);
		this.blessings = this.blessings.filter((p) => p.life < p.max);

		for (const cloud of this.clouds) {
			cloud.x += cloud.speed * dt;
			if (cloud.x > this.W) cloud.x = -cloud.art.width;
		}
	}

	private drawSword() {
		const { ctx, fire } = this;
		const x = fire.x - 1;
		ctx.fillStyle = '#8f93a2';
		ctx.fillRect(x, fire.y - 24, 3, 27);
		ctx.fillStyle = '#c8ccd8';
		ctx.fillRect(x, fire.y - 24, 1, 27);
		ctx.fillStyle = '#d9b24c';
		ctx.fillRect(x - 3, fire.y - 25, 9, 2);
		ctx.fillStyle = '#4a2c2c';
		ctx.fillRect(x + 1, fire.y - 31, 1, 6);
		ctx.fillStyle = '#d9b24c';
		ctx.fillRect(x, fire.y - 33, 3, 2);
	}

	private drawKnight() {
		const { ctx, knight, t } = this;
		if (this.praise > 0) {
			// up, a moment with the arms in the air, and back down to the fire
			const hop = this.praise > PRAISE_SECONDS - 0.3 ? 1 : 0;
			ctx.drawImage(this.art.praise, knight.x, knight.y + hop);
			return;
		}
		ctx.drawImage(this.art.sitting, knight.x, knight.y + (Math.sin(t * 1.1) > 0.4 ? 1 : 0));
	}

	protected draw() {
		const { ctx, t, fire, crown } = this;
		ctx.globalAlpha = 1;
		ctx.globalCompositeOperation = 'source-over';
		ctx.drawImage(this.sky, 0, 0);

		ctx.globalCompositeOperation = 'lighter';
		const breath = 0.85 + Math.sin(t * 0.6) * 0.08 + this.treeGlow * 0.6;
		ctx.globalAlpha = Math.min(1, breath);
		const size = Math.round(this.glowTree.width * (1.35 + this.treeGlow * 0.2));
		ctx.drawImage(this.glowTree, crown.x - (size >> 1), crown.y - (size >> 1), size, size);
		ctx.globalAlpha = 1;
		ctx.globalCompositeOperation = 'source-over';

		ctx.globalAlpha = 0.6;
		for (const cloud of this.clouds) ctx.drawImage(cloud.art, Math.round(cloud.x), Math.round(cloud.y));
		ctx.globalAlpha = 1;

		ctx.drawImage(this.treeArt, 0, 0);
		ctx.fillStyle = '#fff6cc';
		for (const leaf of this.shine) {
			if (Math.sin(t * leaf.speed + leaf.phase) > 0.72 - this.treeGlow * 0.7) ctx.fillRect(leaf.x, leaf.y, 1, 1);
		}

		ctx.drawImage(this.land, 0, 0);

		ctx.globalCompositeOperation = 'lighter';
		const flick = 1 + Math.sin(t * 7) * 0.025 + Math.sin(t * 13.3) * 0.02;
		const lit = (0.5 + (this.shown / 100) * 0.75 + this.flare * 0.15) * flick;
		const gw = Math.round(this.glowFire.width * lit * 1.5);
		const gh = Math.round(this.glowFire.height * lit * 0.8);
		ctx.globalAlpha = 0.55 + (this.shown / 100) * 0.45;
		ctx.drawImage(this.glowFire, fire.x - (gw >> 1), fire.y - 4 - (gh >> 1), gw, gh);
		ctx.globalAlpha = 1;
		ctx.globalCompositeOperation = 'source-over';

		this.drawSword();
		ctx.drawImage(this.flame.canvas, fire.x - 20, fire.y - 42);
		for (const p of this.sparks) {
			const age = p.life / p.max;
			ctx.fillStyle = age < 0.35 ? '#fff0a0' : age < 0.7 ? '#f8b02c' : '#b93e12';
			ctx.fillRect(Math.round(p.x + Math.sin(p.life * 6) * 1.2), Math.round(p.y), 1, 1);
		}

		this.drawKnight();
		if (this.awake > 0) ctx.drawImage(this.art.awake, this.cat.x, this.cat.y - 2);
		else ctx.drawImage(Math.sin(t * 1.5) > 0 ? this.art.breath : this.art.asleep, this.cat.x, this.cat.y + 2);
		for (const p of this.hearts) {
			ctx.globalAlpha = Math.min(1, (p.max - p.life) * 2);
			ctx.drawImage(this.art.heart, Math.round(p.x), Math.round(p.y));
		}
		ctx.globalAlpha = 1;
		for (const p of this.blessings) {
			ctx.fillStyle = p.life / p.max < 0.5 ? '#fff6cc' : '#f8c455';
			ctx.fillRect(Math.round(p.x), Math.round(p.y), 1, 1);
		}

		for (const leaf of this.leaves) {
			ctx.fillStyle = leaf.color;
			ctx.fillRect(Math.round(leaf.x), Math.round(leaf.y), 2, 1);
		}
	}
}
