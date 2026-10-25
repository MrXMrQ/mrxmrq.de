/** Sudoku in the browser: rule conflicts, notes, undo. The solution stays on the server. */

export interface Grid {
	/** 81 digits, 0 = empty */
	entries: string;
	/** candidates per cell as bits 0–8 (digits 1–9) */
	notes: number[];
}

const unit = (cells: (k: number) => number) => Array.from({ length: 9 }, (_, k) => cells(k));
const ROWS = unit((r) => r).map((r) => unit((c) => r * 9 + c));
const COLS = unit((c) => c).map((c) => unit((r) => r * 9 + c));
const BOXES = unit((b) => b).map((b) => unit((k) => (Math.floor(b / 3) * 3 + Math.floor(k / 3)) * 9 + (b % 3) * 3 + (k % 3)));

export const row = (i: number) => Math.floor(i / 9);
export const col = (i: number) => i % 9;
export const box = (i: number) => Math.floor(row(i) / 3) * 3 + Math.floor(col(i) / 3);

/** The 20 cells that share a row, column or box with each cell. */
export const PEERS: number[][] = Array.from({ length: 81 }, (_, i) =>
	[...new Set([...ROWS[row(i)], ...COLS[col(i)], ...BOXES[box(i)]])].filter((p) => p !== i)
);

export const bit = (digit: number) => 1 << (digit - 1);

/** Cells whose digit also stands in a cell they see (both are marked). */
export function conflicts(entries: string): Set<number> {
	const bad = new Set<number>();
	for (let i = 0; i < 81; i++) {
		if (entries[i] === '0') continue;
		for (const p of PEERS[i]) if (entries[p] === entries[i]) bad.add(i);
	}
	return bad;
}

/** A digit into a cell (0 clears it); the digit leaves the notes of every cell that sees it. */
export function place(grid: Grid, i: number, digit: number): Grid {
	const entries = grid.entries.slice(0, i) + digit + grid.entries.slice(i + 1);
	const notes = [...grid.notes];
	notes[i] = 0;
	if (digit) for (const p of PEERS[i]) notes[p] &= ~bit(digit);
	return { entries, notes };
}

export function toggleNote(grid: Grid, i: number, digit: number): Grid {
	const notes = [...grid.notes];
	notes[i] ^= bit(digit);
	return { entries: grid.entries, notes };
}

export const isFull = (entries: string) => !entries.includes('0');

/** How often a digit is on the board (the number pad greys out the ones placed nine times). */
export const countOf = (entries: string, digit: number) => [...entries].filter((e) => e === String(digit)).length;

/** Undo and redo of whole grids. */
export class History {
	private past: Grid[] = [];
	private future: Grid[] = [];

	push(before: Grid) {
		this.past.push(before);
		if (this.past.length > 500) this.past.shift();
		this.future = [];
	}

	undo(current: Grid): Grid | null {
		const before = this.past.pop();
		if (before) this.future.push(current);
		return before ?? null;
	}

	redo(current: Grid): Grid | null {
		const after = this.future.pop();
		if (after) this.past.push(current);
		return after ?? null;
	}

	get canUndo() {
		return this.past.length > 0;
	}

	get canRedo() {
		return this.future.length > 0;
	}
}

/** Arrow keys on the board: wraps around the edges. */
export function move(i: number, key: string): number {
	const r = row(i);
	const c = col(i);
	if (key === 'ArrowUp') return ((r + 8) % 9) * 9 + c;
	if (key === 'ArrowDown') return ((r + 1) % 9) * 9 + c;
	if (key === 'ArrowLeft') return r * 9 + ((c + 8) % 9);
	if (key === 'ArrowRight') return r * 9 + ((c + 1) % 9);
	return i;
}
