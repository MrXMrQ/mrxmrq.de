import { api, ApiError } from '$lib/account.svelte';
import type { RunView } from './types';
import { tr } from '$lib/i18n';

/**
 * One game being played, kept in Svelte state: started or continued on the server, moves sent
 * there, the answers replace the view. Guests get a run token with a new run; it is kept in
 * local storage per game and mode, so a refresh continues the same run.
 */

const STORE = 'games:runs';

interface Saved {
	id: string;
	token: string;
}

function readSaved(): Record<string, Saved> {
	try {
		return JSON.parse(localStorage.getItem(STORE) ?? '{}');
	} catch {
		return {};
	}
}

function writeSaved(slot: string, saved: Saved | null) {
	try {
		const all = readSaved();
		if (saved) all[slot] = saved;
		else delete all[slot];
		localStorage.setItem(STORE, JSON.stringify(all));
	} catch {
		// private mode or blocked storage: the run just won't survive a refresh
	}
}

const sleep = (ms: number) => new Promise((resolve) => setTimeout(resolve, ms));

export class GameRun<P> {
	view = $state<RunView<P> | null>(null);
	/** nothing started yet: the page waits for its start button (see peek) */
	waiting = $state(false);
	/** today, and the level of today's Sudoku, known before anything is started */
	today = $state('');
	level = $state<string | null>(null);
	/** Wordle: the empty board to type on, before the first word starts the run */
	blank = $state<P | null>(null);
	/** no answer from the server right now; requests are being retried */
	offline = $state(false);
	busy = $state(false);
	/** performance.now() when the view arrived; the timer runs on from there */
	receivedAt = $state(0);

	constructor(
		readonly game: string,
		readonly mode: 'daily' | 'free' | 'endless',
		public difficulty: string | null = null
	) {}

	get slot() {
		return [this.game, this.mode, this.difficulty ?? ''].join(':');
	}

	get playing() {
		return this.view?.run.status === 'playing';
	}

	/** A guest's run token (accounts don't need one). */
	get token(): string | null {
		const saved = readSaved()[this.slot];
		return saved && saved.id === this.view?.run.id ? saved.token : null;
	}

	private headers(): Record<string, string> | undefined {
		const token = this.token;
		return token ? { 'x-run-token': token } : undefined;
	}

	private set(view: RunView<P>) {
		// a run of an account just ended: coins and quests may have come with it (gamecenter/store.svelte.ts)
		if (view.run.status !== 'playing' && this.view?.run.status !== view.run.status && !view.run.guest) {
			dispatchEvent(new CustomEvent('gc:refresh'));
		}
		this.view = view;
		this.waiting = false;
		this.receivedAt = performance.now();
	}

	/** Network errors are retried a few times (meanwhile `offline`); other errors are thrown. */
	private async call<T>(request: () => Promise<T>): Promise<T> {
		this.busy = true;
		try {
			for (let attempt = 0; ; attempt++) {
				try {
					const result = await request();
					this.offline = false;
					return result;
				} catch (err) {
					if (err instanceof ApiError && err.status === 0 && attempt < 5) {
						this.offline = true;
						await sleep(1000 * 2 ** attempt);
						continue;
					}
					throw err;
				}
			}
		} finally {
			this.busy = false;
		}
	}

	/**
	 * Starts a run, or continues the one already going (same puzzle, same account or browser).
	 * Wordle starts with its first word (`guess`), a free Pixelsweeper with its first click (`reveal`).
	 */
	async start(options: { new?: boolean; guess?: string; reveal?: number } = {}) {
		const saved = readSaved()[this.slot];
		const view = await this.call(() =>
			api<RunView<P>>(`games/${this.game}/start`, {
				mode: this.mode,
				difficulty: this.difficulty,
				new: !!options.new,
				resume: saved ?? null,
				guess: options.guess ?? null,
				reveal: options.reveal ?? null
			})
		);
		if (view.run.token) writeSaved(this.slot, { id: view.run.id, token: view.run.token });
		this.set(view);
		return view;
	}

	/** The run already going (or finished today), without starting one: opening a page starts no clock. */
	async peek() {
		const saved = readSaved()[this.slot];
		const view = await this.call(() =>
			api<RunView<P> | { run: null; today: string; difficulty?: string; puzzle?: P }>(`games/${this.game}/start`, {
				mode: this.mode,
				difficulty: this.difficulty,
				resume: saved ?? null,
				peek: true
			})
		);
		if (view.run === null) {
			this.view = null;
			this.waiting = true;
			this.today = view.today;
			this.level = view.difficulty ?? null;
			this.blank = view.puzzle ?? null;
			return null;
		}
		const found = view as RunView<P>;
		this.set(found);
		return found;
	}

	/** A move (guess, check, path, …): the server answers with the new view. */
	async act<V extends RunView<P> = RunView<P>>(action: string, body: object = {}): Promise<V> {
		const id = this.view?.run.id;
		if (!id) throw new ApiError(tr('Das Spiel ist noch nicht geladen.', 'The game hasn’t loaded yet.'), 0);
		const view = await this.call(() => api<V>(`games/runs/${id}/${action}`, body, this.headers()));
		this.set(view);
		return view;
	}

	/** Saves progress without changing the view (Sudoku entries, the Zip path). */
	async save(state: object) {
		const id = this.view?.run.id;
		if (!id || !this.playing) return;
		await api(`games/runs/${id}/state`, { state }, this.headers());
	}

	/** Server time of the run in milliseconds, running on while it is being played. */
	elapsed(now: number): number {
		const run = this.view?.run;
		if (!run) return 0;
		if (run.status !== 'playing') return run.durationMs ?? run.elapsedMs;
		return run.elapsedMs + Math.max(0, now - this.receivedAt);
	}

	/** Milliseconds until the next daily puzzle, by the server's clock. */
	untilNext(now: number): number {
		if (!this.view) return 0;
		return Math.max(0, this.view.nextAt - this.view.serverNow - (now - this.receivedAt));
	}
}

/**
 * Saves progress a moment after the last change, and again when the connection is back.
 * Losing a save is harmless: the next change sends the whole state again.
 */
export class Saver {
	private timer: ReturnType<typeof setTimeout> | undefined;
	private pending: object | null = null;
	failed = $state(false);

	constructor(
		private run: GameRun<unknown>,
		private delay = 800
	) {}

	queue(state: object) {
		this.pending = state;
		clearTimeout(this.timer);
		this.timer = setTimeout(() => this.flush(), this.delay);
	}

	async flush() {
		clearTimeout(this.timer);
		const state = this.pending;
		if (!state) return;
		try {
			await this.run.save(state);
			if (this.pending === state) this.pending = null;
			this.failed = false;
		} catch {
			this.failed = true;
		}
	}

	/** Call in an $effect: retries once the browser is online again. */
	watch() {
		const retry = () => this.flush();
		addEventListener('online', retry);
		return () => {
			removeEventListener('online', retry);
			clearTimeout(this.timer);
		};
	}
}

/** performance.now(), updated a few times a second while a component uses it ($effect). */
export class Ticker {
	now = $state(0);

	constructor(private every = 250) {}

	start() {
		this.now = performance.now();
		const timer = setInterval(() => (this.now = performance.now()), this.every);
		return () => clearInterval(timer);
	}
}
