/** Times and days of the games, in the current language. */

import { i18n, locale, tr } from '../i18n.ts';

/** 42300 → "0:42,3"; from an hour on "1:02:03". */
export function fmtTime(ms: number | null | undefined, tenths = true): string {
	if (ms == null) return '–';
	const total = Math.max(0, Math.floor(ms / 100));
	const t = total % 10;
	const s = Math.floor(total / 10) % 60;
	const m = Math.floor(total / 600) % 60;
	const h = Math.floor(total / 36000);
	const ss = String(s).padStart(2, '0');
	const base = h ? `${h}:${String(m).padStart(2, '0')}:${ss}` : `${m}:${ss}`;
	return tenths && !h ? `${base}${i18n.lang === 'en' ? '.' : ','}${t}` : base;
}

/** Countdown to the next puzzle: "3:04:05". */
export function fmtCountdown(ms: number): string {
	const s = Math.max(0, Math.ceil(ms / 1000));
	return `${Math.floor(s / 3600)}:${String(Math.floor(s / 60) % 60).padStart(2, '0')}:${String(s % 60).padStart(2, '0')}`;
}

/** "2026-11-02" → "Mo., 2. Nov." ("Mon 2 Nov") */
export function fmtDay(day: string, long = false): string {
	const date = new Date(`${day}T12:00:00`);
	return date.toLocaleDateString(locale(), long ? { weekday: 'long', day: 'numeric', month: 'long' } : { weekday: 'short', day: 'numeric', month: 'short' });
}

/** "2026-11-02" → "02.11.26" ("02/11/26"), for lists over all days */
export function fmtShortDay(day: string): string {
	return new Date(`${day}T12:00:00`).toLocaleDateString(locale(), { day: '2-digit', month: '2-digit', year: '2-digit' });
}

export function shiftDay(day: string, days: number): string {
	const date = new Date(`${day}T12:00:00Z`);
	date.setUTCDate(date.getUTCDate() + days);
	return date.toISOString().slice(0, 10);
}

export const DIFFICULTY_NAMES: Record<string, string> = {
	get easy() {
		return tr('Leicht', 'Easy');
	},
	get medium() {
		return tr('Mittel', 'Medium');
	},
	get hard() {
		return tr('Schwer', 'Hard');
	},
	get expert() {
		return tr('Experte', 'Expert');
	},
	// Sudoku's 16 × 16 mode
	malte: 'Malte'
};
