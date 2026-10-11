// Declarative metric definitions.
//
// A metric sums one or more sources from a player's stats file:
//   { stat: 'custom', key: 'deaths' }                  single key
//   { stat: 'mined', keys: ['diamond_ore', ...] }       several keys
//   { stat: 'mined' }                                    whole category
//   { stat: 'custom', suffix: '_one_cm', exclude: [] }   all keys ending in suffix
//   { advancements: true }                               completed advancements
// Names without a namespace get "minecraft:" prepended. The raw sum is divided by
// `divisor` (default 1). Projects pick a preset and may add or override metrics by id
// via the `metrics` array in projects.json.

/** @type {Record<string, object[]>} */
export const PRESETS = {
	vanilla: [
		{
			id: 'playtime',
			label: 'Spielzeit',
			unit: 'h',
			divisor: 72000,
			decimals: 1,
			tone: 'gold',
			board: { title: 'Dauerzocker', subtitle: 'Meiste Spielzeit' },
			sources: [{ stat: 'custom', key: 'play_time' }]
		},
		{
			id: 'diamonds',
			label: 'Diamanten',
			unit: '',
			tone: 'diamond',
			board: { title: 'Diamantenbank', subtitle: 'Meiste Diamanterze abgebaut' },
			sources: [{ stat: 'mined', keys: ['diamond_ore', 'deepslate_diamond_ore'] }]
		},
		{
			id: 'deaths',
			label: 'Tode',
			unit: '',
			tone: 'redstone',
			board: { title: 'Friedhof', subtitle: 'Meiste Tode' },
			sources: [{ stat: 'custom', key: 'deaths' }]
		},
		{
			id: 'blocks',
			label: 'Blöcke abgebaut',
			unit: '',
			tone: 'lava',
			board: { title: 'Abrissbirne', subtitle: 'Meiste Blöcke abgebaut' },
			sources: [{ stat: 'mined' }]
		},
		{
			id: 'mobkills',
			label: 'Mob-Kills',
			unit: '',
			tone: 'amethyst',
			board: { title: 'Monsterjäger', subtitle: 'Meiste Mobs erledigt' },
			sources: [{ stat: 'custom', key: 'mob_kills' }]
		},
		{
			id: 'distance',
			label: 'Strecke',
			unit: 'km',
			divisor: 100000,
			decimals: 1,
			tone: 'sky',
			board: { title: 'Weltenbummler', subtitle: 'Weiteste Strecke' },
			sources: [{ stat: 'custom', suffix: '_one_cm', exclude: ['fall_one_cm'] }]
		},
		{
			id: 'playerkills',
			label: 'PvP-Kills',
			unit: '',
			tone: 'redstone',
			board: { title: 'Kopfgeldjäger', subtitle: 'Meiste Spieler besiegt' },
			sources: [{ stat: 'custom', key: 'player_kills' }]
		},
		{
			id: 'jumps',
			label: 'Sprünge',
			unit: '',
			tone: 'grass',
			board: { title: 'Flummi', subtitle: 'Meiste Sprünge' },
			sources: [{ stat: 'custom', key: 'jump' }]
		},
		{
			id: 'damage',
			label: 'Schaden verteilt',
			unit: '♥',
			divisor: 20,
			decimals: 0,
			tone: 'pink',
			board: { title: 'Schläger', subtitle: 'Meisten Schaden verteilt' },
			sources: [{ stat: 'custom', key: 'damage_dealt' }]
		},
		{
			id: 'advancements',
			label: 'Fortschritte',
			unit: '',
			tone: 'gold',
			board: { title: 'Streber', subtitle: 'Meiste Fortschritte' },
			sources: [{ advancements: true }]
		}
	]
};

const ns = (id) => (id.includes(':') ? id : `minecraft:${id}`);

/** Preset metrics merged with project-specific ones (same id overrides). */
export function resolveMetrics(project) {
	const base = PRESETS[project.preset ?? 'vanilla'] ?? [];
	const byId = new Map(base.map((m) => [m.id, m]));
	for (const m of project.metrics ?? []) byId.set(m.id, { ...byId.get(m.id), ...m });
	return [...byId.values()];
}

function sourceValue(source, stats, advancementsDone) {
	if (source.advancements) return advancementsDone;
	const category = stats[ns(source.stat)] ?? {};
	if (source.key) return category[ns(source.key)] ?? 0;
	if (source.keys) return source.keys.reduce((sum, k) => sum + (category[ns(k)] ?? 0), 0);
	if (source.suffix) {
		const exclude = new Set((source.exclude ?? []).map(ns));
		return Object.entries(category)
			.filter(([k]) => k.endsWith(source.suffix) && !exclude.has(k))
			.reduce((sum, [, v]) => sum + v, 0);
	}
	return Object.values(category).reduce((sum, v) => sum + v, 0);
}

/** Computes a metric value for one player, already divided and rounded. */
export function computeMetric(metric, stats, advancementsDone) {
	const raw = metric.sources.reduce((sum, s) => sum + sourceValue(s, stats, advancementsDone), 0);
	const factor = 10 ** (metric.decimals ?? 0);
	return Math.round((raw / (metric.divisor ?? 1)) * factor) / factor;
}

/** Metric definition as exposed to the frontend (no source internals). */
export function publicMetric(metric) {
	const { sources, divisor, ...rest } = metric;
	return rest;
}
