/**
 * The visitor's Gamecenter state: coins, level, notifications and the toasts on screen.
 *
 * The layout starts it for a logged-in account (`watchGamecenter`). It asks /api/gc/me every
 * 30 s while the tab is visible, and at once when a game ends: GameRun and GameSocket send the
 * window event `gc:refresh`. Notifications newer than the last one seen in this tab become toasts
 * (Toasts.svelte); the notification center in the header lists the history.
 */

import { untrack } from 'svelte';
import { api } from '$lib/account.svelte';
import type { Catalog, DailyCoins, Level, Note } from './types';

const POLL_MS = 30_000;
const TOAST_MS = 6500;
/** notifications this old at page load are history, not news */
const FRESH_MS = 3 * 60_000;
const TOASTED = 'gc:toasted';
/** at most this many toasts at once; the others wait for a free place (they never pile over a game) */
const VISIBLE = 2;

export interface Toast {
	key: number;
	note: Note;
}

export const gc = $state<{
	ready: boolean;
	balance: number;
	earned: number;
	level: Level | null;
	unseen: number;
	notes: Note[];
	toasts: Toast[];
	/** grows on every change of the balance, for a little bump in the header */
	bump: number;
	/** today's Daily Coins */
	daily: DailyCoins | null;
}>({ ready: false, balance: 0, earned: 0, level: null, unseen: 0, notes: [], toasts: [], bump: 0, daily: null });

let lastId = 0;
let running = false;
let timer: ReturnType<typeof setTimeout> | undefined;
const dismissTimers = new Map<number, ReturnType<typeof setTimeout>>();

function toasted(): Set<number> {
	try {
		return new Set(JSON.parse(sessionStorage.getItem(TOASTED) ?? '[]'));
	} catch {
		return new Set();
	}
}

function remember(ids: number[]) {
	try {
		const all = [...toasted(), ...ids].slice(-100);
		sessionStorage.setItem(TOASTED, JSON.stringify(all));
	} catch {
		// private mode: a reload may show a toast twice, nothing more
	}
}

/** The balance after a spin or a finished run (both answer with it). */
export function setBalance(balance: number) {
	if (balance !== gc.balance) gc.bump++;
	gc.balance = balance;
}

function show(notes: Note[]) {
	const seen = toasted();
	const fresh = notes.filter((n) => !seen.has(n.id));
	remember(fresh.map((n) => n.id));
	waiting.push(...fresh);
	fill();
}

const waiting: Note[] = [];

function fill() {
	while (gc.toasts.length < VISIBLE && waiting.length) {
		const note = waiting.shift()!;
		gc.toasts = [...gc.toasts, { key: note.id, note }];
		schedule(note.id);
	}
}

function schedule(key: number, ms = TOAST_MS) {
	clearTimeout(dismissTimers.get(key));
	dismissTimers.set(key, setTimeout(() => dismiss(key), ms));
}

export function dismiss(key: number) {
	clearTimeout(dismissTimers.get(key));
	dismissTimers.delete(key);
	gc.toasts = gc.toasts.filter((t) => t.key !== key);
	// the next one after the leaving one has slid out
	setTimeout(fill, 300);
}

/** A toast stays while the pointer rests on it. */
export function hold(key: number, on: boolean) {
	if (on) clearTimeout(dismissTimers.get(key));
	else schedule(key, 2500);
}

interface MeAnswer {
	balance: number;
	earned: number;
	level: Level;
	unseen: number;
	notifications: Note[];
	daily: DailyCoins;
	serverNow: number;
}

/** Claims today's Daily Coins; the coins, or throws (claimed already, offline). */
export async function claimDaily(): Promise<number> {
	const res = await api<DailyCoins & { coins: number; balance: number }>('gc/daily', {});
	gc.daily = { claimed: res.claimed, streak: res.streak, amount: res.amount, next: res.next, max: res.max, nextAt: res.nextAt };
	setBalance(res.balance);
	refreshGamecenter();
	return res.coins;
}

let held = false;

/**
 * While a slot machine plays back a spin the server already paid, news would spoil it (the new
 * balance, a "Giga win" quest): the polls wait until it is over (then `gc:refresh` asks at once).
 */
export function holdNews(on: boolean) {
	held = on;
}

async function poll() {
	clearTimeout(timer);
	if (!running) return;
	if (held) {
		timer = setTimeout(poll, POLL_MS / 3);
		return;
	}
	try {
		const first = !gc.ready;
		const me = await api<MeAnswer>(`gc/me${lastId ? `?after=${lastId}` : ''}`);
		if (!running) return;
		setBalance(me.balance);
		gc.earned = me.earned;
		gc.level = me.level;
		gc.unseen = me.unseen;
		gc.daily = me.daily ?? null;
		if (me.notifications.length) {
			lastId = Math.max(lastId, ...me.notifications.map((n) => n.id));
			gc.notes = first ? me.notifications : [...gc.notes, ...me.notifications].slice(-50);
			// at the first load only what just happened (a game that ended right before a reload)
			const news = first ? me.notifications.filter((n) => !n.seen && me.serverNow - n.at < FRESH_MS) : me.notifications;
			show(news);
		}
		gc.ready = true;
	} catch {
		// offline or logged out meanwhile: the next round tries again
	}
	if (running) timer = setTimeout(poll, document.hidden ? POLL_MS * 4 : POLL_MS);
}

let soon: ReturnType<typeof setTimeout> | undefined;

/** Asks for news in a moment (after a game ended), and once more shortly after. */
export function refreshGamecenter() {
	if (!running) return;
	clearTimeout(soon);
	soon = setTimeout(() => {
		poll();
		soon = setTimeout(poll, 2500);
	}, 250);
}

/**
 * Starts the state for a logged-in account; the returned function stops it. Untracked: called
 * in an effect, it must not depend on the state it changes itself.
 */
export function watchGamecenter(): () => void {
	return untrack(start);
}

function start(): () => void {
	running = true;
	lastId = 0;
	gc.ready = false;
	poll();
	const onRefresh = () => refreshGamecenter();
	const onVisible = () => !document.hidden && refreshGamecenter();
	addEventListener('gc:refresh', onRefresh);
	document.addEventListener('visibilitychange', onVisible);
	return () => {
		running = false;
		clearTimeout(timer);
		clearTimeout(soon);
		waiting.length = 0;
		removeEventListener('gc:refresh', onRefresh);
		document.removeEventListener('visibilitychange', onVisible);
		Object.assign(gc, { ready: false, balance: 0, earned: 0, level: null, unseen: 0, notes: [], toasts: [] });
	};
}

export async function markSeen() {
	if (!lastId || !gc.unseen) return;
	gc.unseen = 0;
	gc.notes = gc.notes.map((n) => ({ ...n, seen: true }));
	try {
		gc.unseen = (await api<{ unseen: number }>('gc/notifications/seen', { upTo: lastId })).unseen;
	} catch {
		// marked again next time
	}
}

let catalog: Promise<Catalog> | null = null;

/** Rewards, quests and the paytable: the same for everyone, loaded once per visit. */
export function loadCatalog(): Promise<Catalog> {
	catalog ??= api<Catalog>('gc/catalog').catch((err) => {
		catalog = null;
		throw err;
	});
	return catalog;
}
