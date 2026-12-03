/** What the games API (/api/games/, app/api/games.py) sends back. */

import type { RunReward } from '$lib/gamecenter/types';

export type RunStatus = 'playing' | 'won' | 'lost' | 'abandoned' | 'done';

export interface Run {
	id: string;
	game: string;
	mode: 'daily' | 'free' | 'endless';
	difficulty: string | null;
	day: string;
	status: RunStatus;
	startedAt: number;
	finishedAt: number | null;
	/** server time since the start (up to the end), when the response was sent */
	elapsedMs: number;
	durationMs: number | null;
	score: number | null;
	attempts: number | null;
	mistakes: number;
	hints: number;
	guest: boolean;
	guestName: string | null;
	/** only for a guest's new run: keeps it theirs across refreshes */
	token?: string;
}

export interface Streak {
	current: number;
	best: number;
	total: number;
	lastDay: string | null;
	/** today's puzzle already solved */
	today: boolean;
}

export interface RunView<P> {
	run: Run;
	puzzle: P;
	today: string;
	nextAt: number;
	serverNow: number;
	streak?: Streak;
	/** an account's finished run: the coins it brought (gamify.run_reward) */
	reward?: RunReward | null;
}

export interface WordlePuzzle {
	number: number;
	/** the language of the word: English, or German with its own word of the day */
	lang: 'en' | 'de';
	length: number;
	tries: number;
	guesses: string[];
	/** per guess: g = right place, y = elsewhere, b = not in the word */
	marks: string[];
	answer: string | null;
}

export interface SudokuPuzzle {
	givens: string;
	difficulty: string;
	entries: string;
	/** candidates per cell as bits 0–8 (digits 1–9) */
	notes: number[];
	solution: string | null;
	/** checks cost one per wrong cell; none left: lost (sudoku.HEARTS) */
	hearts?: { max: number; left: number };
}

export interface ZipPuzzle {
	format: 'zip';
	number: number;
	size: number;
	/** [cell, number] */
	numbers: [number, number][];
	/** cells with a wall between them */
	walls: [number, number][];
	path: number[];
	solution: number[] | null;
}

export interface MinesweeperPuzzle {
	difficulty: string;
	width: number;
	height: number;
	mines: number;
	/** running number of the daily board, null for a free one */
	number: number | null;
	/** the daily's opening, uncovered from the start */
	start: number | null;
	/** one character per cell, see minesweeper/logic.ts */
	cells: string;
	/** once it is over: the fewest clicks that open the board, mines flagged right, mines that went off */
	bbbv: number | null;
	found: number | null;
	exploded: number | null;
}

export interface SnakePuzzle {
	width: number;
	height: number;
	seed: number;
}

export interface BoardColumn {
	key: string;
	label: string;
	kind: 'time' | 'count' | 'days' | 'date' | 'level';
}

export interface BoardMeta {
	id: string;
	title: string;
	subtitle: string;
	/** tab on the game page */
	group: string;
	daily: boolean;
	guests: boolean;
	difficulty: string | null;
	columns: BoardColumn[];
}

export interface BoardRow {
	rank: number;
	name: string;
	guest: boolean;
	me: boolean;
	solved?: boolean;
	day?: string;
	[column: string]: string | number | boolean | null | undefined;
}

export interface BoardData {
	board: BoardMeta;
	day: string | null;
	rows: BoardRow[];
	me: BoardRow | null;
	total: number;
}

export interface HistoryEntry {
	day: string;
	status: RunStatus;
	durationMs: number | null;
	attempts: number | null;
	mistakes: number;
	hints: number;
}

export interface GameStats {
	game: string;
	streak?: Streak;
	daily?: {
		played: number;
		won: number;
		winRate: number | null;
		bestMs: number | null;
		averageMs: number | null;
		history: HistoryEntry[];
	};
	distribution?: number[];
	free?: Record<string, { played: number; won: number; bestMs: number | null }>;
	minesweeper?: {
		played: number;
		won: number;
		lost: number;
		abandoned: number;
		winRate: number | null;
		totalMs: number;
		averageMs: number | null;
		/** mines flagged right, in games played to their end */
		found: number;
		exploded: number;
		levels: Record<string, { played: number; won: number; bestMs: number | null; averageMs: number | null }>;
	};
	snake?: {
		games: number;
		bestScore: number | null;
		longestMs: number | null;
		averageScore: number | null;
		recent: { score: number; durationMs: number; at: number }[];
	};
}

export interface WordleActivity {
	playing: { name: string; status: RunStatus; rows: string[] }[];
	finished: { name: string; status: RunStatus; rows: string[] }[];
	guests: number;
	activeMs: number;
}

/** One match of a knockout tournament (app/api/knockout.py), shared by Schach and Pixel-Pasch. */
export interface KnockoutMatch {
	id: 'sf1' | 'sf2' | 'sf' | 'final' | 'third';
	label: string;
	a: number | null;
	b: number | null;
	games: unknown[];
	playing: unknown | null;
	winner: number | null;
	loser: number | null;
}
