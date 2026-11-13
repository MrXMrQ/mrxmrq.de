/**
 * Sudoku replays: the browser logs what the player does, the server keeps the log of a solved daily
 * Sudoku (app/api/sudoku.py, same format and rules) and anyone may watch it once the day's puzzle
 * is no secret any more. Format: "<tenths of a second since the last action in base 36><op>…",
 * comma-separated; ops p<cell><digit> (place, 0 clears), n<cell><digit> (note), u / r (undo / redo),
 * c (check), s (reload: the undo history starts again). Cells are two base-36 characters, digits
 * one (10–16, the Malte mode's A–G, as a–g; older logs only have 0–9).
 */

import { History, place, toggleNote, type Grid } from './logic.ts';

export type Op = 'p' | 'n' | 'u' | 'r' | 'c' | 's';

export interface Move {
	/** tenths of a second since the start of the run */
	t: number;
	op: Op;
	cell: number;
	digit: number;
}

export function encode(moves: Move[]): string {
	let last = 0;
	return moves
		.map((m) => {
			const dt = (m.t - last).toString(36);
			last = m.t;
			return m.op === 'p' || m.op === 'n' ? `${dt}${m.op}${m.cell.toString(36).padStart(2, '0')}${m.digit.toString(36)}` : `${dt}${m.op}`;
		})
		.join(',');
}

export function decode(text: string): Move[] {
	if (!text) return [];
	let t = 0;
	return text.split(',').map((part) => {
		// as in sudoku.py: an entry or note always has a cell and a digit, the other ops nothing
		const m = /^([0-9a-z]{1,5})(?:([pn])([0-9a-z]{2})([0-9a-g])|([urcs]))$/.exec(part);
		if (!m) throw new Error(`bad move ${part}`);
		t += parseInt(m[1], 36);
		return m[2] ? { t, op: m[2] as Op, cell: parseInt(m[3], 36), digit: parseInt(m[4], 36) } : { t, op: m[5] as Op, cell: -1, digit: 0 };
	});
}

export const start = (givens: string): Grid => ({ entries: givens, notes: Array(givens.length).fill(0) });

export const same = (a: Grid, b: Grid) => a.entries === b.entries && a.notes.every((n, i) => n === b.notes[i]);

/** The grid after every move (frames[i] is the board after moves[i]). */
export function frames(givens: string, moves: Move[]): Grid[] {
	let grid = start(givens);
	let history = new History();
	return moves.map((m) => {
		if (m.op === 'p' || m.op === 'n') {
			history.push(grid);
			grid = m.op === 'p' ? place(grid, m.cell, m.digit) : toggleNote(grid, m.cell, m.digit);
		} else if (m.op === 'u') {
			grid = history.undo(grid) ?? grid;
		} else if (m.op === 'r') {
			grid = history.redo(grid) ?? grid;
		} else if (m.op === 's') {
			history = new History();
		}
		return grid;
	});
}

const PREFIX = 'sudoku:moves:';
// a log nobody continued for this long belongs to an abandoned game
const KEEP_MS = 7 * 24 * 3600_000;

/**
 * The log of the run being played, kept in local storage ("<saved at>|<log>") so a reload continues
 * it. If the board the server has doesn't come out of the log (another device, an older save),
 * nothing is logged for this run: its replay would not add up. Logging never stops the game: any
 * trouble with it just leaves the run without a replay.
 */
export class MoveLog {
	private moves: Move[] = [];
	private key: string | null = null;

	get active() {
		return this.key !== null;
	}

	/** Starts or continues logging the run `id`, whose board is `grid` right now. */
	resume(id: string, givens: string, grid: Grid, t: number) {
		this.key = null;
		this.moves = [];
		try {
			for (const k of Object.keys(localStorage)) {
				const saved = Number(localStorage.getItem(k)?.split('|')[0]);
				if (k.startsWith(PREFIX) && k !== PREFIX + id && !(Date.now() - saved < KEEP_MS)) localStorage.removeItem(k);
			}
			const stored = decode(localStorage.getItem(PREFIX + id)?.split('|')[1] ?? '');
			// the server may have saved a little less than the log (a reload right after a move)
			const all = frames(givens, stored);
			let keep = all.length;
			while (keep > 0 && !same(all[keep - 1], grid)) keep--;
			if (keep === 0 && !same(start(givens), grid)) return;
			this.key = PREFIX + id;
			this.moves = stored.slice(0, keep);
			if (this.moves.length) this.add({ t, op: 's', cell: -1, digit: 0 });
			else this.save();
		} catch {
			this.key = null;
		}
	}

	add(move: Move) {
		if (!this.key) return;
		this.moves.push({ ...move, t: Math.max(move.t, this.moves.at(-1)?.t ?? 0) });
		this.save();
	}

	text() {
		return this.key && this.moves.length ? encode(this.moves) : null;
	}

	/** After the end: the log is on the server now (or the run is over without one). */
	done() {
		try {
			if (this.key) localStorage.removeItem(this.key);
		} catch {
			// nothing to clean up
		}
		this.key = null;
	}

	private save() {
		try {
			if (this.key) localStorage.setItem(this.key, `${Date.now()}|${encode(this.moves)}`);
		} catch {
			// no storage: the log lasts as long as the page
		}
	}
}
