/**
 * Sudoku in the browser: rule conflicts, notes, undo. The solution stays on the server.
 *
 * Two sizes, told apart by the length of the grid: 9 × 9 (boxes of 3 × 3, digits 1–9) and the
 * Malte mode, 16 × 16 (boxes of 4 × 4, 1–9 and the letters A–G). A cell holds one symbol of
 * SYMBOLS, "0" when empty; digits are numbers 1–16 everywhere else (A = 10 … G = 16).
 */

export interface Grid {
	/** one symbol per cell (81 or 256), "0" = empty */
	entries: string;
	/** candidates per cell as bits 0–(n-1) (digits 1–n) */
	notes: number[];
}

export const SYMBOLS = '0123456789ABCDEFG';

/** The symbol of a digit 1–16 ("A" for 10), "0" for 0. */
export const sym = (digit: number) => SYMBOLS[digit] ?? '0';
/** The digit of a symbol ("A" is 10), 0 for an empty cell. */
export const val = (symbol: string) => Math.max(0, SYMBOLS.indexOf(symbol.toUpperCase()));

export interface Shape {
	/** side length: 9 or 16 */
	n: number;
	/** side of a box: 3 or 4 */
	box: number;
	cells: number;
	/** every cell's row, column and box mates */
	peers: number[][];
}

const shapes = new Map<number, Shape>();

/** The shape of a grid of `cells` cells (81 or 256). */
export function shapeOf(cells: number): Shape {
	const n = Math.round(Math.sqrt(cells));
	let shape = shapes.get(n);
	if (!shape) {
		const b = Math.round(Math.sqrt(n));
		const peers = Array.from({ length: n * n }, (_, i) => {
			const r = Math.floor(i / n);
			const c = i % n;
			const out: number[] = [];
			for (let j = 0; j < n * n; j++) {
				if (j === i) continue;
				const rj = Math.floor(j / n);
				const cj = j % n;
				if (rj === r || cj === c || (Math.floor(rj / b) === Math.floor(r / b) && Math.floor(cj / b) === Math.floor(c / b))) out.push(j);
			}
			return out;
		});
		shape = { n, box: b, cells: n * n, peers };
		shapes.set(n, shape);
	}
	return shape;
}

export const row = (i: number, n = 9) => Math.floor(i / n);
export const col = (i: number, n = 9) => i % n;
export const box = (i: number, n = 9) => {
	const b = Math.round(Math.sqrt(n));
	return Math.floor(row(i, n) / b) * b + Math.floor(col(i, n) / b);
};

/** The 20 cells that share a row, column or box with each cell of a 9 × 9. */
export const PEERS: number[][] = shapeOf(81).peers;

export const bit = (digit: number) => 1 << (digit - 1);

/** Cells whose symbol also stands in a cell they see (both are marked). */
export function conflicts(entries: string): Set<number> {
	const { peers } = shapeOf(entries.length);
	const bad = new Set<number>();
	for (let i = 0; i < entries.length; i++) {
		if (entries[i] === '0') continue;
		for (const p of peers[i]) if (entries[p] === entries[i]) bad.add(i);
	}
	return bad;
}

/** A digit into a cell (0 clears it); the digit leaves the notes of every cell that sees it. */
export function place(grid: Grid, i: number, digit: number): Grid {
	const entries = grid.entries.slice(0, i) + sym(digit) + grid.entries.slice(i + 1);
	const notes = [...grid.notes];
	notes[i] = 0;
	if (digit) for (const p of shapeOf(grid.entries.length).peers[i]) notes[p] &= ~bit(digit);
	return { entries, notes };
}

export function toggleNote(grid: Grid, i: number, digit: number): Grid {
	const notes = [...grid.notes];
	notes[i] ^= bit(digit);
	return { entries: grid.entries, notes };
}

export const isFull = (entries: string) => !entries.includes('0');

/** How often a digit is on the board (the pad greys out the ones placed n times). */
export const countOf = (entries: string, digit: number) => [...entries].filter((e) => e === sym(digit)).length;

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
export function move(i: number, key: string, n = 9): number {
	const r = row(i, n);
	const c = col(i, n);
	if (key === 'ArrowUp') return ((r + n - 1) % n) * n + c;
	if (key === 'ArrowDown') return ((r + 1) % n) * n + c;
	if (key === 'ArrowLeft') return r * n + ((c + n - 1) % n);
	if (key === 'ArrowRight') return r * n + ((c + 1) % n);
	return i;
}
