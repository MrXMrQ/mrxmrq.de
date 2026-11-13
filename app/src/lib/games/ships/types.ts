/** What the Pixel-Ships API sends (shipsroutes.py, shipsgame.py). */

import type { AbilityId, CharacterId, Mode, Placed, ShipId } from './rules';

/** why a player is out of a game */
export type OutReason = 'left' | 'abandoned' | 'timeout';

export interface FleetEntry {
	id: ShipId;
	size: number;
	sunk: boolean;
}

export interface PlayerView {
	seat: number;
	name: string;
	guest: boolean;
	connected: boolean;
	out: OutReason | null;
	place: number | null;
	/** the commander (mode tactics, public from the start) */
	character: CharacterId | null;
	energy: number | null;
	/** cells shot at, hits among them, abilities used */
	shots: number;
	hits: number;
	abilities: number;
	/** which ships are sunk is public, never where they lie */
	fleet: FleetEntry[];
}

/** one thing that happened: a shot, an ability, or a player who is out */
export interface LogEvent {
	seat: number;
	kind: 'shot' | 'ability' | 'out';
	turn: number;
	ability?: AbilityId;
	/** the cells the action covered */
	cells?: number[];
	hits?: number[];
	sunk?: ShipId[];
	/** ship segments a scan found */
	found?: number[];
	chart?: Chart;
	/** energy this action earned (mode tactics: +1, 0 at the maximum) */
	energy?: number;
	/** it hit: the same player acts again */
	again?: boolean;
	out?: OutReason;
}

export interface Chart {
	rows: number[];
	cols: number[];
}

export interface OwnSea {
	ships: { id: ShipId; cells: number[]; sunk: boolean }[];
	/** the opponent's shots */
	hits: number[];
	misses: number[];
	/** cells the opponent's scans looked at */
	scanned: number[];
	charted: boolean;
}

export interface TargetSea {
	hits: number[];
	misses: number[];
	sunk: { id: ShipId; cells: number[] }[];
	/** what the own scans showed (cells shot since are only in hits and misses) */
	seenShips: number[];
	seenWater: number[];
	chart: Chart | null;
	/** the opponent's whole fleet, once the game is over */
	ships: { id: ShipId; cells: number[]; sunk: boolean }[] | null;
}

export interface GameView {
	id: string;
	mode: Mode;
	/** coins each seat put in; the winner takes the pot (0: none) */
	stake: number;
	/** all stakes together, as booked (also for a custom pot) */
	pot?: number;
	status: 'active' | 'finished' | 'aborted';
	/** how it ended: complete, forfeit, aborted */
	reason: string | null;
	you: number;
	host: number;
	/** seat to move (null once it is over) */
	turn: number | null;
	/** sent back with every action, so a repeated one is refused */
	version: number;
	turns: number;
	players: PlayerView[];
	own: OwnSea;
	sea: TargetSea;
	/** own abilities used: id -> how often */
	used: Partial<Record<AbilityId, number>>;
	/** ms until the disconnected player to move is out */
	/** ms left of the running action */
	turnLeft: number | null;
	grace: number | null;
	log: LogEvent[];
	/** the lobby of the next round */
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
	mode: Mode;
	max: number;
	players: LobbySeat[];
	/** the own fleet and commander as last sent */
	setup: { fleet: Placed[]; character: CharacterId | null } | null;
	startable: boolean;
	/** coins per seat (0: none) and the choices of the host */
	stake: number;
	stakes: number[];
}

export interface LobbyInfo {
	id: string;
	status: 'open' | 'full' | 'started';
	host?: string;
	mode?: Mode;
	stake?: number;
}

export interface PublicLobby {
	id: string;
	status: 'open' | 'full';
	host: string;
	mode: Mode;
	stake: number;
}

export interface RecentGame {
	id: string;
	mode: Mode;
	reason: string;
	finishedMs: number;
	won: boolean;
	character: CharacterId | null;
	opponent: string;
	opponentCharacter: CharacterId | null;
	shots: number;
	hits: number;
	sunk: number;
}

export interface Stats {
	games: number;
	wins: number;
	losses: number;
	forfeits: number;
	shots: number;
	hits: number;
	misses: number;
	accuracy: number | null;
	sunk: number;
	abilities: number;
	modes: Record<Mode, { games: number; wins: number }>;
	characters: Record<CharacterId, { games: number; wins: number }>;
}

export interface Overview {
	playing: number;
	lobbies: number;
	me:
		| (Stats & {
				name: string;
				recent: RecentGame[];
				active: { id: string; mode: Mode; opponent: string }[];
				lobby: string | null;
		  })
		| null;
}

export interface BoardRow {
	name: string;
	games: number;
	wins: number;
	shots: number;
	hits: number;
	sunk: number;
}
