/** What the Pixel-Pasch API sends (paschroutes.py, paschgame.py). */

import type { KnockoutMatch } from '../types';

export type Box =
	| 'ones'
	| 'twos'
	| 'threes'
	| 'fours'
	| 'fives'
	| 'sixes'
	| 'three_kind'
	| 'four_kind'
	| 'full_house'
	| 'small_straight'
	| 'large_straight'
	| 'five_kind'
	| 'chance';

/** why a player is out of a game */
export type OutReason = 'left' | 'removed' | 'abandoned' | 'timeout';

export interface PlayerView {
	seat: number;
	name: string;
	guest: boolean;
	connected: boolean;
	out: OutReason | null;
	sheet: Partial<Record<Box, number>>;
	/** Pixel-Pasch bonuses (50 each) */
	bonuses: number;
	/** five of a kinds rolled and entered */
	fiveKinds: number;
	filled: number;
	place: number | null;
	upper: number;
	bonus: number;
	lower: number;
	fiveKindBonus: number;
	total: number;
}

/** the last thing that happened: an entry, a throw of the Stechen or a player who is out */
export interface LastEvent {
	seat: number;
	box?: Box;
	points?: number;
	bonus?: boolean;
	dice?: number[];
	tiebreak?: number;
	out?: OutReason;
}

export interface GameView {
	id: string;
	mode: 'casual' | 'tournament';
	/** coins each seat put in; the winner takes the pot (0: none) */
	stake: number;
	/** all stakes together, as booked (also for a custom pot) */
	pot?: number;
	status: 'active' | 'finished' | 'aborted';
	phase: 'play' | 'tiebreak';
	/** how it ended: complete, forfeit (one was left), aborted */
	reason: string | null;
	/** own seat (null: watching) */
	you: number | null;
	/** seat of the lobby's host (casual) */
	host: number | null;
	/** seat to move (null once it is over) */
	turn: number | null;
	/** sent back with every roll and entry, so a repeated one is refused */
	version: number;
	/** the turn of the player to move, 1 to 13 */
	round: number;
	/** 0: not rolled yet this turn */
	dice: number[];
	held: boolean[];
	rolls: number;
	rollsLeft: number;
	/** the boxes the dice may go into now, with their points (null before the first roll) */
	options: Partial<Record<Box, number>> | null;
	players: PlayerView[];
	/** ms left of the turn (tournament games) */
	turnLeft: number | null;
	/** ms until the disconnected player to move is out */
	grace: number | null;
	/** rounds of the Stechen: per seat the five dice, null until thrown */
	tiebreak: (number[] | null)[][] | null;
	last: LastEvent | null;
	tournament: string | null;
	slot: string | null;
	/** the lobby of the next round (casual) */
	rematch: string | null;
}

export interface LobbySeat {
	name: string;
	guest: boolean;
	connected: boolean;
	ready: boolean;
	host: boolean;
	/** what this seat puts into a custom pot (stake -1) */
	pledge?: number;
}

export interface LobbyView {
	type: 'lobby';
	id: string;
	/** own index in `players` (0: the host) */
	you: number;
	public: boolean;
	max: number;
	players: LobbySeat[];
	startable: boolean;
	/** coins per seat (0: none) and the choices of the host */
	stake: number;
	stakes: number[];
}

export interface LobbyInfo {
	id: string;
	status: 'open' | 'full' | 'started';
	host?: string;
	players?: string[];
	max?: number;
	stake?: number;
}

export interface PublicLobby {
	id: string;
	status: 'open' | 'full';
	host: string;
	count: number;
	max: number;
	stake: number;
}

export interface MatchGame {
	id: string;
	/** entrant ids in seat order */
	seats: number[];
	totals: number[];
	winner: number;
	reason: string;
	out: (OutReason | null)[];
	/** sums per round of a Stechen */
	tiebreak: (number | null)[][] | null;
}

export interface PaschMatch extends KnockoutMatch {
	games: MatchGame[];
	playing: { id: string; seats: number[] } | null;
}

export interface Bracket {
	seeds: number[];
	bye: number | null;
	matches: PaschMatch[];
}

export interface Entrant {
	id: number;
	name: string;
	seed: number | null;
	place: number | null;
	online: boolean;
}

export interface StandingRow {
	entrant: number;
	name: string;
	seed: number | null;
	played: number;
	wins: number;
	losses: number;
	/** tournament points: one per match won */
	points: number;
	/** all points of their games, kept apart from the tournament points */
	gamePoints: number;
	best: number | null;
	/** only once the bracket has decided it */
	place: number | null;
	/** still has a match to play */
	alive: boolean;
}

export interface TournamentView {
	type: 'tournament';
	id: string;
	name: string;
	host: string;
	status: 'lobby' | 'running' | 'finished';
	max: number;
	entrants: Entrant[];
	bracket: Bracket | null;
	standings: StandingRow[];
	you: { entrant: number | null; host: boolean; game: string | null } | null;
}

export interface RecentGame {
	id: string;
	mode: 'casual' | 'tournament';
	finishedMs: number;
	tournament: string | null;
	players: { name: string; total: number; place: number | null; out: OutReason | null; you: boolean }[];
}

export interface Stats {
	games: number;
	wins: number;
	forfeits: number;
	best: number | null;
	average: number | null;
	fiveKinds: number;
	medals: Partial<Record<'1' | '2' | '3', number>>;
}

export interface Overview {
	playing: number;
	lobbies: number;
	me:
		| (Stats & {
				name: string;
				recent: RecentGame[];
				active: { id: string; mode: 'casual' | 'tournament'; players: string[] }[];
				lobby: string | null;
				tournament: string | null;
		  })
		| null;
}

export interface BestRow {
	name: string;
	total: number;
	fiveKinds: number;
	finished_ms: number;
}
