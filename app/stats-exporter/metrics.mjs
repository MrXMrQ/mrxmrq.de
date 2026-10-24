// Metrics are defined by stat paths, written the way they appear in a player's stats file:
//
//   "mined/diamond_ore"           one stat (category/key)
//   "custom/*_one_cm"             wildcard: every matching key is summed
//   "!custom/fall_one_cm"         exclude matches from the sum
//   "mined/*"                     whole category
//   "advancements"                completed advancements (recipes excluded)
//   "advancements/nether/*"       completed advancements matching a pattern
//
// Without a namespace, categories default to "minecraft:" and keys match the name part in
// any namespace ("diamond_ore" matches "minecraft:diamond_ore"). Use "mod:key" to be exact.
// The summed value is divided by `divide` and rounded to `decimals`.

const TONES = ['grass', 'diamond', 'gold', 'redstone', 'lava', 'sky', 'amethyst', 'pink'];

/** Everything a player can eat (counted in "used" when eaten). */
const FOODS = [
	'apple', 'baked_potato', 'beef', 'beetroot', 'beetroot_soup', 'bread', 'carrot', 'chicken',
	'chorus_fruit', 'cod', 'cooked_beef', 'cooked_chicken', 'cooked_cod', 'cooked_mutton',
	'cooked_porkchop', 'cooked_rabbit', 'cooked_salmon', 'cookie', 'dried_kelp',
	'enchanted_golden_apple', 'glow_berries', 'golden_apple', 'golden_carrot', 'honey_bottle',
	'melon_slice', 'mushroom_stew', 'mutton', 'poisonous_potato', 'porkchop', 'potato',
	'pufferfish', 'pumpkin_pie', 'rabbit', 'rabbit_stew', 'rotten_flesh', 'salmon', 'spider_eye',
	'suspicious_stew', 'sweet_berries', 'tropical_fish'
];

/** @type {Record<string, object[]>} */
export const PRESETS = {
	vanilla: [
		{
			id: 'playtime',
			label: 'Spielzeit',
			paths: ['custom/play_time'],
			divide: 72000,
			decimals: 1,
			unit: 'h',
			tone: 'sky',
			board: { title: 'Dauerzocker', subtitle: 'Meiste Spielzeit' }
		},
		{
			id: 'diamonds',
			label: 'Diamanten',
			paths: ['mined/diamond_ore', 'mined/deepslate_diamond_ore'],
			tone: 'diamond',
			board: { title: 'Diamantenbank', subtitle: 'Meiste Diamanterze abgebaut' }
		},
		{
			id: 'deaths',
			label: 'Tode',
			paths: ['custom/deaths'],
			tone: 'ender',
			board: { title: 'Friedhof', subtitle: 'Meiste Tode' }
		},
		{
			id: 'blocks',
			label: 'Blöcke abgebaut',
			paths: ['mined/*'],
			tone: 'gold',
			board: { title: 'Abrissbirne', subtitle: 'Meiste Blöcke abgebaut' }
		},
		{
			id: 'mobkills',
			label: 'Mob-Kills',
			paths: ['custom/mob_kills'],
			tone: 'grass',
			board: { title: 'Monsterjäger', subtitle: 'Meiste Mobs erledigt' }
		},
		{
			id: 'distance',
			label: 'Strecke',
			paths: ['custom/*_one_cm', '!custom/fall_one_cm'],
			divide: 100000,
			decimals: 1,
			unit: 'km',
			tone: 'pink',
			board: { title: 'Weltenbummler', subtitle: 'Weiteste Strecke' }
		},
		{
			id: 'totems',
			label: 'Totems verbraucht',
			paths: ['used/totem_of_undying'],
			tone: 'lava',
			board: { title: 'Unsterblich', subtitle: 'Meiste Totems verbraucht' }
		},
		{
			id: 'damage',
			label: 'Schaden ausgeteilt',
			paths: ['custom/damage_dealt'],
			divide: 20,
			unit: '♥',
			tone: 'redstone',
			board: { title: 'Kampfmaschine', subtitle: 'Meisten Schaden ausgeteilt' }
		},
		{
			id: 'food',
			label: 'Mahlzeiten',
			paths: [...FOODS.map((f) => `used/${f}`), 'custom/eat_cake_slice'],
			tone: 'amethyst',
			board: { title: 'Vielfraß', subtitle: 'Meiste Mahlzeiten verdrückt' }
		},
		{
			id: 'playerkills',
			label: 'PvP-Kills',
			paths: ['custom/player_kills'],
			tone: 'redstone',
			board: { title: 'Kopfgeldjäger', subtitle: 'Meiste Spieler besiegt' }
		},
		{
			id: 'jumps',
			label: 'Sprünge',
			paths: ['custom/jump'],
			tone: 'diamond',
			board: { title: 'Flummi', subtitle: 'Meiste Sprünge' }
		},
		{
			id: 'advancements',
			label: 'Fortschritte',
			paths: ['advancements'],
			tone: 'gold',
			board: { title: 'Streber', subtitle: 'Meiste Fortschritte' }
		}
	]
};

const withNs = (id) => (id.includes(':') ? id : `minecraft:${id}`);
const nameOf = (id) => id.slice(id.indexOf(':') + 1);
const slugify = (s) =>
	s
		.toLowerCase()
		.normalize('NFKD')
		.replace(/[^a-z0-9]+/g, '-')
		.replace(/^-|-$/g, '');

/** Glob pattern → predicate on a namespaced id. */
function matcher(pattern) {
	const re = new RegExp(
		`^${pattern.split('*').map((p) => p.replace(/[.+?^${}()|[\]\\]/g, '\\$&')).join('.*')}$`
	);
	return pattern.includes(':') ? (id) => re.test(id) : (id) => re.test(nameOf(id));
}

/** Parses a path string into { exclude, kind, category?, test }. */
export function parsePath(path) {
	const exclude = path.startsWith('!');
	const raw = exclude ? path.slice(1).trim() : path.trim();
	if (raw === 'advancements' || raw.startsWith('advancements/')) {
		return { exclude, kind: 'advancements', test: matcher(raw.slice('advancements/'.length) || '*') };
	}
	const slash = raw.indexOf('/');
	if (slash < 1) throw new Error(`invalid stat path "${path}" (expected category/key)`);
	return {
		exclude,
		kind: 'stat',
		category: withNs(raw.slice(0, slash)),
		test: matcher(raw.slice(slash + 1) || '*')
	};
}

/** Normalizes a metric from a preset or a project's `track` list. */
function normalize(def, index) {
	const paths = [def.paths ?? def.path ?? []].flat();
	if (!def.label || !paths.length) throw new Error(`metric needs "label" and "paths": ${JSON.stringify(def)}`);
	const board =
		typeof def.board === 'string'
			? { title: def.board, subtitle: def.subtitle ?? def.label }
			: def.board;
	return {
		...def,
		id: def.id ?? slugify(def.label),
		unit: def.unit ?? '',
		tone: def.tone ?? TONES[index % TONES.length],
		board,
		paths,
		parsed: paths.map(parsePath)
	};
}

/** Preset metrics plus the project's `track` entries (same id replaces the preset one). */
export function resolveMetrics(project) {
	const preset = project.preset === 'none' ? [] : (PRESETS[project.preset ?? 'vanilla'] ?? []);
	const byId = new Map();
	[...preset, ...(project.track ?? [])].forEach((def, i) => {
		const metric = normalize(def, i);
		byId.set(metric.id, metric);
	});
	return [...byId.values()];
}

/** Leaderboards shown when a project does not list `boards` itself. */
export const DEFAULT_BOARDS = {
	vanilla: ['playtime', 'diamonds', 'deaths', 'blocks', 'mobkills', 'distance', 'totems', 'damage', 'food']
};

/** Leaderboards: `boards` (or the preset defaults) plus every tracked metric with a board. */
export function resolveBoards(project, metrics) {
	const ids = [...(project.boards ?? DEFAULT_BOARDS[project.preset ?? 'vanilla'] ?? [])];
	for (const def of project.track ?? []) {
		const id = def.id ?? slugify(def.label);
		if (def.board && !ids.includes(id)) ids.push(id);
	}
	return ids.filter((id) => metrics.some((m) => m.id === id));
}

function sumPaths(parsed, stats, doneAdvancements) {
	let total = 0;
	for (const p of parsed) {
		let value = 0;
		if (p.kind === 'advancements') {
			value = doneAdvancements.filter(p.test).length;
		} else {
			for (const [key, v] of Object.entries(stats[p.category] ?? {})) if (p.test(key)) value += v;
		}
		total += p.exclude ? -value : value;
	}
	return total;
}

/** Computes a metric value for one player, already divided and rounded. */
export function computeMetric(metric, stats, doneAdvancements) {
	const raw = sumPaths(metric.parsed, stats, doneAdvancements);
	const factor = 10 ** (metric.decimals ?? 0);
	return Math.round((raw / (metric.divide ?? 1)) * factor) / factor;
}

/** Metric definition as exposed to the frontend. */
export function publicMetric({ id, label, unit, decimals, tone, board }) {
	return { id, label, unit, decimals, tone, board };
}
