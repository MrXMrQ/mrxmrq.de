/** Category on the project page, from `groups` in projects.json. */
export interface ProjectGroup {
	id: string;
	name: string;
	description?: string;
	/** colour of the grass layer in the section separator */
	tone?: string;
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

export interface PlayerSummary {
	uuid: string;
	name: string;
	lastSeen: string;
	values: Record<string, number>;
}

export interface Summary {
	slug: string;
	name: string;
	updatedAt: string;
	server: ServerStatus;
	totals: Record<string, number>;
	metrics: MetricDef[];
	boards: string[];
	highlights: string[];
	players: PlayerSummary[];
}

export interface Advancement {
	id: string;
	done: boolean;
	date: string | null;
}

export interface PlayerDetail extends PlayerSummary {
	stats: Record<string, Record<string, number>>;
	advancements: Advancement[];
}

/** One row of a StatList (e.g. a mined block and how often). */
export interface StatRow {
	key: string;
	label: string;
	value: number;
	display: string;
}
