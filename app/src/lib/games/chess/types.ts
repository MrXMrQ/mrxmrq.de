/** What the chess API sends (chessroutes.py, chessgame.py). */

import type { KnockoutMatch } from '../types';

export type Color = 'white' | 'black';
export type Mode = 'casual' | 'ranked' | 'tournament';

export interface SideView {
	name: string;
	guest: boolean;
	rating: number | null;
	/** rating change after a rated game */
	delta: number | null;
	connected: boolean;
	/** ms left (null: no clock) */
	clock: number | null;
}

export interface PositionView {
	fen: string;
	ply: number;
	turn: Color;
	san: string[];
	uci: string[];
	check: boolean;
	/** legal moves in UCI, only for the side to move */
	legal: string[];
}

export interface GameView {
	id: string;
	mode: Mode;
	/** coins each seat put in; the winner takes the pot (0: none) */
	stake: number;
	/** all stakes together, as booked (also for a custom pot) */
	pot?: number;
	rated: boolean;
	status: 'active' | 'finished' | 'aborted';
	result: '1-0' | '0-1' | '1/2-1/2' | null;
	reason: string | null;
	/** null: watching */
	you: Color | null;
	white: SideView;
	black: SideView;
	timeControl: { base: Record<Color, number>; inc: number } | null;
	/** whose clock runs right now */
	running: Color | null;
	/** ms left for the first move of the side to move */
	firstMove: number | null;
	position: PositionView;
	drawOffer: Color | null;
	canOffer: boolean;
	canAbort: boolean;
	/** ms until the disconnected opponent loses */
	opponentGrace: number | null;
	rematch: { white: boolean; black: boolean; game: string | null } | null;
	tournament: string | null;
	armageddon: boolean;
}

export interface LobbySeat {
	name: string;
	guest: boolean;
	rating: number | null;
	connected: boolean;
}

export interface LobbyView {
	type: 'lobby';
	id: string;
	you: 'host' | 'guest';
	host: LobbySeat;
	guest: LobbySeat | null;
	time: string;
	/** the host's colour */
	color: 'random' | Color;
	ready: boolean;
	/** coins per side (0: none, -1: a custom pot) and the choices of the host */
	stake: number;
	stakes: number[];
	/** a custom pot: what each side puts in */
	pledges?: { host: number; guest: number };
}

export interface LobbyInfo {
	id: string;
	status: 'open' | 'full' | 'started';
	host?: string;
	time?: string;
	color?: 'random' | Color;
	stake?: number;
}

export interface BracketGame {
	id: string;
	white: number;
	black: number;
	result?: string;
	armageddon: boolean;
}

export interface BracketMatch extends KnockoutMatch {
	id: 'sf1' | 'sf2' | 'sf' | 'final' | 'third';
	label: string;
	a: number | null;
	b: number | null;
	games: BracketGame[];
	playing: BracketGame | null;
	winner: number | null;
	loser: number | null;
}

export interface Bracket {
	seeds: number[];
	bye: number | null;
	matches: BracketMatch[];
}

export interface Entrant {
	id: number;
	name: string;
	rating: number;
	seed: number | null;
	place: number | null;
	online: boolean;
}

export interface TournamentView {
	type: 'tournament';
	id: string;
	name: string;
	host: string;
	status: 'lobby' | 'running' | 'finished';
	time: string;
	rated: boolean;
	seeding: 'rating' | 'random';
	max: number;
	entrants: Entrant[];
	bracket: Bracket | null;
	you: { entrant: number | null; host: boolean; game: string | null } | null;
}

export interface RecentGame {
	id: string;
	mode: Mode;
	rated: boolean;
	color: Color;
	opponent: string;
	opponentRating: number | null;
	outcome: 'win' | 'draw' | 'loss';
	reason: string;
	/** rating before the game (rated games) */
	rating: number | null;
	delta: number | null;
	moves: number;
	armageddon: boolean;
	finishedMs: number;
}

export interface Profile {
	name: string;
	own: boolean;
	rating: number;
	peak: number;
	games: number;
	wins: number;
	losses: number;
	draws: number;
	winRate: number | null;
	provisional: boolean;
	played: Partial<Record<Mode, number>>;
	medals: Partial<Record<'1' | '2' | '3', number>>;
	recent: RecentGame[];
}

export interface Overview {
	timeControls: string[];
	ranked: string;
	tournamentTimes: string[];
	searching: number;
	playing: number;
	me: (Profile & { active: { id: string; mode: Mode; opponent: string }[]; lobby: string | null; tournament: string | null }) | null;
}

export interface RatingRow {
	name: string;
	rating: number;
	peak: number;
	games: number;
	wins: number;
	losses: number;
	draws: number;
}
