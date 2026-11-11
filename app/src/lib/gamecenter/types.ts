/** Shapes of the Gamecenter API (/api/gc/, see docs/gamecenter.md). */

export type Rarity = 'common' | 'rare' | 'epic' | 'legendary';

/** A line of a reward: what it is for and how many coins (negative: the daily limit). */
export interface RewardLine {
	id: string;
	coins: number;
}

export interface RunReward {
	coins: number;
	lines: RewardLine[];
	balance?: number;
}

export interface Quest {
	id: string;
	group: string;
	icon: string;
	goal: number;
	coins: number;
	/** [German, English] */
	name: [string, string];
	desc: [string, string];
	rarity?: Rarity;
	after?: string;
	/** with an account */
	progress?: number;
	doneAt?: number | null;
	locked?: boolean;
	daily?: boolean;
}

export interface Level {
	level: number;
	from: number;
	to: number;
	progress: number;
}

export interface Note {
	id: number;
	kind: 'quest' | 'reward' | 'welcome';
	data: Record<string, any>;
	at: number;
	seen: boolean;
}

export interface Me {
	balance: number;
	earned: number;
	level: Level;
	unseen: number;
	notifications: Note[];
	serverNow: number;
}

export interface Span {
	min: number;
	max: number;
}

export interface ModeReward extends Span {
	levels?: Record<string, Span>;
	speed?: boolean;
	clean?: boolean;
	tries?: boolean;
	loss?: number;
	limit?: number | null;
	per?: number;
	best?: number;
	play?: number;
	win?: number;
	draw?: number;
	modes?: Record<string, number>;
	tournament?: Record<string, number>;
}

export interface SlotTable {
	bets: number[];
	symbols: string[];
	three: { symbol: string; pays: number; chance: number }[];
	pair: { symbol: string; pays: number }[];
	diamondFirst: number;
	rtp: number;
	hitRate: number;
	gapMs: number;
}

export interface Catalog {
	rewards: { games: Record<string, Record<string, ModeReward>>; lateRate: number; fullPerDay: number };
	permanent: Quest[];
	daily: Quest[][];
	dailyBonus: Quest;
	rarities: Record<Rarity, number>;
	slots: SlotTable;
}

export interface QuestBoard {
	day: string;
	nextAt: number;
	daily: Quest[];
	bonus: Quest;
	permanent: Quest[];
	rarities: Record<Rarity, number>;
}

export interface Spin {
	id: number;
	bet: number;
	payout: number;
	reels: string[];
	line: string | null;
	at: number;
}

export interface Transaction {
	id: number;
	amount: number;
	balance: number;
	kind: string;
	ref: string | null;
	detail: Record<string, any>;
	at: number;
}

export interface PlayerRow {
	name: string;
	since: string;
	earned: number;
	level: number;
	badges: number;
	quests: number;
	showcase: string[];
}

export interface Profile {
	name: string;
	since: string;
	me: boolean;
	balance?: number;
	earned: number;
	level: Level;
	badges: number;
	questsDone: number;
	dailyDone: number;
	matches: { played: number; won: number; rivals: number };
	active: { best: number; current: number };
	streakBest: number;
	gamesPlayed: number;
	stats: Record<string, Record<string, number | null>>;
	permanent: Quest[];
}
