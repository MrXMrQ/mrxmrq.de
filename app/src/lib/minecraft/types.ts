/** Category on the project page, from `groups` in projects.json. */
export interface ProjectGroup {
	id: string;
	name: string;
	description?: string;
	/** English texts (`localized` in registry.ts) */
	en?: EnglishTexts;
	/** colour of the grass layer in the section separator */
	tone?: string;
}

/** the English version of a project's or group's texts in projects.json; missing ones stay German */
export interface EnglishTexts {
	description?: string;
	downloadNote?: string;
}

/** Entry of `projects` in projects.json (build-time registry). */
export interface ProjectConfig {
	slug: string;
	name: string;
	short: string;
	description: string;
	tone: string;
	world: string;
	/** id of a ProjectGroup */
	group?: string;
	server?: { host: string; port?: number; hostPort?: number };
	preset?: string;
	highlights?: string[];
	boards?: string[];
	/** Extra metrics defined by stat paths, see stats-exporter/metrics.mjs */
	track?: { id?: string; label: string; paths: string | string[]; board?: unknown }[];
	/** Offer the world as zip download (built by the exporter) */
	download?: boolean;
	/** Hint shown next to the download, e.g. required mods */
	downloadNote?: string;
	/** English texts (`localized` in registry.ts) */
	en?: EnglishTexts;
	/** Frozen: stats are kept, the world is no longer read and the server not pinged. */
	archived?: boolean;
	active?: boolean;
}

/** Entry of /data/projects.json (runtime status written by the exporter). */
export interface ProjectStatus {
	slug: string;
	name: string;
	short: string;
	description: string;
	tone: string;
	archived?: boolean;
	ok: boolean;
	updatedAt: string | null;
	players?: number;
	server?: { reachable: boolean; online: number; max: number };
	download?: WorldDownload | null;
}

/** World zip; `pending` while the exporter has not built it yet (no file/size then). */
export type WorldDownload =
	| { pending?: false; file: string; size: number; updatedAt: string; note: string | null }
	| { pending: true; note: string | null };

export interface MetricDef {
	id: string;
	label: string;
	unit: string;
	decimals?: number;
	tone: string;
	board?: { title: string; subtitle: string };
}

export interface OnlinePlayer {
	name: string;
	uuid: string;
}

export interface ServerStatus {
	reachable: boolean;
	online: OnlinePlayer[];
	count: number;
	max: number;
}

/** Fixed extra stat ("Noch mehr Zahlen"); values are raw (ticks, cm, tenths of a point). */
export interface ExtraDef {
	id: string;
	label: string;
	kind: 'count' | 'distance' | 'time' | 'damage';
	tone: string;
}

/** One entry of a favourite list, e.g. the most mined block. */
export interface Favourite {
	key: string;
	name: string;
	count: number;
}

export type FavouriteList = 'mined' | 'placed' | 'killed' | 'animals' | 'crafted' | 'killedBy';

/** Play times from the server logs. */
export interface PlayTimes {
	/** minutes played per local hour of day (0–23) */
	hours: number[];
	sessions: number;
	/** longest session in minutes */
	longest: number;
}

export interface PlayerSummary {
	uuid: string;
	name: string;
	/** first join (from logs or the first advancement criterion) */
	firstSeen?: string | null;
	lastSeen: string;
	/** last "joined the game" in the logs */
	lastJoin?: string | null;
	values: Record<string, number>;
	extra?: Record<string, number>;
	fav?: Partial<Record<FavouriteList, Favourite | null>>;
	play?: PlayTimes | null;
}

export interface Summary {
	slug: string;
	name: string;
	updatedAt: string;
	server: ServerStatus;
	totals: Record<string, number>;
	metrics: MetricDef[];
	extras?: ExtraDef[];
	boards: string[];
	highlights: string[];
	players: PlayerSummary[];
}

export interface Advancement {
	id: string;
	done: boolean;
	date: string | null;
	/** German title of vanilla advancements */
	title?: string;
	description?: string;
	frame?: AdvancementFrame;
}

export type AdvancementFrame = 'task' | 'goal' | 'challenge';

export interface PlayerRef {
	uuid: string;
	name: string;
}

export type FeedEvent =
	| ({ type: 'advancement'; at: string; id: string; title: string; frame: AdvancementFrame; first?: boolean } & PlayerRef)
	| ({ type: 'death'; at: string; killer: PlayerRef | null; message: string } & PlayerRef)
	| ({ type: 'join'; at: string } & PlayerRef);

export interface EventFeed {
	updatedAt: string;
	events: FeedEvent[];
}

export interface PlayerDetail extends PlayerSummary {
	stats: Record<string, Record<string, number>>;
	/** German names per stat category and key */
	names?: Record<string, Record<string, string>>;
	advancements: Advancement[];
	favourites?: Record<FavouriteList, Favourite[]>;
	events?: FeedEvent[];
}

/** One stat in a StatList section (e.g. a mined block and how often). */
export interface StatRow {
	key: string;
	label: string;
	value: number;
	display: string;
}
