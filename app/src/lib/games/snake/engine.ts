/**
 * Snake engine, move by move: the same rules as app/api/snake.py, which replays a round from its
 * inputs to get score and time. Both are checked against app/api/fixtures/snake-vectors.json;
 * change them together.
 *
 * Three apples in quick succession (each within COMBO_TICKS moves of the one before) bring a super
 * apple for SUPER_TICKS moves on top of the normal one: worth SUPER_POINTS, one cell longer, but not
 * faster (the pace follows the normal apples).
 */

export const WIDTH = 20;
export const HEIGHT = 15;
const START: [number, number][] = [
	[4, 7],
	[3, 7],
	[2, 7]
];

export const COMBO_APPLES = 3;
export const COMBO_TICKS = 25;
export const SUPER_TICKS = 40;
export const SUPER_POINTS = 5;

export type Dir = 'u' | 'd' | 'l' | 'r';
export const DIRECTIONS: Record<Dir, [number, number]> = { u: [0, -1], d: [0, 1], l: [-1, 0], r: [1, 0] };
export const OPPOSITE: Record<Dir, Dir> = { u: 'd', d: 'u', l: 'r', r: 'l' };

/** Faster with every (normal) apple: 140 ms per move at the start, 60 ms from 20 apples on. */
export const tickMs = (apples: number) => Math.max(60, 140 - 4 * apples);

export function xorshift(x: number): number {
	x = (x ^ (x << 13)) >>> 0;
	x = (x ^ (x >>> 17)) >>> 0;
	x = (x ^ (x << 5)) >>> 0;
	return x;
}

const key = (x: number, y: number) => y * WIDTH + x;

export class Game {
	rng: number;
	/** head first */
	snake: [number, number][] = START.map(([x, y]) => [x, y]);
	body = new Set(START.map(([x, y]) => key(x, y)));
	direction: Dir = 'r';
	score = 0;
	apples = 0;
	supers = 0;
	/** apples eaten in quick succession, and the move on which the current apple appeared */
	combo = 0;
	appleTick = 0;
	ticks = 0;
	durationMs = 0;
	alive = true;
	full = false;
	apple: [number, number] | null = null;
	super: [number, number] | null = null;
	/** moves the super apple has left */
	superLeft = 0;

	constructor(seed: number) {
		this.rng = seed >>> 0 || 1;
		this.apple = this.place();
	}

	/** A free cell: not snake, not the other apple. */
	private place(): [number, number] | null {
		const taken = [this.apple, this.super].filter((c): c is [number, number] => !!c).map(([x, y]) => key(x, y));
		const free: [number, number][] = [];
		for (let y = 0; y < HEIGHT; y++)
			for (let x = 0; x < WIDTH; x++) if (!this.body.has(key(x, y)) && !taken.includes(key(x, y))) free.push([x, y]);
		if (!free.length) return null;
		this.rng = xorshift(this.rng);
		return free[this.rng % free.length];
	}

	/** One move, after an optional turn (turning back is ignored); false once it is over. */
	step(turn?: Dir | null): boolean {
		if (!this.alive) return false;
		if (turn && turn !== OPPOSITE[this.direction]) this.direction = turn;
		this.ticks++;
		this.durationMs += tickMs(this.apples);
		const [dx, dy] = DIRECTIONS[this.direction];
		const [hx, hy] = this.snake[0];
		const head: [number, number] = [hx + dx, hy + dy];
		const at = (cell: [number, number] | null) => !!cell && head[0] === cell[0] && head[1] === cell[1];
		const eats = at(this.apple);
		const eatsSuper = at(this.super);
		if (!eats && !eatsSuper) {
			const [tx, ty] = this.snake.pop()!;
			this.body.delete(key(tx, ty));
		}
		if (head[0] < 0 || head[0] >= WIDTH || head[1] < 0 || head[1] >= HEIGHT || this.body.has(key(head[0], head[1]))) {
			this.alive = false;
			return false;
		}
		this.snake.unshift(head);
		this.body.add(key(head[0], head[1]));
		if (eatsSuper) {
			this.supers++;
			this.score += SUPER_POINTS;
			this.super = null;
		} else if (this.super && !--this.superLeft) {
			this.super = null;
		}
		if (eats) {
			this.apples++;
			this.score++;
			this.combo = this.ticks - this.appleTick <= COMBO_TICKS ? this.combo + 1 : 1;
			this.appleTick = this.ticks;
			this.apple = this.place();
			if (!this.apple) {
				this.alive = false;
				this.full = true;
				return false;
			}
			if (this.combo >= COMBO_APPLES && !this.super) {
				this.combo = 0;
				this.super = this.place();
				this.superLeft = this.super ? SUPER_TICKS : 0;
			}
		}
		return true;
	}

	outcome() {
		return {
			score: this.score,
			apples: this.apples,
			supers: this.supers,
			ticks: this.ticks,
			durationMs: this.durationMs,
			alive: this.alive,
			full: this.full
		};
	}
}

/** Inputs as the server expects them: "<ticks since the last turn in base 36><u|d|l|r>,…". */
export function encode(inputs: [number, Dir][]): string {
	let last = 0;
	return inputs
		.map(([tick, dir]) => {
			const part = (tick - last).toString(36) + dir;
			last = tick;
			return part;
		})
		.join(',');
}

export function decode(text: string): [number, Dir][] {
	if (!text) return [];
	let tick = 0;
	return text.split(',').map((part) => {
		tick += parseInt(part.slice(0, -1), 36);
		return [tick, part.slice(-1) as Dir];
	});
}

/** Plays `ticks` moves (or until the snake dies), like the server's replay. */
export function simulate(seed: number, inputs: [number, Dir][], ticks: number) {
	const game = new Game(seed);
	const turns = new Map(inputs);
	while (game.ticks < ticks && game.step(turns.get(game.ticks))) {
		// keep moving
	}
	return game.outcome();
}
