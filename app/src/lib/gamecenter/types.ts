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

/** Today's Daily Coins (gamify.daily_view) */
export interface DailyCoins {
	claimed: boolean;
	/** days in a row with today's claim (0: none going) */
	streak: number;
	/** what today pays (or paid) */
	amount: number;
	/** what tomorrow pays if claimed */
	next: number;
	max: number;
	nextAt: number;
}

export interface Me {
	balance: number;
	earned: number;
	level: Level;
	unseen: number;
	notifications: Note[];
	daily: DailyCoins;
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
	/** Wordle: coins per guess left over (0 for other games) */
	tries?: number;
	loss?: number;
	limit?: number | null;
	/** Snake: `coins` coins per `per` points */
	per?: number;
	coins?: number;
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

/** The Giga-Slots' rules (giga.py `table()`); pays in times the bet per line length from `lengths` */
export interface GigaTable {
	bets: number[];
	cols: number;
	rows: number;
	symbols: string[];
	minRun: number;
	lengths: number[];
	pays: Record<string, number[]>;
	patterns: Record<'cross' | 'star' | 'fullline', number>;
	orbs: number[];
	freeSpins: Record<string, number>;
	retrigger: [number, number];
	cap: number;
	gambleMax: number;
	gapMs: number;
	rtp: number;
	hitRate: number;
	partRate: number;
	freeChance: number;
	bigChance: number;
	gigaChance: number;
}

export interface GigaSpin {
	id: number;
	bet: number;
	/** what the spin paid */
	win: number;
	/** what is left after double or nothing */
	payout: number;
	times: number;
	label: 'part' | 'win' | 'big' | 'mega' | 'giga' | null;
	/** line and block: from the first version (clusters) */
	pattern: 'cross' | 'star' | 'fullline' | 'line' | 'block' | null;
	free: number;
	gamble: number;
	/** double or nothing still allowed */
	open: boolean;
	at: number;
}

export interface GigaWin {
	symbol: string;
	cells: number[];
	size: number;
	/** cells in order along the line */
	patterns: { id: 'cross' | 'star' | 'fullline'; cells: number[] }[];
	times: number;
	coins: number;
}

export interface GigaRound {
	grid: string[];
	steps: { grid: string[]; coins: number; wins: GigaWin[] }[];
	orbs: { cell: number; value: number }[];
	crowns: number;
	multi: number;
	/** coins before the orbs, and with them */
	base: number;
	coins: number;
	/** free spins this round added (a free spin with three crowns) */
	more: number;
}

export interface GigaAnswer {
	spin: GigaSpin;
	base: GigaRound;
	free: { count: number; extra: number; multi: number; coins: number; rounds: GigaRound[] } | null;
	capped: boolean;
	balance: number;
}

/** Blackjack (blackjack.py): the table's limits */
export interface BjTable {
	chips: number[];
	min: number;
	max: number;
	step: number;
	decks: number;
	maxHands: number;
	/** the house edge per hand with basic strategy (0.0043) */
	edge: number;
}

/** A card: rank (A 2–9 T J Q K) and suit (S H D C), e.g. "TH"; null is the dealer's hidden card */
export type BjCard = string | null;
export type BjAction = 'hit' | 'stand' | 'double' | 'split' | 'insure' | 'no-insure';
export type BjResult = 'blackjack' | 'win' | 'push' | 'lose' | 'bust';

export interface BjPlayerHand {
	cards: string[];
	bet: number;
	doubled: boolean;
	split: boolean;
	total: number;
	soft: boolean;
	done: boolean;
	/** once the hand is over */
	result?: BjResult;
	payout?: number;
}

/** The open (or just finished) hand as the server shows it */
export interface BjHand {
	id: number;
	bet: number;
	staked: number;
	payout: number | null;
	label: 'blackjack' | 'win' | 'push' | 'lose' | null;
	phase: 'insurance' | 'player' | 'done';
	dealer: BjCard[];
	dealerTotal: number;
	dealerSoft: boolean;
	hands: BjPlayerHand[];
	active: number;
	insurance: number | null;
	insurancePay?: number;
	dealerBlackjack?: boolean;
	actions: BjAction[];
}

/** A finished hand in the list */
export interface BjRow {
	id: number;
	bet: number;
	staked: number;
	payout: number;
	label: 'blackjack' | 'win' | 'push' | 'lose';
	dealer: number;
	hands: number[];
	at: number;
}

export interface BjAnswer {
	hand: BjHand;
	balance: number;
	quests: Quest[];
}

export interface Catalog {
	rewards: { games: Record<string, Record<string, ModeReward>>; lateRate: number; fullPerDay: number };
	permanent: Quest[];
	daily: Quest[][];
	dailyBonus: Quest;
	rarities: Record<Rarity, number>;
	slots: SlotTable;
	giga: GigaTable;
	blackjack: BjTable;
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

/** Pixellette (roulette.py `table()`) */
export interface RlRules {
	chips: number[];
	step: number;
	max: number;
	/** the pockets clockwise from zero */
	wheel: number[];
	red: number[];
	edge: number;
}

export interface RlLast {
	round: number;
	staked: number;
	payout: number;
	/** what came back per winning spot */
	wins: Record<string, number>;
	skipped?: boolean;
}

export interface RlSeat {
	name: string;
	host: boolean;
	connected: boolean;
	ready: boolean;
	bets: Record<string, number>;
	total: number;
	rounds: number;
	net: number;
	best: number;
	last: RlLast | null;
}

/** a table as one seat sees it (rouletteroutes `_view`) */
export interface RlState {
	type: 'state';
	id: string;
	you: number;
	host: boolean;
	public: boolean;
	round: number;
	phase: 'betting' | 'spin';
	/** ms until the countdown runs out (betting with others) or the next round starts (spin) */
	left: number | null;
	spinMs: number;
	number: number | null;
	history: number[];
	max: number;
	balance: number;
	lastBets: Record<string, number>;
	seats: RlSeat[];
}

export interface RlPublicTable {
	id: string;
	host: string;
	count: number;
	max: number;
	status: 'open' | 'full';
	history: number[];
}

export interface RlMe {
	tables: number;
	me: { table: string | null; rounds: number; net: number; best: number; straight: number } | null;
}
