/** What the server sends (slfgame.Game.view, slfroutes._lobby_view). */

export type StopRule = 'stop' | 'all' | 'timer';
export type Phase = 'roll' | 'play' | 'voting' | 'results' | 'end';
export type Rule = 'ok' | 'empty' | 'letter';
export type Status = 'empty' | 'letter' | 'rejected' | 'unique' | 'duplicate';
export type Out = 'gone' | 'left' | 'removed';

export interface Settings {
	categories: string[];
	template: string | null;
	rounds: number;
	roundSeconds: number;
	voteSeconds: number;
	approval: number;
	stopRule: StopRule;
	letters: string;
	repeatLetters: boolean;
}

export interface Template {
	id: string;
	name: string;
	nameEn: string;
	categories: string[];
	categoriesEn: string[];
}

export interface LobbyPlayer {
	name: string;
	guest: boolean;
	connected: boolean;
	ready: boolean;
	host: boolean;
}

export interface LobbyView {
	id: string;
	you: number;
	public: boolean;
	max: number;
	min: number;
	players: LobbyPlayer[];
	settings: Settings;
	required: number;
	startable: boolean;
}

export interface LobbyInfo {
	id: string;
	status: 'open' | 'full' | 'started';
	host?: string;
	players?: string[];
	max?: number;
	categories?: string[];
}

export interface PublicLobby {
	id: string;
	status: 'open' | 'full';
	host: string;
	count: number;
	max: number;
	categories: number;
}

export interface Overview {
	playing: number;
	lobbies: number;
	me: { room: { id: string; started: boolean } | null } | null;
}

export interface PlayerView {
	seat: number;
	name: string;
	guest: boolean;
	connected: boolean;
	out: Out | null;
	score: number;
	submitted: boolean;
	done: boolean;
	ready: boolean;
}

export interface BallotRow {
	seat: number;
	cat: number;
	text: string;
	rule: Rule;
	/** the own vote; the others stay hidden until the voting ends */
	vote: boolean | null;
}

export interface Ballot {
	answers: BallotRow[];
	voter: boolean;
	total: number;
	cast: number;
	done: boolean;
}

export interface ResultRow {
	seat: number;
	cat: number;
	text: string;
	status: Status;
	yes: number;
	no: number;
	missing: number;
	points: number;
}

export interface RoundSummary {
	round: number;
	letter: string;
	required: number;
	voters: number;
	answers: ResultRow[];
	points: { seat: number; points: number }[];
}

export interface FinalRow {
	seat: number;
	name: string;
	score: number;
	rounds: number[];
	place: number | null;
	tied: boolean;
	out: Out | null;
}

export interface GameView {
	id: string;
	you: number;
	host: number;
	phase: Phase;
	round: number;
	rounds: number;
	played: number;
	letter: string;
	letters: string[];
	categories: string[];
	settings: Settings;
	left: number | null;
	stoppedBy: number | null;
	voters: number;
	required: number;
	players: PlayerView[];
	reason: 'rounds' | 'alone' | null;
	results: FinalRow[] | null;
	mine?: { answers: string[]; submitted: boolean };
	ballot?: Ballot;
	last?: RoundSummary;
}
