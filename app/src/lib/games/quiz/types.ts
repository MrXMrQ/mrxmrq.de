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
}

export interface QuizQuestion {
	cat: number;
	q: number;
	category: string;
	value: number;
	type: 'text' | 'image' | 'mix';
	revealed: boolean;
	armed: boolean;
	answering: string | null;
	locked: string[];
	/** null while the question is still blurred for players */
	text: string | null;
	image: string | null;
	hints: string[];
	hintsShown: number;
	hintsTotal: number;
	/** only for the host */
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
	question: QuizQuestion | null;
}

export interface QuizState {
	type: 'state';
	you: string;
	role: 'host' | 'player';
	lobby: QuizLobby & { hostSeat: { id: 'host'; name: string; camera: boolean; connected: boolean } };
	game: QuizGame;
}

export interface QuizEvent {
	type: 'event';
	event: 'start' | 'open' | 'reveal' | 'hint' | 'release' | 'buzz' | 'judge' | 'close' | 'round' | 'end' | 'leave' | 'gone';
	player?: string;
	result?: 'correct' | 'wrong';
	delta?: number;
}

export interface BoardSummary {
	name: string;
	rounds: { name: string; questions: number }[][];
	images: number;
}

export interface Preset extends BoardSummary {
	id: string;
}
