/** What the Pixel-Quiz API (/api/quiz/, app/api/quizroutes.py) sends. */

export interface QuizLobby {
	id: string;
	name: string;
	host: string;
	players: number;
	maxPlayers: number;
	locked: boolean;
	status: 'waiting' | 'playing' | 'ended';
	board: string;
}

export interface QuizPlayer {
	id: string;
	name: string;
	guest: boolean;
	score: number;
	connected: boolean;
	camera: boolean;
	/** takes part in camera connections (camera on, or agreed to see the others) */
	watching: boolean;
	/** points per round so far */
	rounds: number[];
}

/** picker: who picked answers first and may pass it on; open: the buzzer for everyone */
export type QuizMode = 'picker' | 'open';

/** The countdown lengths (seconds) the host chooses with the lobby, as on the server. */
export const ANSWER_TIMES = [5, 10, 20, 30, 60, 120] as const;
export const BUZZER_TIMES = [5, 10, 15, 20, 30] as const;
export const TIMES_DEFAULT = { answer: 30, buzzer: 10 } as const;

/** ready: full and waiting for a start (after a reset); cancelled: no longer counts */
export type TimerStatus = 'running' | 'paused' | 'ready' | 'expired' | 'cancelled';

/** The countdown of the current right to answer; only shows the time, the host decides. */
export interface QuizTimer {
	/** new for every right to answer (the host's clicks name it) */
	id: number;
	/** answer: the picker's own right; buzzer: after a buzz */
	kind: 'answer' | 'buzzer';
	player: string;
	seconds: number;
	status: TimerStatus;
	/** milliseconds left when the state was sent */
	remaining: number;
}

export interface QuizQuestion {
	cat: number;
	q: number;
	category: string;
	value: number;
	type: 'text' | 'image' | 'mix';
	/** the player who picked it */
	picker: string | null;
	mode: QuizMode;
	revealed: boolean;
	/** the buzzer is free for everyone who isn't locked out */
	armed: boolean;
	answering: string | null;
	locked: string[];
	/** the solution is shown to everyone */
	solved: boolean;
	/** belongs to `answering` (null while nobody answers) */
	timer: QuizTimer | null;
	/** null while the question is still blurred for players */
	text: string | null;
	image: string | null;
	hints: string[];
	hintsShown: number;
	hintsTotal: number;
	/** for the host, and for everyone once it is solved */
	answer: string | null;
}

export interface QuizGame {
	phase: 'lobby' | 'board' | 'question' | 'round-end' | 'end';
	round: number;
	rounds: number;
	multiplier: number;
	board: { name: string; categories: { name: string; questions: { value: number; used: boolean }[] }[] };
	players: QuizPlayer[];
	/** id of the player who picks the next question */
	turn: string | null;
	/** the host's choice for the next question */
	mode: QuizMode;
	/** the countdown lengths, fixed for the lobby */
	times: { answer: number; buzzer: number };
	question: QuizQuestion | null;
	/** the final places, fixed when the game ended (null before) */
	results: QuizResult[] | null;
}

export interface QuizResult {
	id: string;
	name: string;
	score: number;
	/** points per round played */
	rounds: number[];
	/** equal points share a place: 1, 1, 3 */
	place: number;
	tied: boolean;
}

export interface QuizState {
	type: 'state';
	you: string;
	role: 'host' | 'player';
	lobby: QuizLobby & { hostSeat: { id: 'host'; name: string; camera: boolean; watching: boolean; connected: boolean } };
	game: QuizGame;
}

export interface QuizEvent {
	type: 'event';
	event:
		| 'start'
		| 'open'
		| 'mode'
		| 'reveal'
		| 'hint'
		| 'release'
		| 'buzz'
		| 'judge'
		| 'solve'
		| 'countdown'
		| 'timeout'
		| 'close'
		| 'round'
		| 'end'
		| 'again'
		| 'jingle'
		| 'leave'
		| 'gone';
	player?: string;
	result?: 'correct' | 'wrong';
	delta?: number;
	/** release: why it opened without a click (the picker dropped) */
	reason?: 'gone';
	/** countdown: what the host did */
	op?: TimerOp;
	/** jingle: counts up per lobby */
	id?: number;
}

export type TimerOp = 'start' | 'pause' | 'reset' | 'cancel';

export interface BoardSummary {
	name: string;
	rounds: { name: string; questions: number }[][];
	images: number;
}

export interface Preset extends BoardSummary {
	id: string;
}
