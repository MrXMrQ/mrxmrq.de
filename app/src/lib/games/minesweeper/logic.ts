/**
 * Minesweeper in the browser: what a click means, flags shown before the server answers, the queue
 * of moves on their way, and turning a wide board on narrow screens. The mines stay on the server
 * (app/api/minesweeper.py); the board comes from it as one character per cell:
 * `.` covered, `F` flag, `0`–`8` open, and once it is over `*` mine, `X` mine that went off,
 * `W` flag on a safe cell.
 */

import type { MinesweeperPuzzle } from '../types.ts';

export const LEVELS: Record<string, { width: number; height: number; mines: number }> = {
	easy: { width: 9, height: 9, mines: 10 },
	medium: { width: 16, height: 16, mines: 40 },
	hard: { width: 30, height: 16, mines: 99 }
};

/** A covered board of a level, before the first click draws its mines. */
export function blank(level: string): MinesweeperPuzzle {
	const { width, height, mines } = LEVELS[level];
	return { difficulty: level, width, height, mines, number: null, start: null, cells: '.'.repeat(width * height), bbbv: null, found: null, exploded: null };
}

/** `r` open, `f` flag on or off, `c` chord: open the rest around a number whose flags are complete */
export type Move = `${'r' | 'f' | 'c'}${number}`;

/** a covered cell whose opening is on its way */
export const PRESSED = 'p';

export function neighbours(width: number, height: number, i: number): number[] {
	const r = Math.floor(i / width);
	const c = i % width;
	const out: number[] = [];
	for (let dr = -1; dr <= 1; dr++) {
		for (let dc = -1; dc <= 1; dc++) {
			if ((dr || dc) && r + dr >= 0 && r + dr < height && c + dc >= 0 && c + dc < width) out.push((r + dr) * width + c + dc);
		}
	}
	return out;
}

const isNumber = (cell: string) => cell >= '1' && cell <= '8';

/**
 * What a click on a cell does. The main click opens (or, in flag mode, flags) a covered cell; the
 * other one (right click, long press) always flags. On a number both chord, but only when its flags
 * are complete and something is left to open, so no request is sent for nothing.
 */
export function intent(cells: string, width: number, height: number, i: number, flagging: boolean): Move | null {
	const cell = cells[i];
	if (cell === '.') return flagging ? `f${i}` : `r${i}`;
	if (cell === 'F') return flagging ? `f${i}` : null;
	if (!isNumber(cell)) return null;
	const around = neighbours(width, height, i);
	const flags = around.filter((n) => cells[n] === 'F').length;
	const covered = around.some((n) => cells[n] === '.');
	return flags === Number(cell) && covered ? `c${i}` : null;
}

/** The server's board with the moves not answered yet: flags change at once, openings show pressed. */
export function overlay(cells: string, width: number, height: number, pending: Move[]): string {
	if (!pending.length) return cells;
	const out = cells.split('');
	for (const move of pending) {
		const i = Number(move.slice(1));
		if (move[0] === 'f') {
			if (out[i] === '.') out[i] = 'F';
			else if (out[i] === 'F') out[i] = '.';
		} else if (move[0] === 'r') {
			if (out[i] === '.') out[i] = PRESSED;
		} else {
			for (const n of neighbours(width, height, i)) if (out[n] === '.') out[n] = PRESSED;
		}
	}
	return out.join('');
}

/** Mines left to find as the counter shows them: all mines minus the flags (below 0 with too many). */
export function minesLeft(cells: string, mines: number): number {
	let flags = 0;
	for (const cell of cells) if (cell === 'F' || cell === 'W') flags++;
	return mines - flags;
}

/**
 * A wide board turned on its side, for narrow screens: the hard board (30 × 16) stands as 16 × 30,
 * so its cells stay big enough for a finger. `cellAt` maps a place on screen to the cell.
 */
export function layout(width: number, height: number, turned: boolean) {
	return turned
		? { columns: height, rows: width, cellAt: (row: number, column: number) => column * width + row }
		: { columns: width, rows: height, cellAt: (row: number, column: number) => row * width + column };
}

/** Whether the board should be turned: only a board wider than tall, and only where it wouldn't fit. */
export function shouldTurn(width: number, height: number, room: number, smallest = 24): boolean {
	return width > height && room / width < smallest;
}

/**
 * Moves wait here while the last batch is on its way: clicks never wait for the network, and a
 * batch carries everything that piled up meanwhile. A failed batch drops what is left (the server's
 * board is what counts).
 */
export class MoveQueue {
	private waiting: Move[] = [];
	private sending: Move[] = [];
	private send: (moves: Move[]) => Promise<void>;
	private changed: (pending: Move[]) => void;
	private failed: (err: unknown) => void;
	private most: number;

	// plain fields, no parameter properties: the node tests only strip types
	constructor(send: (moves: Move[]) => Promise<void>, changed: (pending: Move[]) => void, failed: (err: unknown) => void, most = 300) {
		this.send = send;
		this.changed = changed;
		this.failed = failed;
		this.most = most;
	}

	get pending(): Move[] {
		return [...this.sending, ...this.waiting];
	}

	get busy(): boolean {
		return this.sending.length > 0 || this.waiting.length > 0;
	}

	push(move: Move) {
		this.waiting.push(move);
		this.changed(this.pending);
		void this.pump();
	}

	clear() {
		this.waiting = [];
		this.changed(this.pending);
	}

	private async pump() {
		if (this.sending.length || !this.waiting.length) return;
		this.sending = this.waiting.splice(0, this.most);
		try {
			await this.send(this.sending);
		} catch (err) {
			this.waiting = [];
			this.failed(err);
		}
		this.sending = [];
		this.changed(this.pending);
		void this.pump();
	}
}
