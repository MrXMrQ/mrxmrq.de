import type { Ships } from './ships';

/**
 * What the worlds of /aio/ have in common: the black hole (space.ts) and the campfire
 * (campfire.ts) are drawn at a low resolution and scaled by a whole number, so every pixel stays
 * crisp; made for the cooler's LCD (1280×720 is 320×180 scene pixels). They know nothing about the
 * server: `setState` and `event` come from the WebSocket, `send` is how they answer.
 */

/** the server's SCENE_VERSION: a page from an older deploy reloads itself */
export const SCENE_VERSION = 2;

const SCENE_MIN = 180;
const FPS = 30;
const FPS_CALM = 6;

export type Rect = { x: number; y: number; w: number; h: number };
export type WorldName = 'space' | 'campfire';
export type SceneState = { fire: number; burn: number; snow: boolean; world: WorldName };
export type SceneEvent = { kind: string; x?: number; y?: number };
export type Message = { type: string; x?: number; y?: number };
/** A button over the canvas; rect in percent of the window, label in German and English. */
export type Spot = { key: string; rect: Rect; message: Message; label: [string, string] };
export type Hooks = {
	spots: (spots: Spot[]) => void;
	send: (message: Message) => void;
	ships: Ships;
	calm: boolean;
};

export interface World {
	start(): void;
	stop(): void;
	resize(): void;
	setState(state: SceneState): void;
	event(event: SceneEvent): void;
	/** what a click at this place (0 to 1 across the window) does, for all that isn't a spot */
	pick(x: number, y: number): Message;
	/** the way out of this world starts now; how many ms it takes */
	leave(): number;
}

// Hidden in the calendar
export const pumpkinDay = (date: Date) => date.getMonth() === 9 && date.getDate() === 31;
export const santaTime = (date: Date) => date.getMonth() === 11;
/** 11:11 and 23:11: make a wish */
export const wishTime = (date: Date) => date.getMinutes() === 11 && date.getHours() % 12 === 11;

const KONAMI = ['ArrowUp', 'ArrowUp', 'ArrowDown', 'ArrowDown', 'ArrowLeft', 'ArrowRight', 'ArrowLeft', 'ArrowRight', 'b', 'a'];

/** Feed it every key: true when the last ones were the old cheat code. */
export function cheatCode() {
	let seen = 0;
	return (key: string) => {
		const pressed = key.length === 1 ? key.toLowerCase() : key;
		seen = pressed === KONAMI[seen] ? seen + 1 : pressed === KONAMI[0] ? (seen === 2 ? 2 : 1) : 0;
		if (seen < KONAMI.length) return false;
		seen = 0;
		return true;
	};
}

export abstract class Stage implements World {
	protected readonly ctx: CanvasRenderingContext2D;
	protected scale = 1;
	protected W = 0;
	protected H = 0;
	protected t = 0;
	private last = 0;
	private raf = 0;
	private readonly fps: number;
	protected readonly canvas: HTMLCanvasElement;
	protected readonly hooks: Hooks;

	constructor(canvas: HTMLCanvasElement, hooks: Hooks) {
		this.canvas = canvas;
		this.hooks = hooks;
		this.ctx = canvas.getContext('2d', { alpha: false })!;
		this.fps = hooks.calm ? FPS_CALM : FPS;
	}

	protected abstract build(): void;
	protected abstract spots(): Spot[];
	protected abstract update(dt: number): void;
	protected abstract draw(): void;
	abstract setState(state: SceneState): void;
	abstract event(event: SceneEvent): void;
	abstract pick(x: number, y: number): Message;

	leave() {
		return 0;
	}

	start() {
		this.resize();
		this.last = performance.now();
		this.raf = requestAnimationFrame(this.frame);
	}

	stop() {
		cancelAnimationFrame(this.raf);
	}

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
		this.hooks.spots(this.spots());
	}

	protected percent(rect: Rect): Rect {
		return { x: (rect.x / this.W) * 100, y: (rect.y / this.H) * 100, w: (rect.w / this.W) * 100, h: (rect.h / this.H) * 100 };
	}

	private frame = (now: number) => {
		this.raf = requestAnimationFrame(this.frame);
		const elapsed = now - this.last;
		if (elapsed < 1000 / this.fps - 2) return;
		this.last = now;
		const dt = Math.min(elapsed, 250) / 1000;
		this.t += dt;
		this.hooks.ships.step(dt);
		this.update(dt);
		this.draw();
	};
}
