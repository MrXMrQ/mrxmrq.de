/**
 * What the worlds of /aio1/ to /aio3/ have in common: drawn at a low resolution and scaled by a
 * whole number, so every pixel stays crisp; made for the cooler's LCD (1280×720 is 320×180 scene
 * pixels). A world knows nothing about the server: `setState` and `event` come from the WebSocket,
 * and its `spots` are the buttons that send messages.
 */

/** the server's SCENE_VERSION: a page from an older deploy reloads itself */
export const SCENE_VERSION = 3;

const SCENE_MIN = 180;
const FPS = 30;
const FPS_CALM = 6;
const FPS_SCREEN = Infinity;

export type Rect = { x: number; y: number; w: number; h: number };
export type SceneState = { fire: number; burn: number; snow: boolean };
export type SceneEvent = { kind: string; x?: number; y?: number };
export type Message = { type: string; x?: number; y?: number };
/** A button over the canvas: rect in percent of the window, label in German and English. `at`: the place of the click goes along. */
export type Spot = { key: string; rect: Rect; message: Message; label: [string, string]; at?: boolean };
export type Hooks = { spots: (spots: Spot[]) => void; calm: boolean };

export interface World {
	start(): void;
	stop(): void;
	resize(): void;
	setState(state: SceneState): void;
	event(event: SceneEvent): void;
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
	private readonly smooth: boolean;
	protected readonly canvas: HTMLCanvasElement;
	protected readonly hooks: Hooks;

	/** `smooth`: every frame of the screen, on a canvas of real pixels, for what moves slower than a scene pixel can show */
	constructor(canvas: HTMLCanvasElement, hooks: Hooks, smooth = false) {
		this.canvas = canvas;
		this.hooks = hooks;
		this.ctx = canvas.getContext('2d', { alpha: false })!;
		this.smooth = smooth;
		this.fps = hooks.calm ? FPS_CALM : smooth ? FPS_SCREEN : FPS;
	}

	protected abstract build(): void;
	protected abstract spots(): Spot[];
	protected abstract update(dt: number): void;
	protected abstract draw(): void;
	abstract setState(state: SceneState): void;
	abstract event(event: SceneEvent): void;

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
		this.canvas.width = this.smooth ? this.W * this.scale : this.W;
		this.canvas.height = this.smooth ? this.H * this.scale : this.H;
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
		this.update(dt);
		this.draw();
	};
}
